"""
Story index of a Ren'Py game: its lines, labels and menus, read from its compiled scripts (never run).

    What it gives:
      - What's new in an update: the lines of the new version that the old one did not have (count, words,
        reading time, scenes), where they start, and the save to resume from. Found by comparing the index of
        the old version (kept from the previous scan, or made just before Import Update) with the new one.
      - Reading progress: the lines you have seen, from Ren'Py's own record (persistent._seen_ever), read without
        running anything. Ren'Py 8 stores them as hash64(str(statement name)); older versions as the name itself.
      - Walkthrough (games with cheats on): what each menu choice changes, shown in the game after you choose
        (passive) or next to each choice (hints). One small script file, removed with the cheats.
      - "New content from here" notice in the game at the first new line of an update.

    Statement names are (filename, name_version, name_serial): Ren'Py keeps them for unchanged statements when it
    recompiles a script (that is what keeps saves working across versions), so they also identify the lines at
    run time. New / old lines are compared by their text (who + what), which survives a recompilation from scratch.

Index: <F95Checker data>/story_index/<game id>.json.gz
"""
import collections
import contextlib
import gzip
import hashlib
import json
import os
import pathlib
import re
import sys
import time

from common.structs import (
    Game,
)
from external import (
    async_thread,
)
from modules import (
    cheatsheet,
    globals,
    installdate,
    utils,
)

LOG_PREFIX = "[Story]"
INDEX_VERSION = 1
WORDS_PER_MINUTE = 180              # reading a visual novel: text + looking at the pictures
BANNER_FILE = "zz_f95checker_whatsnew.rpy"
WALKTHROUGH_FILE = "zz_f95checker_walkthrough.rpy"
OWN_FILES = ("zz_f95checker", "zz_f95toy", "zz_f95")      # our own scripts are not part of the story
WALKTHROUGH_MODES = ("off", "passive", "hints")


def _log(msg: str):
    print(f"{LOG_PREFIX} {msg}")


# ---------------------------------------------------------------------------
# Hashes (same as Ren'Py's renpy.astsupport.hash64: FNV-1a 64 bits over the characters)
# ---------------------------------------------------------------------------

_MASK64 = 0xFFFFFFFFFFFFFFFF


def hash64(s) -> int:
    rv = 0xcbf29ce484222325
    for ch in str(s):
        rv ^= ord(ch)
        rv = (rv * 0x100000001b3) & _MASK64
    return rv


def name_key(name) -> int:
    """Our key of a statement name, computed the same way by the scripts added to the game (Python 2 and 3)."""
    if isinstance(name, tuple) and len(name) >= 3:
        return hash64(f"{name[0]}|{name[1]}|{name[2]}")
    return hash64(f"label|{name}")


def _text_key(text: str) -> int:
    """Key of a line's text, only compared between two of our indexes (md5: many times faster than hash64)."""
    return int.from_bytes(hashlib.md5(text.encode("utf-8", "replace")).digest()[:8], "big")


def _node_name(d: dict):
    """Statement name of a node: (filename, version, serial), or a string for labels."""
    for key in ("_name", "name"):
        value = d.get(key)
        if isinstance(value, (tuple, str)) and value:
            return value if isinstance(value, str) else tuple(value)
    if d.get("name_version"):
        return (d.get("filename"), d.get("name_version"), d.get("name_serial"))
    return None


_TAG = re.compile(r"\{[^{}]*\}")
_INTERP = re.compile(r"\[[^\[\]]*\]")
_WORD = re.compile(r"\w+", re.UNICODE)


def count_words(text: str) -> int:
    return len(_WORD.findall(_INTERP.sub(" x ", _TAG.sub("", text or ""))))


# ---------------------------------------------------------------------------
# Menu choice effects (walkthrough)
# ---------------------------------------------------------------------------

_ASSIGN = re.compile(r"^\s*(?:store\.)?([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)?)\s*(\+=|-=|=)\s*(.+?)\s*$")
_CALL = re.compile(r"^\s*([A-Za-z_][\w.]*)\s*\((.*)\)\s*$")
_RELATION_CALL = re.compile(r"love|affect|affinity|relation|corrupt|lust|trust|point|karma|stat|like|lewd|dom|sub|romance|arousal",
                            re.IGNORECASE)
_SIMPLE_VALUE = re.compile(r"^(True|False|None|-?\d+(\.\d+)?|u?(['\"])[^'\"]{0,24}\3)$")


def _effects(block, depth=0) -> list[str]:
    """What a choice's block changes: '+1 lily_love', 'route = "harem"', '-> label'. Nested ifs are read too."""
    out = []
    for node in block or ():
        if not isinstance(node, cheatsheet._Stub):
            continue
        kind = node._qualname.rsplit(".", 1)[-1]
        d = node.__dict__
        if kind == "Python":
            for line in cheatsheet._pycode_source(d.get("code")).splitlines():
                m = _ASSIGN.match(line)
                if m:
                    var, op, value = m.groups()
                    if var.startswith("_") or var.split(".")[0] in ("renpy", "config", "store", "gui", "persistent", "preferences"):
                        continue
                    if op == "+=":
                        out.append(f"{var} +{value}" if not value.startswith("-") else f"{var} {value}")
                    elif op == "-=":
                        out.append(f"{var} -{value}")
                    elif _SIMPLE_VALUE.match(value):
                        out.append(f"{var} = {value}")
                    continue
                m = _CALL.match(line)
                if m and _RELATION_CALL.search(m.group(1)) and len(m.group(2)) <= 40:
                    out.append(f"{m.group(1)}({m.group(2)})")
        elif kind == "If" and depth < 2:
            for entry in d.get("entries") or ():
                if isinstance(entry, (tuple, list)) and len(entry) >= 2:
                    out += _effects(entry[1], depth + 1)
        elif kind in ("Jump", "Call") and not d.get("expression"):
            target = cheatsheet._text(d.get("target") if kind == "Jump" else d.get("label"))
            if target:
                out.append(f"-> {target}")
            if kind == "Jump":
                break
    return out


