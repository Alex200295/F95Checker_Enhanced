"""
Saves of a Ren'Py game (right click > Saves...).

    Every save of the game in one window, from both places Ren'Py keeps them (game/saves and the per-user
    folder): its picture, name, date, game version, play time and where it is in the story (label, file, line:
    read from the save without running anything). A save in both places with the same content shows once.
    Pin: a copy kept by F95Checker (<data>/saves_vault/<game id>), restored in one click, even after the game
    was deleted. Bring the saves of an older version folder of the game. Export them all to one zip.
    Delete goes to the recycle bin (Windows).
"""
import contextlib
import dataclasses
import hashlib
import json
import os
import pathlib
import shutil
import time
import zipfile

from common.structs import (
    Game,
    Os,
)
from external import (
    async_thread,
)
from modules import (
    globals,
    installdate,
    storyindex,
    utils,
)

LOG_PREFIX = "[Saves]"


def _log(msg: str):
    print(f"{LOG_PREFIX} {msg}")


@dataclasses.dataclass(slots=True)
class Save:
    path: pathlib.Path              # first place found (game/saves first)
    places: list[str]               # "game folder" / "user folder"
    stem: str
    slot: str
    mtime: float
    size: int
    digest: str
    name: str = ""                  # name typed in the game
    version: str = ""               # game version it was made with
    runtime: float = 0.0            # play time of that playthrough, s
    differs: bool = False           # same file name with another content in the other place
    position: str | None = None     # filled in the background


slot_label = storyindex.slot_label


def _digest(path: pathlib.Path) -> str:
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def list_saves(game: Game) -> list[Save]:
    """Blocking. Newest first. Ren'Py's own technical saves (_reload...) left out."""
    found: dict[str, Save] = {}
    out: list[Save] = []
    for folder, place in zip(storyindex.save_dirs(game), ("game folder", "user folder")):
        try:
            paths = sorted(folder.glob("*.save"))
        except OSError:
            continue
        for path in paths:
            stem = path.stem
            if stem.startswith("_"):
                continue
            try:
                st = path.stat()
                digest = _digest(path)
            except OSError:
                continue
            same = found.get(stem)
            if same is not None and same.digest == digest:
                same.places.append(place)
                continue
            save = Save(path, [place], stem, slot_label(stem), st.st_mtime, st.st_size, digest)
            if same is not None:
                same.differs = save.differs = True
            with contextlib.suppress(Exception):
                with zipfile.ZipFile(path) as z:
                    meta = json.loads(z.read("json"))
                save.name = str(meta.get("_save_name") or "")
                save.version = str(meta.get("_version") or "")
                save.runtime = float(meta.get("_game_runtime") or 0)
            found.setdefault(stem, save)
            out.append(save)
    out.sort(key=lambda s: -s.mtime)
    return out


# ---------------------------------------------------------------------------
# Thumbnails (screenshot.png inside the save)
# ---------------------------------------------------------------------------

def thumbs_dir() -> pathlib.Path:
    return globals.data_path / "save_thumbs"


def thumbnail(save: Save) -> pathlib.Path | None:
    """Blocking. The save's picture, extracted once (named after its content)."""
    path = thumbs_dir() / f"{save.digest}.png"
    if path.is_file():
        return path
    try:
        with zipfile.ZipFile(save.path) as z:
            data = z.read("screenshot.png")
        thumbs_dir().mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(data)
        os.replace(tmp, path)
        return path
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Vault (pinned copies)
# ---------------------------------------------------------------------------

def vault_dir(game: Game) -> pathlib.Path:
    return globals.data_path / "saves_vault" / str(game.id)


def pin(game: Game, save: Save, note: str = "") -> pathlib.Path:
    folder = vault_dir(game)
    folder.mkdir(parents=True, exist_ok=True)
    digest = save.digest or _digest(save.path)        # in the name: two saves of one slot in the same second stay apart
    dest = folder / f"{save.stem}__{time.strftime('%Y%m%d-%H%M%S', time.localtime(save.mtime))}__{digest[:8]}.save"
    if not dest.exists():
        shutil.copy2(save.path, dest)
    if note:
        dest.with_suffix(".txt").write_text(note, encoding="utf-8")
    return dest


