"""
Numbers of a running game: search one (money, points...), search again after it changed, write another.

Used for the games that cannot have the in-game cheat menu (Unity, Unreal, RPG Maker, Godot...). Nothing is added to the
game and none of its files is touched: its memory is read and written while it runs, as the system allows between programs
of the same user. No import from F95Checker here, so that it can be tried alone:  python modules/memscan.py --selftest
"""
import contextlib
import ctypes
import dataclasses
import re
import struct
import sys

import numpy as np

CHUNK = 32 << 20                # memory read at once
MAX_FOUND = 30_000_000          # more places than that: the number is too common to go on
WINDOWS = sys.platform == "win32"


class GameMemoryError(Exception):
    """Something to say to the player, in plain words."""


# ---------------------------------------------------------------------------
# Memory of another program
# ---------------------------------------------------------------------------

if WINDOWS:
    from ctypes import wintypes

    class _Region(ctypes.Structure):            # MEMORY_BASIC_INFORMATION
        _fields_ = [("BaseAddress", ctypes.c_void_p), ("AllocationBase", ctypes.c_void_p), ("AllocationProtect", wintypes.DWORD),
                    ("PartitionId", wintypes.WORD), ("RegionSize", ctypes.c_size_t), ("State", wintypes.DWORD),
                    ("Protect", wintypes.DWORD), ("Type", wintypes.DWORD)]

    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _k32.OpenProcess.argtypes, _k32.OpenProcess.restype = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD), wintypes.HANDLE
    _k32.CloseHandle.argtypes = (wintypes.HANDLE,)
    _k32.VirtualQueryEx.argtypes = (wintypes.HANDLE, ctypes.c_void_p, ctypes.POINTER(_Region), ctypes.c_size_t)
    _k32.VirtualQueryEx.restype = ctypes.c_size_t
    _k32.ReadProcessMemory.argtypes = (wintypes.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t))
    _k32.WriteProcessMemory.argtypes = (wintypes.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t))

    class Process:
        ACCESS = 0x0400 | 0x0010 | 0x0020 | 0x0008          # query, read, write, operation
        COMMITTED, PRIVATE, IMAGE = 0x1000, 0x20000, 0x1000000
        WRITABLE = 0x04 | 0x08 | 0x40 | 0x80                # read-write, copy on write, and the executable ones
        GUARD = 0x100 | 0x01

        def __init__(self, pid: int):
            self.pid = pid
            self.handle = _k32.OpenProcess(self.ACCESS, False, pid)
            if not self.handle:
                if ctypes.get_last_error() == 5:
                    raise GameMemoryError("Windows refuses: the game was started as administrator. Start it normally, from F95Checker.")
                raise GameMemoryError("The game is not running any more.")

        def regions(self) -> list[tuple[int, int]]:
            found, address, info = [], 0, _Region()
            while _k32.VirtualQueryEx(self.handle, address, ctypes.byref(info), ctypes.sizeof(info)):
                base, size = info.BaseAddress or 0, info.RegionSize
                if info.State == self.COMMITTED and info.Type in (self.PRIVATE, self.IMAGE) \
                        and info.Protect & self.WRITABLE and not info.Protect & self.GUARD:
                    found.append((base, size))
                address = base + size
                if not size or address >= 1 << 47:
                    break
            return found

        def read(self, address: int, size: int) -> bytearray | None:
            data, done = bytearray(size), ctypes.c_size_t()
            buffer = (ctypes.c_char * size).from_buffer(data)
            ok = _k32.ReadProcessMemory(self.handle, address, buffer, size, ctypes.byref(done))
            del buffer
            return data if ok and done.value == size else None

        def write(self, address: int, data: bytes) -> bool:
            done = ctypes.c_size_t()
            return bool(_k32.WriteProcessMemory(self.handle, address, data, len(data), ctypes.byref(done))) and done.value == len(data)

        def close(self):
            if self.handle:
                _k32.CloseHandle(self.handle)
                self.handle = None
