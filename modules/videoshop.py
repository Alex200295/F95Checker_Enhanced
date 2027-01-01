"""
Video shop of the 90s: the library as a shop to walk in, one more way to show it next to list / grid / kanban.

The games of the current tab (search, filters and sorting included) are boxes on shelves, by genre. The updates are on the
counter, the last ones you played by the entrance. Take a box: front and back, play. Nothing changes in the other views, and the
choice of view of F95Checker's own settings is not touched (kept apart, in the preferences of this version).

Drawn by the graphics card with OpenGL 3.3, as the rest of the window: a picture of its own (framebuffer), shown like any other.
Redrawn only when something moves. Covers are made once from the banners and kept in <data>/shop_covers.
"""
import contextlib
import hashlib
import math
import os
import random
import re
import textwrap
import threading
import time

import numpy

from modules import (
    globals,
    installdate,
    utils,
    visuals,
    workers,
)

LOG_PREFIX = "[Shop]"

# Metres
BOX_W, BOX_H, BOX_D = 0.25, 0.31, 0.045
SLOT, ROWS, COLS = 0.285, 4, 5
BAY = SLOT * COLS + 0.035
BOARDS = (0.24, 0.64, 1.04, 1.44)           # height of each board
SHELF_H, SIDE = 1.86, 0.30                  # height of the shelves, depth of one side
AISLE, LOBBY, BACK_AISLE, CEILING = 2.15, 4.6, 2.0, 3.0
EYE = 1.56
ROW_ORDER = (2, 1, 3, 0)                    # the first games of a genre at eye level

COVER = (200, 248)                          # on the shelves
COVER_BIG = (768, 952)                      # in the hand
MIPS = 5
MAX_GAMES = 1500
GENRES = (                                  # a game goes to the first shelf it has a tag of: the most particular first
    ("HORROR", ("horror", "paranormal", "possession"), (150, 24, 30)),
    ("SCI-FI & HEROES", ("sci-fi", "superpowers"), (20, 92, 158)),
    ("FANTASY", ("fantasy", "monster", "tentacles"), (96, 42, 140)),
    ("STRATEGY & RPG", ("rpg", "strategy", "combat", "turn-based-combat", "management", "simulator"), (38, 104, 62)),
    ("COMEDY & PARODY", ("humor", "parody"), (222, 128, 18)),
    ("ADVENTURE", ("adventure", "point-click", "puzzle", "platformer", "shooter"), (168, 84, 28)),
    ("DATING", ("dating-sim",), (214, 62, 122)),
    ("HAREM", ("harem",), (176, 30, 96)),
    ("ROMANCE", ("romance",), (202, 40, 62)),
    ("SANDBOX", ("sandbox",), (24, 122, 126)),
    ("DRAMA", (), (70, 74, 96)),
)


def _log(msg: str):
    print(f"{LOG_PREFIX} {msg}")


def prefs() -> dict:
    p = installdate.prefs()
    p.setdefault("shop_view", False)
    p.setdefault("shop_help", True)
    return p


def active() -> bool:
    return bool(installdate.prefs().get("shop_view"))


def safe_screen() -> bool:
    return bool(getattr(globals, "safe_screen", False))


def enter():
    prefs()["shop_view"] = True
    installdate.save_prefs()


def leave():
    if active():
        prefs()["shop_view"] = False
        installdate.save_prefs()


# ---------------------------------------------------------------------------
# Plan of the shop (numbers only)
# ---------------------------------------------------------------------------

def genre_of(tags) -> int:
    names = {getattr(tag, "name", tag) for tag in tags}
    for i, (_, wanted, _) in enumerate(GENRES):
        if names.intersection(wanted):
            return i
    return len(GENRES) - 1


class Side:
    """A row of bays seen from one aisle. right: where its bays go on, for someone who looks at it."""

    def __init__(self, x: float, z: float, normal: tuple, right: tuple, bays: int):
        self.x, self.z, self.normal, self.right, self.bays = x, z, normal, right, bays