def _hint(effects: list[str]) -> str:
    changes = [e for e in dict.fromkeys(effects) if not e.startswith("-> ")]
    if changes:
        return ", ".join(changes[:4]) + (" ..." if len(changes) > 4 else "")
    jumps = [e for e in effects if e.startswith("-> ")]
    return jumps[0] if jumps else ""


# ---------------------------------------------------------------------------
# Translation identifiers ("label_1a2b3c4d"), computed as Ren'Py does when it loads a script (renpy/translation:
# md5 of the line's code). The same in every language and after a rebuild of the game from its sources, unlike
# statement names: a game read in French, or recompiled by its developer, keeps its progress.
# ---------------------------------------------------------------------------

def _arguments_code(args) -> str:
    d = args.__dict__ if isinstance(args, cheatsheet._Stub) else {}
    starred, double = d.get("starred_indexes") or (), d.get("doublestarred_indexes") or ()
    out = []
    for i, (keyword, expression) in enumerate(d.get("arguments") or ()):
        expression = cheatsheet._text(expression)
        prefix = "*" if i in starred else "**" if i in double else f"{keyword}=" if keyword is not None else ""
        out.append(prefix + expression)
    if d.get("extrapos") is not None:
        out.append("*" + cheatsheet._text(d["extrapos"]))
    if d.get("extrakw") is not None:
        out.append("**" + cheatsheet._text(d["extrakw"]))
    return "(" + ", ".join(out) + ")"


def _say_code(d: dict) -> str:
    out = [cheatsheet._text(d["who"])] if d.get("who") else []
    out += [cheatsheet._text(a) for a in d.get("attributes") or ()]
    if d.get("temporary_attributes"):
        out += ["@", *(cheatsheet._text(a) for a in d["temporary_attributes"])]
    what = cheatsheet._text(d.get("what")).replace("\\", "\\\\").replace("\n", "\\n").replace('"', '\\"')
    out.append('"' + re.sub(r"(?<= ) ", r"\\ ", what) + '"')
    if not d.get("interact", True):
        out.append("nointeract")
    if d.get("identifier") and d.get("explicit_identifier", True):
        out += ["id", cheatsheet._text(d["identifier"])]
    if d.get("arguments"):
        out.append(_arguments_code(d["arguments"]))
    if d.get("with_"):
        out += ["with", cheatsheet._text(d["with_"])]
    return " ".join(out)


def _translate_keys(stmts) -> dict[int, list[int]]:
    """{id(Say node): [hash64(identifier)]} for one script. Two keys when a voice line goes with the text: counted
    in the md5 or not depending on the Ren'Py version."""
    out: dict[int, list[int]] = {}
    used: set[str] = set()
    label = None

    def unique(digest: str) -> str:
        base = f"{label.replace('.', '_')}_{digest}" if label else digest
        name, n = base, 0
        while name in used:
            n += 1
            name = f"{base}_{n}"
        return name

    def md5(codes) -> str:
        return hashlib.md5("".join(code + "\r\n" for code in codes).encode("utf-8", "replace")).hexdigest()[:8]

    def close(group):
        codes = [_say_code(n.__dict__) if n._qualname.endswith(".Say") else cheatsheet._text(n.__dict__.get("line")) for n in group]
        says = [i for i, n in enumerate(group) if n._qualname.endswith(".Say")]
        names = [unique(md5(codes))]
        if says and len(says) < len(group):
            names.append(unique(md5(codes[i] for i in says)))
        for i in says:
            if explicit := cheatsheet._text(group[i].__dict__.get("identifier")):
                names = [explicit]
        used.update(names)
        for i in says:
            out[id(group[i])] = [hash64(name) for name in names]

    def blocks(kind, d):
        if kind == "Menu":
            return [item[2] for item in d.get("items") or () if isinstance(item, (tuple, list)) and len(item) >= 3]
        if kind == "If":
            return [entry[1] for entry in d.get("entries") or () if isinstance(entry, (tuple, list)) and len(entry) >= 2]
        if kind == "UserStatement":
            return [d.get("code_block"), *(getattr(sub, "__dict__", {}).get("block") for sub in d.get("subparses") or ())]
        return [d.get("block")]

    def walk(children):
        nonlocal label
        group = []
        for node in children:
            if not isinstance(node, cheatsheet._Stub):
                continue
            kind, d = node._qualname.rsplit(".", 1)[-1], node.__dict__
            if kind == "Label" and not d.get("hide"):
                name = _node_name(d)
                if isinstance(name, str) and not name.startswith("_"):
                    label = name
            if kind != "Translate":
                for block in blocks(kind, d):
                    if isinstance(block, list):
                        walk(block)
            if kind == "Say":
                close([*group, node])
                group = []
            elif d.get("translatable"):
                group.append(node)
            elif group:
                close(group)
                group = []
        if group:
            close(group)

    try:
        walk(stmts if isinstance(stmts, list) else [])
    except (RecursionError, TypeError, ValueError, AttributeError) as exc:
        _log(f"translation identifiers not computed for a script: {exc}")
    return out


