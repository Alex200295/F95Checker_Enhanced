"""
Toy scripts generator: animation video -> funscript (strokes) + air pressure track.

Works without F95Checker's GUI (pure functions) so it can be tested and run from a worker thread.

How a script is made from an animation (no AI, only the pixels' motion):
 1. Decode the video small and in grayscale (96x54 at 20 fps): PyAV if installed, else ffmpeg.
 2. Keep the pixels that move the most (the "action" area of the loop).
 3. The 1st principal component of those pixels over time = the back-and-forth movement.
 4. Band-pass 0.4-4 Hz (24-240 strokes / min) by FFT. FFT is circular, so a looping
    animation gives a script that loops seamlessly too.
 5. Each top / bottom of that curve = one funscript action (pos 100 / 0), the stroke
    length follows the amount of motion (small moves = short strokes).
 6. Air pressure (Lovense Max "Constrict"): the scene intensity (strokes per second x motion
    energy), smoothed over seconds, because the pump is slow.

The vibration is NOT stored: the player derives it from the strokes (speed + position), so
funscripts downloaded from the internet drive the toy exactly like generated ones.
"""
import concurrent.futures
import contextlib
import dataclasses
import errno
import io
import json
import os
import pathlib
import pickle
import re
import shutil
import subprocess
import tempfile
import threading
import time
import zlib

VIDEO_EXTS = (".webm", ".ogv", ".mp4", ".mkv", ".avi", ".m4v", ".mpg", ".mpeg", ".mov")
GENERATOR = "F95Checker toygen 3"
OLD_GENERATORS = ("F95Checker toygen 1", "F95Checker toygen 2")   # wrong length (and lost strokes): made again
FPS = 20
WIDTH, HEIGHT = 96, 54
MAX_SECONDS = 180            # longer videos are cutscenes, analysing the first 3 minutes is enough
MIN_HZ, MAX_HZ = 0.4, 4.0    # 24..240 strokes per minute


# ---------------------------------------------------------------------------
# Ren'Py archives (.rpa): read the index safely, extract one file
# ---------------------------------------------------------------------------

class _SafeUnpickler(pickle.Unpickler):
    """A .rpa index only contains dicts / lists / tuples / str / bytes / int: refuse any class (no code execution)."""
    def find_class(self, module, name):
        if (module, name) == ("_codecs", "encode"):         # how Python 3 writes bytes in an old pickle (repacked archives)
            return lambda text, *_: text.encode("latin-1")
        if name == "bytes" and module in ("__builtin__", "builtins"):
            return lambda *_: b""                            # same, for empty bytes
        raise pickle.UnpicklingError(f"refused {module}.{name}")


def rpa_index(path: pathlib.Path) -> dict[str, tuple[int, int, bytes]]:
    """{'images/xx.webm': (offset, length, prefix)} for RPA-3.0 / 3.2 / 2.0 archives. {} if unreadable."""
    try:
        with open(path, "rb") as f:
            header = f.readline(300).decode("latin-1").split()
            if not header or header[0] not in ("RPA-3.0", "RPA-3.2", "RPA-2.0"):
                return {}
            offset = int(header[1], 16)
            key = 0
            if header[0] == "RPA-3.0":
                for part in header[2:]:
                    key ^= int(part, 16)
            elif header[0] == "RPA-3.2":
                for part in header[3:]:
                    key ^= int(part, 16)
            f.seek(offset)
            raw = _SafeUnpickler(io.BytesIO(zlib.decompress(f.read()))).load()
    except Exception:
        return {}
    index = {}
    for name, entries in raw.items():
        if isinstance(name, bytes):
            name = name.decode("utf-8", "replace")
        if not entries:
            continue
        entry = entries[0]
        off, length = entry[0] ^ key, entry[1] ^ key
        prefix = entry[2] if len(entry) > 2 else b""
        if isinstance(prefix, str):
            prefix = prefix.encode("latin-1")
        index[name.replace("\\", "/")] = (off, length, prefix or b"")
    return index


def rpa_extract(path: pathlib.Path, entry: tuple[int, int, bytes], dest: pathlib.Path):
    off, length, prefix = entry
    with open(path, "rb") as src, open(dest, "wb") as out:
        src.seek(off)
        out.write(prefix)
        remaining = length - len(prefix)
        while remaining > 0:
            chunk = src.read(min(remaining, 1 << 20))
            if not chunk:
                break
            out.write(chunk)
            remaining -= len(chunk)


@dataclasses.dataclass(slots=True)
class Video:
    key: str                       # path as Ren'Py names it, relative to game/ ("images/ep9/sex1.webm"), lowercase
    path: pathlib.Path             # loose file, or the .rpa containing it
    entry: tuple | None = None     # rpa entry, None for loose files
    size: int = 0


