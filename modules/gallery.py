"""
Gallery of a Ren'Py game outside the game (right click > Gallery...).

    The pictures and videos of an installed game, loose or inside its .rpa archives: scenes only (full screen
    pictures, the default), every picture, videos / animations, or your favourites. Big view with previous /
    next and a slideshow; videos open in your video player. Nothing in the game is changed.
    Sizes are read from the first bytes of each file (PNG / WebP / JPEG headers), so even a 7 GB images.rpa is
    listed in seconds. Thumbnails are made on demand (visible ones first) in <data>/gallery_cache/<game id>.
    Hidden while the Safe screen is on.
"""
import collections
import contextlib
import dataclasses
import hashlib
import io
import os
import pathlib
import struct
import subprocess
import time

from common.structs import (
    Game,
)
from external import (
    async_thread,
)
from modules import (
    globals,
    installdate,
    storyindex,
    toygen,
    utils,
)

LOG_PREFIX = "[Gallery]"
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
VIDEO_EXTS = {".webm", ".mp4", ".ogv", ".mkv", ".avi", ".mov", ".m4v"}
SKIP_DIRS = {"gui", "saves", "cache", "tl", "fonts", "__pycache__", "python-packages", "libs", "audio", "music", "sfx", "sounds"}
THUMB_SIZE = 360
MIN_IMAGE_BYTES = 30_000            # smaller: icons, buttons, side images
FILTERS = ["Scenes", "All pictures", "Videos", "Favourites"]


def _log(msg: str):
    print(f"{LOG_PREFIX} {msg}")


@dataclasses.dataclass(slots=True)
class Item:
    rel: str                         # path inside game/
    kind: str                        # "image" / "video"
    length: int
    archive: pathlib.Path | None     # None = loose file
    entry: tuple | None              # rpa (offset, length, prefix)
    size: tuple[int, int] | None = None

    @property
    def key(self) -> str:
        return hashlib.sha1(self.rel.encode("utf-8", "replace")).hexdigest()[:20]


# ---------------------------------------------------------------------------
# Reading
# ---------------------------------------------------------------------------

def _read(game_dir: pathlib.Path, item: Item, limit: int | None = None) -> bytes:
    if item.archive is None:
        with open(game_dir / item.rel, "rb") as f:
            return f.read(limit if limit else -1)
    offset, length, prefix = item.entry
    with open(item.archive, "rb") as f:
        f.seek(offset)
        want = length - len(prefix) if limit is None else max(0, min(limit, length) - len(prefix))
        return prefix + f.read(want)


def header_size(data: bytes) -> tuple[int, int] | None:
    """(width, height) from the first bytes of a PNG / WebP / JPEG file, None if not found."""
    with contextlib.suppress(Exception):
        if data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR":
            return struct.unpack(">II", data[16:24])
        if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            chunk = data[12:16]
            if chunk == b"VP8X":
                return 1 + int.from_bytes(data[24:27], "little"), 1 + int.from_bytes(data[27:30], "little")
            if chunk == b"VP8 ":
                w, h = struct.unpack("<HH", data[26:30])
                return w & 0x3FFF, h & 0x3FFF
            if chunk == b"VP8L":
                bits = int.from_bytes(data[21:25], "little")
                return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
        if data[:2] == b"\xff\xd8":
            pos = 2
            while pos + 9 < len(data):
                if data[pos] != 0xFF:
                    pos += 1
                    continue
                marker = data[pos + 1]
                if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                    h, w = struct.unpack(">HH", data[pos + 5:pos + 9])
                    return w, h
                if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
                    pos += 2
                    continue
                pos += 2 + struct.unpack(">H", data[pos + 2:pos + 4])[0]
    return None


def list_media(game_dir: pathlib.Path) -> list[Item]:
    """Blocking. Pictures and videos of the game: loose files win over archived ones (as in Ren'Py)."""
    items: dict[str, Item] = {}
    archives = []
    for current, dirs, files in os.walk(game_dir):
        dirs[:] = [d for d in dirs if d.lower() not in SKIP_DIRS]
        for name in files:
            if toygen.is_junk(name):
                continue
            ext = os.path.splitext(name)[1].lower()
            path = pathlib.Path(current) / name
            if ext == ".rpa":
                archives.append(path)
            elif ext in IMAGE_EXTS or ext in VIDEO_EXTS:
                with contextlib.suppress(OSError):
                    rel = path.relative_to(game_dir).as_posix()
                    items[rel.lower()] = Item(rel, "image" if ext in IMAGE_EXTS else "video", path.stat().st_size, None, None)
    for archive in archives:
        for name, entry in toygen.rpa_index(archive).items():
            ext = os.path.splitext(name)[1].lower()
            if (ext in IMAGE_EXTS or ext in VIDEO_EXTS) and name.lower() not in items and not toygen.is_junk(name) \
                    and name.split("/")[0].lower() not in SKIP_DIRS:
                items[name.lower()] = Item(name, "image" if ext in IMAGE_EXTS else "video", entry[1], archive, entry)
    media = [i for i in items.values() if i.kind == "video" or i.length >= MIN_IMAGE_BYTES]
    for item in media:
        if item.kind == "image":
            with contextlib.suppress(OSError):
                head = _read(game_dir, item, 64 if not item.rel.lower().endswith((".jpg", ".jpeg")) else 65536)
                item.size = header_size(head)
    media.sort(key=lambda i: i.rel.lower())
    return media