else:
    class Process:
        def __init__(self, pid: int):
            self.pid = pid
            try:
                self.file = open(f"/proc/{pid}/mem", "r+b", buffering=0)
            except FileNotFoundError:
                raise GameMemoryError("The game is not running any more." if sys.platform == "linux" else "This works on Windows and Linux only.")
            except OSError:
                raise GameMemoryError("The system refuses access to the memory of the game (see ptrace_scope).")

        def regions(self) -> list[tuple[int, int]]:
            found = []
            with contextlib.suppress(OSError), open(f"/proc/{self.pid}/maps") as maps:
                for line in maps:
                    parts = line.split(maxsplit=5)
                    name = parts[5].strip() if len(parts) > 5 else ""
                    if parts[1].startswith("rw") and parts[1][3] == "p" and not name.startswith(("[v", "/dev/")):
                        start, end = (int(x, 16) for x in parts[0].split("-"))
                        found.append((start, end - start))
            return found

        def read(self, address: int, size: int) -> bytes | None:
            try:
                self.file.seek(address)
                data = self.file.read(size)
            except (OSError, ValueError, OverflowError):
                return None
            return data if data and len(data) == size else None

        def write(self, address: int, data: bytes) -> bool:
            try:
                self.file.seek(address)
                return self.file.write(data) == len(data)
            except (OSError, ValueError, OverflowError):
                return False

        def close(self):
            with contextlib.suppress(OSError):
                self.file.close()


# ---------------------------------------------------------------------------
# Numbers
# ---------------------------------------------------------------------------

def parse(text: str) -> tuple[float, int] | None:
    """What is written on the screen -> (value, decimals): "$1,250", "1 250", "1.250.000", "12.5", "12,50", "-3"."""
    text = re.sub(r"[\s\u00a0\u202f'_]", "", text)
    m = re.search(r"-?\d[\d.,]*", text)
    if not m:
        return None
    number = m[0].rstrip(".,")
    signs = [c for c in number if c in ".,"]
    decimals = 0
    if signs:
        last = max(number.rfind("."), number.rfind(","))
        after = len(number) - last - 1
        # "1,250": thousands. "1,250.5", "12.5", "0.125": the last sign is the decimal one
        thousands = after == 3 and len(set(signs)) == 1 and not number.lstrip("-").startswith("0")
        if not thousands and signs.count(number[last]) == 1:
            decimals = after
            number = number[:last].replace(".", "").replace(",", "") + "." + number[last + 1:]
        else:
            number = number.replace(".", "").replace(",", "")
    return float(number), decimals


@dataclasses.dataclass(frozen=True, slots=True)
class Kind:
    name: str
    dtype: str                      # numpy type
    step: int = 4                   # distance between two places looked at
    factor: int = 1                 # stored = shown * factor + extra (numbers of JavaScript and Ruby games)
    extra: int = 0

    @property
    def decimal(self) -> bool:
        return "f" in self.dtype

    @property
    def size(self) -> int:
        return int(self.dtype[-1])

    def mask(self, values: np.ndarray, value: float, decimals: int) -> np.ndarray:
        if not self.decimal:
            return values == int(value) * self.factor + self.extra
        # a game shows 12.7 as 12 or as 13: both are looked for. With decimals on the screen: to half of the last one
        low, high = (value - .5, value + 1) if not decimals else (value - .6 * 10 ** -decimals, value + .6 * 10 ** -decimals)
        return (values > low) & (values < high)

    def fits(self, value: float, decimals: int) -> bool:
        if self.decimal:
            return True
        limit = 1 << (8 * self.size - 1)
        return not decimals and value == int(value) and -limit <= int(value) * self.factor + self.extra < limit

    def decode(self, data: bytes) -> float:
        value = np.frombuffer(data, self.dtype, 1)[0]
        return float(value) if self.decimal else (int(value) - self.extra) // self.factor

    def encode(self, value: float) -> bytes:
        return np.array([value if self.decimal else int(value) * self.factor + self.extra], self.dtype).tobytes()


WHOLE, FLOAT, DOUBLE = Kind("whole number", "<i4"), Kind("decimal number", "<f4"), Kind("decimal number (long)", "<f8")
BIG = Kind("large whole number", "<i8")
JAVASCRIPT, RUBY = Kind("whole number (JavaScript)", "<i4", factor=2), Kind("whole number (Ruby)", "<i4", factor=2, extra=1)


def kinds_for(engine: str) -> list[Kind]:
    low = engine.lower()
    kinds = [WHOLE, FLOAT, DOUBLE]
    if any(w in low for w in ("rpg", "html", "tyrano", "node", "nw")):
        kinds += [JAVASCRIPT, RUBY]
    return kinds


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------