# ---------------------------------------------------------------------------
# Building the index
# ---------------------------------------------------------------------------

_SAVE_DIR_RE = re.compile(r"config\.save_directory\s*=\s*u?(['\"])(.+?)\1")
_VERSION_RE = re.compile(r"config\.version\s*=\s*u?(['\"])(.+?)\1")
_GUI_INIT_RE = re.compile(r"gui\.init\(\s*(\d+)\s*,\s*(\d+)\s*\)")


def _literal_any(text: str):
    """A plain Python literal (text, number, True / False), None otherwise: never runs anything."""
    import ast
    with contextlib.suppress(Exception):
        return ast.literal_eval((text or "").strip())
    return None


def _note_meta(meta: dict, kind: str, d: dict):
    """Save folder, version and size of the screen, from a define / python block of the game."""
    if kind == "Define" and cheatsheet._text(d.get("store")) == "store.config":
        var = cheatsheet._text(d.get("varname"))
        value = _literal_any(cheatsheet._pycode_source(d.get("code")))
        if var == "save_directory" and isinstance(value, str):
            meta["save_dir"] = value
        elif var == "version" and isinstance(value, str):
            meta["game_version"] = value
        elif var in ("screen_width", "screen_height") and isinstance(value, int):
            meta["screen"][0 if var == "screen_width" else 1] = value
    elif kind in ("Python", "EarlyPython"):
        source = cheatsheet._pycode_source(d.get("code"))
        if "config." in source or "gui.init" in source:
            if m := _SAVE_DIR_RE.search(source):
                meta["save_dir"] = meta["save_dir"] or m.group(2)
            if m := _VERSION_RE.search(source):
                meta["game_version"] = meta["game_version"] or m.group(2)
            if (m := _GUI_INIT_RE.search(source)) and not meta["screen"][0]:
                meta["screen"] = [int(m.group(1)), int(m.group(2))]


def _read_version(game_dir: pathlib.Path) -> str:
    """Blocking. config.version, from options.rpy(c) alone (loose or in an archive): much faster than the whole index."""
    meta = {"save_dir": "", "game_version": "", "screen": [0, 0]}
    for rel, (kind, where) in cheatsheet.script_sources(game_dir).items():
        if pathlib.PurePosixPath(rel).name.lower() != "options":
            continue
        with contextlib.suppress(OSError):
            source = cheatsheet.read_source(kind, where)
            if isinstance(source, str):
                if m := _VERSION_RE.search(source):
                    meta["game_version"] = m.group(2)
                continue
            tree, seen = cheatsheet.rpyc_tree(source), set()
            stack = [tree[1] if isinstance(tree, tuple) and len(tree) == 2 else tree]
            while stack:
                obj = stack.pop()
                if isinstance(obj, (list, tuple)):
                    stack += obj
                elif isinstance(obj, cheatsheet._Stub) and id(obj) not in seen:
                    seen.add(id(obj))
                    _note_meta(meta, obj._qualname.rsplit(".", 1)[-1], obj.__dict__)
                    stack += [v for k, v in obj.__dict__.items() if k == "block" and isinstance(v, (list, tuple))]
    return meta["game_version"]


def own_version(game: Game, files_ts: int) -> str:
    """Blocking. The version the game on disk gives itself ("" if none): the folder keeps the name of an older one
    when the game is updated in place. Read again only when the files change."""
    game_dir = game_dir_of(game)
    if game_dir is None:
        return ""
    info = installdate.local_info().setdefault(game.id, {})
    mark = [str(game_dir), files_ts]
    if (info.get("own") or [])[:2] != mark:
        index = load_index(game.id) if list(info.get("story") or [])[:2] == mark else None
        info["own"] = [*mark, index["game_version"] if index is not None else _read_version(game_dir)]
    return info["own"][2]


