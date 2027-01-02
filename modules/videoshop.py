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
    arcade,
    globals,
    installdate,
    shopgl,
    shopprops,
    shoptv,
    utils,
    visuals,
    workers,
)
from modules.shopgl import BOX_D, BOX_H, BOX_W, CEILING, view_matrices

LOG_PREFIX = "[Shop]"

# Metres
SLOT, ROWS, COLS = 0.285, 4, 5
BAY = SLOT * COLS + 0.035
BOARDS = (0.24, 0.64, 1.04, 1.44)           # height of each board
SHELF_H, SIDE = 1.86, 0.30                  # height of the shelves, depth of one side
AISLE, LOBBY, BACK_AISLE = 2.15, 7.6, 2.0
TILES = LOBBY - 0.9                         # shiny tiles from the door to there, then the carpet
EYE = 1.56
ROW_ORDER = (2, 1, 3, 0)                    # the first games of a genre at eye level

COVER = (200, 248)                          # on the shelves of a very big library
COVER_FINE = (320, 396)                     # up to FINE_UNTIL games
FINE_UNTIL = 500
COVER_BIG = (768, 952)                      # in the hand
MIPS = shopgl.MIPS
TICKER_W, TICKER_H = 2.9, 0.165             # luminous band above the television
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
    p.setdefault("shop_drawing", "auto")            # auto, full, light
    p.setdefault("shop_alive", True)                # screens, cat and street move when nobody does anything
    p.setdefault("shop_best", {})                   # records of the arcade machines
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

    def __init__(self, games: list[tuple], updated=(), recent=(), employee=None):
        self.employee = employee                    # the game played most, this month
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
        self.seen = seen                            # genres that have a shelf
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
        self.machines: list[dict] = []              # what can be used: kind, place, block around it, where to stand for it
        # the counter, on the right, and what has just been updated on it
        self.counter = (w - 1.05, 0.55, w - 0.35, 3.7)
        x0, z0, x1, z1 = self.counter
        self.solids.append((x0, z0, x1, z1, 1.0))
        self.stops.insert(0, ("Counter: updates", x0 - 1.15, 2.3, math.pi / 2))
        for i, game_id in enumerate(updated[:16]):
            row, col = divmod(i, 8)
            self.places.append((game_id, x0 + 0.13 + row * 0.20, 1.02 + row * 0.27, z1 - 0.22 - col * 0.30, -math.pi / 2, 1.0))
        self.updates = (min(len(updated), 16), len(updated))
        self.signs.append(("JUST UPDATED" if updated else "ALL UP TO DATE", (214, 30, 110), x0 + 0.52, 1.02 + 0.27 * (1 + (len(updated) > 8)) + 0.24, 2.45, -math.pi / 2, 1.9, 1.9 / 8))
        self.cat = (x0 + 0.34, 1.0, 0.92, -math.pi / 2 - 0.35)
        cx, cy, cz, _ = self.cat
        self.machines.append({"kind": "cat", "low": (cx - 0.20, cy, cz - 0.20), "high": (cx + 0.20, cy + 0.24, cz + 0.20)})
        # the last ones played, on the left
        self.rack = (0.0, 1.0, 0.45, 3.5)
        self.solids.append((*self.rack, 1.35))
        for i, game_id in enumerate(recent[:16]):
            row, col = divmod(i, 8)
            self.places.append((game_id, 0.36 - row * 0.16, 0.62 + row * 0.38, 1.16 + col * 0.31, math.pi / 2, 1.0))
        self.signs.append(("STILL IN YOUR VCR" if recent else "BE KIND, REWIND", (16, 110, 150), 0.10, 1.62, 2.25, math.pi / 2, 1.9, 1.9 / 8))
        if recent:
            self.stops.insert(1, ("Last played", 1.65, 2.25, -math.pi / 2))
        # arcade machines along the left wall, crane machine on the right, television in the middle
        for i in range(len(shopprops.ARCADES)):
            self._machine("arcade", i, 0.02 + shopprops.CAB_D / 2, 4.27 + i * 0.80, math.pi / 2, (shopprops.CAB_W, shopprops.CAB_D, shopprops.CAB_H), (0.68, 45.0))
        self._machine("crane", 0, w - 0.02 - shopprops.CRANE_D / 2, 4.95, -math.pi / 2, (shopprops.CRANE_W, shopprops.CRANE_D, shopprops.CRANE_H), (0.80, 52.0))
        self._machine("tv", 0, w / 2, 5.55, math.pi, (2 * shopprops.TV_W + 0.08, 0.58, 1.78), (1.75, 46.0))
        self.stops[-len(self.seen):-len(self.seen)] = [("Arcade", 1.55, 5.07, -math.pi / 2), ("Crane machine", w - 1.80, 4.90, math.pi / 2), ("Television", w / 2, 3.75, 0.0)]
        # posters at the end of each gondola
        seen = {}
        for game_id, genre in games:
            seen.setdefault(genre, game_id)
        firsts = list(dict.fromkeys([*recent[:2], *seen.values()]))
        for i in range(self.gondolas):
            if i < len(firsts):
                self.posters.append((firsts[i], SIDE + AISLE + SIDE + i * (AISLE + 2 * SIDE), 0.78, LOBBY - 0.03, math.pi, 1.9 if SIDE * 2 >= .55 else 1.5))
        if self.employee is not None:
            self.posters.append((self.employee, w - 0.035, 1.50, 0.78, -math.pi / 2, 1.70))
            self.signs.append(("EMPLOYEE OF THE MONTH", (150, 108, 20), w - 0.015, 1.34, 0.78, -math.pi / 2, 1.0, 0.125))
        self.signs.append(("F95 VIDEO", None, w / 2, 2.52, self.length - 0.03, math.pi, min(4.4, w - 1), min(4.4, w - 1) / 8))

    def _machine(self, kind: str, index: int, x: float, z: float, yaw: float, size: tuple, view: tuple):
        """view: (how far to stand, field of view)."""
        nx, nz = math.sin(yaw), math.cos(yaw)
        wide, deep, high = size
        across, along = (deep, wide) if abs(nx) > 0.5 else (wide, deep)
        low, high_ = (x - across / 2, 0.0, z - along / 2), (x + across / 2, high, z + along / 2)
        far, fov = view
        if kind == "arcade":
            y, depth = shopprops.SCREEN_AT
            up, out = shopprops.SCREEN_N
            eye, pitch = (x + nx * (depth + out * far), y + up * far, z + nz * (depth + out * far)), -math.asin(up)
        elif kind == "crane":
            eye, pitch = (x + nx * (deep / 2 + far), 1.52, z + nz * (deep / 2 + far)), -0.235
        else:
            eye, pitch = (x + nx * (0.2 + far), shopprops.TV_BASE - 0.02 + shopprops.TV_H, z + nz * (0.2 + far)), 0.0
        self.machines.append({"kind": kind, "index": index, "x": x, "z": z, "yaw": yaw, "low": low, "high": high_,
                              "view": (*eye, math.atan2(-nx, -nz), pitch, fov)})
        self.solids.append((low[0], low[2], high_[0], high_[2], high))

    @property
    def walls(self) -> list[tuple]:
        """What hides the boxes behind it; the machines are looked for apart."""
        machines = {(m["low"][0], m["low"][2]) for m in self.machines if m["kind"] != "cat"}
        return [s for s in self.solids if s[:2] not in machines]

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


def cover_key(game, size=COVER) -> str:
    path = visuals.source_image(game.id)
    told = [COVER_VERSION if size == COVER else (COVER_VERSION, *size), game.name, game.developer, game.version, genre_of(game.tags), [s[0] for s in stickers_of(game)], visuals.signature(path) if path else ""]
    return hashlib.sha1(repr(told).encode("utf-8", "replace")).hexdigest()[:16]