class Search:
    """Places that hold a number. first() then next() as many times as needed: only the places that follow the number on
    the screen are left. Blocking: called from a thread."""

    def __init__(self, pids: list[int], engine: str = ""):
        self.processes = []
        failure = None
        for pid in pids:
            try:
                self.processes.append(Process(pid))
            except GameMemoryError as exc:
                failure = exc
        if not self.processes:
            raise failure or GameMemoryError("The game is not running any more.")
        self.kinds = kinds_for(engine)
        self.found: list[tuple] = []            # (process, kind, address of a block, its size, offsets in it)
        self.last: list[tuple] | None = None    # before the last next(), for back()
        self.done = self.total = 0              # bytes, for the progress bar
        self.stop = False
        self.before: dict[tuple, bytes] = {}    # (process, address) -> bytes before the first change
        self.kept: dict[tuple, bytes] = {}      # written again all the time

    @property
    def count(self) -> int:
        return sum(len(f[4]) for f in self.found)

    def first(self, value: float, decimals: int = 0) -> int:
        kinds = [k for k in self.kinds if k.fits(value, decimals)]
        if not decimals and abs(value) >= 1 << 31:
            kinds.append(BIG)
        regions = [(p, base, size) for p in self.processes for base, size in p.regions()]
        self.done, self.total, self.found, self.last = 0, sum(r[2] for r in regions) or 1, [], None
        if not regions:
            raise GameMemoryError("The game is not running any more.")
        count = 0
        for process, base, size in regions:
            for start in range(0, size, CHUNK):
                if self.stop:
                    return self.count
                length = min(CHUNK + 4, size - start)           # 4 more: a long number across two blocks
                data = process.read(base + start, length)
                self.done += min(CHUNK, size - start)
                if data is None:
                    continue
                for kind, offsets in self._look(data, min(length, CHUNK), kinds, value, decimals):
                    self.found.append((process, kind, base + start, length, offsets))
                    count += len(offsets)
                if count > MAX_FOUND:
                    self.found = []
                    raise GameMemoryError("Too many places hold this number. Make it bigger or less usual in the game first (not 0, 1 or 100).")
        return count

    @staticmethod
    def _look(data, length: int, kinds: list[Kind], value: float, decimals: int):
        for kind in kinds:
            for shift in range(0, kind.size, kind.step):
                n = (len(data) - shift) // kind.size
                if n <= 0:
                    continue
                with np.errstate(invalid="ignore"):
                    hits = np.flatnonzero(kind.mask(np.frombuffer(data, kind.dtype, n, shift), value, decimals))
                offsets = (hits * kind.size + shift).astype(np.uint32)
                offsets = offsets[offsets < length]
                if len(offsets):
                    yield kind, offsets

    def next(self, value: float, decimals: int = 0) -> int:
        """Keeps the places that hold this number now."""
        left, self.done, self.total = [], 0, len(self.found) or 1
        for process, kind, base, size, offsets in self.found:
            self.done += 1
            if not kind.fits(value, decimals):
                continue
            if len(offsets) > 64:
                data = process.read(base, size)
                if data is None:
                    continue
                units = np.frombuffer(data, np.uint8)
                values = units[offsets[:, None].astype(np.int64) + np.arange(kind.size)].copy().view(kind.dtype)[:, 0]
            else:
                parts = [process.read(base + int(o), kind.size) for o in offsets]
                offsets = offsets[[p is not None for p in parts]]
                values = np.frombuffer(b"".join(p for p in parts if p is not None), kind.dtype)
            with np.errstate(invalid="ignore"):
                offsets = offsets[kind.mask(values, value, decimals)]
            if len(offsets):
                left.append((process, kind, base, size, offsets))
        self.last, self.found = self.found, left
        return self.count

    def back(self) -> int:
        """Forgets the last next(): a typing mistake, or a number that moved while it was typed."""
        if self.last is not None:
            self.found, self.last = self.last, None
        return self.count

    def places(self, limit: int = 50) -> list[tuple]:
        """[(process, kind, address, what it holds now)]"""
        rows = []
        for process, kind, base, _, offsets in self.found:
            for offset in offsets[:limit - len(rows)]:
                data = process.read(base + int(offset), kind.size)
                if data is not None:
                    rows.append((process, kind, base + int(offset), kind.decode(data)))
            if len(rows) >= limit:
                break
        return rows

    def change(self, value: float, keep: bool = False, only: set[int] | None = None) -> int:
        """Writes the number in every place left (or only at these addresses). Returns how many."""
        done = 0
        for process, kind, address, _ in self.places(10 ** 6):
            if only is not None and address not in only:
                continue
            if not kind.decimal and not kind.fits(float(int(value)), 0):
                continue
            key, data = (process, address), kind.encode(value)
            old = process.read(address, kind.size)
            if old is None or not process.write(address, data):
                continue
            self.before.setdefault(key, bytes(old))
            if keep:
                self.kept[key] = data
            else:
                self.kept.pop(key, None)
            done += 1
        return done

    def keep_up(self) -> int:
        """Writes the kept numbers again. Called some times a second. 0 when the game is gone."""
        return sum(process.write(address, data) for (process, address), data in list(self.kept.items()))

    def put_back(self) -> int:
        self.kept.clear()
        done = sum(process.write(address, data) for (process, address), data in self.before.items())
        self.before.clear()
        return done

    def close(self):
        self.stop = True
        self.kept.clear()
        for process in self.processes:
            process.close()
        self.found, self.last = [], None