def build_index(game_dir: pathlib.Path) -> dict:
    """Blocking (reads every script). Index of a Ren'Py game's game/ folder."""
    files: list[str] = []
    labels: list[str] = []
    file_ids: dict[str, int] = {}
    label_ids: dict[str, int] = {}
    says = []                       # [key, file, line, label, words, text hash, ren'py seen key (hash64), translation key(s)]
    menus = {}                      # key -> [file, line, label, [hint per item]]
    meta = {"save_dir": "", "game_version": "", "screen": [0, 0]}
    unreadable = 0

    def file_id(name):
        if name not in file_ids:
            file_ids[name] = len(files)
            files.append(name)
        return file_ids[name]

    def label_id(name):
        if name not in label_ids:
            label_ids[name] = len(labels)
            labels.append(name)
        return label_ids[name]

    for rel, (kind, where) in sorted(cheatsheet.script_sources(game_dir).items()):
        if pathlib.PurePosixPath(rel).name.lower().startswith(OWN_FILES):
            continue
        if kind not in ("rpyc", "rpa-rpyc"):
            continue                # .rpy only: Ren'Py compiles them at the first start, read next time
        try:
            tree = cheatsheet.rpyc_tree(cheatsheet.read_source(kind, where))
        except OSError:
            tree = None
        if tree is None:
            unreadable += 1
            continue
        stmts = tree[1] if isinstance(tree, tuple) and len(tree) == 2 else tree
        translate_keys = _translate_keys(stmts)
        # story order: depth first, the label of each statement carried down
        stack = [(stmts, "")]
        seen = set()
        while stack:
            obj, label = stack.pop()
            if isinstance(obj, list):
                for item in reversed(obj):
                    stack.append((item, label))
                continue
            if isinstance(obj, tuple):
                for item in reversed(obj):
                    if isinstance(item, (list, tuple, cheatsheet._Stub)):
                        stack.append((item, label))
                continue
            if not isinstance(obj, cheatsheet._Stub) or id(obj) in seen:
                continue
            seen.add(id(obj))
            kind_name = obj._qualname.rsplit(".", 1)[-1]
            d = obj.__dict__
            if not obj._qualname.startswith("renpy.ast."):
                continue
            if kind_name == "Label":
                name = _node_name(d)
                label = name if isinstance(name, str) else label
            elif kind_name == "Say":
                name = _node_name(d)
                what = cheatsheet._text(d.get("what"))
                if name is not None and what:
                    who = cheatsheet._text(d.get("who"))
                    says.append([name_key(name), file_id(d.get("filename") or rel), int(d.get("linenumber") or 0),
                                 label_id(label), count_words(what), _text_key(f"{who}\0{what}"), hash64(str(name)),
                                 *translate_keys.get(id(obj), ())])
                continue
            elif kind_name == "Menu":
                name = _node_name(d)
                items = d.get("items") or []
                hints = []
                for item in items:
                    block = item[2] if isinstance(item, (tuple, list)) and len(item) >= 3 else None
                    hints.append(_hint(_effects(block)) if block else "")
                if name is not None:                    # without any effect too: a save made there is found
                    menus[str(name_key(name))] = [file_id(d.get("filename") or rel), int(d.get("linenumber") or 0),
                                                  label_id(label), hints]
            elif kind_name in ("Define", "Python", "EarlyPython"):
                _note_meta(meta, kind_name, d)
            # children: blocks, if entries, menu items...
            for key, value in d.items():
                if key in ("statement_start", "next", "_args", "code", "parameters", "arguments", "atl"):
                    continue
                if isinstance(value, (list, tuple)):
                    stack.append((value, label))
    return {"v": INDEX_VERSION, "files": files, "labels": labels, "says": says, "menus": menus,
            "save_dir": meta["save_dir"], "game_version": meta["game_version"], "screen": meta["screen"],
            "unreadable": unreadable, "built": int(time.time())}


# ---------------------------------------------------------------------------
# Storage
# ---------------------------------------------------------------------------

def index_dir() -> pathlib.Path:
    return globals.data_path / "story_index"


def index_path(game_id: int) -> pathlib.Path:
    return index_dir() / f"{game_id}.json.gz"


_loaded: dict[int, tuple[float, dict]] = {}
MAX_LOADED = 3                      # indexes kept in memory: a whole library would take about 1 GB


def load_index(game_id: int) -> dict | None:
    path = index_path(game_id)
    try:
        mtime = path.stat().st_mtime
    except OSError:
        return None
    cached = _loaded.get(game_id)
    if cached and cached[0] == mtime:
        return cached[1]
    try:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            data = json.load(f)
    except Exception as exc:
        _log(f"Index {path.name} unreadable: {exc}")
        return None
    if not isinstance(data, dict) or data.get("v") != INDEX_VERSION:
        return None
    _loaded.pop(game_id, None)
    while len(_loaded) >= MAX_LOADED:
        _loaded.pop(next(iter(_loaded)), None)              # the oldest one
    _loaded[game_id] = (mtime, data)
    return data


def save_index(game_id: int, data: dict):
    index_dir().mkdir(parents=True, exist_ok=True)
    path = index_path(game_id)
    tmp = path.with_name(path.name + ".tmp")
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        json.dump(data, f, separators=(",", ":"))
    os.replace(tmp, path)
    _loaded.pop(game_id, None)


def game_dir_of(game: Game) -> pathlib.Path | None:
    return cheatsheet.game_dir_of(game) if installdate.engine_now(game) == "Ren'Py" else None


def _folder_version(game_dir: pathlib.Path) -> str:
    for folder in (game_dir.parent, *game_dir.parent.parents[:2]):
        label = installdate.version_label(folder.name)
        if label:
            return label
    return ""


# ---------------------------------------------------------------------------
# What's new
# ---------------------------------------------------------------------------

def diff(old: dict, new: dict) -> dict | None:
    """Lines of the new version the old one did not have (by text), or None if nothing new."""
    before = collections.Counter(s[5] for s in old.get("says") or ())
    fresh = []
    for say in new.get("says") or ():
        if before.get(say[5]):
            before[say[5]] -= 1
        else:
            fresh.append(say)
    if not fresh:
        return None
    words = sum(s[4] for s in fresh)
    labels = new["labels"]
    by_label = collections.Counter(labels[s[3]] for s in fresh if labels[s[3]])
    scenes = [name for name, _ in sorted(by_label.items(), key=lambda kv: -kv[1])][:8]
    first = fresh[0]
    return {
        "from": old.get("version") or old.get("game_version") or "",
        "to": new.get("version") or new.get("game_version") or "",
        "from_game_version": old.get("game_version") or "",
        "lines": len(fresh),
        "words": words,
        "minutes": max(1, round(words / WORDS_PER_MINUTE)),
        "scenes": scenes,
        "first": [new["files"][first[1]], first[2], labels[first[3]]],
        "keys": [k for s in fresh for k in (s[0], *s[7:])],
        "seen_keys": [s[6:] for s in fresh],
        "date": int(time.time()),
    }