NEW_TAG = ".f95new"          # a video that HD & 60 fps is making (remaster.py): not one of the game's


def is_junk(name: str) -> bool:
    """Files that Macs leave next to the real ones ("._sex1.webm", a __MACOSX folder in a .zip): no picture, no video inside."""
    parts = name.replace("\\", "/").split("/")
    return parts[-1].startswith("._") or any(part.lower() == "__macosx" for part in parts[:-1])


def list_videos(game_dir: pathlib.Path) -> list[Video]:
    """Every animation of a Ren'Py game: loose in game/ and inside its .rpa archives. Loose files win (Ren'Py does the same)."""
    videos: dict[str, Video] = {}
    archives = []
    for cur, dirs, files in os.walk(game_dir):
        dirs[:] = [d for d in dirs if d.lower() not in ("cache", "saves", "__pycache__", "toy_scripts", "__macosx")]
        for name in files:
            if is_junk(name):
                continue
            full = pathlib.Path(cur) / name
            low = name.lower()
            if low.endswith(VIDEO_EXTS) and NEW_TAG not in low:
                key = full.relative_to(game_dir).as_posix().lower()
                try:
                    size = full.stat().st_size
                except OSError:
                    size = 0
                videos[key] = Video(key, full, None, size)
            elif low.endswith(".rpa"):
                archives.append(full)
    for archive in sorted(archives):
        for name, entry in rpa_index(archive).items():
            key = name.lower()
            if key.endswith(VIDEO_EXTS) and key not in videos and not is_junk(key):
                videos[key] = Video(key, archive, entry, entry[1])
    return sorted(videos.values(), key=lambda v: v.key)


def video_key(filename: str) -> str:
    """Normalises what the game reports ('images/Ep9/Sex 1.webm', 'game/images/..') to the key of list_videos()."""
    key = filename.replace("\\", "/").strip().lower()
    key = re.sub(r"^<[^>]*>", "", key)   # Ren'Py playback specs: "<loop 2.0>images/a.webm"
    if key.startswith("game/"):
        key = key[5:]
    return key.lstrip("/")


def script_name(key: str) -> str:
    """Cache file name for a video key: 'images/ep9/sex1.webm' -> 'images__ep9__sex1.funscript'."""
    stem = key.rsplit(".", 1)[0]
    return re.sub(r"[^a-z0-9_\-\.]+", "_", stem.replace("/", "__")) + ".funscript"


# ---------------------------------------------------------------------------
# Decoding
# ---------------------------------------------------------------------------

def find_ffmpeg(custom: str = "") -> str | None:
    if custom and pathlib.Path(custom).is_file():
        return custom
    # shipped with the release (<app>/tools/ffmpeg/bin): a recent ffmpeg, before an older one on PATH
    # (common.meta and not modules.globals: this module also runs in the worker processes)
    from common.meta import self_path
    for name in ("ffmpeg.exe", "ffmpeg"):
        for bundled in (self_path / "tools" / "ffmpeg" / "bin" / name, self_path / "tools" / "ffmpeg" / name):
            if bundled.is_file():
                return str(bundled)
    found = shutil.which("ffmpeg")
    if found:
        return found
    for candidate in (r"C:\ffmpeg\bin\ffmpeg.exe", r"C:\Program Files\ffmpeg\bin\ffmpeg.exe"):
        if pathlib.Path(candidate).is_file():
            return candidate
    return None


def decoder_available(ffmpeg: str = "") -> str:
    """'PyAV' / 'ffmpeg' / '' (no way to decode videos)."""
    try:
        import av  # noqa: F401
        return "PyAV"
    except Exception:
        pass
    return "ffmpeg" if find_ffmpeg(ffmpeg) else ""


# ---- VP9 (nearly every animation): read without its last step, a filter that smooths the edges of the blocks.
# Useless to follow a movement, and a fifth of the time. ffmpeg has no option for it: its level is set to 0 in the
# header of each frame (VP9 bitstream specification, 6.2 uncompressed_header).