class Plan:
    """Where everything is. games: [(id, genre)], in the order of the library; updated / recent: ids, first ones first."""

    def __init__(self, games: list[tuple], updated=(), recent=()):
        self.places: list[tuple] = []               # (game id or None, x, y, z of the bottom of the box, yaw, scale)
        self.signs: list[tuple] = []                # (text, colour, x, y, z, yaw, width, height)
        self.posters: list[tuple] = []              # (game id, x, y, z, yaw, scale)
        self.solids: list[tuple] = []               # (x0, z0, x1, z1, height): walked around, and hide what is behind
        self.stops: list[tuple] = []                # (name, x, z, yaw): "Go to"
        shelves = [[] for _ in GENRES]
        for game_id, genre in games:
            shelves[genre].append(game_id)
        bays = []                                   # (genre, ids of this bay)
        for genre, ids in enumerate(shelves):
            per_bay = ROWS * COLS
            bays += [(genre, ids[i:i + per_bay]) for i in range(0, len(ids), per_bay)]
        self.gondolas, self.deep = self.size_for(len(bays))
        self.width = (self.gondolas + 1) * AISLE + self.gondolas * 2 * SIDE + 2 * SIDE
        self.stock = self.deep * BAY                # length of the shelves
        self.length = LOBBY + self.stock + BACK_AISLE + SIDE
        self.aisles = [SIDE + AISLE / 2 + i * (AISLE + 2 * SIDE) for i in range(self.gondolas + 1)]
        self.sides = self._sides()
        self._fill(self.sides, bays)
        self._lobby(list(updated), list(recent), games)
        w, l = self.width, self.length
        self.solids += [(0, LOBBY, SIDE, LOBBY + self.stock, SHELF_H), (w - SIDE, LOBBY, w, LOBBY + self.stock, SHELF_H), (0, l - SIDE, w, l, SHELF_H)]
        self.start = (w / 2 - 0.5, 1.0, 0.0)        # x, z, yaw

    @staticmethod
    def back_bays(gondolas: int) -> int:
        return int(((gondolas + 1) * AISLE + gondolas * 2 * SIDE - 0.2) // BAY)

    @classmethod
    def size_for(cls, bays: int) -> tuple[int, int]:
        """(gondolas, bays long) of the smallest shop with room for them, not a corridor."""
        best = None
        for gondolas in range(1, 13):
            for deep in range(2, 11):
                room = 2 * deep * (gondolas + 1) + cls.back_bays(gondolas)
                if room < bays:
                    continue
                width = (gondolas + 1) * AISLE + gondolas * 2 * SIDE
                cost = (room - bays) + 0.8 * abs(width - (deep * BAY + 2.0))
                if best is None or cost < best[0]:
                    best = (cost, gondolas, deep)
        return best[1:] if best else (12, 10)

    def _sides(self) -> list[Side]:
        """In the order of a visit: along the left wall, then from aisle to aisle, and the back wall at the end."""
        end, sides = LOBBY + self.stock, [Side(SIDE, LOBBY, (1, 0), (0, 1), self.deep)]
        for i in range(self.gondolas):
            x = SIDE + AISLE + i * (AISLE + 2 * SIDE)
            sides.append(Side(x, end, (-1, 0), (0, -1), self.deep))
            sides.append(Side(x + 2 * SIDE, LOBBY, (1, 0), (0, 1), self.deep))
            self.solids.append((x, LOBBY, x + 2 * SIDE, end, SHELF_H))
        sides.append(Side(self.width - SIDE, end, (-1, 0), (0, -1), self.deep))
        count = self.back_bays(self.gondolas)
        spare = (self.width - count * BAY) / 2
        sides.append(Side(self.width - spare, self.length - SIDE, (0, -1), (-1, 0), count))
        # the right of someone who looks at a shelf: bays are filled from the left to the right
        for side in sides:
            nx, nz = side.normal
            rx, rz = -nz, nx                        # looking at -normal
            if (rx, rz) != side.right:
                side.x, side.z = side.x + side.right[0] * side.bays * BAY, side.z + side.right[1] * side.bays * BAY
                side.right = (rx, rz)
        return sides

    def _fill(self, sides: list[Side], bays: list[tuple]):
        rng, todo, seen = random.Random(7), list(bays), set()
        for side in sides:
            nx, nz = side.normal
            rx, rz = side.right
            yaw = math.atan2(nx, nz)
            run = None                              # [genre, first bay, last bay]
            for b in range(side.bays):
                genre, ids = todo.pop(0) if todo else (None, [])
                if run and run[0] != genre:
                    self._sign(side, run, yaw, seen)
                    run = None
                if genre is not None:
                    run = run or [genre, b, b]
                    run[2] = b
                spots = [(row, col) for row in ROW_ORDER for col in range(COLS)]
                for n, (row, col) in enumerate(spots):
                    along = b * BAY + 0.0175 + SLOT * (col + 0.5)
                    x = side.x + rx * along - nx * 0.055
                    z = side.z + rz * along - nz * 0.055
                    if n < len(ids):
                        self.places.append((ids[n], x, BOARDS[row] + 0.02, z, yaw, 1.0))
                    elif rng.random() < (0.8 if ids else 0.55):
                        self.places.append((None, x, BOARDS[row] + 0.02, z, yaw, 1.0))
            if run:
                self._sign(side, run, yaw, seen)

    def _sign(self, side: Side, run: list, yaw: float, seen: set):
        name, _, colour = GENRES[run[0]]
        nx, nz = side.normal
        rx, rz = side.right
        middle = (run[1] + run[2] + 1) * BAY / 2
        width = min(2.6, (run[2] - run[1] + 1) * BAY - 0.1)
        x, z = side.x + rx * middle, side.z + rz * middle
        self.signs.append((name, colour, x - nx * 0.10, SHELF_H + 0.17, z - nz * 0.10, yaw, width, width / 8))
        if run[0] not in seen:
            seen.add(run[0])
            self.stops.append((name, x + nx * 1.25, z + nz * 1.25, math.atan2(-nx, -nz)))

    def _lobby(self, updated: list, recent: list, games: list):
        w = self.width
        # the counter, on the right, and what has just been updated on it
        self.counter = (w - 1.05, 0.9, w - 0.35, 3.7)
        x0, z0, x1, z1 = self.counter
        self.solids.append((x0, z0, x1, z1, 1.0))
        self.stops.insert(0, ("Counter: updates", x0 - 1.15, (z0 + z1) / 2, math.pi / 2))
        for i, game_id in enumerate(updated[:16]):
            row, col = divmod(i, 8)
            self.places.append((game_id, x0 + 0.13 + row * 0.20, 1.02 + row * 0.27, z1 - 0.22 - col * 0.30, -math.pi / 2, 1.0))
        self.updates = (min(len(updated), 16), len(updated))
        self.signs.append(("JUST UPDATED" if updated else "ALL UP TO DATE", (214, 30, 110), x0 + 0.52, 1.02 + 0.27 * (1 + (len(updated) > 8)) + 0.24, (z0 + z1) / 2, -math.pi / 2, 1.9, 1.9 / 8))
        # the last ones played, on the left
        self.rack = (0.0, 1.0, 0.45, 3.5)
        self.solids.append((*self.rack, 1.35))
        for i, game_id in enumerate(recent[:16]):
            row, col = divmod(i, 8)
            self.places.append((game_id, 0.36 - row * 0.16, 0.62 + row * 0.38, 1.16 + col * 0.31, math.pi / 2, 1.0))
        self.signs.append(("STILL IN YOUR VCR" if recent else "BE KIND, REWIND", (16, 110, 150), 0.10, 1.62, 2.25, math.pi / 2, 1.9, 1.9 / 8))
        if recent:
            self.stops.insert(1, ("Last played", 1.65, 2.25, -math.pi / 2))
        # posters at the end of each gondola
        seen = {}
        for game_id, genre in games:
            seen.setdefault(genre, game_id)
        firsts = list(dict.fromkeys([*recent[:2], *seen.values()]))
        for i in range(self.gondolas):
            if i < len(firsts):
                self.posters.append((firsts[i], SIDE + AISLE + SIDE + i * (AISLE + 2 * SIDE), 0.78, LOBBY - 0.03, math.pi, 1.9 if SIDE * 2 >= .55 else 1.5))
        self.signs.append(("F95 VIDEO", None, w / 2, 2.52, self.length - 0.03, math.pi, min(4.4, w - 1), min(4.4, w - 1) / 8))

    def free(self, x: float, z: float, body=0.28) -> bool:
        if not (body <= x <= self.width - body and body + 0.1 <= z <= self.length - body):
            return False
        return not any(x0 - body < x < x1 + body and z0 - body < z < z1 + body for x0, z0, x1, z1, _ in self.solids)

    def walk(self, x: float, z: float, dx: float, dz: float) -> tuple[float, float]:
        """One step, sliding along what is in the way."""
        if self.free(x + dx, z + dz):
            return x + dx, z + dz
        if self.free(x + dx, z):
            return x + dx, z
        if self.free(x, z + dz):
            return x, z + dz
        return x, z


def view_matrices(eye, yaw: float, pitch: float, aspect: float, fov=62.0, near=0.05, far=60.0):
    """(view, projection), column vectors. yaw 0: towards +z; positive: to the right (+x)."""
    f = numpy.array([math.sin(yaw) * math.cos(pitch), math.sin(pitch), math.cos(yaw) * math.cos(pitch)])
    r = numpy.array([math.cos(yaw), 0.0, -math.sin(yaw)])
    u = numpy.cross(f, r)
    view = numpy.eye(4)
    view[0, :3], view[1, :3], view[2, :3] = r, u, -f
    view[:3, 3] = -view[:3, :3] @ numpy.asarray(eye, dtype=float)
    t = 1.0 / math.tan(math.radians(fov) / 2)
    proj = numpy.zeros((4, 4))
    proj[0, 0], proj[1, 1] = t / aspect, t
    proj[2, 2], proj[2, 3], proj[3, 2] = (far + near) / (near - far), 2 * far * near / (near - far), -1.0
    return view, proj


def ray(eye, yaw, pitch, aspect, u: float, v: float, fov=62.0):
    """Direction seen at u, v of the picture (0..1, from the top left)."""
    f = numpy.array([math.sin(yaw) * math.cos(pitch), math.sin(pitch), math.cos(yaw) * math.cos(pitch)])
    r = numpy.array([math.cos(yaw), 0.0, -math.sin(yaw)])
    up = numpy.cross(f, r)
    t = math.tan(math.radians(fov) / 2)
    d = f + r * (2 * u - 1) * t * aspect + up * (1 - 2 * v) * t
    return d / numpy.linalg.norm(d)


def first_hit(origin, direction, low, high) -> tuple[int, float]:
    """(index of the nearest of these blocks on the way, distance), (-1, inf) if there is none."""
    if not len(low):
        return -1, math.inf
    with numpy.errstate(divide="ignore", invalid="ignore"):
        a, b = (low - origin) / direction, (high - origin) / direction
    near = numpy.nanmax(numpy.minimum(a, b), axis=1)
    far = numpy.nanmin(numpy.maximum(a, b), axis=1)
    near = numpy.where((far >= near) & (far > 0), numpy.maximum(near, 0), numpy.inf)
    best = int(numpy.argmin(near))
    return (best, float(near[best])) if math.isfinite(near[best]) else (-1, math.inf)


# ---------------------------------------------------------------------------
# Covers (PIL, in threads)
# ---------------------------------------------------------------------------

def _font(size: int, text=""):
    from PIL import ImageFont
    folder = globals.self_path / "resources" / "fonts"
    name = "NotoSans-Regular*.ttf" if any(ord(c) > 0x24f for c in text) else "Karla-Bold*.ttf"
    return ImageFont.truetype(str(next(folder.glob(name))), size)


def _fit_text(draw, text: str, width: int, height: int, biggest: int, smallest: int, lines: int):
    """(font, lines of text): as big as it can be in this place."""
    for size in range(biggest, smallest - 1, -2):
        font = _font(size, text)
        for count in range(1, lines + 1):
            wrapped = textwrap.wrap(text, max(4, math.ceil(len(text) / count) + 3), break_long_words=False) or [text]
            if len(wrapped) <= count and len(wrapped) * size * 1.08 <= height and max(draw.textlength(l, font=font) for l in wrapped) <= width:
                return font, wrapped
    font = _font(smallest, text)
    wrapped = textwrap.wrap(text, max(6, int(width / (smallest * 0.56))))[:lines] or [text]
    return font, wrapped


_finder = None
_finder_lock = threading.Lock()


def face_centre(picture) -> float | None:
    """Where to cut the banner: middle of the faces (0..1 of its width), found by the detector of modules/headtrack.py."""
    global _finder
    with contextlib.suppress(Exception), _finder_lock:
        from modules import headtrack
        if _finder is None:
            _finder = headtrack.Finder()
        w = min(960, max(320, round(picture.width * 320 / max(1, picture.height))))
        w, h = -(-w // 32) * 32, 320
        pixels = numpy.asarray(picture.resize((w, h)), dtype=numpy.float32)[:, :, ::-1]
        outputs = dict(zip(_finder.names, _finder.session.run(None, {"input": pixels.transpose(2, 0, 1)[None].copy()})))
        faces = headtrack.decode_faces(outputs, h, w, 0.55)
        if faces:
            biggest = max(f[4] for f in faces)
            kept = [f for f in faces if f[4] > biggest * 0.6]
            main = max(kept, key=lambda f: f[0] * f[4])
            return main[5] / w
    return None


def busy_centre(picture) -> float:
    """No face: where there is the most to see, rather near the middle."""
    small = numpy.asarray(picture.convert("L").resize((96, 32)), dtype=float)
    detail = numpy.abs(numpy.diff(small, axis=1)).sum(axis=0)
    window = numpy.convolve(detail, numpy.ones(25), mode="same") * (1 - 0.5 * numpy.abs(numpy.linspace(-1, 1, 95)))
    return float(numpy.argmax(window)) / 94


def make_cover(size: tuple, title: str, developer: str, version: str, banner, colour: tuple, stickers=(), centre=None):
    """Front of a box. banner: PIL RGB or None."""
    from PIL import Image, ImageDraw, ImageEnhance, ImageFilter
    W, H = COVER_BIG
    k = tuple(colour)
    im = Image.new("RGB", (W, H), tuple(int(c * 0.35) for c in k))
    d = ImageDraw.Draw(im)
    rng = random.Random(title)
    title = re.sub(r"\s+", " ", title).strip() or "?"
    band = 236                                                                      # title, at the bottom
    if banner is not None and banner.height > 8:
        ratio = banner.width / banner.height
        strip = max(150, min(330, round(W / ratio))) if ratio > 1.35 else 0         # the whole banner: it has the game's logo
        art_h = H - band - strip
        cut_w = min(banner.width, banner.height * W / art_h)
        cut_h = min(banner.height, cut_w * art_h / W)
        cx = (centre if centre is not None else 0.5) * banner.width
        x0 = max(0, min(banner.width - cut_w, cx - cut_w / 2))
        y0 = (banner.height - cut_h) * 0.3
        art = banner.crop((int(x0), int(y0), int(x0 + cut_w), int(y0 + cut_h))).resize((W, art_h), Image.LANCZOS)
        im.paste(ImageEnhance.Color(art).enhance(1.12), (0, 0))
        if strip:
            im.paste(banner.resize((W, max(strip, round(W / ratio))), Image.LANCZOS).crop((0, 0, W, strip)), (0, art_h))
            d.rectangle((0, art_h - 7, W, art_h), fill=(245, 240, 226))
            d.rectangle((0, art_h + strip, W, art_h + strip + 7), fill=(245, 240, 226))
    else:
        for y in range(H - band):
            t = y / (H - band)
            d.line((0, y, W, y), fill=tuple(int(c * (1.15 - 0.8 * t)) for c in k))
        for _ in range(26):
            x, y, r = rng.randrange(W), rng.randrange(H - band), rng.randrange(10, 120)
            d.ellipse((x - r, y - r, x + r, y + r), outline=tuple(min(255, c + 60) for c in k), width=5)
    # title band: colour of the genre, two stripes of the time
    top = H - band + 7
    d.rectangle((0, top, W, H), fill=tuple(int(c * 0.62) for c in k))
    for i, c in enumerate(((255, 206, 40), (232, 58, 120), (40, 190, 200))):
        d.polygon([(W - 150 + i * 46, H), (W - 50 + i * 46, top), (W - 18 + i * 46, top), (W - 118 + i * 46, H)], fill=c)
    font, lines = _fit_text(d, title.upper(), W - 200, band - 78, 104, 40, 3)
    y = top + 14 + max(0, (band - 78 - len(lines) * font.size * 1.08) / 2)
    for line in lines:
        d.text((30, y + 4), line, font=font, fill=(0, 0, 0))
        d.text((26, y), line, font=font, fill=(255, 255, 255))
        y += font.size * 1.08
    small = _font(32, developer + version)
    foot = "  ".join(x for x in (developer[:26], version[:14]) if x)
    d.text((28, H - 48), foot, font=small, fill=(255, 224, 140))
    for i, (text, back, ink) in enumerate(stickers):
        font = _font(46, text)
        w = int(d.textlength(text, font=font)) + 44
        tag = Image.new("RGBA", (w, 74), (0, 0, 0, 0))
        t = ImageDraw.Draw(tag)
        t.rounded_rectangle((0, 0, w - 1, 73), 14, fill=(*back, 255), outline=(255, 255, 255, 255), width=5)
        t.text((22, 7), text, font=font, fill=(*ink, 255))
        tag = tag.rotate(7, expand=True, resample=Image.BICUBIC)
        im.paste(tag, (W - tag.width - 12, 14 + i * 96), tag)
    # worn edges
    edge = Image.new("L", (W, H), 0)
    ImageDraw.Draw(edge).rectangle((9, 9, W - 10, H - 10), fill=255)
    im = Image.composite(im, ImageEnhance.Brightness(im).enhance(0.72), edge.filter(ImageFilter.GaussianBlur(7)))
    return im if size == COVER_BIG else im.resize(size, Image.LANCZOS)


def make_back(title: str, lines: list[tuple], text: str, colour: tuple, pictures=()):
    """Back of the box in the hand: pictures, story, and the small print."""
    from PIL import Image, ImageDraw
    W, H = COVER_BIG
    im = Image.new("RGB", (W, H), tuple(int(c * 0.30) for c in colour))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, W, 92), fill=tuple(int(c * 0.75) for c in colour))
    font, wrapped = _fit_text(d, title.upper(), W - 60, 76, 58, 30, 2)
    y = 46 - len(wrapped) * font.size * 0.54
    for line in wrapped:
        d.text((30, y), line, font=font, fill=(255, 255, 255))
        y += font.size * 1.06
    y = 112
    if pictures:
        w = (W - 60 - 16 * (len(pictures[:2]) - 1)) // len(pictures[:2])
        for i, p in enumerate(pictures[:2]):
            h = min(260, round(w * p.height / max(1, p.width)))
            d.rectangle((30 + i * (w + 16) - 4, y - 4, 30 + i * (w + 16) + w + 3, y + h + 3), fill=(245, 240, 226))
            im.paste(p.resize((w, h), Image.LANCZOS), (30 + i * (w + 16), y))
        y += max(min(260, round(w * p.height / max(1, p.width))) for p in pictures[:2]) + 24
    bottom = H - 40 - 38 * len(lines)
    text = re.sub(r"\s+", " ", text or "").strip() or "No story on the back of this one. You will have to play it."
    for size in (32, 29, 26, 24):
        font = _font(size, text)
        wrapped = textwrap.wrap(text, int((W - 60) / (size * 0.495)))
        room = int((bottom - 20 - y) // (size * 1.28))
        if len(wrapped) <= room:
            break
    if len(wrapped) > room:
        wrapped = wrapped[:max(1, room)]
        wrapped[-1] = wrapped[-1][:-3].rstrip(" ,.;") + "..."
    for line in wrapped:
        d.text((30, y), line, font=font, fill=(236, 236, 240))
        y += size * 1.28
    d.rectangle((0, bottom - 8, W, H), fill=(18, 18, 24))
    for i, (name, value) in enumerate(lines):
        d.text((30, bottom + 4 + i * 38), name, font=_font(27), fill=(255, 206, 40))
        value = str(value)
        font = _font(27, value)
        while value and d.textlength(value, font=font) > W - 250:
            value = value[:-4].rstrip(" ,") + "..."
            if len(value) < 8:
                break
        d.text((200, bottom + 4 + i * 38), value, font=font, fill=(236, 236, 240))
    return im


def make_spine(title: str, version: str, colour: tuple):
    """Side of the box in the hand, the title along it (stretched on the side: drawn narrow here)."""
    from PIL import Image, ImageDraw
    length, thick = COVER_BIG[1], 138
    im = Image.new("RGB", (length, thick), tuple(int(c * 0.62) for c in colour))
    d = ImageDraw.Draw(im)
    for i, c in enumerate(((255, 206, 40), (232, 58, 120), (40, 190, 200))):
        d.rectangle((i * 26, 0, i * 26 + 25, thick), fill=c)
    font, lines = _fit_text(d, title.upper(), length - 290, thick - 20, 76, 30, 1)
    d.text((104, thick / 2 - font.size * 0.60), lines[0], font=font, fill=(255, 255, 255))
    small = _font(34, version)
    d.text((length - 24 - d.textlength(version[:9], font=small), thick / 2 - 22), version[:9], font=small, fill=(255, 224, 140))
    return im.rotate(-90, expand=True).resize(COVER_BIG, Image.LANCZOS)


def make_blank(kind: int):
    """Boxes that fill the empty places: tapes without a film."""
    from PIL import Image, ImageDraw
    W, H = COVER_BIG
    colours = ((28, 30, 38), (52, 30, 74), (20, 62, 84), (84, 34, 30))[kind % 4]
    im = Image.new("RGB", (W, H), colours)
    d = ImageDraw.Draw(im)
    for i, c in enumerate(((255, 206, 40), (232, 58, 120), (40, 190, 200))):
        d.rectangle((0, 560 + i * 44, W, 590 + i * 44), fill=tuple(int(x * 0.55) for x in c))
    words = (("E-180", "BLANK TAPE"), ("E-240", "HI-FI STEREO"), ("RESERVED", "FOR A MEMBER"), ("SOON", "ON THIS SHELF"))[kind % 4]
    font, _ = _fit_text(d, words[0], W - 120, 220, 210, 80, 1)
    d.text((60, 250), words[0], font=font, fill=(150, 150, 158))
    d.text((64, 250 + font.size * 1.15), words[1], font=_font(54), fill=(120, 120, 130))
    return im


def make_sign(text: str, colour: tuple | None, size=(1024, 128)):
    from PIL import Image, ImageChops, ImageDraw, ImageFilter
    W, H = size
    if colour is None:                                                              # neon
        im = Image.new("RGB", size, (10, 9, 20))
        letters = Image.new("L", size, 0)
        d = ImageDraw.Draw(letters)
        font, _ = _fit_text(d, text, W - 160, H, 104, 40, 1)
        x = (W - d.textlength(text, font=font)) / 2
        d.text((x, H / 2 - font.size * 0.62), text, font=font, fill=0, stroke_width=4, stroke_fill=255)
        for blur, tint, gain in ((16, (255, 30, 150), 1.6), (6, (255, 60, 170), 1.0), (0, (255, 214, 240), 1.0)):
            glow = letters.filter(ImageFilter.GaussianBlur(blur)) if blur else letters
            im = ImageChops.add(im, Image.merge("RGB", [glow.point(lambda v, c=c: min(255, int(v * gain * c / 255))) for c in tint]))
        d = ImageDraw.Draw(im)
        for x0 in (22, W - 92):
            d.rounded_rectangle((x0, 30, x0 + 70, H - 30), 8, outline=(60, 220, 235), width=5)
        return im
    im = Image.new("RGB", size, colour)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, W, 9), fill=(255, 206, 40))
    d.rectangle((0, H - 10, W, H), fill=(255, 206, 40))
    font, _ = _fit_text(d, text, W - 80, H - 20, 92, 40, 1)
    x = (W - d.textlength(text, font=font)) / 2
    y = H / 2 - font.size * 0.62
    d.text((x + 4, y + 4), text, font=font, fill=tuple(int(c * 0.4) for c in colour))
    d.text((x, y), text, font=font, fill=(255, 255, 255))
    return im