def _state(game: Game, game_dir: pathlib.Path, signature: list) -> list:
    """Everything the index and the scripts in the game depend on, cheap to read: same as last time = nothing to do."""
    return [*signature, INDEX_VERSION, _TEMPLATES_KEY, walkthrough_mode(), bool(installdate.prefs().get("whatsnew_banner", True)),
            bool(installdate.cheats_enabled(game)), (game_dir / BANNER_FILE).is_file(), (game_dir / WALKTHROUGH_FILE).is_file()]


def refresh(game: Game, force: bool = False) -> dict | None:
    """Blocking. Index made again if the game's files changed since the last one (local scan, Import Update).
    Returns the What's new report when this update brought new lines. In-game files written / removed."""
    game_dir = game_dir_of(game)
    if game_dir is None:
        return None
    info = installdate.local_info().get(game.id, {})
    signature = [str(game_dir), info.get("files_ts") or 0]
    if not force and index_path(game.id).is_file() and info.get("story") == _state(game, game_dir, signature):
        return None                                         # scan of the whole library: the index is not even opened
    old = load_index(game.id)
    if old is not None and not force and old.get("sig") == signature:
        write_ingame_files(game, old)
        info["story"] = _state(game, game_dir, signature)
        return None
    new = build_index(game_dir)
    if not new["says"] and old is not None and old.get("says"):
        _log(f"'{game.name}': no script read this time ({new['unreadable']} unreadable): previous index kept")
        return None
    new["sig"] = signature
    info["own"] = [*signature, new["game_version"]]
    new["version"] = new["game_version"] or _folder_version(game_dir)
    report = None
    if old is not None and old.get("says") and new["says"]:
        report = diff(old, new)
        if report is None:
            new["whatsnew"] = old.get("whatsnew")          # same lines (a patch, a mod): the last report stays
        else:
            new["whatsnew"] = report
            _log(f"'{game.name}': {report['lines']} new lines ({report['words']} words) "
                 f"{report['from'] or '?'} -> {report['to'] or '?'}")
    save_index(game.id, new)
    write_ingame_files(game, new)
    info["story"] = _state(game, game_dir, signature)
    return report


def ensure_index(game: Game):
    """Blocking. Index of the version installed now, before Import Update replaces it (to compare after)."""
    try:
        refresh(game)
    except Exception as exc:
        _log(f"'{game.name}': index before the update not made: {exc}")


# ---------------------------------------------------------------------------
# Reading progress (persistent._seen_ever)
# ---------------------------------------------------------------------------

def renpy_appdata() -> pathlib.Path | None:
    if sys.platform.startswith("win"):
        root = os.environ.get("APPDATA")
        return pathlib.Path(root, "RenPy") if root else None
    if sys.platform == "darwin":
        return pathlib.Path.home() / "Library" / "RenPy"
    return pathlib.Path.home() / ".renpy"


def save_dirs(game: Game, index: dict | None = None) -> list[pathlib.Path]:
    """Where Ren'Py keeps this game's saves and persistent data: game/saves and the per-user folder."""
    game_dir = game_dir_of(game)
    dirs = []
    if game_dir is not None:
        dirs.append(game_dir / "saves")
    index = index if index is not None else load_index(game.id)
    appdata = renpy_appdata()
    if appdata is not None and index and index.get("save_dir"):
        dirs.append(appdata / index["save_dir"])
    return dirs


_seen_cache: dict[str, tuple[float, set]] = {}


def _seen_keys(path: pathlib.Path) -> set:
    """What was read, from one persistent file: _seen_ever (statements: ints on Ren'Py 8, names before) and
    _seen_translates (lines, whatever the language: ints or identifiers)."""
    try:
        mtime = path.stat().st_mtime
    except OSError:
        return set()
    cached = _seen_cache.get(str(path))
    if cached and cached[0] == mtime:
        return cached[1]
    keys = set()
    try:
        import io
        import zlib
        raw = zlib.decompress(path.read_bytes())
        data = cheatsheet._InertUnpickler(io.BytesIO(raw), encoding="utf-8", errors="replace").load()
        seen = data.__dict__.get("_seen_ever") if isinstance(data, cheatsheet._Stub) else None
        if isinstance(seen, cheatsheet._Stub):
            seen = seen.__dict__.get("_map")
        if isinstance(seen, dict):
            for key in seen:
                if isinstance(key, int):
                    keys.add(key)                                   # Ren'Py 8: hash64(str(name))
                elif isinstance(key, (tuple, list)):
                    keys.add(hash64(str(tuple(key))))               # Ren'Py 7 / hash_seen off: the name itself
        lines = data.__dict__.get("_seen_translates") if isinstance(data, cheatsheet._Stub) else None
        if isinstance(lines, cheatsheet._Stub):
            lines = lines.__dict__.get("_map") or next(iter(lines.__dict__.get("_args") or ()), None)
        for key in lines if isinstance(lines, (set, frozenset, dict, list, tuple)) else ():
            keys.add(key if isinstance(key, int) else hash64(cheatsheet._text(key)))
    except Exception as exc:
        _log(f"{path}: persistent unreadable ({exc.__class__.__name__})")
    _seen_cache[str(path)] = (mtime, keys)
    return keys