def _vp9_frame(data: bytearray, offset: int):
    pos = offset * 8

    def bits(count):
        nonlocal pos
        value = 0
        for _ in range(count):
            value = value << 1 | (data[pos >> 3] >> (7 - (pos & 7)) & 1)
            pos += 1
        return value

    def color():
        if profile >= 2:
            bits(1)
        if bits(3) != 7:
            bits(1)
            if profile & 1:
                bits(3)
        elif profile & 1:
            bits(1)

    def render_size():
        if bits(1):
            bits(32)

    if bits(2) != 2:
        return
    profile = bits(1) | bits(1) << 1
    if profile == 3:
        bits(1)
    if bits(1):                                          # a frame already decoded is shown again: nothing to change
        return
    inter, show, resilient = bits(1), bits(1), bits(1)
    if not inter:
        bits(24)
        color()
        bits(32)
        render_size()
    else:
        intra_only = 0 if show else bits(1)
        if not resilient:
            bits(2)
        if intra_only:
            bits(24)
            if profile > 0:
                color()
            bits(8 + 32)
            render_size()
        else:
            bits(8 + 12)
            for _ in range(3):
                if bits(1):
                    break
            else:
                bits(32)
            render_size()
            bits(1)
            if not bits(1):
                bits(2)
    if not resilient:
        bits(2)
    bits(2)
    for at in range(pos, pos + 6):                       # loop_filter_level
        data[at >> 3] &= ~(128 >> (at & 7)) & 255


def vp9_light(packet: bytes) -> bytes:
    """The same packet, its frames (one, or several in a superframe) without loop filter."""
    data = bytearray(packet)
    marker = data[-1]
    if marker & 0xe0 == 0xc0:
        count, width = (marker & 7) + 1, (marker >> 3 & 3) + 1
        size = 2 + width * count
        if len(data) >= size and data[-size] == marker:
            offset, index = 0, len(data) - size + 1
            for i in range(count):
                length = int.from_bytes(data[index + i * width:index + (i + 1) * width], "little")
                if length:
                    _vp9_frame(data, offset)
                offset += length
            return bytes(data)
    _vp9_frame(data, 0)
    return bytes(data)


class NoPicture(ValueError):
    """Nothing to follow in this file: empty, cut before its first picture, or sound only. Trying again is useless."""


def _shown(container, stream):
    """(pts, frame) of a video, as ffmpeg gives them."""
    import av
    last = None
    for packet in container.demux(stream):
        if not packet.size and packet.pts is not None:   # Theora (.ogv): "same picture again". ffmpeg itself refuses it
            if last is not None:
                yield packet.pts, last
            continue
        try:
            frames = stream.codec_context.decode(packet)
        except av.error.InvalidDataError:                # a damaged picture: the others are still good
            continue
        for last in frames:
            yield last.pts, last


# NVIDIA's own decoders: they also make the pictures smaller, so only tiny ones come back from the graphics card
CUVID = {"vp9": "vp9_cuvid", "vp8": "vp8_cuvid", "h264": "h264_cuvid", "hevc": "hevc_cuvid", "av1": "av1_cuvid",
         "libdav1d": "av1_cuvid", "libvpx-vp9": "vp9_cuvid", "mpeg4": "mpeg4_cuvid"}
CUVID_SIZE = (WIDTH * 5, HEIGHT * 5)        # 480 x 270: reduced in two steps, like the processor does (no flickering)


def _pictures(container, stream, threads: int, device: str):
    """(pts, frame) of a video, decoded by the processor or the graphics card."""
    import av
    context = stream.codec_context
    name = context.name
    if device == "cuvid":
        if name not in CUVID:
            raise ValueError(f"{name}: not decoded by the graphics card")
        size = (context.width, context.height)
        extra = context.extradata
        context = av.CodecContext.create(CUVID[name], "r")
        context.width, context.height = size
        if extra:
            context.extradata = extra
        if size[0] > CUVID_SIZE[0] and size[1] > CUVID_SIZE[1]:
            context.options = {"resize": f"{CUVID_SIZE[0]}x{CUVID_SIZE[1]}"}
        sent = received = 0
        last_sent = last_received = last = None
        for packet in container.demux(stream):
            if packet.size:
                sent += 1
                if packet.pts is not None:
                    last_sent = max(packet.pts, last_sent if last_sent is not None else packet.pts)
            for frame in context.decode(packet if packet.size else None):
                received += 1
                last, last_received = frame, frame.pts
                yield frame.pts, frame
        if received < sent * 0.9:
            raise ValueError("pictures lost by the graphics card")
        if last is not None and None not in (last_sent, last_received) and last_sent > last_received:
            yield last_sent, last       # VP9 with hidden pictures: the very last one never comes out (measured on an
        return                          # RTX 3060). The one before stands in for it: the length stays exact
    if device:
        yield from _shown(container, stream)
        return
    stream.thread_type = "AUTO"
    if threads:
        context.thread_count = threads
    if name != "vp9":
        context.options = {**context.options, "skip_loop_filter": "all"}       # the same filter, in the other formats
        yield from _shown(container, stream)
        return
    for packet in container.demux(stream):
        if packet.size:
            with contextlib.suppress(IndexError):        # cut short: as it is
                light = av.Packet(vp9_light(bytes(packet)))
                light.pts, light.dts, light.time_base = packet.pts, packet.dts, packet.time_base
                packet = light
        for frame in context.decode(packet):
            yield frame.pts, frame