def mip_bytes(im) -> list[bytes]:
    """The picture and its smaller copies, for the boxes seen from far."""
    out, w, h = [], *im.size
    for _ in range(MIPS):
        out.append(im.tobytes())
        w, h = max(1, w // 2), max(1, h // 2)
        im = im.resize((w, h), resample=4)                                          # BOX
    return out


def covers_dir():
    return globals.data_path / "shop_covers"


def stickers_of(game) -> tuple:
    out = []
    if game.updated:
        out.append(("NEW VERSION", (255, 206, 40), (20, 20, 20)))
    if not game.installed:
        out.append(("TO DOWNLOAD", (70, 76, 92), (255, 255, 255)))
    elif game.finished and game.finished == (game.installed or game.version):
        out.append(("FINISHED", (34, 130, 70), (255, 255, 255)))
    return tuple(out)


def open_banner(game_id: int, big=False):
    """PIL RGB picture of the banner (first image of an animated one), None if there is none."""
    from PIL import Image
    path = None
    if big:
        path = next(iter(visuals.upscaled_dir().glob(f"{game_id}.*")), None)
    path = path or visuals.source_image(game_id)
    if path is None:
        return None
    with contextlib.suppress(Exception), Image.open(path) as im:
        im.seek(0)
        im = im.convert("RGBA")
        back = Image.new("RGB", im.size, (20, 20, 28))
        back.paste(im, mask=im.getchannel("A"))
        return back
    return None


def cover_key(game) -> str:
    path = visuals.source_image(game.id)
    told = [COVER_VERSION, game.name, game.developer, game.version, genre_of(game.tags), [s[0] for s in stickers_of(game)], visuals.signature(path) if path else ""]
    return hashlib.sha1(repr(told).encode("utf-8", "replace")).hexdigest()[:16]


COVER_VERSION = 1


def cover_of(game, size=COVER):
    """Blocking, in a thread. The small ones are kept on disk."""
    from PIL import Image
    small, folder = size == COVER, covers_dir()
    if small:
        path = folder / f"{game.id}_{cover_key(game)}.webp"
        with contextlib.suppress(Exception), Image.open(path) as im:
            if im.size == size:
                return im.convert("RGB")
    banner = open_banner(game.id, big=not small)
    centre = None
    if banner is not None:
        centre = face_centre(banner)
        if centre is None:
            centre = busy_centre(banner)
    im = make_cover(size, game.name, game.developer, game.version, banner, GENRES[genre_of(game.tags)][2], stickers_of(game), centre)
    if small:
        with contextlib.suppress(OSError):
            folder.mkdir(parents=True, exist_ok=True)
            for old in folder.glob(f"{game.id}_*.webp"):
                old.unlink(missing_ok=True)
            tmp = folder / f"{game.id}_{os.getpid()}.tmp"
            im.save(tmp, "WEBP", quality=88, method=4)
            os.replace(tmp, path)
    return im


def spine_colour(im) -> tuple:
    r, g, b = im.resize((1, 1), resample=4).getpixel((0, 0))
    return r / 255 * 0.8, g / 255 * 0.8, b / 255 * 0.8


# ---------------------------------------------------------------------------
# Drawing (OpenGL 3.3, in the thread of the window)
# ---------------------------------------------------------------------------

LIGHT = """
uniform vec3 eye;
uniform vec4 room;                      // width, length, ceiling, lobby
uniform float rows[16];                 // lines of lamps, one above each aisle
uniform int row_count;
float lamp(vec2 p, float soft) {
    float best = 0.0;
    for (int i = 0; i < row_count; i++) {
        float dx = abs(p.x - rows[i]);
        float dz = abs(mod(p.y + 0.7, 2.4) - 1.2);
        best = max(best, (1.0 - smoothstep(0.26 - soft, 0.28 + soft, dx)) * (1.0 - smoothstep(0.58 - soft, 0.60 + soft, dz)));
    }
    return best;
}
vec3 light(vec3 p, vec3 n) {
    float sum = 0.0;
    for (int i = 0; i < row_count; i++) {
        vec3 to = vec3(rows[i] - p.x, room.z - 0.05 - p.y, 0.0);
        float d2 = dot(to, to);
        sum += (0.30 + 0.70 * max(dot(n, to / sqrt(d2)), 0.0)) / (0.75 + d2);
    }
    float down = mix(0.80, 1.0, smoothstep(0.0, 1.5, p.y));
    return vec3(1.0, 0.975, 0.93) * (0.40 + 2.05 * sum) * down;
}
float shine(vec3 p, vec3 n, float soft) {
    vec3 r = reflect(normalize(p - eye), n);
    if (r.y < 0.03) return 0.0;
    float t = (room.z - p.y) / r.y;
    return lamp(p.xz + r.xz * t, soft * (0.4 + t)) * (0.35 + 0.65 * pow(1.0 - max(dot(-normalize(p - eye), n), 0.0), 2.0));
}
vec3 finish(vec3 c, vec3 p) {
    float far = length(p - eye);
    c = mix(c, vec3(0.075, 0.065, 0.115), 1.0 - exp(-far * 0.012));
    return pow(clamp(c, 0.0, 1.0), vec3(0.94));
}
"""

ROOM_VERTEX = """#version 330 core
layout(location = 0) in vec3 a_pos; layout(location = 1) in vec3 a_normal; layout(location = 2) in vec3 a_uv; layout(location = 3) in vec4 a_colour;
uniform mat4 camera; out vec3 P; out vec3 N; out vec3 T; out vec4 C;
void main() { P = a_pos; N = a_normal; T = a_uv; C = a_colour; gl_Position = camera * vec4(a_pos, 1.0); }
"""
# C.a: what it is made of. 0 carpet, 1 wall, 2 ceiling, 3 panel of a shelf, 4 board, 5 plain, 6 sign, 7 window on the street, 8 glowing sign
ROOM_FRAGMENT = """#version 330 core
in vec3 P; in vec3 N; in vec3 T; in vec4 C; out vec4 O;
uniform sampler2DArray signs;
""" + LIGHT + """
float hash(vec2 p) { return fract(sin(dot(p, vec2(41.3, 289.1))) * 43758.5453); }
vec3 carpet(vec2 p) {
    vec3 base = vec3(0.085, 0.080, 0.215);
    vec2 g = p * 2.3; vec2 cell = floor(g); vec2 f = fract(g) - 0.5;
    float h = hash(cell), k = hash(cell + 7.7), a = h * 6.283;
    vec2 q = mat2(cos(a), -sin(a), sin(a), cos(a)) * (f - 0.22 * (vec2(k, hash(cell + 3.1)) - 0.5));
    float w = max(fwidth(g.x), fwidth(g.y)) + 0.002, d;
    if (h < 0.28) d = abs(length(q) - 0.17) - 0.035;
    else if (h < 0.52) d = max(abs(q.x) - 0.24, abs(q.y - 0.07 * sin(q.x * 26.0)) - 0.035);
    else if (h < 0.76) d = max(dot(abs(q), vec2(0.866, 0.5)) - 0.15, -q.y - 0.11);
    else d = max(abs(q.x) - 0.15, abs(q.y) - 0.045);
    vec3 ink = k < 0.25 ? vec3(0.95, 0.22, 0.52) : k < 0.5 ? vec3(0.10, 0.70, 0.76) : k < 0.75 ? vec3(0.98, 0.76, 0.16) : vec3(0.48, 0.30, 0.86);
    vec3 c = mix(base, ink * 0.72, 1.0 - smoothstep(-w, w, d));
    c = mix(c, base + vec3(0.055, 0.045, 0.06), smoothstep(0.35, 1.1, w));
    return c * (0.90 + 0.10 * hash(floor(p * 190.0)) * (1.0 - smoothstep(0.1, 0.5, w)));
}
void main() {
    vec3 n = normalize(N); int kind = int(C.a + 0.5); vec3 c = C.rgb; vec3 lit = light(P, n);
    if (kind == 0) {
        c = carpet(P.xz) * lit * 1.30;
        float edge = min(min(P.x, room.x - P.x), min(P.z, room.y - P.z));
        c *= 0.45 + 0.55 * smoothstep(0.0, 0.5, edge);
    } else if (kind == 1) {
        float y = P.y;
        c = y < 0.95 ? vec3(0.13, 0.14, 0.30) : vec3(0.80, 0.76, 0.66);
        if (y > 2.02 && y < 2.10) c = vec3(0.98, 0.76, 0.16);
        if (y > 2.12 && y < 2.20) c = vec3(0.90, 0.20, 0.46);
        if (y > 2.22 && y < 2.30) c = vec3(0.12, 0.66, 0.72);
        c *= lit * (0.55 + 0.45 * smoothstep(0.0, 0.25, y)) * (0.70 + 0.30 * smoothstep(0.0, 0.5, room.z - y));
    } else if (kind == 2) {
        vec2 g = abs(fract(P.xz / 0.6) - 0.5);
        float w = fwidth(P.x / 0.6) + fwidth(P.z / 0.6);
        float line = smoothstep(0.485 - w, 0.49, max(g.x, g.y)) * (1.0 - smoothstep(0.1, 0.5, w));
        float l = lamp(P.xz, 0.01), near = lamp(P.xz, 0.9);
        c = vec3(0.66, 0.65, 0.61) * (0.50 + 0.45 * near) * (1.0 - 0.35 * line);
        c = mix(c, vec3(1.0, 0.985, 0.94) * 1.1, l);
    } else if (kind == 3) {
        vec2 g = fract(T.xy * 20.0) - 0.5; float w = fwidth(T.x * 20.0) + fwidth(T.y * 20.0);
        float hole = (1.0 - smoothstep(0.16 - w, 0.16 + w, length(g))) * (1.0 - smoothstep(0.3, 1.0, w));
        c *= lit * (1.0 - 0.45 * hole);
        float under = 1.0;
        for (int i = 1; i < 5; i++) { float top = 0.24 + 0.40 * float(i); under = min(under, 1.0 - 0.42 * (1.0 - smoothstep(0.0, 0.20, top - P.y)) * step(P.y, top)); }
        c *= under * 0.78;
    } else if (kind == 4) {
        c *= lit; c += shine(P, n, 0.10) * 0.10;
    } else if (kind == 5) {
        c *= lit; c += shine(P, n, 0.05) * 0.16;
    } else if (kind == 6) {
        c = texture(signs, T).rgb * (0.52 + 0.62 * lit);
    } else if (kind == 8) {
        c = texture(signs, T).rgb * 1.15;
    } else {
        vec2 q = T.xy; c = mix(vec3(0.015, 0.018, 0.050), vec3(0.085, 0.045, 0.110), q.y * 0.6);
        for (int i = 0; i < 14; i++) {
            float fi = float(i); vec2 at = vec2(hash(vec2(fi, 1.0)), 0.15 + 0.55 * hash(vec2(fi, 2.0))); float r = 0.020 + 0.035 * hash(vec2(fi, 3.0));
            float d = length((q - at) * vec2(T.z, 1.0));
            vec3 tint = hash(vec2(fi, 4.0)) < 0.5 ? vec3(1.0, 0.62, 0.25) : (hash(vec2(fi, 5.0)) < 0.5 ? vec3(0.95, 0.18, 0.40) : vec3(0.30, 0.65, 1.0));
            c += tint * 0.30 * (1.0 - smoothstep(r - 0.010, r, d)) + tint * 0.05 * exp(-d * 9.0);
        }
        c += shine(P, n, 0.02) * 0.35;
    }
    O = vec4(finish(c, P), 1.0);
}
"""

BOX_VERTEX = """#version 330 core
layout(location = 0) in vec3 a_pos; layout(location = 1) in vec3 a_normal; layout(location = 2) in vec2 a_uv;
layout(location = 3) in vec4 i_place; layout(location = 4) in vec4 i_look; layout(location = 5) in vec4 i_colour;
uniform mat4 camera; out vec3 P; out vec3 N; out vec3 T; flat out vec4 K; flat out vec2 S; out vec3 L;
void main() {
    float s = i_look.x, out_ = i_look.y, c = cos(i_place.w), n = sin(i_place.w);
    vec3 p = a_pos * s * (1.0 + 0.07 * out_) + vec3(0.0, 0.0, out_ * 0.075);
    P = vec3(p.x * c + p.z * n, p.y, -p.x * n + p.z * c) + i_place.xyz;
    N = vec3(a_normal.x * c + a_normal.z * n, a_normal.y, -a_normal.x * n + a_normal.z * c);
    T = vec3(a_uv, i_look.z); K = i_colour; S = vec2(out_, i_look.w); L = a_normal; gl_Position = camera * vec4(P, 1.0);
}
"""
BOX_FRAGMENT = """#version 330 core
in vec3 P; in vec3 N; in vec3 T; flat in vec4 K; flat in vec2 S; in vec3 L; out vec4 O;
uniform sampler2DArray covers; uniform float hand;
""" + LIGHT + """
void main() {
    vec3 n = normalize(N), c; float gloss = 0.0;
    vec3 lit = hand > 0.5 ? vec3(0.98) : light(P, n) * 1.06;
    bool front = L.z > 0.5, back = L.z < -0.5;
    if (front || (back && hand > 1.5)) {                        // hand: 1 taken, not printed in big yet; 2: printed
        float layer = hand > 1.5 ? (front ? 0.0 : 1.0) : T.z;
        c = layer < 0.0 ? K.rgb * 0.7 : texture(covers, vec3(T.xy, layer)).rgb;
        gloss = 1.0;
    } else if (hand > 1.5 && abs(L.x) > 0.5) {
        c = texture(covers, vec3(T.xy, 2.0)).rgb; gloss = 0.6;
    } else {
        c = K.rgb;
        if (abs(L.x) > 0.5) { float v = T.y; c = v < 0.16 ? vec3(0.95, 0.80, 0.18) : (v > 0.86 ? vec3(0.08) : c); }
        else c *= 0.6;
        gloss = 0.5;
    }
    c *= K.a;                                                   // tapes without a film stay in the dark
    c *= lit;
    if (hand > 0.5) {
        vec3 r = reflect(normalize(P - eye), n);
        float a = abs(r.x + r.y * 0.55 - 0.30), b = abs(r.x + r.y * 0.55 - 0.08);
        c += vec3(1.0) * gloss * (0.26 * (1.0 - smoothstep(0.0, 0.045, a)) + 0.10 * (1.0 - smoothstep(0.0, 0.10, b)));
    } else {
        c += shine(P, n, 0.06) * 0.30 * gloss * K.a;
        c *= front ? 1.0 - 0.34 * smoothstep(0.55, 1.0, 1.0 - T.y) * (1.0 - S.x) * S.y : 1.0;
        c += S.x * 0.10;
    }
    O = vec4(hand > 0.5 ? clamp(c, 0.0, 1.0) : finish(c, P), 1.0);
}
"""
DARK_VERTEX = """#version 330 core
void main() { gl_Position = vec4(gl_VertexID == 1 ? 3.0 : -1.0, gl_VertexID == 2 ? 3.0 : -1.0, 0.0, 1.0); }
"""
DARK_FRAGMENT = """#version 330 core
uniform float dark; out vec4 O; void main() { O = vec4(0.015, 0.012, 0.035, dark); }
"""


def room_mesh(plan: Plan, sign_layers: dict) -> numpy.ndarray:
    """Triangles of everything that does not move: position, normal, uv + layer, colour + material (13 numbers a corner)."""
    out = []

    def quad(a, b, c, d, normal, colour, kind, uv=((0, 1), (1, 1), (1, 0), (0, 0)), layer=0.0):
        """a b c d: bottom left, bottom right, top right, top left, for who looks at it."""
        corners = [(*p, *normal, *t, layer, *colour, kind) for p, t in zip((a, b, c, d), uv)]
        out.extend((corners[0], corners[1], corners[2], corners[0], corners[2], corners[3]))

    def block(x0, y0, z0, x1, y1, z1, colour, kind=5, faces="+x-x+y+z-z"):
        if "+x" in faces:
            quad((x1, y0, z0), (x1, y0, z1), (x1, y1, z1), (x1, y1, z0), (1, 0, 0), colour, kind)
        if "-x" in faces:
            quad((x0, y0, z1), (x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (-1, 0, 0), colour, kind)
        if "+z" in faces:
            quad((x1, y0, z1), (x0, y0, z1), (x0, y1, z1), (x1, y1, z1), (0, 0, 1), colour, kind)
        if "-z" in faces:
            quad((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (0, 0, -1), colour, kind)
        if "+y" in faces:
            quad((x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1), (0, 1, 0), colour, kind)

    w, l, h = plan.width, plan.length, CEILING
    grey, panel = (1, 1, 1), (0.235, 0.245, 0.345)
    quad((0, 0, 0), (w, 0, 0), (w, 0, l), (0, 0, l), (0, 1, 0), grey, 0)
    quad((0, h, l), (w, h, l), (w, h, 0), (0, h, 0), (0, -1, 0), grey, 2)
    quad((0, 0, 0), (0, 0, l), (0, h, l), (0, h, 0), (1, 0, 0), grey, 1)
    quad((w, 0, l), (w, 0, 0), (w, h, 0), (w, h, l), (-1, 0, 0), grey, 1)
    quad((0, 0, l), (w, 0, l), (w, h, l), (0, h, l), (0, 0, -1), grey, 1)
    quad((w, 0, 0), (0, 0, 0), (0, h, 0), (w, h, 0), (0, 0, 1), grey, 1)
    # front: windows on the street, door in the middle
    door = w / 2
    for x0, x1, y0, y1 in ((0.5, door - 0.75, 0.75, 2.5), (door + 0.75, w - 0.5, 0.75, 2.5), (door - 0.5, door + 0.5, 0.06, 2.3)):
        if x1 - x0 < 0.3:
            continue
        block(x0 - 0.06, y0 - 0.06, 0, x1 + 0.06, y1 + 0.06, 0.04, (0.72, 0.70, 0.66), faces="+x-x+y+z")
        ratio = (x1 - x0) / (y1 - y0)
        quad((x1, y0, 0.045), (x0, y0, 0.045), (x0, y1, 0.045), (x1, y1, 0.045), (0, 0, 1), grey, 7, layer=ratio, uv=((0, 1), (1, 1), (1, 0), (0, 0)))
    board, rail, foot = (0.66, 0.67, 0.72), (0.96, 0.75, 0.16), (0.10, 0.10, 0.16)

    def shelf(side: Side):
        nx, nz = side.normal
        rx, rz = side.right
        length = side.bays * BAY
        back = SIDE - 0.02

        def at(along, y, depth):                # depth: 0 at the front, towards the back
            return side.x + rx * along - nx * depth, y, side.z + rz * along - nz * depth
        quad(at(0, 0, back), at(length, 0, back), at(length, SHELF_H, back), at(0, SHELF_H, back), (nx, 0, nz), panel, 3,
             uv=((0, 0), (length, 0), (length, SHELF_H), (0, SHELF_H)))
        quad(at(0, 0, 0.02), at(length, 0, 0.02), at(length, 0.20, 0.02), at(0, 0.20, 0.02), (nx, 0, nz), foot, 5)
        for y in (*BOARDS, SHELF_H):
            quad(at(0, y, 0), at(length, y, 0), at(length, y, back), at(0, y, back), (0, 1, 0), board, 4)
            quad(at(0, y - 0.045, 0), at(length, y - 0.045, 0), at(length, y, 0), at(0, y, 0), (nx, 0, nz), rail if y != SHELF_H else board, 4)
            quad(at(0, y - 0.045, back), at(length, y - 0.045, back), at(length, y - 0.045, 0), at(0, y - 0.045, 0), (0, -1, 0), (0.30, 0.30, 0.36), 4)
        for b in range(side.bays + 1):          # uprights
            a = min(length - 0.0175, max(0.0175, b * BAY))
            for s, normal in ((-1, (-rx, 0, -rz)), (1, (rx, 0, rz))):
                corners = (at(a + s * 0.009, 0, back), at(a + s * 0.009, 0, 0), at(a + s * 0.009, SHELF_H, 0), at(a + s * 0.009, SHELF_H, back))
                quad(*(corners if s > 0 else corners[::-1]), normal, board, 4)
            quad(at(a - 0.009, 0, 0), at(a + 0.009, 0, 0), at(a + 0.009, SHELF_H, 0), at(a - 0.009, SHELF_H, 0), (nx, 0, nz), board, 4)
    for side in plan.sides:
        shelf(side)
    # ends of the gondolas
    for i in range(plan.gondolas):
        x0 = SIDE + AISLE + i * (AISLE + 2 * SIDE)
        for z, normal in ((LOBBY - 0.02, (0, 0, -1)), (LOBBY + plan.stock + 0.02, (0, 0, 1))):
            a, b = ((x0 - 0.02, x0 + 2 * SIDE + 0.02), (x0 + 2 * SIDE + 0.02, x0 - 0.02))[normal[2] > 0]
            quad((a, 0, z), (b, 0, z), (b, SHELF_H + 0.02, z), (a, SHELF_H + 0.02, z), normal, (0.16, 0.17, 0.36), 5)
        block(x0 - 0.02, SHELF_H, LOBBY - 0.02, x0 + 2 * SIDE + 0.02, SHELF_H + 0.02, LOBBY + plan.stock + 0.02, board, 4, "+y")
    # counter, with its till and its television
    x0, z0, x1, z1 = plan.counter
    block(x0, 0, z0, x1, 0.96, z1, (0.16, 0.17, 0.38))
    for y, colour in ((0.28, (0.12, 0.66, 0.72)), (0.38, (0.90, 0.20, 0.46)), (0.48, (0.98, 0.76, 0.16))):
        block(x0 - 0.006, y, z0 - 0.006, x1, y + 0.06, z1 + 0.006, colour, faces="-x+z-z")
    block(x0 - 0.05, 0.96, z0 - 0.05, x1 + 0.05, 1.0, z1 + 0.05, (0.70, 0.66, 0.58))
    if plan.updates[0] > 8:
        block(x0 + 0.26, 1.0, z0 + 0.35, x0 + 0.42, 1.27, z1 - 0.1, (0.26, 0.27, 0.40))
    block(x1 - 0.10, 1.0, (z0 + z1) / 2 - 0.03, x1 - 0.06, 1.62 + 0.27 * (plan.updates[0] > 8), (z0 + z1) / 2 + 0.03, (0.5, 0.5, 0.55))
    # rack of the last ones played
    x0, z0, x1, z1 = plan.rack
    for depth, top in ((x1, 0.60), (x1 - 0.17, 0.98), (x1 - 0.34, 1.35)):
        block(0, 0, z0, depth, top, z1, (0.20, 0.22, 0.42))
        block(depth - 0.012, top - 0.05, z0 - 0.004, depth + 0.006, top + 0.004, z1 + 0.004, rail, 4)
    block(0, 1.35, 2.18, 0.05, 1.50, 2.32, (0.5, 0.5, 0.55))
    # signs, with their thickness
    for i, (text, colour, x, y, z, yaw, width, height) in enumerate(plan.signs):
        nx, nz = math.sin(yaw), math.cos(yaw)
        rx, rz = -nz, nx                        # to the right of who looks at it
        layer = sign_layers[(text, colour)]
        a, b = (x - rx * width / 2, z - rz * width / 2), (x + rx * width / 2, z + rz * width / 2)
        quad((a[0], y, a[1]), (b[0], y, b[1]), (b[0], y + height, b[1]), (a[0], y + height, a[1]), (nx, 0, nz), grey, 6 if colour else 8, layer=layer)
        t = 0.03
        back_a, back_b = (a[0] - nx * t, a[1] - nz * t), (b[0] - nx * t, b[1] - nz * t)
        dark = tuple(c / 255 * 0.45 for c in colour) if colour else (0.05, 0.05, 0.09)
        quad((back_b[0], y, back_b[1]), (back_a[0], y, back_a[1]), (back_a[0], y + height, back_a[1]), (back_b[0], y + height, back_b[1]), (-nx, 0, -nz), dark, 5)
        quad((back_a[0], y, back_a[1]), (a[0], y, a[1]), (a[0], y + height, a[1]), (back_a[0], y + height, back_a[1]), (-rx, 0, -rz), dark, 5)
        quad((b[0], y, b[1]), (back_b[0], y, back_b[1]), (back_b[0], y + height, back_b[1]), (b[0], y + height, b[1]), (rx, 0, rz), dark, 5)
        quad((back_a[0], y, back_a[1]), (back_b[0], y, back_b[1]), (b[0], y, b[1]), (a[0], y, a[1]), (0, -1, 0), dark, 5)
    return numpy.array(out, dtype=numpy.float32)


def box_mesh(width=BOX_W, height=BOX_H, depth=BOX_D) -> numpy.ndarray:
    """One box, standing, its back at z = -depth / 2: position, normal, uv (top of the picture at the top)."""
    x, d, out = width / 2, depth / 2, []
    for corners, normal in (
        (((x, 0, d), (-x, 0, d), (-x, height, d), (x, height, d)), (0, 0, 1)),          # someone who looks at it has +x on the left
        (((-x, 0, -d), (x, 0, -d), (x, height, -d), (-x, height, -d)), (0, 0, -1)),
        (((x, 0, -d), (x, 0, d), (x, height, d), (x, height, -d)), (1, 0, 0)),
        (((-x, 0, d), (-x, 0, -d), (-x, height, -d), (-x, height, d)), (-1, 0, 0)),
        (((-x, height, d), (x, height, d), (x, height, -d), (-x, height, -d)), (0, 1, 0)),
        (((-x, 0, -d), (x, 0, -d), (x, 0, d), (-x, 0, d)), (0, -1, 0)),
    ):
        points = [(*p, *normal, *t) for p, t in zip(corners, ((0, 1), (1, 1), (1, 0), (0, 0)))]
        out.extend(points[i] for i in (0, 1, 2, 0, 2, 3))
    return numpy.array(out, dtype=numpy.float32)


def _gl():
    import OpenGL.GL as gl
    return gl


class Painter:
    """Programs, meshes and textures. Everything here runs in the thread of the window."""
    SAMPLES = 4

    def __init__(self):
        gl = _gl()
        self.size = (0, 0)
        self.frame = self.solved = self.texture = self.colour = self.depth = None
        self.programs = {name: self._program(*sources) for name, sources in (
            ("room", (ROOM_VERTEX, ROOM_FRAGMENT)), ("box", (BOX_VERTEX, BOX_FRAGMENT)), ("dark", (DARK_VERTEX, DARK_FRAGMENT)))}
        self.room_vao, self.room_vbo, self.room_count = gl.glGenVertexArrays(1), gl.glGenBuffers(1), 0
        gl.glBindVertexArray(self.room_vao)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.room_vbo)
        self._layout(((0, 3), (1, 3), (2, 3), (3, 4)), 13)
        mesh = box_mesh()
        self.box_vao, self.box_vbo, self.box_instances, self.box_count = gl.glGenVertexArrays(1), gl.glGenBuffers(1), gl.glGenBuffers(1), len(mesh)
        gl.glBindVertexArray(self.box_vao)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.box_vbo)
        gl.glBufferData(gl.GL_ARRAY_BUFFER, mesh.nbytes, mesh, gl.GL_STATIC_DRAW)
        self._layout(((0, 3), (1, 3), (2, 2)), 8)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.box_instances)
        self._layout(((3, 4), (4, 4), (5, 4)), 12, 1)
        self.empty_vao = gl.glGenVertexArrays(1)
        gl.glBindVertexArray(0)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, 0)
        self.covers, self.capacity = None, 0
        self.signs = None
        self.hand = self._array(*COVER_BIG, 3, 4)       # front, back, side
        self.sharp = 0.0
        with contextlib.suppress(Exception):        # covers seen from the side stay readable
            extensions = {gl.glGetStringi(gl.GL_EXTENSIONS, i).decode() for i in range(gl.glGetIntegerv(gl.GL_NUM_EXTENSIONS))}
            if "GL_EXT_texture_filter_anisotropic" in extensions or "GL_ARB_texture_filter_anisotropic" in extensions:
                self.sharp = min(8.0, float(gl.glGetFloatv(0x84FF)))

    def _program(self, vertex: str, fragment: str):
        gl = _gl()
        program = gl.glCreateProgram()
        for kind, source in ((gl.GL_VERTEX_SHADER, vertex), (gl.GL_FRAGMENT_SHADER, fragment)):
            shader = gl.glCreateShader(kind)
            gl.glShaderSource(shader, source)
            gl.glCompileShader(shader)
            if not gl.glGetShaderiv(shader, gl.GL_COMPILE_STATUS):
                raise RuntimeError(gl.glGetShaderInfoLog(shader))
            gl.glAttachShader(program, shader)
            gl.glDeleteShader(shader)
        gl.glLinkProgram(program)
        if not gl.glGetProgramiv(program, gl.GL_LINK_STATUS):
            raise RuntimeError(gl.glGetProgramInfoLog(program))
        return program

    @staticmethod
    def _layout(parts, stride: int, divisor=0):
        import ctypes
        gl = _gl()
        offset = 0
        for where, count in parts:
            gl.glEnableVertexAttribArray(where)
            gl.glVertexAttribPointer(where, count, gl.GL_FLOAT, gl.GL_FALSE, stride * 4, ctypes.c_void_p(offset * 4))
            if divisor:
                gl.glVertexAttribDivisor(where, divisor)
            offset += count

    def _array(self, width: int, height: int, layers: int, mips: int):
        """Empty pile of pictures of the same size."""
        gl = _gl()
        texture = gl.glGenTextures(1)
        gl.glBindTexture(gl.GL_TEXTURE_2D_ARRAY, texture)
        for level in range(mips):
            gl.glTexImage3D(gl.GL_TEXTURE_2D_ARRAY, level, gl.GL_RGB8, max(1, width >> level), max(1, height >> level), layers, 0, gl.GL_RGB, gl.GL_UNSIGNED_BYTE, None)
        for name, value in ((gl.GL_TEXTURE_MAX_LEVEL, mips - 1), (gl.GL_TEXTURE_MIN_FILTER, gl.GL_LINEAR_MIPMAP_LINEAR), (gl.GL_TEXTURE_MAG_FILTER, gl.GL_LINEAR),
                            (gl.GL_TEXTURE_WRAP_S, gl.GL_CLAMP_TO_EDGE), (gl.GL_TEXTURE_WRAP_T, gl.GL_CLAMP_TO_EDGE)):
            gl.glTexParameteri(gl.GL_TEXTURE_2D_ARRAY, name, value)
        if getattr(self, "sharp", 0):
            gl.glTexParameterf(gl.GL_TEXTURE_2D_ARRAY, 0x84FE, self.sharp)
        gl.glBindTexture(gl.GL_TEXTURE_2D_ARRAY, 0)
        return texture

    @staticmethod
    def put(texture, layer: int, size: tuple, levels: list[bytes]):
        gl = _gl()
        gl.glPixelStorei(gl.GL_UNPACK_ALIGNMENT, 1)
        gl.glBindTexture(gl.GL_TEXTURE_2D_ARRAY, texture)
        w, h = size
        for level, data in enumerate(levels):
            gl.glTexSubImage3D(gl.GL_TEXTURE_2D_ARRAY, level, 0, 0, layer, w, h, 1, gl.GL_RGB, gl.GL_UNSIGNED_BYTE, data)
            w, h = max(1, w // 2), max(1, h // 2)
        gl.glBindTexture(gl.GL_TEXTURE_2D_ARRAY, 0)
        gl.glPixelStorei(gl.GL_UNPACK_ALIGNMENT, 4)

    def room_for(self, covers: int) -> bool:
        """The pile of covers, bigger if needed. True: it is a new one, empty."""
        gl = _gl()
        most = int(gl.glGetIntegerv(gl.GL_MAX_ARRAY_TEXTURE_LAYERS))
        if covers <= self.capacity or self.capacity >= most:
            return False
        if self.covers is not None:
            gl.glDeleteTextures([self.covers])
        self.capacity = min(most, covers + 64)
        self.covers = self._array(*COVER, self.capacity, MIPS)
        return True

    def build(self, plan: Plan):
        gl = _gl()
        wanted = list(dict.fromkeys((text, colour) for text, colour, *_ in plan.signs))
        if self.signs is not None:
            gl.glDeleteTextures([self.signs])
        self.signs = self._array(1024, 128, len(wanted), 5)
        for i, (text, colour) in enumerate(wanted):
            self.put(self.signs, i, (1024, 128), mip_bytes(make_sign(text, colour)))
        mesh = room_mesh(plan, {key: float(i) for i, key in enumerate(wanted)})
        self.room_count = len(mesh)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.room_vbo)
        gl.glBufferData(gl.GL_ARRAY_BUFFER, mesh.nbytes, mesh, gl.GL_STATIC_DRAW)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, 0)

    def resize(self, width: int, height: int):
        if self.size == (width, height):
            return
        gl = _gl()
        if self.frame is not None:
            gl.glDeleteFramebuffers(2, [self.frame, self.solved])
            gl.glDeleteRenderbuffers(2, [self.colour, self.depth])
            gl.glDeleteTextures([self.texture])
        self.size = (width, height)
        samples = min(self.SAMPLES, int(gl.glGetIntegerv(gl.GL_MAX_SAMPLES)))
        self.frame, self.solved = (int(x) for x in gl.glGenFramebuffers(2))
        self.colour, self.depth = (int(x) for x in gl.glGenRenderbuffers(2))
        gl.glBindRenderbuffer(gl.GL_RENDERBUFFER, self.colour)
        gl.glRenderbufferStorageMultisample(gl.GL_RENDERBUFFER, samples, gl.GL_RGBA8, width, height)
        gl.glBindRenderbuffer(gl.GL_RENDERBUFFER, self.depth)
        gl.glRenderbufferStorageMultisample(gl.GL_RENDERBUFFER, samples, gl.GL_DEPTH_COMPONENT24, width, height)
        gl.glBindRenderbuffer(gl.GL_RENDERBUFFER, 0)
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self.frame)
        gl.glFramebufferRenderbuffer(gl.GL_FRAMEBUFFER, gl.GL_COLOR_ATTACHMENT0, gl.GL_RENDERBUFFER, self.colour)
        gl.glFramebufferRenderbuffer(gl.GL_FRAMEBUFFER, gl.GL_DEPTH_ATTACHMENT, gl.GL_RENDERBUFFER, self.depth)
        self.texture = gl.glGenTextures(1)
        gl.glBindTexture(gl.GL_TEXTURE_2D, self.texture)
        gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_RGBA8, width, height, 0, gl.GL_RGBA, gl.GL_UNSIGNED_BYTE, None)
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MIN_FILTER, gl.GL_LINEAR)
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MAG_FILTER, gl.GL_LINEAR)
        gl.glBindTexture(gl.GL_TEXTURE_2D, 0)
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self.solved)
        gl.glFramebufferTexture2D(gl.GL_FRAMEBUFFER, gl.GL_COLOR_ATTACHMENT0, gl.GL_TEXTURE_2D, self.texture, 0)
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)

    def _use(self, name: str, camera, eye, plan: Plan, **numbers):
        gl = _gl()
        program = self.programs[name]
        gl.glUseProgram(program)

        def at(uniform):
            return gl.glGetUniformLocation(program, uniform)
        gl.glUniformMatrix4fv(at("camera"), 1, gl.GL_TRUE, numpy.asarray(camera, dtype=numpy.float32))
        gl.glUniform3f(at("eye"), *(float(x) for x in eye))
        gl.glUniform4f(at("room"), plan.width, plan.length, CEILING, LOBBY)
        rows = plan.aisles[:16]
        gl.glUniform1fv(at("rows"), len(rows), numpy.array(rows, dtype=numpy.float32))
        gl.glUniform1i(at("row_count"), len(rows))
        for key, value in numbers.items():
            gl.glUniform1f(at(key), value)
        return at

    def draw(self, plan: Plan, eye, yaw, pitch, boxes: numpy.ndarray, hand=None, dark=0.0):
        """boxes: 12 numbers each (place + yaw, scale + out + layer + shade, colour + light).
        hand: (yaw, pitch, arrival 0..1, colour, its cover in the pile, or None once printed in big)."""
        gl = _gl()
        width, height = self.size
        before = [int(x) for x in gl.glGetIntegerv(gl.GL_VIEWPORT)]
        scissor = gl.glIsEnabled(gl.GL_SCISSOR_TEST)
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self.frame)
        gl.glViewport(0, 0, width, height)
        gl.glDisable(gl.GL_SCISSOR_TEST)
        gl.glDisable(gl.GL_BLEND)
        gl.glDisable(gl.GL_CULL_FACE)
        gl.glEnable(gl.GL_DEPTH_TEST)
        gl.glClearColor(0.05, 0.05, 0.08, 1.0)
        gl.glClear(gl.GL_COLOR_BUFFER_BIT | gl.GL_DEPTH_BUFFER_BIT)
        gl.glActiveTexture(gl.GL_TEXTURE0)
        try:
            view, proj = view_matrices(eye, yaw, pitch, width / max(1, height))
            camera = proj @ view
            self._use("room", camera, eye, plan)
            gl.glBindTexture(gl.GL_TEXTURE_2D_ARRAY, self.signs)
            gl.glBindVertexArray(self.room_vao)
            gl.glDrawArrays(gl.GL_TRIANGLES, 0, self.room_count)
            self._use("box", camera, eye, plan, hand=0.0)
            gl.glBindTexture(gl.GL_TEXTURE_2D_ARRAY, self.covers)
            self._boxes(boxes)
            if hand or dark > 0:
                gl.glEnable(gl.GL_BLEND)
                gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)
                gl.glDisable(gl.GL_DEPTH_TEST)
                gl.glUseProgram(self.programs["dark"])
                gl.glUniform1f(gl.glGetUniformLocation(self.programs["dark"], "dark"), max(dark, 0.74 * hand[2] if hand else 0.0))
                gl.glBindVertexArray(self.empty_vao)
                gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)
                gl.glDisable(gl.GL_BLEND)
                gl.glEnable(gl.GL_DEPTH_TEST)
            if hand:
                gl.glClear(gl.GL_DEPTH_BUFFER_BIT)
                turn, tilt, arrival, colour, draft = hand
                ease = 1 - (1 - arrival) ** 3
                aspect = width / max(1, height)
                view, proj = view_matrices((0.0, 0.0, 0.0), 0.0, 0.0, aspect, fov=34.0)
                lean = numpy.eye(4)
                lean[1, 1] = lean[2, 2] = math.cos(tilt)
                lean[1, 2], lean[2, 1] = -math.sin(tilt), math.sin(tilt)
                move = numpy.eye(4)
                move[:3, 3] = (-0.085 * aspect / 1.6, -0.30 * (1 - ease), 0.72 + 0.5 * (1 - ease))
                centre = numpy.eye(4)
                centre[1, 3] = -BOX_H / 2
                self._use("box", proj @ view @ move @ lean @ centre, (0.0, BOX_H / 2, -0.72), plan, hand=2.0 if draft is None else 1.0)
                gl.glBindTexture(gl.GL_TEXTURE_2D_ARRAY, self.hand if draft is None else self.covers)
                self._boxes(numpy.array([[0, 0, 0, math.pi + turn, 1, 0, draft or 0, 0, *colour, 1]], dtype=numpy.float32))
            gl.glBindFramebuffer(gl.GL_READ_FRAMEBUFFER, self.frame)
            gl.glBindFramebuffer(gl.GL_DRAW_FRAMEBUFFER, self.solved)
            gl.glBlitFramebuffer(0, 0, width, height, 0, 0, width, height, gl.GL_COLOR_BUFFER_BIT, gl.GL_NEAREST)
        finally:
            gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)
            gl.glBindVertexArray(0)
            gl.glBindBuffer(gl.GL_ARRAY_BUFFER, 0)
            gl.glBindTexture(gl.GL_TEXTURE_2D_ARRAY, 0)
            gl.glUseProgram(0)
            gl.glDisable(gl.GL_DEPTH_TEST)
            gl.glViewport(*before)
            if scissor:
                gl.glEnable(gl.GL_SCISSOR_TEST)

    def _boxes(self, boxes: numpy.ndarray):
        if not len(boxes):
            return
        gl = _gl()
        gl.glBindVertexArray(self.box_vao)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.box_instances)
        gl.glBufferData(gl.GL_ARRAY_BUFFER, boxes.nbytes, boxes, gl.GL_STREAM_DRAW)
        gl.glDrawArraysInstanced(gl.GL_TRIANGLES, 0, self.box_count, len(boxes))