def _was_read(keys, seen: set) -> bool:
    return any(key in seen for key in keys)


def progress(game: Game, index: dict | None = None) -> dict | None:
    """{"seen", "total", "pct", "new_seen", "new_total"} of the lines read, or None (no index / not Ren'Py)."""
    index = index if index is not None else load_index(game.id)
    if not index or not index.get("says"):
        return None
    seen = set()
    for folder in save_dirs(game, index):
        seen |= _seen_keys(folder / "persistent")
    total = len(index["says"])
    read = sum(1 for s in index["says"] if _was_read(s[6:], seen))
    rv = {"seen": read, "total": total, "pct": round(100 * read / total) if total else 0}
    report = index.get("whatsnew")
    if report and report.get("seen_keys"):
        new_keys = report["seen_keys"]
        rv["new_total"] = len(new_keys)
        rv["new_seen"] = sum(1 for keys in new_keys if _was_read(keys, seen))
    return rv


# ---------------------------------------------------------------------------
# Saves: where each one is in the story
# ---------------------------------------------------------------------------

_SLOT_RE = re.compile(r"^(\d+)-(\d+)")


def slot_label(stem: str) -> str:
    """'1-3-LT1' -> 'Page 1, slot 3'; 'auto-2' -> 'Auto save 2'; 'quick-1' -> 'Quick save 1'."""
    if m := _SLOT_RE.match(stem):
        return f"Page {m.group(1)}, slot {m.group(2)}"
    for prefix, label in (("auto-", "Auto save"), ("quick-", "Quick save")):
        if stem.startswith(prefix):
            number = stem[len(prefix):].split("-")[0]
            return f"{label} {number}"
    return stem


def _contexts(log) -> list:
    """Execution contexts of a save's rollback log, latest first ([] if the log is not laid out as expected)."""
    for part in log if isinstance(log, (tuple, list)) else (log,):
        if isinstance(part, cheatsheet._Stub) and part._qualname.endswith(".RollbackLog"):
            steps = part.__dict__.get("log")
            if isinstance(steps, cheatsheet._Stub):
                steps = next(iter(steps.__dict__.get("_args") or ()), None)
            steps = [part.__dict__.get("current"), *reversed(steps if isinstance(steps, (list, tuple)) else ())]
            found = [step.__dict__.get("context") for step in steps if isinstance(step, cheatsheet._Stub)]
            return [c for c in found if isinstance(c, cheatsheet._Stub)]
    return [node for node in cheatsheet._walk(log) if node._qualname.endswith(".Context")]


def save_position(save_path: pathlib.Path, index: dict | None) -> str:
    """'label (file.rpy line 123)' of a Ren'Py save, read from its rollback log without running it, '(file.rpy)' when it
    was not made on a line of text, '' if unknown."""
    if not index:
        return ""
    try:
        import io
        import zipfile
        with zipfile.ZipFile(save_path) as z:
            raw = z.read("log")
        log = cheatsheet._InertUnpickler(io.BytesIO(raw), encoding="utf-8", errors="replace").load()
    except Exception:
        return ""
    by_key = {s[0]: s for s in index["says"]}
    for key, entry in index["menus"].items():       # saved while a choice was on screen
        by_key.setdefault(int(key), [int(key), *entry[:3]])
    for say in index["says"]:                       # saved on a translated line, or before the game was compiled again
        for key in say[7:]:
            by_key.setdefault(key, say)
    best = None
    script = ""
    for context in _contexts(log):                  # latest first: the last line shown before saving
        d = context.__dict__
        current = d.get("current")
        if isinstance(current, (list, tuple)):
            current = tuple(current)
            if not script and current and str(current[0]).startswith("game/"):
                script = pathlib.PurePosixPath(str(current[0])).name
        best = by_key.get(name_key(current)) if current else None
        identifier = d.get("translate_identifier") or d.get("deferred_translate_identifier")
        if best is None and identifier:
            best = by_key.get(hash64(cheatsheet._text(identifier)))
        if best is not None:
            break
    if best is None:
        return f"({script})" if script else ""              # on a map, a phone, a mini-game: no line of text there
    label = index["labels"][best[3]]
    return f"{label + ' ' if label else ''}({pathlib.PurePosixPath(index['files'][best[1]]).name} line {best[2]})"


# ---------------------------------------------------------------------------
# Scripts added to the game: "new content from here" notice, walkthrough
# ---------------------------------------------------------------------------

_KEY_FUNC = '''    def _f95_hash(s):
        rv = 0xcbf29ce484222325
        for ch in s:
            rv = ((rv ^ ord(ch)) * 0x100000001b3) & 0xFFFFFFFFFFFFFFFF
        return rv

    def _f95_key(cur):
        try:
            if isinstance(cur, tuple) and len(cur) >= 3:
                return _f95_hash(u"%s|%s|%s" % (cur[0], cur[1], cur[2]))
            return _f95_hash(u"label|%s" % (cur,))
        except Exception:
            return None
'''