def _decode_av(source, threads: int = 0, device: str = ""):
    """source: path, or a file object (video read from an archive). (frames at FPS, real length in ms).
    threads: of the decoder (0 = all). device: decoded by the graphics card (an exception if it cannot)."""
    import av
    import numpy as np
    frames = []
    shown = None                             # frame on screen until the next one
    end = 0.0

    def fill(until: float):
        """Like a screen refreshed FPS times a second: each time slot gets the frame shown at that moment.
        Counting the frames instead gave scripts up to 1.8 times too long (60 fps) or twice too short (10 fps)."""
        small = None
        while shown is not None and len(frames) / FPS < until - 2e-3:      # times are rounded to 1 ms in .webm
            if small is None:
                small = shown.reformat(width=WIDTH, height=HEIGHT, format="gray").to_ndarray()
            frames.append(small)

    extra = {}
    if hasattr(source, "read"):
        source.seek(0)
    else:
        source = str(source)
    if device and device != "cuvid":
        from av.codec.hwaccel import HWAccel
        extra["hwaccel"] = HWAccel(device, allow_software_fallback=False)
    try:
        container = av.open(source, **extra)
    except (av.error.InvalidDataError, av.error.EOFError) as exc:
        raise NoPicture(f"not a video: {exc.strerror}") from exc
    with container:
        if not container.streams.video:
            raise NoPicture("sound only, no picture")
        stream = container.streams.video[0]
        step = 1 / float(stream.average_rate) if stream.average_rate else 1 / FPS
        tick = float(stream.time_base) if stream.time_base else 0.0
        start = None
        for pts, frame in _pictures(container, stream, threads, device):
            t = pts * tick if pts is not None and tick else end + (start or 0.0)
            if start is None:
                start = t
            t -= start
            if t >= MAX_SECONDS:
                break
            fill(t)
            shown, end = frame, max(end, t + step)
        fill(end)
    if not frames:
        raise NoPicture("no picture in the file")
    return np.asarray(frames, dtype=np.float32), int(round(end * 1000))


def _decode_ffmpeg(path: pathlib.Path, ffmpeg: str):
    """(frames at FPS, length in ms)."""
    import numpy as np
    cmd = [
        ffmpeg, "-v", "error", "-nostdin", "-t", str(MAX_SECONDS), "-i", str(path), "-an",
        "-vf", f"fps={FPS},scale={WIDTH}:{HEIGHT},format=gray", "-f", "rawvideo", "-",
    ]
    flags = 0x08000000 if os.name == "nt" else 0   # CREATE_NO_WINDOW: no console popping up on Windows
    proc = subprocess.run(cmd, capture_output=True, timeout=300, creationflags=flags)
    if proc.returncode != 0:
        raise ValueError(proc.stderr.decode("utf-8", "replace").strip()[:300] or f"ffmpeg exit {proc.returncode}")
    raw = np.frombuffer(proc.stdout, dtype=np.uint8)
    count = raw.size // (WIDTH * HEIGHT)
    if count == 0:
        raise ValueError("no frame decoded")
    return raw[:count * WIDTH * HEIGHT].reshape(count, HEIGHT, WIDTH).astype(np.float32), int(round(count * 1000 / FPS))


GPU_VIDEOS = 4                # videos decoded by the graphics card at once, next to those of the processor
gpu_done = 0                  # scripts made with it in this session
_gpu_lock = threading.Lock()
_gpu_slots = threading.Semaphore(GPU_VIDEOS)
_gpu_device: str | None = None          # None = not checked yet, "" = not used
_gpu_tries = 0                          # videos it failed on: one of them can be in a format the card does not know


GPU_DEVICES = ("cuvid", "cuda", "d3d11va") if os.name == "nt" else ("cuvid", "cuda")
# Run by F95Checker.exe -c: exit code 10 + number of the device that works
_GPU_TEST = """import os, sys
n = 0
try:
    from modules import toygen
    n = toygen.test_gpu(sys.argv[-1])
except BaseException:
    pass
os._exit(10 + n)"""


def test_gpu(source) -> int:
    """First device (1 = the first of GPU_DEVICES) that gives the same pictures, at the same times, as the processor,
    GPU_VIDEOS videos at once. 0 = none."""
    import numpy as np
    ref, ref_length = _decode_av(source)
    for i, device in enumerate(GPU_DEVICES):
        try:
            if hasattr(source, "read"):
                results = [_decode_av(source, device=device)]
            else:
                with concurrent.futures.ThreadPoolExecutor(GPU_VIDEOS) as pool:
                    results = list(pool.map(lambda _: _decode_av(source, device=device), range(GPU_VIDEOS)))
            if all(f.shape == ref.shape and n == ref_length and float(np.abs(f - ref).mean()) < 4 for f, n in results):
                return i + 1
        except Exception:
            continue
    return 0