# ---------------------------------------------------------------------------
# Trial on another program (here and in the Windows build)
# ---------------------------------------------------------------------------

_TOY_GAME = r"""
import array, ctypes, sys
noise = array.array('i', range(3_000_000)); decimals = array.array('f', (i * .37 for i in range(1_000_000)))
class Hero(ctypes.Structure): _fields_ = [('pad', ctypes.c_int), ('money', ctypes.c_int), ('love', ctypes.c_float), ('xp', ctypes.c_double), ('gold', ctypes.c_longlong), ('js', ctypes.c_int)]
h = Hero(7, 1250, 42.4, 3100.0, 5_000_000_000, 2 * 777)
print('ready', flush=True)
for line in sys.stdin:
    name, _, v = line.strip().partition('=')
    if v: setattr(h, name, type(getattr(h, name))(float(v)))
    print(h.money, round(h.love, 2), h.xp, h.gold, h.js, flush=True)
"""


def selftest() -> bool:
    import subprocess
    import time
    game = subprocess.Popen([sys.executable, "-c", _TOY_GAME], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    good = True

    def say(line: str = "") -> list[str]:
        game.stdin.write(line + "\n")
        game.stdin.flush()
        return game.stdout.readline().split()

    def check(ok: bool, what: str):
        nonlocal good
        good &= bool(ok)
        print(("PASS " if ok else "FAIL ") + what, flush=True)
    try:
        game.stdout.readline()
        for name, start, steps, wanted, column, engine in (("money", 1250, (1180, 993), 99999, 0, "Unity (Mono)"), ("love", 42, (57, 31), 90, 1, "Unity (IL2CPP)"),
                                                            ("xp", 3100, (3217, 4021), 8000, 2, "Unreal"), ("gold", 5_000_000_000, (4_999_999_000,), 9_000_000_000, 3, "Unity"),
                                                            ("js", 777, (), 4000, 4, "RPGM MV")):
            search, t = Search([game.pid], engine), time.time()
            n = [search.first(start)]
            factor = 2 if name == "js" else 1
            for step in steps or (812, 655):
                say(f"{name}={step * factor}")
                n.append(search.next(step))
            check(1 <= n[-1] <= 20, f"{name}: {' -> '.join(map(str, n))} places, {time.time() - t:.1f} s")
            written = search.change(wanted)
            check(written and float(say()[column]) == wanted * factor, f"{name}: changed in the game ({say()[column]})")
            check(search.put_back() == written and float(say()[column]) == (steps or (812, 655))[-1] * factor, f"{name}: put back")
            if name == "money":
                search.change(500, keep=True)
                say("money=3")
                search.keep_up()
                check(say()[0] == "500", "money: kept, whatever the game does")
            search.close()
        pid = game.pid
    finally:
        game.kill()
        game.wait()
    try:
        Search([pid]).first(5)
        check(False, "a game that was closed: said")
    except GameMemoryError as exc:
        check("not running" in str(exc), "a game that was closed: said")
    return good


if __name__ == "__main__" and "--selftest" in sys.argv:
    sys.exit(0 if selftest() else 1)