COVER_VERSION = 1


def cover_of(game, size=COVER):
    """Blocking, in a thread. The small ones are kept on disk."""
    from PIL import Image
    small, folder = size != COVER_BIG, covers_dir()
    if small:
        path = folder / f"{game.id}_{cover_key(game, size)}.webp"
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

def room_mesh(plan: Plan, sign_layers: dict) -> numpy.ndarray:
    """Triangles of everything that does not move: position, normal, uv + layer, colour + material (13 numbers a corner)."""
    mesh = shopprops.Mesh()
    quad, block = mesh.quad, mesh.block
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
    # machines, each in its own axes
    for m in plan.machines:
        if m["kind"] == "cat":
            continue
        mesh.at(m["x"], 0.0, m["z"], m["yaw"])
        if m["kind"] == "arcade":
            shopprops.arcade(mesh, m["index"])
        else:
            {"crane": shopprops.crane, "tv": shopprops.television}[m["kind"]](mesh)
    mesh.at()
    # luminous band above the television, and neons along the walls of the entrance
    x0, x1, y0, z0 = w / 2 - TICKER_W / 2, w / 2 + TICKER_W / 2, 2.30, 5.30
    block(x0 - 0.03, y0 - 0.03, z0 + 0.004, x1 + 0.03, y0 + TICKER_H + 0.03, z0 + 0.07, (0.06, 0.06, 0.07), shopprops.GLOSS)
    quad((x0, y0, z0), (x1, y0, z0), (x1, y0 + TICKER_H, z0), (x0, y0 + TICKER_H, z0), (0, 0, -1), grey, shopprops.TICKER, layer=round(TICKER_W / TICKER_H * 16))
    for x in (x0 + 0.3, x1 - 0.3):
        block(x - 0.008, y0 + TICKER_H, z0 + 0.03, x + 0.008, h, z0 + 0.046, (0.5, 0.5, 0.55), shopprops.METAL, "+x-x+z-z")
    for y, colour in ((2.66, (1.0, 0.16, 0.52)), (2.74, (0.10, 0.80, 1.0))):
        for a, b in ((0.012, 0.032), (w - 0.032, w - 0.012)):
            block(a, y, 0.08, b, y + 0.018, LOBBY - 0.25, colour, shopprops.GLOW)
        block(0.03, y, 0.012, w - 0.03, y + 0.018, 0.032, colour, shopprops.GLOW)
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
    return mesh.array()


# ---------------------------------------------------------------------------
# The shop: visit, boxes, hand
# ---------------------------------------------------------------------------

def month_favourite(games: list):
    """The employee of the month: the game played most in the last 31 days, else since ever. Its id, or None."""
    minutes, known = {}, {g.id for g in games}
    with contextlib.suppress(Exception):
        from modules import showcase
        first = time.strftime("%Y-%m-%d", time.localtime(time.time() - 31 * 86400))
        for day, played in showcase.play_log().items():
            if day >= first:
                for game_id, n in played.items():
                    if int(game_id) in known:
                        minutes[int(game_id)] = minutes.get(int(game_id), 0) + n
    if minutes:
        return max(minutes, key=minutes.get)
    best = max(games, key=lambda g: g.playtime, default=None)
    return best.id if best is not None and best.playtime > 60 else None


def outdoors(when: float) -> tuple:
    """Colour of the daylight behind the windows, and rain: the street follows the clock of the PC."""
    t = time.localtime(when)
    hour = t.tm_hour + t.tm_min / 60
    summer = 0.5 - 0.5 * math.cos((t.tm_yday + 10) / 365 * math.tau)               # 0 in winter, 1 in summer
    rise, fall = 8.3 - 2.3 * summer, 17.2 + 4.3 * summer
    day = max(0.0, min(1.0, (hour - rise + 0.6) / 1.5)) * max(0.0, min(1.0, (fall + 0.6 - hour) / 1.5))
    low = 1 - abs(2 * day - 1) if day < 1 else 0.0                                  # orange when the sun is low
    rain = 1.0 if random.Random(f"{t.tm_year}{t.tm_yday}{t.tm_hour // 3}").random() < 0.28 else 0.0
    gain = day * (0.55 if rain else 1.0)
    return 0.012 + gain * (0.82 + 0.55 * low), 0.016 + gain * 0.84, 0.036 + gain * (0.95 - 0.55 * low), rain


def placed(x: float, y: float, z: float, yaw=0.0, tilt=0.0, roll=0.0, scale=1.0) -> numpy.ndarray:
    """Matrix of a thing that moves, in the axes of shopprops.Mesh."""
    s, c, a, b, e, f = math.sin(yaw), math.cos(yaw), math.cos(tilt), math.sin(tilt), math.cos(roll), math.sin(roll)
    m = numpy.eye(4)
    m[:3, :3] = numpy.array([[c, 0, s], [0, 1, 0], [-s, 0, c]]) @ numpy.array([[1, 0, 0], [0, a, -b], [0, b, a]]) @ numpy.array([[e, -f, 0], [f, e, 0], [0, 0, 1]]) * scale
    m[:3, 3] = x, y, z
    return m


def quaternion(m) -> numpy.ndarray:
    """Of a rotation matrix."""
    w = math.sqrt(max(0.0, 1 + m[0, 0] + m[1, 1] + m[2, 2])) / 2
    x = math.sqrt(max(0.0, 1 + m[0, 0] - m[1, 1] - m[2, 2])) / 2
    y = math.sqrt(max(0.0, 1 - m[0, 0] + m[1, 1] - m[2, 2])) / 2
    z = math.sqrt(max(0.0, 1 - m[0, 0] - m[1, 1] + m[2, 2])) / 2
    q = numpy.array((w, math.copysign(x, m[2, 1] - m[1, 2]), math.copysign(y, m[0, 2] - m[2, 0]), math.copysign(z, m[1, 0] - m[0, 1])))
    return q / numpy.linalg.norm(q)