def check_gpu(source, start_cmd: list | None = None) -> str:
    """Graphics card decoding, checked in each session on a real video (3 at most). Name of the device, or "".
    start_cmd: command of F95Checker. The test then runs in its own process: a faulty driver closes that one, not the app."""
    global _gpu_device, _gpu_tries
    with _gpu_lock:
        if _gpu_device is None:
            _gpu_tries += 1
            found, tmp = 0, None
            try:
                if start_cmd is None:
                    found = test_gpu(source)
                else:
                    if hasattr(source, "read"):
                        fd, tmp = tempfile.mkstemp(prefix="f95toy_")
                        with open(fd, "wb") as f:
                            source.seek(0)
                            shutil.copyfileobj(source, f)
                    code = subprocess.run([*start_cmd, "-c", _GPU_TEST, str(tmp or source)], timeout=90, stdin=subprocess.DEVNULL,
                                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                          creationflags=0x08000000 if os.name == "nt" else 0).returncode
                    found = code - 10 if 10 < code <= 10 + len(GPU_DEVICES) else 0
            except Exception:
                found = 0
            finally:
                if tmp:
                    with contextlib.suppress(OSError):
                        os.unlink(tmp)
            if found:
                _gpu_device = GPU_DEVICES[found - 1]
            elif _gpu_tries >= 3:
                _gpu_device = ""
        return _gpu_device or ""


use_gpu = True               # Toy settings


def decode(source, ffmpeg: str = "", threads: int = 0, gpu: bool = True):
    """(grayscale frames [T, 54, 96] float32 at FPS, real length in ms). source: path or file object.
    gpu: on the graphics card, if it was checked and is free."""
    global gpu_done
    try:
        import av  # noqa: F401
    except ImportError:
        exe = find_ffmpeg(ffmpeg)
        if not exe:
            raise RuntimeError("No video decoder: install PyAV (pip install av) or ffmpeg")
        return _decode_ffmpeg(source, exe)
    if gpu and use_gpu and _gpu_device and _gpu_slots.acquire(blocking=False):
        try:
            result = _decode_av(source, device=_gpu_device)
            gpu_done += 1
            return result
        except Exception:
            pass                             # format the card does not know: the processor does it
        finally:
            _gpu_slots.release()
    return _decode_av(source, threads)


# ---------------------------------------------------------------------------
# Analysis
# ---------------------------------------------------------------------------

@dataclasses.dataclass(slots=True)
class Analysis:
    duration_ms: int
    actions: list[dict]          # funscript actions [{"at": ms, "pos": 0..100}]
    air: list[list]              # [[ms, 0..1], ...] constrict / air pump level
    bpm: float                   # strokes per minute (0 = no rhythm found: still / slow scene)
    energy: float                # 0..1 overall motion amount
    periodicity: float           # 0..1 how clearly rhythmic the motion is


def _smooth(x, n):
    import numpy as np
    n = min(int(n), x.size)
    if n <= 1 or x.size < 2:
        return x
    kernel = np.ones(n, dtype=np.float32) / n
    pad = np.concatenate([x[-n:], x, x[:n]])        # circular (looping animations)
    return np.convolve(pad, kernel, mode="same")[n:-n]


MIN_SWING = 0.3               # smaller back-and-forth = hesitation, not a stroke (a full stroke is about 2)
MIN_FAST_SWING = 0.7          # the same between two turns closer than min_gap (a real thrust can be quick)


def _extrema(s, min_gap):
    """Alternating maxima / minima of s: [(index, is_top)]. Hesitations are removed smallest first, as a top + bottom
    pair: the strokes around them stay whole."""
    import numpy as np
    sign = np.sign(np.diff(s))
    for i in range(1, sign.size):                    # flat parts take the previous slope
        if sign[i] == 0:
            sign[i] = sign[i - 1]
    turns = [int(i) for i in np.where(np.diff(sign) != 0)[0] + 1]
    while len(turns) > 1:
        idx = np.asarray(turns)
        swing = np.abs(np.diff(s[idx]))
        small = np.where(np.diff(idx) < min_gap, swing < MIN_FAST_SWING, swing < MIN_SWING) | (np.diff(idx) < 2)
        if not small.any():
            break
        k = int(np.argmin(np.where(small, swing, np.inf)))
        del turns[k:k + 2]
    return [(i, bool(sign[i - 1] > 0)) for i in turns]


MIN_ANALYSIS_SECONDS = 12


