"""
Old Ren'Py scripts left next to the new ones (an update extracted over an older version).

Ren'Py loads every script found below game/. When the developer moves a script to another folder (or packs it in an
archive), the copy of the older version stays, both are read, and the game stops at start or mixes two versions.
A script is called old only with a proof:
  - the new version has a script of the same name in another folder, with at least half of the same lines;
  - the new version has the same script in an archive (Ren'Py reads the loose one first);
  - the new version only has the compiled script (.rpyc) and the source next to it (.rpy) is the older one (Ren'Py
    compiles it again and plays the older one);
  - a translation that translates a text again in the same language (Ren'Py refuses to start: "already exists");
  - an archive that holds nothing but scripts, at least half of them in the new version.
Mods, translations that the game does not have, and files without a proof stay. Nothing is deleted: the files go to
<game folder>/_f95checker_old_scripts/, same place inside (move them back to undo).
"""
import contextlib
import dataclasses
import os
import pathlib
import re
import struct
import zlib

from modules import cheatsheet, installdate, toygen

OLD_SCRIPTS_DIR = "_f95checker_old_scripts"
SOURCE_EXTS, COMPILED_EXTS = (".rpy", ".rpym"), (".rpyc", ".rpymc")
SCRIPT_EXTS = SOURCE_EXTS + COMPILED_EXTS
SKIP_DIRS = {"cache", "saves", "__pycache__", "_f95depth"}
SAME = .5                   # part of the lines of the older script found in the new one
A_DAY = 86400
_OLD_TEXT_RE = re.compile(r'^[ \t]+old[ \t]+_?\(?[ \t]*(?:"((?:[^"\\]|\\.)*)"|\'((?:[^\'\\]|\\.)*)\')', re.MULTILINE)
_QUOTED_RE = re.compile(r'"((?:[^"\\]|\\.){12,})"|\'((?:[^\'\\]|\\.){12,})\'')


@dataclasses.dataclass(slots=True)
class Script:
    stem: str                       # "scripts/custom/events/main_events", lowercase, relative to game/
    files: dict = dataclasses.field(default_factory=dict)       # extension -> path
    time: float = 0.0               # the most recent of its files
    new: set = dataclasses.field(default_factory=set)           # extensions brought by the update

    @property
    def key(self) -> tuple[str, str]:
        """(language folder or "", name): a translation is only compared with the same language."""
        parts = self.stem.split("/")
        return ("/".join(parts[:2]) if parts[0] == "tl" and len(parts) > 2 else ""), parts[-1]


def _strings(data: bytes) -> set[str]:
    """Texts (and lines of Python) of a compiled script."""
    if data.startswith(b"RENPY RPC2"):
        pos, body = 10, b""
        while pos + 12 <= len(data):
            slot, start, length = struct.unpack("<III", data[pos:pos + 12])
            pos += 12
            if slot == 1:
                body = data[start:start + length]
            if slot in (0, 1):
                break
        data = body
    data = zlib.decompress(data)
    found = set()
    for m in re.finditer(rb"X(?=(....))|\x8c(?=(.))", data, re.DOTALL):       # the two ways a pickle writes a text
        size = int.from_bytes(m[1] or m[2], "little")
        start = m.end() + (4 if m[1] else 1)
        if 12 <= size <= 1 << 20 and start + size <= len(data):
            with contextlib.suppress(UnicodeDecodeError):
                text = data[start:start + size].decode("utf-8")
                if "\0" not in text and not text.endswith((".rpy", ".rpym")) and not text.startswith("renpy."):
                    found.update(line for l in text.split("\n") if len(line := l.strip()) >= 12)
    return found


def _lines(script: Script, compiled: bool) -> set[str]:
    try:
        if compiled:
            return _strings(next(script.files[e] for e in COMPILED_EXTS if e in script.files).read_bytes())
        source = next(script.files[e] for e in SOURCE_EXTS if e in script.files)
        text = source.read_text(encoding="utf-8", errors="replace")
    except (OSError, StopIteration, zlib.error, struct.error):
        return set()
    return {line for l in text.splitlines() if len(line := l.strip()) >= 12 and not line.startswith("#")}


def _quoted(script: Script) -> set[str]:
    """Texts between quotes of a source script: what its compiled copy holds too."""
    return {next(t for t in m if t).replace('\\"', '"') for line in _lines(script, False) for m in _QUOTED_RE.findall(line)}


def same_script(old: Script, new: Script) -> bool:
    """At least half of the lines of the older one are in the new one."""
    source = [any(e in s.files for e in SOURCE_EXTS) for s in (old, new)]
    compiled = [any(e in s.files for e in COMPILED_EXTS) for s in (old, new)]
    if all(source):
        a, b = _lines(old, False), _lines(new, False)
    elif all(compiled):
        a, b = _lines(old, True), _lines(new, True)
    elif source[0]:
        a, b = _quoted(old), _lines(new, True)
    else:
        a, b = _lines(old, True), _quoted(new)
    return bool(a) and len(a & b) >= SAME * len(a)


def _translated(script: Script) -> set[str]:
    """Texts of the menus and screens that this script translates (old "..." / new "...")."""
    for ext in SOURCE_EXTS + COMPILED_EXTS:
        if ext not in script.files:
            continue
        try:
            data = script.files[ext].read_bytes()
        except OSError:
            continue
        if ext in SOURCE_EXTS:
            found = (a or b for a, b in _OLD_TEXT_RE.findall(data.decode("utf-8", "replace")))
            return {t.replace('\\"', '"').replace("\\'", "'").replace("\\n", "\n") for t in found}
        tree = cheatsheet.rpyc_tree(data)
        return {cheatsheet._text(o.__dict__.get("old")) for o in cheatsheet._walk(tree) if type(o).__name__ == "TranslateString"} - {""}
    return set()