def pinned(game: Game) -> list[pathlib.Path]:
    with contextlib.suppress(OSError):
        return sorted(vault_dir(game).glob("*.save"), key=lambda p: -p.stat().st_mtime)
    return []


def restore(game: Game, vault_file: pathlib.Path) -> str:
    """Pinned copy back in game/saves under its slot. A different save in that slot is pinned first, never lost."""
    dirs = storyindex.save_dirs(game)
    if not dirs:
        return "The game's folder was not found."
    stem = vault_file.stem.split("__")[0]
    dest = dirs[0] / f"{stem}.save"
    dest.parent.mkdir(parents=True, exist_ok=True)
    kept = ""
    if dest.is_file() and _digest(dest) != _digest(vault_file):
        st = dest.stat()
        pin(game, Save(dest, ["game folder"], stem, slot_label(stem), st.st_mtime, st.st_size, ""))
        kept = " The save that was in this slot was pinned first."
    shutil.copy2(vault_file, dest)
    # the copy in the user folder (if any) would win if newer: it goes too, the pinned one is now the newest
    for other in dirs[1:]:
        twin = other / f"{stem}.save"
        if twin.is_file() and _digest(twin) != _digest(vault_file):
            st = twin.stat()
            pin(game, Save(twin, ["user folder"], stem, slot_label(stem), st.st_mtime, st.st_size, ""))
            shutil.copy2(vault_file, twin)
    os.utime(dest)                                   # newest: Ren'Py shows this one
    return f"Restored to {slot_label(stem)}.{kept}"


def delete(save: Save, game: Game) -> str:
    """Recycle bin on Windows (both places). Elsewhere: moved to the vault's 'deleted' folder."""
    paths = [folder / f"{save.stem}.save" for folder in storyindex.save_dirs(game)]
    paths = [p for p in paths if p.is_file() and _digest(p) == save.digest]
    for path in paths:
        if globals.os is Os.Windows:
            installdate._recycle(path)
        else:
            dest = vault_dir(game) / "deleted"
            dest.mkdir(parents=True, exist_ok=True)
            shutil.move(str(path), dest / f"{path.stem}__{int(time.time())}.save")
    return f"{save.slot} deleted{' (recycle bin)' if globals.os is Os.Windows else ''}."


def export_all(game: Game, saves: list[Save]) -> pathlib.Path:
    """One zip with every save and the persistent data, in the Downloads folder."""
    folder = pathlib.Path.home() / "Downloads"
    if not folder.is_dir():
        folder = globals.data_path
    dest = folder / f"{utils.clean_str(game.name)[:40]} saves {time.strftime('%Y-%m-%d %H%M')}.zip"
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_STORED) as z:
        used = set()
        for save in saves:
            name = f"{save.stem}.save"
            if name in used:                              # same slot, other content in the other place: both kept
                name = f"{save.stem} ({save.places[0]}).save"
            used.add(name)
            z.write(save.path, name)
        for folder_, place in zip(storyindex.save_dirs(game), ("game", "user")):
            if (folder_ / "persistent").is_file():
                z.write(folder_ / "persistent", f"persistent ({place} folder)")
    return dest


def older_versions(game: Game) -> list[pathlib.Path]:
    """Folders of other versions of the game next to the one in use, holding saves in game/saves. Double folders
    too (Game-0.2-pc/Game-0.2-pc next to Game-0.1-pc/Game-0.1-pc: an archive extracted into its own folder)."""
    game_dir = storyindex.game_dir_of(game)
    if game_dir is None:
        return []
    root = game_dir.parent
    def key_of(path: pathlib.Path) -> str:
        return installdate.folder_key(installdate.folder_title(path))    # "Game\\v0.5": the name is the one above

    key = key_of(root)
    out = []
    levels = [root]
    if key and key_of(root.parent) == key:
        levels.append(root.parent)
    for level in levels if key else ():
        with contextlib.suppress(OSError):
            for sibling in level.parent.iterdir():
                if sibling in levels or not sibling.is_dir() or key_of(sibling) != key:
                    continue
                for folder in (sibling, sibling / sibling.name):
                    if folder not in out and any((folder / "game" / "saves").glob("*.save")):
                        out.append(folder)
    return sorted(out, key=lambda p: installdate.version_tuple(p.name))