def _dominant_hz(signal, lo, hi):
    """(frequency, share of the power) of the strongest periodic component of signal within [lo, hi] Hz."""
    import numpy as np
    sig = signal - signal.mean()
    power = np.abs(np.fft.rfft(sig)) ** 2
    freqs = np.fft.rfftfreq(sig.size, d=1 / FPS)
    band = (freqs >= lo) & (freqs <= hi)
    if not band.any() or power[1:].sum() <= 0:
        return 0.0, 0.0
    i = int(np.argmax(np.where(band, power, 0)))
    return float(freqs[i]), float(power[max(i - 1, 1):i + 2].sum() / (power[1:].sum() + 1e-9))


def _interp_pos(a: dict, b: dict, at: int) -> int:
    if b["at"] == a["at"]:
        return b["pos"]
    return int(round(a["pos"] + (b["pos"] - a["pos"]) * (at - a["at"]) / (b["at"] - a["at"])))


def _components(x):
    """The 3 main movements of x [frames, pixels], strongest first (same as an SVD, several times faster)."""
    import numpy as np
    small = x.shape[0] <= x.shape[1]
    weights, vectors = np.linalg.eigh((x @ x.T if small else x.T @ x).astype(np.float64))
    order = np.argsort(weights)[::-1][:3]
    if small:
        return [vectors[:, k] * np.sqrt(max(0.0, weights[k])) for k in order]
    return [x @ vectors[:, k] for k in order]