def _twice_translated(scripts: list[Script], is_old) -> list[Script]:
    """Scripts that translate a text already translated by a newer script of the same language. is_old(script, other)."""
    holders: dict[str, list[Script]] = {}
    for script in scripts:
        for text in _translated(script):
            holders.setdefault(text, []).append(script)
    found = {}
    for group in holders.values():
        for script in group if len(group) > 1 else ():
            if script.stem not in found and any(is_old(script, other) for other in group):
                found[script.stem] = script
    return list(found.values())


def _mine(name: str) -> bool:
    """Files of F95Checker, and mods by their name (the folder they are in is looked at too, see _walk)."""
    low = name.lower()
    return low.startswith("zz_f95") or low in installdate.EXCLUDED_FILES or bool(installdate.MOD_RE.search(low))


def _walk(game_dir: pathlib.Path, new: set | None, keep) -> tuple[dict[str, Script], list[pathlib.Path]]:
    scripts, archives = {}, []
    base = len(str(game_dir)) + 1
    for current, dirs, files in os.walk(game_dir):
        dirs[:] = [d for d in dirs if d.lower() not in SKIP_DIRS]
        in_mod = bool(installdate.MOD_RE.search(current[base:]))
        for name in files:
            stem, ext = os.path.splitext(name)
            ext = ext.lower()
            if ext not in SCRIPT_EXTS and ext != ".rpa":
                continue
            path = os.path.join(current, name)
            norm = os.path.normcase(path)
            brought = new is not None and norm in new
            if not brought and (in_mod or norm in keep or _mine(name)):
                continue
            if ext == ".rpa":
                archives.append(pathlib.Path(path))
                continue
            rel = os.path.join(current, stem)[base:].replace("\\", "/").lower()
            script = scripts.setdefault(rel, Script(rel))
            script.files[ext] = pathlib.Path(path)
            if brought:
                script.new.add(ext)
            with contextlib.suppress(OSError):
                script.time = max(script.time, os.stat(path).st_mtime)
    return scripts, archives


def _script_keys(archive: pathlib.Path) -> tuple[set[str], int]:
    """(scripts of an archive, number of other files). Unreadable: (empty, 0)."""
    names = [os.path.splitext(k.lower()) for k in toygen.rpa_index(archive)]
    stems = {s for s, e in names if e in SCRIPT_EXTS}
    return stems, sum(e not in SCRIPT_EXTS for _, e in names)


def find(game_dir: pathlib.Path, new: set | None = None, keep=frozenset(), translations=True) -> list[pathlib.Path]:
    """Scripts of an older version. `new`: normcase'd paths an update has just brought (a whole game); without it, the
    dates tell: a day or more older than the other copy. `keep`: paths never touched (mods installed by F95Checker).
    `translations`: look for texts translated twice too (reads every translation: some seconds in a big game)."""
    scripts, archives = _walk(game_dir, new, keep)
    by_name: dict[tuple, list[Script]] = {}
    for script in scripts.values():
        by_name.setdefault(script.key, []).append(script)
    languages: dict[str, list[Script]] = {}
    for script in scripts.values():
        if translations and script.stem.startswith("tl/"):
            languages.setdefault(script.stem.split("/")[1], []).append(script)
    old: list[pathlib.Path] = []
    if new is None:
        def older(script, other):
            return other.time - script.time > A_DAY
        gone = {s.stem: s for group in by_name.values() if len(group) > 1 for s in group
                if any(older(s, other) and same_script(s, other) for other in group)}
        for group in languages.values():
            gone.update((s.stem, s) for s in _twice_translated([s for s in group if s.stem not in gone], older))
        return sorted(p for s in gone.values() for p in s.files.values())
    packed, old_archives = set(), []
    for archive in archives:
        if os.path.normcase(str(archive)) in new:
            packed |= _script_keys(archive)[0]
        else:
            old_archives.append(archive)
    loose = {s.stem for s in scripts.values() if s.new}
    gone = {s.stem: s for s in scripts.values() if not s.new and (
        s.stem in packed or any(other.new and same_script(s, other) for other in by_name[s.key]))}
    for group in languages.values():
        left = [s for s in group if s.stem not in gone]
        if not all(s.new for s in left):
            gone.update((s.stem, s) for s in _twice_translated(left, lambda s, other: bool(other.new and not s.new)))
    old += [p for s in gone.values() for p in s.files.values()]
    for script in scripts.values():
        if script.new and not script.new & set(SOURCE_EXTS):
            old += [p for e, p in script.files.items() if e in SOURCE_EXTS]
    for archive in old_archives:
        stems, others = _script_keys(archive)
        if stems and not others and len(stems & (loose | packed)) >= SAME * len(stems):
            old.append(archive)
    return sorted(old)


def set_aside(root: pathlib.Path, files: list[pathlib.Path]) -> int:
    """Moves them to <game folder>/_f95checker_old_scripts/. Returns how many."""
    moved = 0
    for path in files:
        target = root / OLD_SCRIPTS_DIR / path.relative_to(root)
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            os.replace(path, target)
            moved += 1
        except OSError as exc:
            print(f"[OldScripts] Not moved {path}: {exc}")
    if moved:
        print(f"[OldScripts] {moved} file(s) of an older version set aside in {root / OLD_SCRIPTS_DIR}")
    return moved