def bring_from(game: Game, folder: pathlib.Path) -> str:
    """Copies the saves of an older version folder that this version does not have (none replaced)."""
    dirs = storyindex.save_dirs(game)
    if not dirs:
        return "The game's folder was not found."
    dest = dirs[0]
    dest.mkdir(parents=True, exist_ok=True)
    copied = 0
    for path in (folder / "game" / "saves").glob("*.save"):
        if not (dest / path.name).exists():
            shutil.copy2(path, dest / path.name)
            copied += 1
    return f"{copied} save(s) copied from {folder.name}." if copied else f"Nothing to copy: {folder.name} has no save this version lacks."


def count(game: Game) -> int:
    slots = set()                                       # the same slot is often in both places
    for folder in storyindex.save_dirs(game):
        with contextlib.suppress(OSError):
            slots.update(p.stem for p in folder.glob("*.save") if not p.stem.startswith("_"))
    return len(slots)


# ---------------------------------------------------------------------------
# Window
# ---------------------------------------------------------------------------

def _runtime(seconds: float) -> str:
    if seconds <= 0:
        return ""
    h, m = divmod(int(seconds // 60), 60)
    return f"{h} h {m:02d} min played" if h else f"{m} min played"


def open_popup(game: Game):
    import imgui
    from external import imagehelper
    from modules import callbacks, extras
    state = {"busy": True, "saves": [], "pinned": [], "older": [], "images": {}, "msg": "", "confirm": None}

    async def load():
        import asyncio
        loop = asyncio.get_running_loop()
        state["busy"] = True
        saves = await loop.run_in_executor(None, list_saves, game)
        state["saves"], state["pinned"] = saves, pinned(game)
        state["older"] = await loop.run_in_executor(None, older_versions, game)
        state["busy"] = False
        globals.popup_stack_changed = True              # nothing is drawn while the mouse does not move
        index = await loop.run_in_executor(None, storyindex.load_index, game.id)
        for save in saves:
            thumb = await loop.run_in_executor(None, thumbnail, save)
            if thumb is not None:
                state["images"][save.digest] = thumb
                globals.popup_stack_changed = True
        for save in saves:                              # where each save is in the story (slower)
            save.position = await loop.run_in_executor(None, storyindex.save_position, save.path, index)
            globals.popup_stack_changed = True

    def run(func, *args):
        async def task():
            import asyncio
            try:
                state["msg"] = await asyncio.get_running_loop().run_in_executor(None, func, *args)
            except Exception as exc:
                state["msg"] = f"Failed: {exc}"
            await load()
        async_thread.run(task())

    async_thread.run(load())
    helpers: dict[str, object] = {}

    def picture(save: Save, width: float):
        height = width * 9 / 16
        path = state["images"].get(save.digest)
        if path is None or extras.safe_screen_on():
            imgui.dummy(width, height)
            return
        helper = helpers.get(save.digest)
        if helper is None:
            helper = helpers[save.digest] = imagehelper.ImageHelper(path)
        helper.render(width, height, *helper.crop_to_ratio(16 / 9, fit=True), rounding=(globals.gui.scaled if globals.gui else float)(globals.settings.style_corner_radius))

    def popup_content():
        scaled = globals.gui.scaled if globals.gui else (lambda x: x)
        if state["busy"]:
            imgui.text("Reading the saves...")
            return
        saves = state["saves"]
        places = ", ".join(str(d) for d in storyindex.save_dirs(game))
        imgui.text(f"{len(saves)} save(s)")
        imgui.same_line()
        imgui.text_disabled(f"({places})" if places else "")
        if imgui.button("Open folder###sv_open"):
            dirs = [d for d in storyindex.save_dirs(game) if d.is_dir()]
            if dirs:
                async_thread.run(callbacks.default_open(str(dirs[-1])))
        imgui.same_line()
        if saves and imgui.button("Export all to a zip###sv_export"):
            run(lambda: f"Exported to {export_all(game, saves)}")
        for folder in state["older"]:
            imgui.same_line()
            if imgui.button(f"Bring saves of {folder.name}###sv_bring_{folder.name}"):
                run(bring_from, game, folder)
        if state["msg"]:
            imgui.text_colored(state["msg"], 0.4, 0.85, 0.4)
        imgui.separator()
        width = scaled(200)
        # Popups stop at 90% of F95Checker's window: up to 5 saves per row, the pinned ones and the Ok button stay in sight
        style, size = imgui.get_style(), imgui.io.display_size
        room = size.x * 0.9 - 2 * style.window_padding.x - style.scrollbar_size - scaled(4)
        per_row = max(1, min(5, int(room // (width + scaled(14)))))
        below = imgui.get_frame_height() + 4 * style.item_spacing.y + style.window_padding.y + scaled(4)
        if state["pinned"]:
            below += (min(len(state["pinned"]), 5) + 1) * imgui.get_text_line_height_with_spacing() + style.item_spacing.y
        list_h = max(scaled(200), min(scaled(620), size.y * 0.9 - imgui.get_cursor_pos_y() - below))
        imgui.begin_child("###sv_list", per_row * (width + scaled(14)) + style.scrollbar_size, list_h, border=False)
        for i, save in enumerate(saves):
            if i % per_row:
                imgui.same_line(spacing=scaled(14))
            imgui.begin_group()
            picture(save, width)
            imgui.text(save.name or save.slot)
            if save.name:
                imgui.text_disabled(save.slot)
            imgui.text_disabled(time.strftime("%Y-%m-%d %H:%M", time.localtime(save.mtime))
                                + (f"  v{save.version}" if save.version else ""))
            if save.runtime:
                imgui.text_disabled(_runtime(save.runtime))
            if save.position:
                imgui.push_text_wrap_pos(imgui.get_cursor_pos_x() + width)
                imgui.text_disabled(save.position)
                imgui.pop_text_wrap_pos()
            if save.differs:
                imgui.text_colored("other copy differs", 0.95, 0.7, 0.2)
            elif len(save.places) > 1:
                imgui.text_disabled("in both places")
            if imgui.small_button(f"Pin###sv_pin_{i}"):
                run(lambda s=save: f"{s.slot} pinned: {pin(game, s).name}")
            if imgui.is_item_hovered():
                imgui.set_tooltip("A copy kept by F95Checker: restore it any time, even after deleting the game.")
            imgui.same_line()
            if state["confirm"] == save.digest:
                if imgui.small_button(f"Really delete###sv_del2_{i}"):
                    state["confirm"] = None
                    run(delete, save, game)
                imgui.same_line()
                if imgui.small_button(f"No###sv_del3_{i}"):
                    state["confirm"] = None
            elif imgui.small_button(f"Delete###sv_del_{i}"):
                state["confirm"] = save.digest
            imgui.end_group()
        imgui.end_child()
        vault = state["pinned"]
        if vault:
            imgui.separator()
            imgui.text(f"Pinned ({len(vault)}): kept by F95Checker")
            for j, path in enumerate(vault[:30]):
                stem, _, rest = path.stem.partition("__")
                when = rest.split("__")[0]
                imgui.text(f"{slot_label(stem)}, {when[:4]}-{when[4:6]}-{when[6:8]} {when[9:11]}:{when[11:13]}")
                imgui.same_line()
                if imgui.small_button(f"Restore###sv_rest_{j}"):
                    run(restore, game, path)
                imgui.same_line()
                if imgui.small_button(f"Remove###sv_unpin_{j}"):
                    run(lambda p=path: (p.unlink(), p.with_suffix(".txt").unlink(missing_ok=True), "Pinned copy removed.")[2])

    utils.push_popup(
        utils.popup, f"Saves - {game.name}", popup_content,
        buttons=True, closable=True, outside=False, popup_uuid=f"saves_{game.id}",
    )