def is_scene(item: Item, screen: tuple[int, int]) -> bool:
    """A full screen picture (a scene / CG), not a sprite, a side image or a button."""
    if item.kind != "image" or not item.size:
        return False
    sw, sh = screen if screen and screen[0] else (1280, 720)
    w, h = item.size
    return w >= sw * 0.8 and h >= sh * 0.8 and 1.2 <= w / max(1, h) <= 2.4


# ---------------------------------------------------------------------------
# Cache: thumbnails, full pictures, videos
# ---------------------------------------------------------------------------

def cache_dir(game_id: int) -> pathlib.Path:
    return globals.data_path / "gallery_cache" / str(game_id)


def make_thumb(game_dir: pathlib.Path, game_id: int, item: Item) -> pathlib.Path | None:
    """Blocking. Small JPEG of a picture (Pillow) or of a video's first second (ffmpeg)."""
    dest = cache_dir(game_id) / f"{item.key}.jpg"
    if dest.is_file():
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".tmp.jpg")
    try:
        if item.kind == "image":
            from PIL import Image
            with Image.open(io.BytesIO(_read(game_dir, item))) as image:
                image.thumbnail((THUMB_SIZE, THUMB_SIZE))
                image.convert("RGB").save(tmp, "JPEG", quality=82)
        else:
            from modules import remaster
            ffmpeg = remaster.tools()["ffmpeg"]
            if not ffmpeg:
                return None
            source = full_file(game_dir, game_id, item)
            if source is None:
                return None
            subprocess.run([ffmpeg, "-y", "-v", "error", "-ss", "1", "-i", str(source), "-frames:v", "1",
                            "-vf", f"scale={THUMB_SIZE}:-2", str(tmp)], timeout=30, capture_output=True,
                           **({"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}))
            if not tmp.is_file():
                subprocess.run([ffmpeg, "-y", "-v", "error", "-i", str(source), "-frames:v", "1",
                                "-vf", f"scale={THUMB_SIZE}:-2", str(tmp)], timeout=30, capture_output=True,
                               **({"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}))
        if tmp.is_file():
            os.replace(tmp, dest)
            return dest
    except Exception as exc:
        _log(f"{item.rel}: no thumbnail ({exc.__class__.__name__})")
    with contextlib.suppress(OSError):
        tmp.unlink()
    return None


def full_file(game_dir: pathlib.Path, game_id: int, item: Item) -> pathlib.Path | None:
    """Blocking. The file itself: loose -> its own path; archived -> copied once to the cache (removed on close)."""
    if item.archive is None:
        return game_dir / item.rel
    dest = cache_dir(game_id) / "full" / f"{item.key}{os.path.splitext(item.rel)[1].lower()}"
    if not dest.is_file():
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_name(dest.name + ".tmp")
        tmp.write_bytes(_read(game_dir, item))
        os.replace(tmp, dest)
    return dest


def clear_full(game_id: int):
    import shutil
    shutil.rmtree(cache_dir(game_id) / "full", ignore_errors=True)


def clear_cache(game_id: int):
    import shutil
    shutil.rmtree(cache_dir(game_id), ignore_errors=True)


def favourites(game: Game) -> set[str]:
    return set(installdate.local_info().get(game.id, {}).get("gallery_favs") or [])


def toggle_favourite(game: Game, rel: str):
    info = installdate.local_info().setdefault(game.id, {})
    favs = set(info.get("gallery_favs") or [])
    favs.symmetric_difference_update({rel})
    info["gallery_favs"] = sorted(favs)
    installdate.save_local_info()


# ---------------------------------------------------------------------------
# Window
# ---------------------------------------------------------------------------

def open_popup(game: Game):
    import imgui
    from external import imagehelper
    from modules import callbacks, extras
    game_dir = storyindex.game_dir_of(game)
    state = {"busy": True, "items": [], "screen": (0, 0), "filter": 0, "thumbs": {}, "view": None,
             "slideshow": False, "next_at": 0.0, "full": {}, "msg": ""}
    popup = None
    queue: collections.deque = collections.deque()
    queued: set = set()
    helpers: dict[str, object] = {}

    async def load():
        import asyncio
        loop = asyncio.get_running_loop()
        if game_dir is None:
            state["busy"] = False
            return
        index = storyindex.load_index(game.id)
        state["screen"] = tuple(index.get("screen") or (0, 0)) if index else (0, 0)
        state["items"] = await loop.run_in_executor(None, list_media, game_dir)
        if not any(is_scene(i, state["screen"]) for i in state["items"]):
            state["filter"] = 1                         # no full screen picture found: show them all
        state["busy"] = False

    async def worker():
        import asyncio
        loop = asyncio.get_running_loop()
        while popup.open:
            if state["slideshow"] and state["view"] is not None and time.monotonic() >= state["next_at"]:
                globals.popup_stack_changed = True      # nothing is drawn while the mouse does not move
            if not queue:
                await asyncio.sleep(0.1)
                continue
            item = queue.pop()                          # last asked first: what is on screen now
            path = await loop.run_in_executor(None, make_thumb, game_dir, game.id, item)
            state["thumbs"][item.key] = path or False
            globals.popup_stack_changed = True
        await loop.run_in_executor(None, clear_full, game.id)       # pictures copied out of the archives go

    def area(scaled) -> tuple[float, float]:
        """Room for the pictures: popups stop at 90% of F95Checker's window, the Ok button stays in sight."""
        style, size = imgui.get_style(), imgui.io.display_size
        width = min(scaled(1400), size.x * 0.9 - 2 * style.window_padding.x - scaled(4))
        height = min(scaled(860), size.y * 0.9 - imgui.get_cursor_pos_y() - imgui.get_frame_height()
                     - 3 * style.item_spacing.y - style.window_padding.y - scaled(4))
        return max(scaled(240), width), max(scaled(140), height)

    def shown_items() -> list[Item]:
        items = state["items"]
        f = FILTERS[state["filter"]]
        if f == "Scenes":
            return [i for i in items if is_scene(i, state["screen"])]
        if f == "All pictures":
            return [i for i in items if i.kind == "image"]
        if f == "Videos":
            return [i for i in items if i.kind == "video"]
        favs = favourites(game)
        return [i for i in items if i.rel in favs]

    def thumb(item: Item, width: float, height: float) -> bool:
        path = state["thumbs"].get(item.key)
        if path is None:
            if item.key not in queued:
                queued.add(item.key)
                queue.append(item)
            imgui.dummy(width, height)
            return False
        if path is False:
            imgui.dummy(width, height)
            return False
        helper = helpers.get(item.key)
        if helper is None:
            helper = helpers[item.key] = imagehelper.ImageHelper(path)
        helper.render(width, height, *helper.crop_to_ratio(width / height, fit=True))
        return True

    def open_view(items: list[Item], index: int):
        state["view"] = (items, index)
        state["next_at"] = time.monotonic() + 5

    def view_content(scaled):
        items, index = state["view"]
        item = items[index]
        favs = favourites(game)
        imgui.text(f"{index + 1} / {len(items)}   {item.rel}" + (f"   {item.size[0]}x{item.size[1]}" if item.size else ""))
        import glfw
        if imgui.button("< Previous###gl_prev") or imgui.is_key_pressed(glfw.KEY_LEFT):
            open_view(items, (index - 1) % len(items))
        imgui.same_line()
        if imgui.button("Next >###gl_next") or imgui.is_key_pressed(glfw.KEY_RIGHT):
            open_view(items, (index + 1) % len(items))
        imgui.same_line()
        _, state["slideshow"] = imgui.checkbox("Slideshow (5 s)###gl_slide", state["slideshow"])
        imgui.same_line()
        if imgui.button(("Unfavourite" if item.rel in favs else "Favourite") + "###gl_fav"):
            toggle_favourite(game, item.rel)
        imgui.same_line()
        if imgui.button("Back to the grid###gl_back"):
            state["view"] = None
            return
        if state["slideshow"] and time.monotonic() >= state["next_at"]:
            open_view(items, (index + 1) % len(items))
        avail_w, height = area(scaled)
        if item.kind == "video":
            height -= imgui.get_frame_height_with_spacing()
            thumb(item, min(avail_w, height * 16 / 9), min(height, avail_w * 9 / 16))
            if imgui.button("Play in your video player###gl_play"):
                async def play():
                    import asyncio
                    path = await asyncio.get_running_loop().run_in_executor(None, full_file, game_dir, game.id, item)
                    if path is not None:
                        await callbacks.default_open(str(path))
                async_thread.run(play())
            return
        path = state["full"].get(item.key)
        if path is None:
            state["full"][item.key] = False

            async def fetch():
                import asyncio
                state["full"][item.key] = await asyncio.get_running_loop().run_in_executor(None, full_file, game_dir, game.id, item)
            async_thread.run(fetch())
            thumb(item, min(avail_w, height * 16 / 9), min(height, avail_w * 9 / 16))
            return
        if path is False:
            thumb(item, min(avail_w, height * 16 / 9), min(height, avail_w * 9 / 16))
            return
        helper = helpers.get("full:" + item.key)
        if helper is None:
            helper = helpers["full:" + item.key] = imagehelper.ImageHelper(path)
        ratio = (item.size[0] / item.size[1]) if item.size else 16 / 9
        w = min(avail_w, height * ratio)
        if w < avail_w:                                 # same window for every picture: centered in it
            imgui.dummy((avail_w - w) / 2, 0)
            imgui.same_line(spacing=0)
        helper.render(w, w / ratio)
        imgui.same_line(spacing=0)
        imgui.dummy((avail_w - w) / 2, 0)

    def popup_content():
        scaled = globals.gui.scaled if globals.gui else (lambda x: x)
        if extras.safe_screen_on():
            imgui.text("Hidden while the Safe screen is on (Ctrl+Alt+B turns it off).")
            return
        if game_dir is None:
            imgui.text(f"{game.name}: the game's folder was not found.")
            return
        if state["busy"]:
            imgui.text("Listing the pictures and videos...")
            return
        if state["view"] is not None:
            view_content(scaled)
            return
        imgui.set_next_item_width(scaled(220))
        changed, value = imgui.combo("###gl_filter", state["filter"], FILTERS)
        if changed:
            state["filter"] = value
        items = shown_items()
        imgui.same_line()
        imgui.text_disabled(f"{len(items):,} of {len(state['items']):,} files")
        imgui.same_line()
        if imgui.small_button("Clear the thumbnails###gl_clear"):
            clear_cache(game.id)
            state["thumbs"].clear()
            queued.clear()
            helpers.clear()
        if imgui.is_item_hovered():
            imgui.set_tooltip("Deletes the small pictures F95Checker made for this game (they are made again when shown).")
        if not items:
            imgui.text_disabled("Nothing here." if state["filter"] != 3 else "No favourite yet: open a picture, then Favourite.")
            return
        avail, child_h = area(scaled)
        room = avail - imgui.get_style().scrollbar_size
        per_row = max(1, int(room // (scaled(220) + scaled(8))))
        width = room / per_row - scaled(8)                              # the row fills the window
        height = width * 9 / 16
        imgui.begin_child("###gl_grid", avail, child_h, border=False)
        rows = (len(items) + per_row - 1) // per_row
        row_h = height + imgui.get_style().item_spacing.y
        first = max(0, int(imgui.get_scroll_y() // row_h) - 1)          # only the rows on screen are drawn
        last = min(rows, first + int(child_h // row_h) + 3)
        if first:
            imgui.dummy(1, first * row_h - imgui.get_style().item_spacing.y)
        if True:
            for row in range(first, last):
                for col in range(per_row):
                    i = row * per_row + col
                    if i >= len(items):
                        break
                    if col:
                        imgui.same_line(spacing=scaled(8))
                    item = items[i]
                    pos = imgui.get_cursor_pos()
                    thumb(item, width, height)
                    if item.kind == "video":
                        imgui.set_cursor_pos((pos.x + scaled(6), pos.y + scaled(4)))
                        imgui.text("VIDEO" if state["thumbs"].get(item.key) else f"VIDEO\n{os.path.basename(item.rel)}")
                    imgui.set_cursor_pos(pos)
                    if imgui.invisible_button(f"###gl_{i}", width, height):      # last item of the cell: layout follows it
                        open_view(items, i)
        if last < rows:
            imgui.dummy(1, (rows - last) * row_h)
        imgui.end_child()

    popup = utils.push_popup(
        utils.popup, f"Gallery - {game.name}", popup_content,
        buttons=True, closable=True, outside=False, popup_uuid=f"gallery_{game.id}",
    )
    async_thread.run(load())
    async_thread.run(worker())