BANNER_TEMPLATE = '''# Added by F95Checker (What's new). Delete this file to remove it.
# Shows "New in {version} from here" once per session at the first line this update added that you have not seen.
init 999 python:
{key_func}
    _f95_new_keys = set({keys!r})
    _f95_new_text = {text!r}

    def _f95_new_cb(event, interact=True, **kwargs):
        if event != "begin" or _f95_new_cb.done:
            return
        try:
            ctx = renpy.game.context()
            line = getattr(ctx, "translate_identifier", None)       # the same line in every language
            new = _f95_key(ctx.current) in _f95_new_keys or (line and _f95_hash(line) in _f95_new_keys)
            if new and not renpy.is_seen(ever=True):
                _f95_new_cb.done = True
                renpy.notify(_f95_new_text)
        except Exception:
            pass
    _f95_new_cb.done = False
    if hasattr(config, "all_character_callbacks"):
        config.all_character_callbacks.append(_f95_new_cb)
'''

WALKTHROUGH_TEMPLATE = '''# Added by F95Checker (walkthrough, with the cheats of this game). Removed when the cheats are disabled.
# {mode}: what each choice changes, read from this game's scripts ({count} menus).
init 999 python:
{key_func}
    _f95_wt = {menus!r}
    _f95_wt_mode = {mode!r}

    def _f95_wt_index(value):
        value = getattr(value, "value", value)
        if isinstance(value, bool):
            return None
        try:
            return int(value)
        except Exception:
            return None

    def _f95_wt_wrap(inner):
        def _f95_wt_menu(items, *args, **kwargs):
            try:
                hints = _f95_wt.get(_f95_key(renpy.game.context().current))
            except Exception:
                hints = None
            if not hints:
                return inner(items, *args, **kwargs)
            if _f95_wt_mode == "hints":
                shown = []
                for item in items:
                    i = _f95_wt_index(item[1]) if len(item) > 1 else None
                    if i is not None and 0 <= i < len(hints) and hints[i]:
                        item = (item[0] + u" {{size=-6}}{{color=#7fd7ff}}(" + hints[i] + u"){{/color}}{{/size}}",) + tuple(item[1:])
                    shown.append(item)
                return inner(shown, *args, **kwargs)
            rv = inner(items, *args, **kwargs)
            i = _f95_wt_index(rv)
            if i is not None and 0 <= i < len(hints) and hints[i]:
                renpy.notify(hints[i])
            return rv
        return _f95_wt_menu

    menu = _f95_wt_wrap(menu)
    if "nvl_menu" in globals():
        nvl_menu = _f95_wt_wrap(nvl_menu)
'''


_TEMPLATES_KEY = str(hash64(_KEY_FUNC + BANNER_TEMPLATE + WALKTHROUGH_TEMPLATE))      # new F95Checker: scripts written again


def _escape(text: str) -> str:
    return text.replace("{", "{{").replace("[", "[[")


def walkthrough_mode() -> str:
    mode = installdate.prefs().get("walkthrough", "passive")
    return mode if mode in WALKTHROUGH_MODES else "passive"


def _write(path: pathlib.Path, content: str | None):
    """Writes (or removes when None) one of our scripts; its compiled copy goes with it."""
    try:
        if content is None:
            if path.is_file():
                path.unlink()
            path.with_suffix(".rpyc").unlink(missing_ok=True)
        elif not (path.is_file() and path.read_text(encoding="utf-8") == content):
            path.write_text(content, encoding="utf-8")
            path.with_suffix(".rpyc").unlink(missing_ok=True)
    except OSError as exc:
        _log(f"{path}: {exc}")


def banner_script(index: dict) -> str | None:
    report = index.get("whatsnew")
    if not report or not report.get("keys") or not installdate.prefs().get("whatsnew_banner", True):
        return None
    version = report.get("to") or "this update"
    return BANNER_TEMPLATE.format(key_func=_KEY_FUNC, keys=sorted(report["keys"]), version=version,
                                  text=_escape(f"New in {version} from here"))


def walkthrough_script(index: dict) -> str | None:
    mode = walkthrough_mode()
    if mode == "off" or not index.get("menus"):
        return None
    menus = {int(key): [_escape(h) for h in entry[3]] for key, entry in index["menus"].items() if any(entry[3])}
    if not menus:
        return None
    return WALKTHROUGH_TEMPLATE.format(key_func=_KEY_FUNC, menus=menus, mode=mode, count=len(menus))


def write_ingame_files(game: Game, index: dict | None = None):
    """Blocking. Notice and walkthrough scripts brought in line with the index, the settings and the cheats."""
    game_dir = game_dir_of(game)
    if game_dir is None or not (game_dir.parent / "renpy").is_dir():
        return
    index = index if index is not None else load_index(game.id)
    _write(game_dir / BANNER_FILE, banner_script(index) if index else None)
    walkthrough = walkthrough_script(index) if index and installdate.cheats_enabled(game) else None
    _write(game_dir / WALKTHROUGH_FILE, walkthrough)


def walkthrough_enabled(game: Game) -> bool:
    game_dir = game_dir_of(game)
    return game_dir is not None and (game_dir / WALKTHROUGH_FILE).is_file()


# ---------------------------------------------------------------------------
# Window: What's new / reading progress
# ---------------------------------------------------------------------------