def analyze(frames, length_ms: int = 0) -> Analysis:
    """length_ms: real length of the video (the frames only give it to the nearest 1 / FPS)."""
    import numpy as np
    loop_count = frames.shape[0]
    duration_ms = int(length_ms or round(loop_count * 1000 / FPS))
    frame_ms = duration_ms / loop_count
    if loop_count < FPS // 2:                         # < 0.5 s: a still image / title card
        return Analysis(duration_ms, [{"at": 0, "pos": 0}], [[0, 0.0]], 0.0, 0.0, 0.0)
    # Ren'Py animations are short loops (1-6 s): tile the loop to >= 12 s, which is exact for a loop
    # and gives the FFT enough resolution / the stroke detection enough cycles. Actions of the
    # first loop are kept at the end.
    repeats = max(1, int(np.ceil(MIN_ANALYSIS_SECONDS * FPS / loop_count)))
    if repeats > 1:
        frames = np.concatenate([frames] * repeats, axis=0)
    count = frames.shape[0]

    flat = frames.reshape(count, -1)
    flat = flat - flat.mean(axis=1, keepdims=True)    # ignore global fades / flashes
    diff = np.abs(np.diff(flat, axis=0)).mean(axis=1)
    contrast = float(np.percentile(np.abs(flat), 90)) + 1.0
    # Motion energy per frame, 0..1 (frame diff relative to the image contrast, saturates at 12 %)
    motion = np.clip(np.concatenate([diff[:1], diff]) / contrast / 0.12, 0, 1)
    energy = float(np.clip(np.percentile(motion, 75), 0, 1))

    # Pixels that move the most = the action area
    std = flat.std(axis=0)
    mask = std >= np.percentile(std, 85)
    x = flat[:, mask]
    x = x - x.mean(axis=0, keepdims=True)

    # Principal components of the moving area, keep the most rhythmic one
    try:
        components = _components(x)
    except np.linalg.LinAlgError:
        components = [np.zeros(count)]
    freqs = np.fft.rfftfreq(count, d=1 / FPS)
    band = (freqs >= MIN_HZ) & (freqs <= MAX_HZ)
    best = None
    for k, comp in enumerate(components):
        spec = np.fft.rfft(comp)
        power = np.abs(spec) ** 2
        total = power[1:].sum() + 1e-9
        if not band.any():
            break
        inband = power[band].sum() / total
        peak_i = np.argmax(np.where(band, power, 0))
        # periodicity: share of the power around the main peak (±1 bin + 1st harmonic)
        bins = {b for b in (peak_i - 1, peak_i, peak_i + 1, 2 * peak_i - 1, 2 * peak_i, 2 * peak_i + 1) if 1 <= b < power.size}
        periodicity = float(min(1.0, sum(power[b] for b in bins) / total))
        score = inband * (0.5 + periodicity) * (1.0 if k == 0 else 0.85)
        if best is None or score > best[0]:
            best = (score, comp, spec, peak_i, periodicity)

    if best is None or energy < 0.04:
        # still or nearly still scene: no strokes, air follows the (tiny) motion
        return Analysis(duration_ms, [{"at": 0, "pos": 0}, {"at": duration_ms, "pos": 0}],
                        [[0, round(energy * 0.5, 3)]], 0.0, energy, 0.0)

    _, comp, spec, peak_i, periodicity = best
    main_hz = float(freqs[peak_i])
    # Cross-check: the motion energy peaks twice per stroke (once per direction). If the principal
    # component is not clearly rhythmic but the energy is, trust the energy (half its frequency).
    energy_hz, energy_share = _dominant_hz(motion, MIN_HZ * 2, MAX_HZ * 2)
    if energy_hz and energy_share > periodicity and energy_share > 0.3 and abs(energy_hz / 2 - main_hz) > 0.15:
        target = energy_hz / 2
        peak_i = int(np.argmin(np.abs(freqs - target)))
        main_hz = float(freqs[peak_i])
        periodicity = energy_share
    # Band-pass around the rhythm: from 0.6x the main frequency up to 2.6x (keeps the stroke shape)
    lo, hi = max(MIN_HZ, main_hz * 0.6), min(MAX_HZ * 1.3, max(main_hz * 2.6, main_hz + 0.8))
    filt = spec.copy()
    filt[(freqs < lo) | (freqs > hi)] = 0
    s = np.fft.irfft(filt, n=count)
    s = s / (np.percentile(np.abs(s), 95) + 1e-9)

    period = FPS / main_hz if main_hz > 0 else FPS
    min_gap = max(2, int(period * 0.35))
    local_motion = _smooth(motion, max(1, int(period)))
    if repeats > 1:
        # a loop: turns of the middle one of 3 copies (no edge), shifted back to 0
        turns = [(i - loop_count, top) for i, top in _extrema(np.tile(s[:loop_count], 3), min_gap) if loop_count <= i < 2 * loop_count]
    else:
        turns = _extrema(s, min_gap)

    actions = []
    for i, top in turns:
        amp = min(1.0, abs(float(s[i])))
        # stroke length 30..100 %: size of this movement x absolute motion around it (gentle scenes = short strokes)
        length = 0.3 + 0.7 * min(1.0, amp) * (0.35 + 0.65 * min(1.0, float(local_motion[i]) / 0.35))
        half = 50 * length
        pos = 50 + half if top else 50 - half
        actions.append({"at": int(round(i * frame_ms)), "pos": int(round(np.clip(pos, 0, 100)))})
    if repeats > 1 and len(actions) > 1 and actions[0]["at"] > 0:
        last = {"at": actions[-1]["at"] - duration_ms, "pos": actions[-1]["pos"]}
        actions.insert(0, {"at": 0, "pos": _interp_pos(last, actions[0], 0)})
    if not actions:
        actions = [{"at": 0, "pos": 0}]
    if actions[0]["at"] > 0:
        actions.insert(0, {"at": 0, "pos": actions[-1]["pos"]})   # loop: start where the end lands

    bpm = 60.0 * main_hz * 1000 / FPS / frame_ms if periodicity >= 0.15 else 60000.0 * len(turns) / 2 / max(duration_ms, 1)

    # Air pressure: scene intensity (rhythm x motion), smoothed over 3 s, quantised later by the player
    speed_factor = min(1.0, bpm / 150.0)
    intensity = np.clip(_smooth(motion, FPS * 3) / max(energy, 1e-3), 0, 1.5) * (0.35 + 0.65 * speed_factor)
    intensity = np.clip(intensity * (0.4 + 0.6 * energy), 0, 1)
    air = []
    step = FPS * 2                                       # one point every 2 s at most
    count = loop_count                                   # air of the first loop only
    for i in range(0, count, step):
        level = round(float(intensity[i:i + step].mean()), 3)
        if not air or abs(air[-1][1] - level) >= 0.08:
            air.append([int(i * frame_ms), level])
    return Analysis(duration_ms, actions, air or [[0, 0.0]], round(bpm, 1), round(energy, 3), round(periodicity, 3))


def to_funscript(result: Analysis, source: str) -> dict:
    return {
        "version": "1.0",
        "inverted": False,
        "range": 100,
        "actions": result.actions,
        "metadata": {
            "creator": GENERATOR,
            "description": f"Generated from {source}",
            "duration": round(result.duration_ms / 1000, 3),   # OpenFunscripter convention: seconds
        },
        "f95toy": {
            "generator": GENERATOR,
            "duration_ms": result.duration_ms,
            "air": result.air,
            "bpm": result.bpm,
            "energy": result.energy,
            "periodicity": result.periodicity,
        },
    }


MAX_IN_MEMORY = 300_000_000   # bigger videos of an archive go through a temporary file


@contextlib.contextmanager
def open_video(video: Video):
    """Path of a loose video, or the video read from its archive: in memory (no temporary file) when PyAV is there."""
    if video.entry is None:
        yield video.path
        return
    offset, length, prefix = video.entry
    if length <= MAX_IN_MEMORY and decoder_available() == "PyAV":
        with open(video.path, "rb") as f:
            f.seek(offset)
            yield io.BytesIO(prefix + f.read(length - len(prefix)))
        return
    fd, tmp = tempfile.mkstemp(prefix="f95toy_", suffix=os.path.splitext(video.key)[1])
    os.close(fd)
    try:
        rpa_extract(video.path, video.entry, pathlib.Path(tmp))
        yield pathlib.Path(tmp)
    finally:
        with contextlib.suppress(OSError):
            os.unlink(tmp)