# ---------------------------------------------------------------------------
# The shop: visit, boxes, hand
# ---------------------------------------------------------------------------

class Shop:
    def __init__(self):
        self.painter: Painter | None = None
        self.error = ""
        self.plan: Plan | None = None
        self.told = None                            # what the plan was made from
        self.x = self.z = self.yaw = self.pitch = 0.0
        self.speed = [0.0, 0.0]                     # forward, sideways
        self.push = 0.0                             # mouse wheel
        self.fade, self.going = 0.0, None           # "Go to": (x, z, yaw)
        self.layers: dict[int, int] = {}            # game id -> its cover in the pile
        self.ready: dict[int, tuple] = {}           # game id -> colour of its spine, once its cover is there
        self.keys: dict[int, tuple] = {}            # what its cover was made from
        self.missing: dict[int, tuple] = {}         # game id -> where it is
        self.done: list[tuple] = []
        self.lock = threading.Lock()
        self.pool = None
        self.running = 0
        self.seen = 0.0                             # last time it was drawn
        self.hover, self.out = -1, None
        self.hovered = self.dirty = self.moving = False
        self.press = None
        self.taken = None                           # the box in the hand
        self.menu = None

    # ---- content -------------------------------------------------------
    def furnish(self, ids: list[int]):
        """Shelves for these games, in this order. Made again only when something changed."""
        games = [globals.games[i] for i in ids if i in globals.games][:MAX_GAMES]
        told = tuple((g.id, g.updated, g.name, g.version, g.installed, g.finished, genre_of(g.tags)) for g in games)
        recent = sorted((g for g in games if g.last_launched.value), key=lambda g: -g.last_launched.value)[:8]
        told = (told, tuple(g.id for g in recent), safe_screen())
        if told != self.told:
            first = self.told is None
            self.told = told
            updated = sorted((g for g in games if g.updated), key=lambda g: -g.last_updated.value)
            self.plan = Plan([(g.id, genre_of(g.tags)) for g in games], [g.id for g in updated], [g.id for g in recent])
            if first or not self.plan.free(self.x, self.z):
                self.x, self.z, self.yaw = self.plan.start
                self.pitch = -0.03
            self.painter.build(self.plan)
            places = [p for p in self.plan.places] + [(i, x, y, z, yaw, scale) for i, x, y, z, yaw, scale in self.plan.posters]
            self.ids = [p[0] for p in places]
            self.where = numpy.array([p[1:] for p in places], dtype=numpy.float64).reshape(-1, 5)
            half = numpy.array([BOX_W / 2, 0, BOX_D / 2])
            turned = numpy.abs(numpy.sin(self.where[:, 3])) > 0.5
            size = self.where[:, 4:5] * numpy.where(turned[:, None], half[[2, 1, 0]], half)
            self.low = self.where[:, :3] - size
            self.high = self.where[:, :3] + size
            self.high[:, 1] += BOX_H * self.where[:, 4]
            walls = numpy.array([(a, 0, b, c, h, d) for a, b, c, d, h in self.plan.solids], dtype=numpy.float64).reshape(-1, 6)
            inset = numpy.array([0.12, 0, 0.0])
            self.wall_low, self.wall_high = walls[:, :3] + inset, walls[:, 3:] - inset
            self.out = numpy.zeros(len(places))
            self.hover = -1
            self._covers(games)
            self.dirty = True

    def _covers(self, games: list):
        if self.painter.room_for(len(globals.games) + 4) or not self.layers:
            self.layers, self.ready, self.keys = {}, {}, {}
            for kind in range(4):
                self.painter.put(self.painter.covers, kind, COVER, mip_bytes(make_blank(kind).resize(COVER)))
        if safe_screen():
            with self.lock:
                self.missing.clear()                # Library tools > Safe screen: blank boxes, nothing to read on them
            self.taken = None
            return
        places = {i: (x, z) for i, (x, _, z, _, _) in zip(self.ids, self.where) if i is not None}
        with self.lock:
            self.missing.clear()
            for game in games:
                key = (game.name, game.version, game.developer, bool(game.installed), bool(game.updated), game.finished, genre_of(game.tags))
                if game.id not in self.layers:
                    if len(self.layers) + 4 >= self.painter.capacity:
                        continue
                    self.layers[game.id] = len(self.layers) + 4
                if self.keys.get(game.id) != key:
                    self.keys[game.id] = key
                    self.missing[game.id] = places.get(game.id, (0, 0))
        self._work()

    def _work(self):
        with self.lock:
            need = min(3, len(self.missing)) - self.running
            if need <= 0:
                return
            self.running += need
        if self.pool is None:
            self.pool = workers.pool(3, "videoshop")
        for _ in range(need):
            self.pool.submit(self._worker)

    def _worker(self):
        """Covers, the nearest first. Stops when they are all there, or when another view is shown."""
        try:
            while time.monotonic() - self.seen < 5:
                with self.lock:
                    if not self.missing:
                        return
                    game_id = min(self.missing, key=lambda i: (self.missing[i][0] - self.x) ** 2 + (self.missing[i][1] - self.z) ** 2)
                    place = self.missing.pop(game_id)
                game = globals.games.get(game_id)
                if game is None:
                    continue
                try:
                    im = cover_of(game)
                    made = (game_id, mip_bytes(im), spine_colour(im))
                except Exception as exc:
                    _log(f"cover of {game.name}: {exc!r}")
                    continue
                with self.lock:
                    self.done.append(made)
                while len(self.done) > 40 and time.monotonic() - self.seen < 5:
                    time.sleep(0.02)                # not too many waiting for the window
        finally:
            with self.lock:
                self.running -= 1

    def _receive(self):
        with self.lock:
            made, self.done = self.done[:10], self.done[10:]
        for game_id, levels, colour in made:
            if game_id in self.layers:
                self.painter.put(self.painter.covers, self.layers[game_id], COVER, levels)
                self.ready[game_id] = colour
                self.dirty = True

    def boxes(self) -> numpy.ndarray:
        rows = numpy.zeros((len(self.ids), 12), dtype=numpy.float32)
        rows[:, 0:4] = self.where[:, 0:4]
        rows[:, 4] = self.where[:, 4]
        rows[:, 5] = self.out
        rows[:, 7] = numpy.where(self.where[:, 1] > 0.99, 0.55, 1.0)
        safe = safe_screen()
        for i, game_id in enumerate(self.ids):
            if game_id is None or safe:
                rows[i, 6:] = (i % 4, 1, 0.10, 0.10, 0.14, 0.62)
            elif game_id in self.ready:
                rows[i, 6] = self.layers[game_id]
                rows[i, 8:] = (*self.ready[game_id], 1.0)
            else:
                rows[i, 6] = -1
                rows[i, 8:] = (0.20, 0.20, 0.30, 1.0)
        if self.taken and self.taken["index"] >= 0:
            rows[self.taken["index"], 4] = 0.0      # its place is empty
        return rows

    # ---- hand ----------------------------------------------------------
    def take(self, index: int):
        game = globals.games.get(self.ids[index])
        if game is None or safe_screen():
            return
        self.taken = {"game": game, "index": index, "since": time.monotonic(), "turn": 0.0, "side": 0, "tilt": 0.0, "pictures": None, "leaving": None,
                      "colour": self.ready.get(game.id, (0.3, 0.3, 0.4))}
        taken = self.taken

        def print_it():
            try:
                front = cover_of(game, COVER_BIG)
                back = make_back(game.name, small_print(game), game.description, GENRES[genre_of(game.tags)][2], back_pictures(game))
                out = []
                for im in (front, back, make_spine(game.name, game.version, GENRES[genre_of(game.tags)][2])):
                    levels, (w, h) = [], im.size
                    for _ in range(4):
                        levels.append(im.tobytes())
                        w, h = max(1, w // 2), max(1, h // 2)
                        im = im.resize((w, h), resample=4)
                    out.append(levels)
                taken["pictures"] = out
            except Exception as exc:
                _log(f"box of {game.name}: {exc!r}")
                taken["pictures"] = []
        threading.Thread(target=print_it, name="videoshop-box", daemon=True).start()

    def put_back(self):
        if self.taken and not self.taken["leaving"]:
            self.taken["leaving"] = time.monotonic()

    # ---- visit ---------------------------------------------------------
    def go(self, x: float, z: float, yaw: float):
        self.going = (x, z, yaw)

    def visit(self, dt: float, forward: float, sideways: float, turn: float, fast: bool):
        """One moment of the visit: wishes of the keyboard, -1..1."""
        top = 3.9 if fast else 2.2
        for i, wish in enumerate((forward, sideways)):
            self.speed[i] += (wish * top - self.speed[i]) * min(1.0, dt * 9)
            if abs(self.speed[i]) < 0.02 and not wish:
                self.speed[i] = 0.0
        step = self.speed[0] * dt
        if abs(self.push) > 0.004:
            part = self.push * min(1.0, dt * 8)
            self.push -= part
            step += part
        else:
            self.push = 0.0
        self.yaw += turn * dt * 1.7
        if step or self.speed[1]:
            s, c = math.sin(self.yaw), math.cos(self.yaw)
            self.x, self.z = self.plan.walk(self.x, self.z, s * step + c * self.speed[1] * dt, c * step - s * self.speed[1] * dt)
        if self.going:
            self.fade = min(1.0, self.fade + dt * 6)
            if self.fade >= 1.0:
                self.x, self.z, self.yaw = self.going
                self.pitch, self.going, self.speed = -0.05, None, [0.0, 0.0]
        elif self.fade > 0:
            self.fade = max(0.0, self.fade - dt * 4)
        target = numpy.zeros(len(self.out))
        if self.hover >= 0:
            target[self.hover] = 1.0
        self.out += (target - self.out) * min(1.0, dt * 14)
        self.out[numpy.abs(self.out - target) < 0.01] = 0.0
        if self.hover >= 0 and self.out[self.hover] == 0.0:
            self.out[self.hover] = 1.0
        return bool(forward or sideways or turn or any(self.speed) or self.push or self.going or self.fade > 0
                    or numpy.any((self.out > 0) & (self.out < 1)))

    def look_at(self, u: float, v: float, aspect: float) -> int:
        """Box under the mouse, -1 if there is none within reach."""
        eye = numpy.array([self.x, EYE, self.z])
        direction = ray(eye, self.yaw, self.pitch, aspect, u, v)
        index, far = first_hit(eye, direction, self.low, self.high)
        if index < 0 or far > 6.5 or self.ids[index] is None:
            return -1
        _, wall = first_hit(eye, direction, self.wall_low, self.wall_high)
        return index if far <= wall + 0.05 else -1


def small_print(game) -> list[tuple]:
    version = game.version + (f"  (yours: {game.installed})" if game.installed and game.installed != game.version else "")
    tags = ", ".join(getattr(tag, "text", tag.name) for tag in game.tags[:12])
    rating = f"{game.score:.1f}  ({game.votes} votes)" + (f"   yours: {game.rating} / 5" if game.rating else "")
    return [("Studio", game.developer or "?"), ("Version", version), ("Genre", tags or "?"), ("Rating", rating),
            ("Played", game.playtime_display or "not yet"), ("Last time", game.last_launched.display or "never")]


def back_pictures(game) -> list:
    """Two screenshots of its thread if F95Checker already has them, else its banner."""
    from PIL import Image
    out = []
    for path in sorted((globals.images_path / "previews").glob(f"{game.id}*"))[:2]:
        files = [path] if path.is_file() else sorted(p for p in path.iterdir() if p.is_file() and p.suffix.lower() != ".zst")[:2]
        for file in files:
            with contextlib.suppress(Exception), Image.open(file) as im:
                out.append(im.convert("RGB"))
    if not out and (banner := open_banner(game.id)) is not None:
        out.append(banner)
    return out[:2]


shop: Shop | None = None


def needs_redraw() -> bool:
    """GUI draw condition: someone walks, a box moves, covers arrive."""
    return bool(shop and active() and time.monotonic() - shop.seen < 2 and (shop.moving or shop.done or shop.running))


def holds_keys() -> bool:
    """The keys are for walking (mouse over the shop), not for the search."""
    return bool(shop and active() and shop.hovered)


def draw(gui):
    """The view, in place of the list / grid / kanban."""
    global shop
    import glfw
    import imgui
    from modules import icons
    gui.tick_list_columns()
    if shop is None:
        shop = Shop()
    imgui.begin_child("###videoshop", height=-imgui.get_frame_height_with_spacing(), flags=imgui.WINDOW_NO_SCROLLBAR | imgui.WINDOW_NO_SCROLL_WITH_MOUSE)
    try:
        _draw(gui, shop, imgui, glfw, icons)
    except Exception as exc:
        if not shop.error:
            import traceback
            _log(traceback.format_exc())
        shop.error = f"{type(exc).__name__}: {exc}"
    if shop.error:
        imgui.text_wrapped(f"The video shop cannot be drawn on this PC:\n{shop.error[:600]}\n\nThe other views are at the bottom left.")
    imgui.end_child()


def _draw(gui, shop: Shop, imgui, glfw, icons):
    if shop.error:
        return
    now = time.monotonic()
    dt = min(0.05, max(0.001, now - shop.seen)) if now - shop.seen < 1 else 0.016
    shop.seen = now
    if shop.painter is None:
        shop.painter = Painter()
    ids = gui.show_games_ids.get(gui.current_tab, [])
    shop.furnish(ids)
    if shop.missing:
        shop._work()
    shop._receive()
    width, height = (max(64, int(v)) for v in imgui.get_content_region_available())
    left, top = imgui.get_cursor_screen_pos()
    imgui.invisible_button("###videoshop_view", width, height)
    hovered = imgui.is_item_hovered() and not globals.popup_stack
    held = imgui.is_item_active()
    imgui.set_item_allow_overlap()
    shop.hovered = (hovered or held) and not imgui.is_popup_open("###videoshop_menu")
    io, taken = imgui.get_io(), shop.taken
    mx, my = imgui.get_mouse_pos()
    u, v = (mx - left) / width, (my - top) / height

    # keyboard: places of the keys, so ZQSD on a French keyboard
    forward = sideways = turn = 0.0
    down = lambda *keys: float(any(imgui.is_key_down(k) for k in keys))
    if shop.hovered:
        gui.input_chars.clear()
        if not taken:
            forward = down(glfw.KEY_W, glfw.KEY_UP) - down(glfw.KEY_S, glfw.KEY_DOWN)
            sideways = down(glfw.KEY_D) - down(glfw.KEY_A)
            turn = down(glfw.KEY_RIGHT) - down(glfw.KEY_LEFT)
            if io.mouse_wheel:
                shop.push = max(-3.0, min(3.0, shop.push + io.mouse_wheel * 0.6))
        elif imgui.is_key_pressed(glfw.KEY_ESCAPE) or imgui.is_key_pressed(glfw.KEY_BACKSPACE):
            shop.put_back()

    # mouse
    play = None
    clicked = False
    if hovered and (imgui.is_mouse_clicked(0) or imgui.is_mouse_clicked(1)):
        shop.press = (mx, my, 0 if imgui.is_mouse_clicked(0) else 1, now, False)
    if shop.press:
        x0, y0, button, since, dragged = shop.press
        dragged = dragged or abs(mx - x0) + abs(my - y0) > 5
        shop.press = (x0, y0, button, since, dragged)
        if imgui.is_mouse_down(button):
            if dragged and (io.mouse_delta.x or io.mouse_delta.y):
                if taken:
                    taken["turn"] += io.mouse_delta.x * 0.009
                    taken["tilt"] = max(-0.6, min(0.6, taken["tilt"] + io.mouse_delta.y * 0.005))
                else:
                    shop.yaw -= io.mouse_delta.x * 0.0032
                    shop.pitch = max(-1.1, min(0.8, shop.pitch + io.mouse_delta.y * 0.0032))
                shop.dirty = True
        else:
            shop.press = None
            clicked = not dragged and hovered
            if dragged and taken:
                taken["side"] = round(taken["turn"] / math.pi)      # the side nearest to where the hand let it
            if clicked and button == 1 and not taken and shop.hover >= 0:
                shop.menu, clicked = shop.ids[shop.hover], False
                imgui.open_popup("###videoshop_menu")
            elif button == 1:
                clicked = False
    pointed = -1
    if hovered and not taken and not (shop.press and shop.press[4]):
        pointed = shop.look_at(u, v, width / height)
    if pointed != shop.hover:
        shop.hover, shop.dirty = pointed, True
    if clicked and not taken and shop.hover >= 0:
        shop.take(shop.hover)
        taken = shop.taken
    elif clicked and taken and now - taken["since"] < 0.45:
        play = taken["game"]                                    # double click: straight to the game
        shop.put_back()
    elif clicked and taken and taken["pictures"]:
        taken["side"] += 1                                      # turn it over

    moving = shop.visit(dt, forward, sideways, turn, bool(down(glfw.KEY_LEFT_SHIFT, glfw.KEY_RIGHT_SHIFT)))
    hand = None
    if taken:
        arrival = min(1.0, (now - taken["since"]) / 0.35)
        if taken["leaving"]:
            arrival = 1.0 - min(1.0, (now - taken["leaving"]) / 0.2)
        if isinstance(taken["pictures"], list):                 # just printed
            for layer, levels in enumerate(taken["pictures"]):
                shop.painter.put(shop.painter.hand, layer, COVER_BIG, levels)
            taken["pictures"], taken["printed"] = True, True
        wish = taken["side"] * math.pi
        if not (shop.press and shop.press[4]):
            taken["turn"] += (wish - taken["turn"]) * min(1.0, dt * 7) if abs(wish - taken["turn"]) > 0.002 else 0.0
            taken["tilt"] *= 1 - min(1.0, dt * 5)
        sway = (0.16 * (u - 0.35) if hovered else 0.0, 0.10 * (v - 0.5) if hovered else 0.0)
        draft = None if taken.get("printed") else shop.layers[taken["game"].id] if taken["game"].id in shop.ready else -1
        hand = (taken["turn"] - sway[0], taken["tilt"] + sway[1], arrival, taken["colour"], draft)
        moving = True if arrival < 1 or taken["leaving"] or not taken["pictures"] or abs(taken["turn"] - wish) > 0.002 or abs(taken["tilt"]) > 0.002 else moving
        shop.dirty = True
        if taken["leaving"] and arrival <= 0:
            shop.taken = taken = hand = None
    shop.moving = moving
    scale = max(1.0, float(io.display_fb_scale[0]) if io.display_fb_scale else 1.0)
    size = (int(width * scale), int(height * scale))
    if size != shop.painter.size:
        shop.painter.resize(*size)
        shop.dirty = True
    if shop.dirty or moving:
        shop.painter.draw(shop.plan, (shop.x, EYE, shop.z), shop.yaw, shop.pitch, shop.boxes(), hand, shop.fade)
        shop.dirty = False
    picture = imgui.get_window_draw_list()
    picture.add_image(shop.painter.texture, (left, top), (left + width, top + height), (0, 1), (1, 0))
    _overlay(gui, shop, imgui, icons, ids, left, top, width, height, hovered)
    if play is not None:
        _play(play)


def _play(game):
    from modules import callbacks
    callbacks.launch_game(game)


def _overlay(gui, shop: Shop, imgui, icons, ids, left, top, width, height, hovered):
    """What is written on the picture, and the buttons."""
    pad, taken = gui.scaled(10), shop.taken
    paper = imgui.get_window_draw_list()
    if not taken:
        # where to go
        names = [name for name, *_ in shop.plan.stops]
        box = gui.scaled(210)
        imgui.set_cursor_screen_pos((left + width - box - pad, top + pad))
        imgui.set_next_item_width(box)
        changed, index = imgui.combo("###videoshop_go", 0, ["Go to...", *(n.title() if n.isupper() else n for n in names)])
        if changed and index:
            shop.go(*shop.plan.stops[index - 1][1:])
        p = prefs()
        if p["shop_help"]:
            lines = ("Walk: arrows or WASD / ZQSD, or the mouse wheel (Shift: faster)", "Look around: drag with the mouse",
                     "Click: take a box.  Double click: play.  Right click: menu", "Keep the mouse out of the picture to type a search")
            w, line = max(imgui.calc_text_size(t).x for t in lines), imgui.get_text_line_height_with_spacing()
            x, y = left + pad, top + height - pad * 2 - line * (len(lines) + 1)
            paper.add_rect_filled(x, y, x + w + pad * 2, top + height - pad, imgui.get_color_u32_rgba(0, 0, 0, 0.62), rounding=gui.scaled(6))
            for i, text in enumerate(lines):
                paper.add_text(x + pad, y + pad * 0.7 + i * line, imgui.get_color_u32_rgba(1, 1, 1, 0.92), text)
            imgui.set_cursor_screen_pos((x + pad, y + pad * 0.5 + len(lines) * line))
            if imgui.small_button("Got it###videoshop_help"):
                p["shop_help"] = False
                installdate.save_prefs()
        if shop.hover >= 0 and hovered and (game := globals.games.get(shop.ids[shop.hover])):
            gui.hovered_game = game
            if not (shop.press and shop.press[4]):
                imgui.begin_tooltip()
                imgui.text(game.name)
                imgui.text_disabled("  ".join(t for t in (game.version, game.developer, game.playtime_display) if t))
                imgui.end_tooltip()
        if not ids:
            text = "No game in this tab, or none matches the search: the shelves are empty."
            w = imgui.calc_text_size(text).x
            paper.add_rect_filled(left + (width - w) / 2 - pad, top + height * 0.45, left + (width + w) / 2 + pad, top + height * 0.45 + gui.scaled(36),
                                  imgui.get_color_u32_rgba(0, 0, 0, 0.7), rounding=gui.scaled(6))
            paper.add_text(left + (width - w) / 2, top + height * 0.45 + gui.scaled(9), imgui.get_color_u32_rgba(1, 1, 1, 1), text)
    elif not taken["leaving"]:
        game = taken["game"]
        gui.hovered_game = game
        x, w = left + width * 0.66, max(gui.scaled(150), min(gui.scaled(240), width * 0.30))
        y = top + height * 0.5 - gui.scaled(100)
        imgui.set_cursor_screen_pos((x, y))
        imgui.push_text_wrap_pos(x - left + w + pad)
        imgui.push_style_var(imgui.STYLE_FRAME_PADDING, (gui.scaled(14), gui.scaled(8)))
        imgui.begin_group()
        imgui.push_font(imgui.fonts.big)
        imgui.text_wrapped(game.name)
        imgui.pop_font()
        imgui.text_disabled("  ".join(t for t in (game.version, game.developer) if t))
        imgui.dummy(0, gui.scaled(6))
        gui.draw_game_play_button(game, f"{icons.play} Play###videoshop_play")
        if imgui.button(f"{icons.rotate_3d_variant} Turn it over###videoshop_turn"):
            taken["side"] += 1
        if imgui.button(f"{icons.information_outline} More about it###videoshop_info"):
            utils.push_popup(gui.draw_game_info_popup, game, list(ids))
        if imgui.button(f"{icons.keyboard_backspace} Put it back###videoshop_back"):
            shop.put_back()
        imgui.end_group()
        imgui.pop_style_var()
        imgui.pop_text_wrap_pos()
    if imgui.begin_popup("###videoshop_menu"):
        if game := globals.games.get(shop.menu):
            gui.draw_game_context_menu(game)
        imgui.end_popup()