def between(m0, m1, k: float) -> numpy.ndarray:
    """Rotation on the way from one to the other."""
    a, b = quaternion(m0), quaternion(m1)
    dot = float(a @ b)
    if dot < 0:
        b, dot = -b, -dot
    angle = math.acos(min(1.0, dot))
    q = a * (1 - k) + b * k if angle < 1e-3 else (a * math.sin((1 - k) * angle) + b * math.sin(k * angle)) / math.sin(angle)
    w, x, y, z = q / numpy.linalg.norm(q)
    return numpy.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def ease(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


FOV, HAND_FOV = 62.0, 34.0
FLIGHT = 0.55                                       # seconds from the shelf to the hand


class Shop:
    def __init__(self):
        self.painter: shopgl.Painter | None = None
        self.error = ""
        self.plan: Plan | None = None
        self.told = None                            # what the plan was made from
        self.x = self.z = self.yaw = self.pitch = 0.0
        self.speed = [0.0, 0.0]                     # forward, sideways
        self.walked = 0.0                           # metres: the head goes up and down a little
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
        self.painted = 0.0                          # last time its picture was made again
        self.hover, self.out, self.spring = -1, None, None
        self.pointed = None                         # machine under the mouse
        self.hovered = self.dirty = self.moving = False
        self.press = None
        self.taken = None                           # the box in the hand
        self.menu = None
        # machines
        self.opened = None                          # when the lights were switched on
        self.focus, self.zoom = None, 0.0           # the machine in front of which one stands, and how near
        self.cards: dict[int, arcade.Card] = {}
        self.banners: dict[int, object] = {}        # pictures behind the bricks: None while it is read
        self.arcades = [arcade.GAMES[key](self._cards_ready, self._banner, prefs()["shop_best"].get(key, 0)) for key, *_ in shopprops.ARCADES]
        self.late = [0.0] * len(self.arcades)
        self.glow = [(0.0, 0.0, 0.0)] * (len(self.arcades) + 1)
        self.crane = None
        self.tv = shoptv.Television(self._tv_banners, self._tv_folder, tv_pictures)
        self.purr = -99.0
        self.street = (0.0, (0.0, 0.0, 0.0, 0.0))
        self.tape = 0.0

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
            self.plan = plan = Plan([(g.id, genre_of(g.tags)) for g in games], [g.id for g in updated], [g.id for g in recent], month_favourite(games))
            if first or not plan.free(self.x, self.z):
                self.x, self.z, self.yaw = plan.start
                self.pitch = -0.03
            if first:
                parts = {**shopprops.claw_parts(), **shopprops.cat_parts()}
                glass = shopprops.Mesh()
                shopprops.crane_glass(glass)
                parts["glass"] = glass.array()
                self.painter.furnish(parts, [mip_bytes(im) for im in shopprops.art(_font)], shopprops.ART_SIZE, COVER_BIG)
            wanted = list(dict.fromkeys((text, colour) for text, colour, *_ in plan.signs))
            self.painter.build(room_mesh(plan, {key: float(i) for i, key in enumerate(wanted)}), [mip_bytes(make_sign(*key)) for key in wanted],
                               shopgl.ground_shade(plan.width, plan.length, plan.solids))
            self.painter.message(band(games, updated))
            places = [*plan.places, *plan.posters]
            self.ids = [p[0] for p in places]
            self.where = numpy.array([p[1:] for p in places], dtype=numpy.float64).reshape(-1, 5)
            half = numpy.array([BOX_W / 2, 0, BOX_D / 2])
            turned = numpy.abs(numpy.sin(self.where[:, 3])) > 0.5
            size = self.where[:, 4:5] * numpy.where(turned[:, None], half[[2, 1, 0]], half)
            self.low = self.where[:, :3] - size
            self.high = self.where[:, :3] + size
            self.high[:, 1] += BOX_H * self.where[:, 4]
            walls = numpy.array([(a, 0, b, c, h, d) for a, b, c, d, h in plan.walls], dtype=numpy.float64).reshape(-1, 6)
            inset = numpy.array([0.12, 0, 0.0])
            self.wall_low, self.wall_high = walls[:, :3] + inset, walls[:, 3:] - inset
            self.machine_low = numpy.array([m["low"] for m in plan.machines], dtype=numpy.float64)
            self.machine_high = numpy.array([m["high"] for m in plan.machines], dtype=numpy.float64)
            rng = numpy.random.default_rng(5)                       # nobody puts boxes back quite straight
            count = len(plan.places)
            self.askew = numpy.zeros((len(places), 2))
            self.askew[:count] = rng.normal(0, 1, (count, 2)) * (0.030, 0.011)
            self.out, self.spring = numpy.zeros(len(places)), numpy.zeros(len(places))
            self.hover, self.pointed = -1, None
            if self.focus:                                          # the same machine, in the new shop
                self.focus = next((m for m in plan.machines if (m["kind"], m.get("index")) == (self.focus["kind"], self.focus.get("index"))), None)
            self._covers(games)
            self.dirty = True

    def _covers(self, games: list):
        size = COVER_FINE if len(globals.games) <= FINE_UNTIL else COVER
        if self.painter.room_for(len(globals.games) + 4, size) or not self.layers:
            self.layers, self.ready, self.keys = {}, {}, {}
            for kind in range(4):
                self.painter.put(self.painter.covers, kind, size, mip_bytes(make_blank(kind).resize(size)))
        self.tv.blank = safe_screen()
        if safe_screen():
            with self.lock:
                self.missing.clear()                # Library tools > Safe screen: blank boxes, nothing to read on them
            self.taken = None
            self.tv.insert(None)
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
                elif game.id not in self.ready:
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
                    im = cover_of(game, self.painter.cover_size)
                    w, h = im.size
                    icon = numpy.asarray(im.crop((0, 0, w, int(h * 0.62))).resize((16, 16), resample=4))
                    made = (game_id, mip_bytes(im), spine_colour(im), icon)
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
        for game_id, levels, colour, icon in made:
            if game_id in self.layers and (game := globals.games.get(game_id)):
                self.painter.put(self.painter.covers, self.layers[game_id], self.painter.cover_size, levels)
                self.ready[game_id] = colour
                self.cards[game_id] = arcade.Card(game_id, game.name, tuple(int(c / 0.8 * 255) for c in colour), icon, not game.last_launched.value)
                self.dirty = True

    def boxes(self) -> numpy.ndarray:
        cage = self._cage()
        rows = numpy.zeros((len(self.ids) + len(cage), shopgl.STRIDE), dtype=numpy.float32)
        n = len(self.ids)
        rows[:n, 0:4] = self.where[:, 0:4]
        rows[:n, 3] += self.askew[:, 0]
        rows[:n, 4] = self.where[:, 4]
        rows[:n, 5] = self.out
        rows[:n, 7] = numpy.where(self.where[:, 1] > 0.99, 0.55, 1.0)
        rows[:n, 13] = self.askew[:, 1]
        safe = safe_screen()
        for i, game_id in enumerate(self.ids):
            if game_id is None or safe:
                rows[i, 6], rows[i, 8:12] = i % 4, (0.34, 0.34, 0.40, 0.55)
            elif game_id in self.ready:
                rows[i, 6], rows[i, 8:12] = self.layers[game_id], (*self.ready[game_id], 1.0)
            else:
                rows[i, 6], rows[i, 8:12] = -1, (0.26, 0.26, 0.36, 1.0)
        if self.taken and self.taken["index"] >= 0:
            rows[self.taken["index"], 4] = 0.0      # its place is empty
        for i, row in enumerate(cage):
            rows[n + i] = row
        return rows

    # ---- machines ------------------------------------------------------
    def _cards_ready(self) -> list:
        return [] if safe_screen() else [self.cards[i] for i in self.ready if i in self.cards]

    def _banner(self, card):
        """Picture behind the bricks, read in a thread the first time."""
        if card.id not in self.banners:
            self.banners[card.id] = None
            if self.pool is None:
                self.pool = workers.pool(3, "videoshop")
            self.pool.submit(self._read_banner, card.id)
        return self.banners[card.id]

    def _read_banner(self, game_id: int):
        with contextlib.suppress(Exception):
            picture = open_banner(game_id)
            if picture is not None:
                if len(self.banners) > 60:
                    self.banners = {i: p for i, p in self.banners.items() if i == game_id or p is None}
                self.banners[game_id] = numpy.asarray(shoptv.fill(picture, arcade.BrickRewind.PICTURE, down=0.3))

    def _tv_banners(self, n: int) -> list:
        """A few games for the channel of the shop, the updates first."""
        games = [globals.games[i] for i in list(self.ready) if i in globals.games]
        picked = random.sample(games, min(n, len(games)))
        return [(g.name, im) for g in sorted(picked, key=lambda g: not g.updated) if (im := open_banner(g.id)) is not None]

    @staticmethod
    def _tv_folder(game):
        """Where its animations are: game/ and its archives for Ren'Py, any loose video for the others."""
        from modules import storyindex
        folder = storyindex.game_dir_of(game)
        if folder is None and (exe := installdate._main_exe(game)) is not None:
            folder = exe.parent
        return folder

    def _pick_for_crane(self, n: int) -> list[int]:
        """Installed and not finished; those you never started are more often there."""
        games = [globals.games[i] for i in self.ready if i in globals.games]
        good = [g for g in games if g.installed and not (g.finished and g.finished == g.installed)] or games
        return [g.id for g in sorted(good, key=lambda g: random.random() * (1.0 if g.last_launched.value else 0.35))[:n]]

    def _cage(self) -> list:
        """Boxes of the crane machine, the one it holds included."""
        if self.crane is None or safe_screen():
            return []
        m, out = next(m for m in self.plan.machines if m["kind"] == "crane"), []
        s, c, crane = math.sin(m["yaw"]), math.cos(m["yaw"]), self.crane

        def row(x, y, z, yaw, tilt, roll, game_id):
            if game_id not in self.ready:
                return
            out.append((x * c + z * s + m["x"], y - BOX_H / 2 * crane.SCALE, -x * s + z * c + m["z"], yaw + m["yaw"], crane.SCALE, 0, self.layers[game_id], 0, *self.ready[game_id], 1.0, tilt, roll))
        for b in crane.boxes:
            row(b["x"], b["y"] + 0.012, b["z"], b["yaw"], b["tilt"], b["roll"], b["id"])
        if crane.held is not None:
            b = crane.held_box
            y = crane.TOP - crane.rope - crane.LOW + 0.045 - crane.falling()
            if y > 0.35:
                row(crane.x + math.sin(crane.swing[0]) * crane.rope, y, crane.z + math.sin(crane.swing[1]) * crane.rope, b["yaw"], b["tilt"] * (1 - 0.5 * min(1.0, crane.clock if crane.state == "up" else 1.0)), b["roll"], crane.held)
        return out

    def props(self, now: float) -> list[tuple]:
        """Everything that moves on its own: the claw, the cat."""
        out = []
        for m in self.plan.machines:
            if m["kind"] == "crane" and self.crane is not None:
                crane, base = self.crane, placed(m["x"], 0, m["z"], m["yaw"])
                hang = base @ placed(crane.x, crane.TOP, crane.z, 0, crane.swing[1], -crane.swing[0])
                out.append(("carriage", base @ placed(crane.x, crane.TOP + 0.03, crane.z)))
                rope = numpy.diag((1.0, crane.rope, 1.0, 1.0))
                out.append(("cable", hang @ rope))
                hub = hang @ placed(0, -crane.rope, 0)
                out.append(("hub", hub))
                for i in range(3):
                    out.append(("finger", hub @ placed(0, -0.045, 0, i * math.tau / 3) @ placed(0, 0, 0.014, 0, -0.55 * crane.open + 0.12)))
                out.append(("glass", base))
            elif m["kind"] == "cat":
                x, y, z, yaw = self.plan.cat
                happy = max(0.0, 1 - (now - self.purr) / 4)
                breath = 1 + 0.012 * math.sin(now * (2.2 + 3 * happy))
                base = placed(x, y, z, yaw)
                out.append(("cat_body", base @ numpy.diag((1.0, breath, 1.0, 1.0))))
                # it follows you with its eyes, from time to time it looks elsewhere
                look = math.atan2(self.x - x, self.z - z) - yaw
                look = (look + math.pi) % math.tau - math.pi
                if abs(look) > 1.25 or math.sin(now * 0.21) > 0.55:
                    look = 0.5 * math.sin(now * 0.33)
                self.cat_look = getattr(self, "cat_look", 0.0) + (max(-1.1, min(1.1, look)) - getattr(self, "cat_look", 0.0)) * 0.10
                head = base @ placed(0, 0.118, 0.118, self.cat_look, -0.10 + 0.16 * happy * math.sin(now * 5), 0.10 * math.sin(now * 0.4) + 0.15 * happy)
                out.append(("cat_head", head))
                if now % 5.3 > 0.16 and not happy > 0.15:            # it blinks; it closes its eyes when it is stroked
                    out.append(("cat_eyes", head))
                out.append(("cat_tail", base @ placed(0, 0, 0, 0.10 * math.sin(now * 1.1) + 0.25 * happy * math.sin(now * 3))))
        return out

    def use(self, machine: dict):
        """In front of a machine, ready to play."""
        if machine["kind"] == "cat":
            self.purr = time.monotonic()
            return
        self.focus, self.speed, self.push = machine, [0.0, 0.0], 0.0
        if machine["kind"] == "arcade":
            self.arcades[machine["index"]].play()

    def leave(self):
        """Back in the shop."""
        if self.focus and self.focus["kind"] == "arcade":
            game = self.arcades[self.focus["index"]]
            best, key = prefs()["shop_best"], shopprops.ARCADES[self.focus["index"]][0]
            if game.best > best.get(key, 0):
                best[key] = game.best
                installdate.save_prefs()
            game.leave()
        self.last_focus, self.focus = self.focus, None

    def watch(self, game):
        """Its tape in the television."""
        self.tv.insert(game)
        self.put_back()
        self.focus = next(m for m in self.plan.machines if m["kind"] == "tv")

    def machines(self, dt: float, now: float, keys, steer: float | None) -> bool:
        """One moment of the machines. keys: of who plays. steer: place of the mouse on the screen, 0..1. True: something moved."""
        near = self.z < LOBBY + 2.5 or math.cos(self.yaw) < 0.3
        playing = self.focus if self.zoom > 0.6 else None
        moved = False
        for i, game in enumerate(self.arcades):
            mine = bool(playing and playing["kind"] == "arcade" and playing["index"] == i)
            if not near and not mine:
                continue
            self.late[i] += dt
            if mine:
                if steer is not None and hasattr(game, "paddle"):
                    game.paddle = max(game.wide / 2 + 2, min(arcade.WIDTH - game.wide / 2 - 2, steer * arcade.WIDTH))
                game.step(dt, keys)
            elif self.late[i] >= 1 / 25:
                game.step(min(0.08, self.late[i]))
            else:
                continue
            self.late[i] = 0.0
            pixels = game.picture()
            self.painter.screen(i, pixels)
            self.glow[i] = tuple(float(c) for c in (pixels[::6, ::6].reshape(-1, 3).mean(axis=0) / 255) ** 1.6)
            moved = True
        if self.crane is None and (len(self.ready) >= 12 or (self.ready and not self.missing)):
            self.crane = arcade.Crane(self._pick_for_crane)
            moved = True
        if self.crane is not None:
            mine = bool(playing and playing["kind"] == "crane")
            if mine or self.crane.moving():
                self.crane.step(dt, keys if mine and keys else arcade.Keys())
                moved = True
            if self.crane.caught is not None:
                caught, self.crane.caught = self.crane.caught, None
                m = next(m for m in self.plan.machines if m["kind"] == "crane")
                s, c = math.sin(m["yaw"]), math.cos(m["yaw"])
                self.leave()
                self.take_game(caught, (0.27 * c + 0.52 * s + m["x"], 0.42, -0.27 * s + 0.52 * c + m["z"], m["yaw"], -1.2, arcade.Crane.SCALE), "The machine has chosen your evening:")
        if near and (frame := self.tv.take()) is not None:
            self.painter.television(frame)
            self.glow[-1] = tuple(float(c) for c in (frame[::32, ::32].reshape(-1, 3).mean(axis=0) / 255) ** 1.5)
            moved = True
        want = 1.0 if self.tv.game else 0.25
        self.tape += (want - self.tape) * min(1.0, dt * 4)
        return moved

    # ---- hand ----------------------------------------------------------
    def take(self, index: int):
        x, y, z, yaw, scale = self.where[index]
        self.take_game(self.ids[index], (x, y + BOX_H / 2 * scale, z, yaw + self.askew[index][0], 0.0, scale), index=index)

    def take_game(self, game_id, start: tuple, note="", index=-1):
        """start: where the box comes from: middle, yaw, tilt, scale."""
        game = globals.games.get(game_id)
        if game is None or safe_screen():
            return
        self.taken = {"game": game, "index": index, "since": time.monotonic(), "turn": 0.0, "side": 0, "tilt": 0.0, "pictures": None, "leaving": None,
                      "colour": self.ready.get(game.id, (0.3, 0.3, 0.4)), "start": start, "note": note}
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

    def hand_matrix(self, arrival: float, turn: float, tilt: float, aspect: float) -> numpy.ndarray:
        """The box between its place in the shop (0) and the hand (1), seen from the eye: x right, y up, z ahead."""
        k = ease(arrival)
        eye, yaw, pitch, fov = self.pose()
        x, y, z, box_yaw, box_tilt, scale = self.taken["start"]
        f = numpy.array([math.sin(yaw) * math.cos(pitch), math.sin(pitch), math.cos(yaw) * math.cos(pitch)])
        r = numpy.array([math.cos(yaw), 0.0, -math.sin(yaw)])
        axes = numpy.stack((r, numpy.cross(f, r), f))
        start = axes @ (numpy.array((x, y, z)) - eye)
        start[2] = max(0.05, start[2]) * math.tan(math.radians(fov) / 2) / math.tan(math.radians(HAND_FOV) / 2)      # the lens changes on the way
        end = numpy.array((-0.085 * aspect / 1.6, 0.0, 0.72))
        here = placed(0, 0, 0, math.pi + turn, 0.0)[:3, :3]
        lean = placed(0, 0, 0, 0, tilt)[:3, :3]
        m = numpy.eye(4)
        m[:3, :3] = between(axes @ placed(0, 0, 0, box_yaw, box_tilt)[:3, :3], lean @ here, k) * (scale + (1 - scale) * k)
        m[:3, 3] = start * (1 - k) + end * k + numpy.array((0, 0.035 * math.sin(k * math.pi), 0))
        centre = numpy.eye(4)
        centre[1, 3] = -BOX_H / 2
        return m @ centre

    # ---- visit ---------------------------------------------------------
    def go(self, x: float, z: float, yaw: float):
        self.going = (x, z, yaw)

    def pose(self) -> tuple:
        """(eye, yaw, pitch, field of view): walking, or in front of a machine, or on the way."""
        eye = numpy.array((self.x, EYE + 0.013 * math.sin(self.walked * 4.2), self.z))
        machine = self.focus or getattr(self, "last_focus", None)
        if self.zoom <= 0 or not machine:
            return eye, self.yaw, self.pitch, FOV
        k = ease(self.zoom)
        x, y, z, yaw, pitch, fov = machine["view"]
        turn = (yaw - self.yaw + math.pi) % math.tau - math.pi
        return eye * (1 - k) + numpy.array((x, y, z)) * k, self.yaw + turn * k, self.pitch * (1 - k) + pitch * k, FOV * (1 - k) + fov * k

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
            x, z = self.x, self.z
            self.x, self.z = self.plan.walk(x, z, s * step + c * self.speed[1] * dt, c * step - s * self.speed[1] * dt)
            self.walked += math.hypot(self.x - x, self.z - z)
        if self.going:
            self.fade = min(1.0, self.fade + dt * 6)
            if self.fade >= 1.0:
                self.x, self.z, self.yaw = self.going
                self.pitch, self.going, self.speed = -0.05, None, [0.0, 0.0]
        elif self.fade > 0:
            self.fade = max(0.0, self.fade - dt * 4)
        zoom = self.zoom
        self.zoom = min(1.0, self.zoom + dt / 0.75) if self.focus else max(0.0, self.zoom - dt / 0.55)
        # boxes come out on a spring
        target = numpy.zeros(len(self.out))
        if self.hover >= 0:
            target[self.hover] = 1.0
        if self.spring is None or len(self.spring) != len(self.out):
            self.spring = numpy.zeros(len(self.out))
        busy = (numpy.abs(self.out - target) > 0.004) | (numpy.abs(self.spring) > 0.03)
        if busy.any():
            for _ in range(2):
                self.spring += ((target - self.out) * 260 - self.spring * 19) * dt / 2
                self.out += self.spring * dt / 2
        self.out[~busy], self.spring[~busy] = target[~busy], 0.0
        return bool(forward or sideways or turn or any(self.speed) or self.push or self.going or self.fade > 0 or zoom != self.zoom or busy.any())

    def look_at(self, u: float, v: float, aspect: float) -> int:
        """Box under the mouse, -1 if there is none within reach. self.pointed: the machine, or None."""
        eye = numpy.array([self.x, EYE, self.z])
        direction = ray(eye, self.yaw, self.pitch, aspect, u, v)
        index, far = first_hit(eye, direction, self.low, self.high)
        machine, close = first_hit(eye, direction, self.machine_low, self.machine_high)
        _, wall = first_hit(eye, direction, self.wall_low, self.wall_high)
        self.pointed = self.plan.machines[machine] if machine >= 0 and close < min(far, 6.5) and close <= wall + 0.05 else None
        if self.pointed or index < 0 or far > 6.5 or self.ids[index] is None or close < far:
            return -1
        return index if far <= wall + 0.05 else -1

    def spots(self, now: float) -> list[tuple]:
        """Coloured lights: screens, neons. (x, y, z, reach, red, green, blue)."""
        plan, out = self.plan, []
        for m in plan.machines:
            if m["kind"] == "cat":
                continue
            nx, nz = math.sin(m["yaw"]), math.cos(m["yaw"])
            if m["kind"] == "arcade":
                one, two = (tuple((c / 255) ** 2.2 for c in colour) for colour in shopprops.ARCADES[m["index"]][2:])
                r, g, b = (0.10 * p + 0.04 * q + 1.1 * s for p, q, s in zip(one, two, self.glow[m["index"]]))
                out.append((m["x"] + nx * 0.62, 1.42, m["z"] + nz * 0.62, 2.4, r, g, b))
            elif m["kind"] == "crane":
                out.append((m["x"] + nx * 0.20, 1.50, m["z"] + nz * 0.20, 2.2, 0.36, 0.20, 0.30))
                out.append((m["x"] + nx * 0.75, 1.75, m["z"] + nz * 0.75, 2.0, 0.22, 0.05, 0.16))
            else:
                r, g, b = (1.5 * c for c in self.glow[-1])
                out.append((m["x"] + nx * 0.75, 1.20, m["z"] + nz * 0.75, 3.6, r, g, b))
        far = plan.length - 0.5
        out.append((plan.width / 2, 2.5, far, 4.0, 0.55, 0.06, 0.26))
        for x, colour in ((0.35, (0.30, 0.05, 0.17)), (plan.width - 0.35, (0.05, 0.20, 0.30))):
            out.append((x, 2.55, 2.4, 3.2, *colour))
        out.append((plan.width / 2, 2.2, 4.9, 2.2, 0.16, 0.035, 0.008))
        return out

    def scene(self, now: float) -> dict:
        """What the painter needs for one picture."""
        plan = self.plan
        eye, yaw, pitch, fov = self.pose()
        if now - self.street[0] > 30 or not self.street[0]:
            self.street = (now, outdoors(time.time()))
        since = now - (self.opened if self.opened is not None else now - 99)
        power = []
        for i in range(len(plan.aisles)):           # the lamps start one after the other, as tubes do
            t = since - 0.25 - 0.22 * i
            k = 0.0 if t < 0 else (1.0 if math.sin(t * 61 + i) > 0.1 else 0.15) * 0.7 if t < 0.45 else min(1.0, 0.75 + (t - 0.45) * 0.6)
            if i == len(plan.aisles) - 1 and now % 41 < 0.5:
                k *= 0.55 + 0.45 * (math.sin(now * 70) > 0)
            power.append(k)
        return {"eye": eye, "yaw": yaw, "pitch": pitch, "fov": fov, "room": (plan.width, plan.length, CEILING, TILES), "rows": plan.aisles, "power": power,
                "spots": self.spots(now), "outside": self.street[1], "now": now % 3600, "boxes": self.boxes(), "props": self.props(now), "tape": self.tape,
                "shiny": eye[2] < TILES + 1.5 or math.cos(yaw) < 0.45}


def band(games: list, updated: list) -> numpy.ndarray:
    """What the luminous band says, in lamps."""
    parts = [f"{len(games)} TAPES ON THE SHELVES"]
    if updated:
        parts.append(f"{len(updated)} NEW VERSIONS ON THE COUNTER")
    new = sum(1 for g in games if not g.last_launched.value)
    if new:
        parts.append(f"{new} NEVER PLAYED")
    started = [g for g in games if g.last_launched.value and not g.finished and g.installed]
    if started and not safe_screen():
        late = min(started, key=lambda g: g.last_launched.value)
        days = int((time.time() - late.last_launched.value) / 86400)
        if days > 30:
            parts.append(f"LATE FEE: {arcade.plain(late.name)[:30]}, {days} DAYS")
    parts += ["BE KIND, REWIND", "TRY THE CRANE MACHINE"]
    width, height = shopgl.TICKER_SIZE
    text = "   *   ".join(parts) + "   *   "
    text = (text * 9)[:max(len(text), width // 12 // len(text) * len(text))][:width // 12]
    dots = arcade.word(text).repeat(2, 0).repeat(2, 1)
    out = numpy.zeros((height, width), dtype=numpy.uint8)
    out[1:15, :min(width, dots.shape[1])] = dots[:, :width] * 255
    return out


def tv_pictures(game) -> list:
    """For a game whose files cannot be read: its banner and the pictures of its thread."""
    banner = open_banner(game.id, big=True)
    return [*([banner] if banner is not None else []), *back_pictures(game)]


def shortcuts_of(game) -> str:
    """Keys that this version adds to the game, or why there are none."""
    return installdate.shortcuts(game)[0]


def small_print(game) -> list[tuple]:
    version = game.version + (f"  (yours: {game.installed})" if game.installed and game.installed != game.version else "")
    tags = ", ".join(getattr(tag, "text", tag.name) for tag in game.tags[:12])
    rating = f"{game.score:.1f}  ({game.votes} votes)" + (f"   yours: {game.rating} / 5" if game.rating else "")
    return [("Studio", game.developer or "?"), ("Version", version), ("Genre", tags or "?"), ("Rating", rating),
            ("Played", game.playtime_display or "not yet"), ("Last time", game.last_launched.display or "never"),
            *([("In game", keys)] if (keys := shortcuts_of(game)) != "?" else [])]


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


def _due(now: float) -> bool:
    """Nobody does anything: the screens, the cat and the street still move, at a quieter pace."""
    gui = globals.gui
    if not shop.painter or not prefs()["shop_alive"] or globals.popup_stack or (gui and not getattr(gui, "focused", True)):
        return False
    return now - shop.painted >= (1 / 30 if shop.painter.full else 1 / 15)


def needs_redraw() -> bool:
    """GUI draw condition: someone walks, a box moves, covers arrive, a machine plays."""
    now = time.monotonic()
    return bool(shop and active() and not shop.error and now - shop.seen < 2 and (shop.moving or shop.done or shop.running or shop.focus or _due(now)))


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
    p = prefs()
    if shop.painter is None:
        shop.painter = shopgl.Painter(p["shop_drawing"] != "light")
        shop.opened = now
    _choose_drawing(shop, p)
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
    shop.hovered = (hovered or held or bool(shop.focus and not globals.popup_stack)) and not imgui.is_popup_open("###videoshop_menu")
    io, taken, focus = imgui.get_io(), shop.taken, shop.focus
    mx, my = imgui.get_mouse_pos()
    u, v = (mx - left) / width, (my - top) / height
    aspect = width / height

    # keyboard: places of the keys, so ZQSD on a French keyboard
    forward = sideways = turn = 0.0
    down = lambda *keys: float(any(imgui.is_key_down(k) for k in keys))
    tap = lambda *keys: any(imgui.is_key_pressed(k) for k in keys)
    keys, back = None, False
    if shop.hovered:
        gui.input_chars.clear()
        back = tap(glfw.KEY_ESCAPE, glfw.KEY_BACKSPACE)
        ahead, behind, to_left, to_right = down(glfw.KEY_W, glfw.KEY_UP), down(glfw.KEY_S, glfw.KEY_DOWN), down(glfw.KEY_A, glfw.KEY_LEFT), down(glfw.KEY_D, glfw.KEY_RIGHT)
        if taken:
            if back:
                shop.put_back()
        elif focus:
            keys = arcade.Keys(bool(to_left), bool(to_right), bool(ahead), bool(behind), bool(down(glfw.KEY_SPACE, glfw.KEY_ENTER)) or held, tap(glfw.KEY_SPACE, glfw.KEY_ENTER))
            if back or (focus["kind"] == "tv" and (ahead or behind or to_left or to_right)):
                shop.leave()
        else:
            forward, sideways = ahead - behind, down(glfw.KEY_D) - down(glfw.KEY_A)
            turn = down(glfw.KEY_RIGHT) - down(glfw.KEY_LEFT)
            if io.mouse_wheel:
                shop.push = max(-3.0, min(3.0, shop.push + io.mouse_wheel * 0.6))

    # mouse
    play = None
    clicked = False
    if hovered and (imgui.is_mouse_clicked(0) or imgui.is_mouse_clicked(1)):
        shop.press = (mx, my, 0 if imgui.is_mouse_clicked(0) else 1, now, False)
        if keys and imgui.is_mouse_clicked(0):
            keys.hit = True
    if shop.press:
        x0, y0, button, since, dragged = shop.press
        dragged = dragged or abs(mx - x0) + abs(my - y0) > 5
        shop.press = (x0, y0, button, since, dragged)
        if imgui.is_mouse_down(button):
            if dragged and (io.mouse_delta.x or io.mouse_delta.y):
                if taken:
                    taken["turn"] += io.mouse_delta.x * 0.009
                    taken["tilt"] = max(-0.6, min(0.6, taken["tilt"] + io.mouse_delta.y * 0.005))
                elif not focus:
                    shop.yaw -= io.mouse_delta.x * 0.0032
                    shop.pitch = max(-1.1, min(0.8, shop.pitch + io.mouse_delta.y * 0.0032))
                shop.dirty = True
        else:
            shop.press = None
            clicked = not dragged and hovered
            if dragged and taken:
                taken["side"] = round(taken["turn"] / math.pi)      # the side nearest to where the hand let it
            if clicked and button == 1 and not taken and not focus and shop.hover >= 0:
                shop.menu, clicked = shop.ids[shop.hover], False
                imgui.open_popup("###videoshop_menu")
            elif button == 1:
                if clicked and focus:
                    shop.leave()
                clicked = False
    pointed, machine = -1, None
    if hovered and not taken and not focus and shop.zoom <= 0 and not (shop.press and shop.press[4]):
        pointed = shop.look_at(u, v, aspect)
        machine = shop.pointed
    shop.pointed = machine
    if pointed != shop.hover:
        shop.hover, shop.dirty = pointed, True
    if clicked and not taken and machine:
        shop.use(machine)
    elif clicked and not taken and shop.hover >= 0:
        shop.take(shop.hover)
        taken = shop.taken
    elif clicked and taken and now - taken["since"] < 0.45:
        play = taken["game"]                                    # double click: straight to the game
        shop.put_back()
    elif clicked and taken and taken["pictures"]:
        taken["side"] += 1                                      # turn it over

    moving = shop.visit(dt, forward, sideways, turn, bool(down(glfw.KEY_LEFT_SHIFT, glfw.KEY_RIGHT_SHIFT)))
    steer = None
    if shop.focus and shop.focus["kind"] == "arcade" and hovered and io.mouse_delta.x:
        far, fov = 0.68, shop.focus["view"][5]
        steer = (u - 0.5) * (2 * far * math.tan(math.radians(fov) / 2) * aspect) / 0.57 + 0.5
    shop.dirty |= shop.machines(dt, now, keys, steer)
    taken = shop.taken                                          # the crane may have given one
    hand = None
    if taken:
        arrival = taken.get("arrival", 0.0) + (-dt / (FLIGHT * 0.75) if taken["leaving"] else dt / FLIGHT)
        arrival = taken["arrival"] = max(0.0, min(1.0, arrival))
        if isinstance(taken["pictures"], list):                 # just printed
            for layer, levels in enumerate(taken["pictures"]):
                shop.painter.put(shop.painter.hand, layer, COVER_BIG, levels)
            taken["printed"] = bool(taken["pictures"])
            taken["pictures"] = True
        wish = taken["side"] * math.pi
        if not (shop.press and shop.press[4]):
            taken["turn"] += (wish - taken["turn"]) * min(1.0, dt * 7) if abs(wish - taken["turn"]) > 0.002 else 0.0
            taken["tilt"] *= 1 - min(1.0, dt * 5)
        sway = (0.16 * (u - 0.35) if hovered else 0.0, 0.10 * (v - 0.5) if hovered else 0.0)
        draft = None if taken.get("printed") else shop.layers[taken["game"].id] if taken["game"].id in shop.ready else -1
        hand = {"matrix": shop.hand_matrix(arrival, taken["turn"] - sway[0], taken["tilt"] + sway[1], aspect), "fov": HAND_FOV, "colour": taken["colour"],
                "draft": draft, "dark": shopgl.BEHIND * ease(arrival)}
        moving = True if arrival < 1 or taken["leaving"] or not taken["pictures"] or abs(taken["turn"] - wish) > 0.002 or abs(taken["tilt"]) > 0.002 else moving
        shop.dirty = True
        if taken["leaving"] and arrival <= 0:
            shop.taken = taken = hand = None
    if shop.opened is not None and now - shop.opened < 3 or now - shop.purr < 4:
        moving = True
    shop.moving = moving
    scale = max(1.0, float(io.display_fb_scale[0]) if io.display_fb_scale else 1.0)
    size = (int(width * scale), int(height * scale))
    if size != shop.painter.size:
        shop.painter.resize(*size)
        shop.dirty = True
    if shop.dirty or moving or _due(now):
        shop.painter.draw(shop.scene(now), hand, shop.fade)
        shop.dirty, shop.painted = False, now
    picture = imgui.get_window_draw_list()
    picture.add_image(shop.painter.texture, (left, top), (left + width, top + height), (0, 1), (1, 0))
    _overlay(gui, shop, imgui, icons, ids, left, top, width, height, hovered)
    if play is not None:
        _play(play)


SLOW = 26.0                                         # milliseconds of the graphics card for one picture: too much for the full drawing


def _choose_drawing(shop: Shop, p: dict):
    """Full drawing, unless this PC takes too long for it or you chose the light one."""
    painter, wish = shop.painter, p["shop_drawing"]
    if wish == "auto":
        if painter.full and len(painter.cost) >= 15 and sorted(painter.cost)[len(painter.cost) // 2] > SLOW:
            _log(f"{sorted(painter.cost)[len(painter.cost) // 2]:.0f} ms a picture: light drawing from now on")
            painter.full, painter.cost, shop.dirty = False, [], True
    elif painter.full != (wish == "full"):
        painter.full, painter.cost, shop.dirty = wish == "full", [], True


def _play(game):
    from modules import callbacks
    callbacks.launch_game(game)


MACHINE_TEXT = {
    "crane": ("Tape Catcher", "Let the crane choose what you play tonight"),
    "tv": ("Television", "Take a box, then \"Watch the tape\""),
    "cat": ("Rewind", "The cat of the shop"),
}


def _told_of(machine: dict, shop: Shop) -> tuple:
    if machine["kind"] == "arcade":
        game = shop.arcades[machine["index"]]
        return game.title.title(), {"brick": "Break the wall: one of your games is behind it", "snake": "Every tape makes the snake longer",
                                    "shoot": "Shoot down the games you never started"}[shopprops.ARCADES[machine["index"]][0]] + (f"\nRecord: {game.best}" if game.best else "")
    return MACHINE_TEXT[machine["kind"]]


def _overlay(gui, shop: Shop, imgui, icons, ids, left, top, width, height, hovered):
    """What is written on the picture, and the buttons."""
    pad, taken, focus = gui.scaled(10), shop.taken, shop.focus
    paper = imgui.get_window_draw_list()
    white = imgui.get_color_u32_rgba(1, 1, 1, 0.92)

    def note(lines, middle, bottom):
        """Words on a dark strip."""
        line = imgui.get_text_line_height_with_spacing()
        w = max(imgui.calc_text_size(t).x for t in lines)
        y = bottom - line * len(lines) - pad
        paper.add_rect_filled(middle - w / 2 - pad, y, middle + w / 2 + pad, bottom, imgui.get_color_u32_rgba(0, 0, 0, 0.66), rounding=gui.scaled(6))
        for i, text in enumerate(lines):
            paper.add_text(middle - imgui.calc_text_size(text).x / 2, y + pad * 0.6 + i * line, white, text)
        return y
    if not taken and not focus:
        _corner(gui, shop, imgui, icons, left, top, width, pad)
        p = prefs()
        if p["shop_help"]:
            lines = ("Walk: arrows or WASD / ZQSD, or the mouse wheel (Shift: faster)", "Look around: drag with the mouse",
                     "Click: take a box, use a machine.  Double click: play.  Right click: menu", "Keep the mouse out of the picture to type a search")
            w, line = max(imgui.calc_text_size(t).x for t in lines), imgui.get_text_line_height_with_spacing()
            x, y = left + pad, top + height - pad * 2 - line * (len(lines) + 1)
            paper.add_rect_filled(x, y, x + w + pad * 2, top + height - pad, imgui.get_color_u32_rgba(0, 0, 0, 0.62), rounding=gui.scaled(6))
            for i, text in enumerate(lines):
                paper.add_text(x + pad, y + pad * 0.7 + i * line, white, text)
            imgui.set_cursor_screen_pos((x + pad, y + pad * 0.5 + len(lines) * line))
            if imgui.small_button("Got it###videoshop_help"):
                p["shop_help"] = False
                installdate.save_prefs()
        if hovered and not (shop.press and shop.press[4]):
            if shop.hover >= 0 and (game := globals.games.get(shop.ids[shop.hover])):
                gui.hovered_game = game
                imgui.begin_tooltip()
                imgui.text(game.name)
                imgui.text_disabled("  ".join(t for t in (game.version, game.developer, game.playtime_display) if t))
                imgui.end_tooltip()
            elif shop.pointed:
                name, told = _told_of(shop.pointed, shop)
                imgui.begin_tooltip()
                imgui.text(name)
                imgui.text_disabled(told)
                imgui.end_tooltip()
        if not ids:
            note(["No game in this tab, or none matches the search: the shelves are empty."], left + width / 2, top + height * 0.5)
    elif focus and not taken:
        _at_machine(gui, shop, imgui, icons, note, left, top, width, height, pad)
    elif taken and not taken["leaving"] and taken.get("arrival", 0) > 0.55:
        game = taken["game"]
        gui.hovered_game = game
        x, w = left + width * 0.66, max(gui.scaled(150), min(gui.scaled(240), width * 0.30))
        y = top + height * 0.5 - gui.scaled(130)
        imgui.set_cursor_screen_pos((x, y))
        imgui.push_text_wrap_pos(x - left + w + pad)
        imgui.push_style_var(imgui.STYLE_FRAME_PADDING, (gui.scaled(14), gui.scaled(8)))
        imgui.begin_group()
        if taken["note"]:
            imgui.push_style_color(imgui.COLOR_TEXT, 1.0, 0.80, 0.25)
            imgui.text_wrapped(taken["note"])
            imgui.pop_style_color()
        imgui.push_font(imgui.fonts.big)
        imgui.text_wrapped(game.name)
        imgui.pop_font()
        imgui.text_disabled("  ".join(t for t in (game.version, game.developer) if t))
        imgui.dummy(0, gui.scaled(6))
        gui.draw_game_play_button(game, f"{icons.play} Play###videoshop_play")
        if imgui.button(f"{icons.television_play} Watch the tape###videoshop_watch"):
            shop.watch(game)
        if imgui.is_item_hovered():
            imgui.set_tooltip("Its animations on the television of the shop, else its pictures.")
        if imgui.button(f"{icons.rotate_3d_variant} Turn it over###videoshop_turn"):
            taken["side"] += 1
        if imgui.button(f"{icons.information_outline} More about it###videoshop_info"):
            utils.push_popup(gui.draw_game_info_popup, game, list(ids))
        if imgui.button(f"{icons.keyboard_backspace} Put it back###videoshop_back"):
            shop.put_back()
        imgui.end_group()
        imgui.pop_style_var()
        imgui.pop_text_wrap_pos()
    _hearts(gui, shop, imgui, icons, paper, left, top, width, height)
    if imgui.begin_popup("###videoshop_menu"):
        if game := globals.games.get(shop.menu):
            gui.draw_game_context_menu(game)
        imgui.end_popup()


def _corner(gui, shop: Shop, imgui, icons, left, top, width, pad):
    """Top right: where to go, and how the shop is drawn."""
    p, box = prefs(), gui.scaled(210)
    names = [name for name, *_ in shop.plan.stops]
    side = imgui.get_frame_height()
    imgui.set_cursor_screen_pos((left + width - box - pad * 1.5 - side, top + pad))
    imgui.set_next_item_width(box)
    changed, index = imgui.combo("###videoshop_go", 0, ["Go to...", *(n.title() if n.isupper() else n for n in names)])
    if changed and index:
        shop.go(*shop.plan.stops[index - 1][1:])
    imgui.set_cursor_screen_pos((left + width - side - pad, top + pad))
    if imgui.button(f"{icons.cog}###videoshop_cog", side, side):
        imgui.open_popup("###videoshop_cog_popup")
    if imgui.begin_popup("###videoshop_cog_popup"):
        for key, text in (("auto", "Drawing: automatic"), ("full", "Drawing: full (reflections, soft shadows, glow)"), ("light", "Drawing: light (for a small graphics card)")):
            if imgui.radio_button(f"{text}###videoshop_{key}", p["shop_drawing"] == key):
                p["shop_drawing"], shop.dirty = key, True
                installdate.save_prefs()
        cost = shop.painter.cost
        imgui.text_disabled(f"Now: {'full' if shop.painter.full else 'light'}" + (f", {sorted(cost)[len(cost) // 2]:.1f} ms a picture" if cost else ""))
        imgui.separator()
        changed, value = imgui.checkbox("The shop lives when you do nothing (screens, cat, street)###videoshop_alive", p["shop_alive"])
        if changed:
            p["shop_alive"] = value
            installdate.save_prefs()
        changed, value = imgui.checkbox("Show the keys###videoshop_keys", p["shop_help"])
        if changed:
            p["shop_help"] = value
            installdate.save_prefs()
        imgui.end_popup()


def _at_machine(gui, shop: Shop, imgui, icons, note, left, top, width, height, pad):
    """In front of a machine: what to press, and the way out."""
    focus = shop.focus
    imgui.push_style_var(imgui.STYLE_FRAME_PADDING, (gui.scaled(12), gui.scaled(7)))
    imgui.set_cursor_screen_pos((left + pad, top + pad))
    if imgui.button(f"{icons.keyboard_backspace} Back to the shop (Esc)###videoshop_leave"):
        shop.leave()
    middle, bottom = left + width / 2, top + height - pad
    offer = None
    if focus["kind"] == "arcade":
        game = shop.arcades[focus["index"]]
        note([game.help + "     Esc: leave"], middle, bottom)
        if game.won and game.played:
            offer = game.won
    elif focus["kind"] == "crane":
        if shop.crane is None:
            note(["The crane machine is being filled..."], middle, bottom)
        else:
            tried = f"     {shop.crane.tries} tries" if shop.crane.tries > 1 else ""
            note(["Arrows or WASD / ZQSD: move the claw     Space or click: let it down" + tried], middle, bottom)
    elif shop.tv.game:
        y = note([shop.tv.game.name, shop.tv.say], middle, bottom)
        imgui.set_cursor_screen_pos((middle - gui.scaled(105), y - gui.scaled(44)))
        if imgui.button(f"{icons.eject} Take it out###videoshop_eject"):
            shop.tv.insert(None)
        imgui.same_line()
        gui.draw_game_play_button(shop.tv.game, f"{icons.play} Play###videoshop_tv_play") if shop.tv.game else None
    else:
        note(["No tape inside. Take a box on a shelf, then \"Watch the tape\"."], middle, bottom)
    if offer is not None:
        text = f"{icons.hand_okay} Take this box"
        imgui.set_cursor_screen_pos((middle - imgui.calc_text_size(text).x / 2 - gui.scaled(12), bottom - gui.scaled(88)))
        if imgui.button(f"{text}###videoshop_won"):
            x, z, yaw = focus["x"], focus["z"], focus["yaw"]
            shop.leave()
            shop.take_game(offer.id, (x + math.sin(yaw) * 0.12, 1.29, z + math.cos(yaw) * 0.12, yaw, 0.0, 0.5), "It was behind the wall:")
    imgui.pop_style_var()


def _hearts(gui, shop: Shop, imgui, icons, paper, left, top, width, height):
    """The cat was stroked."""
    since = time.monotonic() - shop.purr
    if since > 4:
        return
    eye, yaw, pitch, fov = shop.pose()
    view, proj = view_matrices(eye, yaw, pitch, width / height, fov)
    x, y, z, _ = shop.plan.cat
    for i in range(4):
        t = (since - i * 0.35) / 1.9
        if not 0 < t < 1:
            continue
        spot = proj @ view @ numpy.array((x + 0.05 * math.sin(i * 2.4 + t * 5), y + 0.26 + 0.32 * t, z + 0.06 * math.cos(i * 1.7), 1.0))
        if spot[3] > 0.1:
            at = left + (spot[0] / spot[3] * 0.5 + 0.5) * width, top + (0.5 - spot[1] / spot[3] * 0.5) * height
            paper.add_text(*at, imgui.get_color_u32_rgba(1.0, 0.30, 0.50, 1 - t * t), icons.heart)
    if since < 2.5:
        spot = proj @ view @ numpy.array((x, y + 0.30, z, 1.0))
        if spot[3] > 0.1:
            text = "Prrrrrr..."
            paper.add_text(left + (spot[0] / spot[3] * 0.5 + 0.5) * width + gui.scaled(22), top + (0.5 - spot[1] / spot[3] * 0.5) * height, imgui.get_color_u32_rgba(1, 1, 1, 1 - since / 2.5), text)