def disk_full(exc: BaseException) -> bool:
    return isinstance(exc, OSError) and (exc.errno in (errno.ENOSPC, errno.EDQUOT) or getattr(exc, "winerror", None) in (39, 112))


def _write(target: pathlib.Path, text: str, no_room=None):
    """no_room(): called while the drive is full, waits a little; False = give up."""
    tmp = target.with_suffix(".tmp")
    tries = 0
    while True:
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            tmp.write_text(text, encoding="utf-8")
            os.replace(tmp, target)
            return
        except OSError as exc:
            with contextlib.suppress(OSError):
                tmp.unlink()
            if disk_full(exc):
                if no_room is None or not no_room():
                    raise
            elif isinstance(exc, PermissionError) and tries < 20:      # an antivirus reads the new file
                tries += 1
                time.sleep(0.1)
            else:
                raise


UNREADABLE = "no_picture.json"   # {script name: [size of the file, DECODER]}: files without a picture, not tried again
DECODER = 2                      # + 1 when more files can be read: those are tried again
_unreadable_lock = threading.Lock()


def unreadable(out_dir: pathlib.Path) -> dict[str, list[int]]:
    with contextlib.suppress(OSError, ValueError):
        data = json.loads((out_dir / UNREADABLE).read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return data
    return {}


def generate(video: Video, out_dir: pathlib.Path, ffmpeg: str = "", threads: int = 0, gpu: bool = True, no_room=None) -> pathlib.Path:
    """Analyse one video and write its .funscript in out_dir. Returns the script path. no_room: see _write()."""
    target = out_dir / script_name(video.key)
    try:
        with open_video(video) as source:
            frames, length_ms = decode(source, ffmpeg, threads, gpu)
    except NoPicture:
        with _unreadable_lock, contextlib.suppress(OSError):
            _write(out_dir / UNREADABLE, json.dumps({**unreadable(out_dir), target.name: [video.size, DECODER]}))
        raise
    result = analyze(frames, length_ms)
    _write(target, json.dumps(to_funscript(result, video.key)), no_room)
    return target


# ---------------------------------------------------------------------------
# Reading scripts (generated or downloaded) for the player
# ---------------------------------------------------------------------------

@dataclasses.dataclass(slots=True)
class Script:
    times: list[int]             # ms, sorted
    pos: list[float]             # 0..1
    duration_ms: int
    air: list[tuple[int, float]]
    generated: bool
    path: str = ""
    outdated: bool = False       # generated by an older version (wrong length, lost strokes): to be made again


def load_script(path: pathlib.Path) -> Script | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        actions = sorted(
            ((int(a["at"]), float(a["pos"])) for a in data.get("actions", []) if "at" in a and "pos" in a),
            key=lambda a: a[0],
        )
    except Exception:
        return None
    if not actions:
        return None
    rng = float(data.get("range") or 100) or 100.0
    inverted = bool(data.get("inverted"))
    times = [a[0] for a in actions]
    pos = [min(1.0, max(0.0, a[1] / rng)) for a in actions]
    if inverted:
        pos = [1.0 - p for p in pos]
    extra = data.get("f95toy") if isinstance(data.get("f95toy"), dict) else {}
    duration = int(extra.get("duration_ms") or times[-1] or 1)
    air = [(int(a[0]), float(a[1])) for a in extra.get("air", []) if isinstance(a, (list, tuple)) and len(a) == 2]
    return Script(times, pos, max(duration, times[-1], 1), air, bool(extra.get("generator")), str(path),
                  extra.get("generator") in OLD_GENERATORS)


def to_make(videos: list[Video], out_dir: pathlib.Path) -> list[Video]:
    """Animations without a script yet, or whose script was made by an older version."""
    todo = []
    bad = unreadable(out_dir)
    for video in videos:
        path = out_dir / script_name(video.key)
        script = load_script(path) if path.is_file() else None
        if (script is None or script.outdated) and not _no_picture(video, bad):
            todo.append(video)
    return todo


def _no_picture(video: Video, bad: dict) -> bool:
    return bad.get(script_name(video.key)) == [video.size, DECODER]


def without_picture(videos: list[Video], out_dir: pathlib.Path) -> int:
    """How many of these files are known to have no picture."""
    bad = unreadable(out_dir)
    return sum(_no_picture(video, bad) for video in videos) if bad else 0