def progress_text(game: Game) -> str:
    """'56% read (4,716 / 8,362 lines)' or ''."""
    with contextlib.suppress(Exception):
        p = progress(game)
        if p:
            text = f"{p['pct']}% read ({p['seen']:,} / {p['total']:,} lines)"
            if p.get("new_total"):
                text += f", new content {round(100 * p['new_seen'] / p['new_total'])}%"
            return text
    return ""


_progress_texts: dict[int, tuple[float, str]] = {}


def progress_text_soon(game: Game) -> str:
    """progress_text() for a window drawn all the time: the last known text at once, read again in the background
    every 10 s (a big game's record of the lines seen takes a second or two to read)."""
    now = time.monotonic()
    at, text = _progress_texts.get(game.id, (None, ""))
    if at is None and index_path(game.id).is_file():
        text = "reading..."
    if at is None or now - at > 10:
        _progress_texts[game.id] = (now, text)

        async def run():
            import asyncio
            fresh = await asyncio.get_running_loop().run_in_executor(None, progress_text, game)
            _progress_texts[game.id] = (time.monotonic(), fresh)
        async_thread.run(run())
    return text


def open_popup(game: Game):
    """What's new in the last update + reading progress (right click > What's new)."""
    import imgui
    state = {"busy": True, "index": None, "progress": None, "resume": None}

    async def load():
        import asyncio
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(None, refresh, game)
        index = load_index(game.id)
        state["index"] = index
        state["progress"] = await loop.run_in_executor(None, progress, game, index)
        state["resume"] = await loop.run_in_executor(None, _resume_save, game, index)
        state["busy"] = False

    async_thread.run(load())

    def popup_content():
        if state["busy"]:
            imgui.text("Reading the game's scripts...")
            return
        index = state["index"]
        if not index or not index.get("says"):
            imgui.text("No compiled script could be read in this game yet.\n"
                       "Start it once (Ren'Py compiles its scripts at the first start), then open this again.")
            return
        p = state["progress"]
        if p:
            imgui.text(f"Read: {p['pct']}%  ({p['seen']:,} of {p['total']:,} lines)")
            imgui.progress_bar(p["pct"] / 100, (imgui.get_content_region_available_width(), 0))
        report = index.get("whatsnew")
        imgui.spacing()
        if not report:
            imgui.text_disabled("No update compared yet: after the next update of this game (Import Update or a new\n"
                                "version folder found by the scan), its new lines are listed here.")
            return
        imgui.text(f"What's new {report.get('from') or '?'} -> {report.get('to') or '?'}")
        imgui.separator()
        imgui.text(f"{report['lines']:,} new lines, {report['words']:,} words: about {report['minutes']} min of reading")
        if p and p.get("new_total"):
            imgui.text(f"You have read {round(100 * p['new_seen'] / p['new_total'])}% of it.")
        if report.get("scenes"):
            imgui.text_wrapped("Scenes: " + ", ".join(report["scenes"]))
        first = report.get("first")
        if first:
            imgui.text_disabled(f"Starts in {pathlib.PurePosixPath(first[0]).name} line {first[1]}"
                                f"{' (' + first[2] + ')' if first[2] else ''}")
        imgui.spacing()
        resume = state["resume"]
        if resume:
            imgui.text_wrapped(f"Resume from: {resume}")
        if installdate.prefs().get("whatsnew_banner", True):
            imgui.text_disabled("In the game, a notice shows where the new content starts.")

    utils.push_popup(
        utils.popup, f"What's new - {game.name}", popup_content,
        buttons=True, closable=True, outside=False, popup_uuid=f"whatsnew_{game.id}",
    )


def _resume_save(game: Game, index: dict | None) -> str:
    """Latest save made on the version before the update: the one to load to read the new content."""
    report = (index or {}).get("whatsnew")
    if not report:
        return ""
    import zipfile
    best = None
    for folder in save_dirs(game, index):
        with contextlib.suppress(OSError):
            for path in folder.glob("*.save"):
                if path.stem.startswith("_"):
                    continue                                # Ren'Py's own technical saves (_reload...)
                try:
                    with zipfile.ZipFile(path) as z:
                        meta = json.loads(z.read("json"))
                except Exception:
                    continue
                version = str(meta.get("_version") or "")
                if report.get("from_game_version") and version and version != report["from_game_version"]:
                    continue
                ctime = float(meta.get("_ctime") or path.stat().st_mtime)
                if not version and ctime > report.get("date", ctime):
                    continue                                # Ren'Py 6: no version in the save, made after the update
                if best is None or ctime > best[0]:
                    best = (ctime, path, meta)
    if best is None:
        return ""
    ctime, path, meta = best
    name = meta.get("_save_name") or slot_label(path.stem)
    where = save_position(path, index)
    return f"{name}, {time.strftime('%Y-%m-%d %H:%M', time.localtime(ctime))}{' - ' + where if where else ''}"


def apply_settings_all():
    """Library tools: notice / walkthrough settings changed -> the scripts of every indexed game follow."""
    async def run():
        import asyncio
        loop = asyncio.get_running_loop()
        for game in list(globals.games.values()):
            if index_path(game.id).is_file():
                with contextlib.suppress(Exception):
                    await loop.run_in_executor(None, write_ingame_files, game)
    async_thread.run(run())
