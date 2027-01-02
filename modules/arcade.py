"""
Arcade machines of the video shop (modules/videoshop.py): three small games made of the library, and the crane machine.

- Brick Rewind: the wall hides the banner of one of your games, break it to see which one.
- Tape Eater: the snake grows with every tape it eats.
- Backlog Attack: the games you never started come down, in rows.
- Crane: the box you catch is the game of tonight.

Each screen is a plain numpy picture (WIDTH x HEIGHT, RGB). Nobody plays: the machines play by themselves, as in a real arcade.
No window, no graphics card, no clock of their own here: step(seconds, keys), then picture().
"""
import collections
import dataclasses
import math
import random
import unicodedata

import numpy

WIDTH, HEIGHT = 224, 168

_FONT = {                                       # 5 columns of 7 dots, the top one in the lowest bit
    "!": "00005F0000", "%": "2313086462", "&": "3649552250", "'": "0005030000", "(": "001C224100", ")": "0041221C00", "*": "082A1C2A08",
    "+": "08083E0808", ",": "0050300000", "-": "0808080808", ".": "0060600000", "/": "2010080402", "0": "3E5149453E", "1": "00427F4000",
    "2": "4261514946", "3": "2141454B31", "4": "1814127F10", "5": "2745454539", "6": "3C4A494930", "7": "0171090503", "8": "3649494936",
    "9": "064949291E", ":": "0036360000", "?": "0201510906", "A": "7E1111117E", "B": "7F49494936", "C": "3E41414122", "D": "7F4141221C",
    "E": "7F49494941", "F": "7F09090101", "G": "3E41415132", "H": "7F0808087F", "I": "00417F4100", "J": "2040413F01", "K": "7F08142241",
    "L": "7F40404040", "M": "7F0204027F", "N": "7F0408107F", "O": "3E4141413E", "P": "7F09090906", "Q": "3E4151215E", "R": "7F09192946",
    "S": "4649494931", "T": "01017F0101", "U": "3F4040403F", "V": "1F2040201F", "W": "7F2018207F", "X": "6314081463", "Y": "0304780403",
    "Z": "6151494543", ">": "4122140800", "<": "0814224100", "=": "1414141414",
}
GLYPHS = {char: numpy.array([[int(code[i * 2:i * 2 + 2], 16) >> row & 1 for i in range(5)] for row in range(7)], dtype=bool) for char, code in _FONT.items()}
_words: dict[str, numpy.ndarray] = {}


def plain(text: str) -> str:
    """Capital letters that the machines know."""
    text = "".join(c for c in unicodedata.normalize("NFD", text or "") if unicodedata.category(c) != "Mn").upper().replace("’", "'")
    return " ".join("".join(c if c in GLYPHS else " " for c in text).split())


def word(text: str) -> numpy.ndarray:
    """Dots of a line of text, 7 high, 6 a letter."""
    dots = _words.get(text)
    if dots is None:
        dots = numpy.zeros((7, max(1, len(text) * 6 - 1)), dtype=bool)
        for i, char in enumerate(text):
            if char in GLYPHS:
                dots[:, i * 6:i * 6 + 5] = GLYPHS[char]
        if len(_words) > 600:
            _words.clear()
        _words[text] = dots
    return dots


@dataclasses.dataclass
class Keys:
    left: bool = False
    right: bool = False
    up: bool = False
    down: bool = False
    fire: bool = False                          # held
    hit: bool = False                           # just pressed


@dataclasses.dataclass
class Card:
    """A game of the library, as the machines see it."""
    id: int
    name: str
    colour: tuple                               # of its cover, 0..255
    icon: numpy.ndarray | None = None           # 16 x 16 x 3, its cover in very small
    new: bool = False                           # never started


class Screen:
    """Picture with what the machines of the time could draw."""

    def __init__(self):
        self.pixels = numpy.zeros((HEIGHT, WIDTH, 3), dtype=numpy.uint8)

    def clear(self, colour=(0, 0, 0)):
        self.pixels[:] = colour

    def rect(self, x, y, w, h, colour):
        x0, y0, x1, y1 = max(0, int(x)), max(0, int(y)), min(WIDTH, int(x + w)), min(HEIGHT, int(y + h))
        if x1 > x0 and y1 > y0:
            self.pixels[y0:y1, x0:x1] = colour

    def stamp(self, x, y, picture, mask=None):
        """picture: h x w x 3, or a colour with its mask."""
        x, y = int(x), int(y)
        h, w = (mask if mask is not None else picture).shape[:2]
        x0, y0, x1, y1 = max(0, x), max(0, y), min(WIDTH, x + w), min(HEIGHT, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        part = (slice(y0 - y, y1 - y), slice(x0 - x, x1 - x))
        place = self.pixels[y0:y1, x0:x1]
        if mask is None:
            place[:] = picture[part]
        elif isinstance(picture, tuple):
            place[mask[part]] = picture
        else:
            place[mask[part]] = picture[part][mask[part]]

    def text(self, x, y, text, colour=(255, 255, 255), middle=False, big=1, shade=(0, 0, 0)):
        dots = word(text)
        if big > 1:
            dots = dots.repeat(big, 0).repeat(big, 1)
        if middle:
            x -= dots.shape[1] / 2
        if shade is not None:
            self.stamp(x + 1, y + 1, shade, dots)
        self.stamp(x, y, tuple(colour), dots)


class Machine:
    """What the three games have in common."""
    title = ""
    colour = (255, 255, 255)
    help = ""

    def __init__(self, cards, picture_of=lambda card: None, best=0, seed=None):
        """cards: () -> [Card]; picture_of(card): its banner in PICTURE size once it is ready, None before."""
        self.cards, self.picture_of, self.best = cards, picture_of, best
        self.rng = random.Random(seed)
        self.screen = Screen()
        self.played = False                     # by someone
        self.over = 0.0                         # seconds since the game is over, 0 = still on
        self.score, self.lives, self.clock = 0, 3, 0.0
        self.won: Card | None = None            # a game that the machine has just shown
        self.record = False
        self.begin()

    def play(self):
        """Someone puts a coin in."""
        self.played = True
        self.begin()

    def leave(self):
        if self.played:
            self.played = False
            self.begin()

    def begin(self):
        self.score, self.lives, self.over, self.clock, self.record, self.won = 0, 3, 0.0, 0.0, False, None
        self.new()

    def points(self, n: int):
        self.score += n
        if self.played and self.score > self.best:
            self.best, self.record = self.score, True

    def lose(self):
        self.lives -= 1
        if self.lives <= 0:
            self.over = 0.001

    def step(self, dt: float, keys: Keys | None = None):
        self.clock += dt
        keys = keys if self.played and keys else Keys()
        if self.over:
            self.over += dt
            if (self.played and keys.hit and self.over > 0.6) or (not self.played and self.over > 3):
                self.begin()
            return
        self.move(dt, keys if self.played else self.think())

    def picture(self) -> numpy.ndarray:
        s = self.screen
        self.show()
        s.rect(0, 0, WIDTH, 11, (0, 0, 0))
        s.text(3, 2, f"{self.score:05d}", (255, 255, 255))
        s.text(WIDTH / 2, 2, f"HI {max(self.best, 0):05d}", (255, 80, 80), middle=True)
        for i in range(max(0, self.lives - 1)):
            s.rect(WIDTH - 9 - i * 9, 3, 7, 5, self.colour)
            s.rect(WIDTH - 7 - i * 9, 5, 1, 1, (0, 0, 0))
            s.rect(WIDTH - 5 - i * 9, 5, 1, 1, (0, 0, 0))
        if self.over:
            s.rect(40, 62, WIDTH - 80, 44, (0, 0, 0))
            s.text(WIDTH / 2, 68, "GAME OVER", (255, 70, 70), middle=True, big=2)
            s.text(WIDTH / 2, 92, "NEW RECORD!" if self.record else "PRESS SPACE", (255, 230, 80), middle=True)
        elif not self.played and not self.won and self.clock % 1.4 < 0.9:
            s.text(WIDTH / 2, HEIGHT - 46, "CLICK TO PLAY", (255, 255, 255), middle=True)
        return s.pixels

    def card(self) -> Card | None:
        cards = self.cards()
        return self.rng.choice(cards) if cards else None


# ---------------------------------------------------------------------------

class BrickRewind(Machine):
    title, colour, help = "BRICK REWIND", (255, 64, 120), "Left / Right (or the mouse): move     Space: launch the ball"
    COLS, ROWS, BW, BH, X, Y = 10, 8, 20, 11, 12, 16
    PICTURE = (200, 88)

    def new(self):
        self.level, self.sparks = 1, []
        self.wall()

    def wall(self):
        self.hidden, self.image = self.card(), None
        self.bricks = numpy.ones((self.ROWS, self.COLS), dtype=bool)
        self.tints = None
        self.paddle, self.wide = WIDTH / 2, 36
        self.won, self.shown = None, 0.0
        self.serve()

    def serve(self):
        self.held, self.ball, self.way, self.trail = 0.0, [self.paddle, 150.0], [0.0, 0.0], collections.deque(maxlen=6)
        self.aim = 0.0

    def speed(self) -> float:
        return min(210.0, 118.0 + 12 * self.level + 0.5 * int((~self.bricks).sum()))

    def _look(self):
        """Colours of the bricks: the picture itself, in very big dots. Its main colour until the picture is there."""
        if self.image is None and self.hidden is not None and (image := self.picture_of(self.hidden)) is not None:
            self.image = image
            self.tints = image.reshape(self.ROWS, self.BH, self.COLS, self.BW, 3).mean(axis=(1, 3))
        elif self.tints is None:
            base = numpy.array(self.hidden.colour if self.hidden else (90, 90, 200), dtype=float)
            fade = numpy.linspace(1.25, 0.55, self.ROWS)[:, None, None] * numpy.where((numpy.arange(self.COLS) % 2)[None, :, None], 1.0, 0.85)
            self.tints = numpy.clip(base * fade + 30, 0, 255)

    def think(self) -> Keys:
        target = self.ball[0] + 9 * math.sin(self.clock * 1.7) if self.way[1] > 0 or self.held else WIDTH / 2 + 50 * math.sin(self.clock)
        return Keys(left=target < self.paddle - 3, right=target > self.paddle + 3, fire=True, hit=self.held > 0.7)

    def move(self, dt: float, keys: Keys):
        for spark in self.sparks:
            spark[0] += spark[2] * dt
            spark[1] += spark[3] * dt
            spark[3] += 260 * dt
            spark[4] -= dt
        self.sparks = [s for s in self.sparks if s[4] > 0]
        if self.won:
            self.shown += dt
            if self.shown > (7.0 if self.played else 4.0) or (keys.hit and self.shown > 0.8):
                self.level += 1
                self.wall()
            return
        self.paddle += (keys.right - keys.left) * 190 * dt
        self.paddle = max(self.wide / 2 + 2, min(WIDTH - self.wide / 2 - 2, self.paddle))
        if not any(self.way):
            self.held += dt
            self.ball = [self.paddle + 6 * math.sin(self.clock * 3), 151.0]
            if keys.hit or (not self.played and self.held > 0.7):
                a = (self.ball[0] - self.paddle) * 0.07 + 0.25
                self.way = [math.sin(a), -math.cos(a)]
            return
        left = self.speed() * dt
        while left > 0:
            part = min(2.0, left)
            left -= part
            for axis in (0, 1):
                self.ball[axis] += self.way[axis] * part
                if self._brick(axis):
                    self.ball[axis] -= self.way[axis] * part
                    self.way[axis] = -self.way[axis]
            x, y = self.ball
            if x < 3 or x > WIDTH - 3:
                self.way[0] = abs(self.way[0]) if x < 3 else -abs(self.way[0])
            if y < 14:
                self.way[1] = abs(self.way[1])
            if 153 <= y <= 158 and self.way[1] > 0 and abs(x - self.paddle) < self.wide / 2 + 3:
                a = max(-1.1, min(1.1, (x - self.paddle) / (self.wide / 2) * 1.0))
                self.way = [math.sin(a), -math.cos(a)]
            if y > HEIGHT + 6:
                self.lose()
                if not self.over:
                    self.serve()
                return
            if self.won:
                return
        self.trail.append(tuple(self.ball))

    def _brick(self, axis: int) -> bool:
        x, y = self.ball
        side = math.copysign(2.5, self.way[axis])
        px, py = (x + side, y) if axis == 0 else (x, y + side)
        col, row = int((px - self.X) // self.BW), int((py - self.Y) // self.BH)
        if not (0 <= col < self.COLS and 0 <= row < self.ROWS) or not self.bricks[row, col]:
            return False
        self.bricks[row, col] = False
        self.points(10 * (self.ROWS - row))
        tint = tuple(int(v) for v in self.tints[row, col]) if self.tints is not None else (255, 255, 255)
        for _ in range(7):
            self.sparks.append([self.X + (col + self.rng.random()) * self.BW, self.Y + (row + self.rng.random()) * self.BH,
                                self.rng.uniform(-60, 60), self.rng.uniform(-70, 20), self.rng.uniform(0.25, 0.6), tint])
        # most of it is enough to know the game: the last bricks are no fun
        if self.bricks.sum() <= self.COLS * self.ROWS * 0.12:
            self.bricks[:] = False
            self.points(500)
            self.won, self.shown = self.hidden, 0.0
        return True

    def show(self):
        s = self.screen
        self._look()
        s.clear((10, 6, 24))
        s.pixels[12:, ::16] = (20, 12, 44)
        s.pixels[12::16, :] = (20, 12, 44)
        x, y, (w, h) = self.X, self.Y, self.PICTURE
        if self.image is not None:
            s.stamp(x, y, self.image if self.won else self.image // 4 * 3)
        else:
            s.rect(x, y, w, h, (24, 16, 48))
        for row in range(self.ROWS):
            for col in range(self.COLS):
                if self.bricks[row, col]:
                    bx, by = x + col * self.BW, y + row * self.BH
                    tint = self.tints[row, col]
                    s.rect(bx, by, self.BW, self.BH, (0, 0, 0))
                    s.rect(bx, by, self.BW - 1, self.BH - 1, numpy.minimum(tint * 1.0 + 70, 255))
                    s.rect(bx + 1, by + 1, self.BW - 2, self.BH - 2, tint * 0.55)
                    s.rect(bx + 1, by + 1, self.BW - 3, self.BH - 3, tint)
        for px, py, *_, tint in self.sparks:
            s.rect(px, py, 2, 2, tint)
        if self.won:
            s.rect(0, 108, WIDTH, 40, (0, 0, 0))
            s.text(WIDTH / 2, 113, "IT WAS...", (255, 230, 80), middle=True)
            for i, line in enumerate(fold(plain(self.won.name), 36)[:2]):
                s.text(WIDTH / 2, 125 + i * 10, line, (255, 255, 255), middle=True)
        for i, (px, py) in enumerate(self.trail):
            s.rect(px - 1, py - 1, 3, 3, (40 + 22 * i, 20 + 10 * i, 60 + 18 * i))
        s.rect(self.ball[0] - 2, self.ball[1] - 2, 5, 5, (255, 255, 255))
        left = self.paddle - self.wide / 2
        s.rect(left, 156, self.wide, 7, (255, 64, 120))
        s.rect(left + 1, 157, self.wide - 2, 2, (255, 190, 210))
        s.rect(left, 156, 5, 7, (255, 200, 40))
        s.rect(left + self.wide - 5, 156, 5, 7, (255, 200, 40))


def fold(text: str, width: int) -> list[str]:
    lines = [""]
    for piece in text.split():
        if lines[-1] and len(lines[-1]) + 1 + len(piece) > width:
            lines.append("")
        lines[-1] = f"{lines[-1]} {piece}".strip()[:width]
    return lines


class TapeEater(Machine):
    title, colour, help = "TAPE EATER", (30, 200, 120), "Arrows: turn"
    CELL, COLS, ROWS, TOP = 8, 28, 18, 12

    def new(self):
        self.body = collections.deque([(8 - i, 9) for i in range(4)])
        self.tints = [(40, 220, 120)] * 4
        self.way, self.turns, self.wait = (1, 0), collections.deque(maxlen=2), 0.0
        self.lives, self.eaten, self.said, self.food = 1, None, 0.0, None
        self.drop()

    def drop(self):
        free = [(x, y) for x in range(1, self.COLS - 1) for y in range(1, self.ROWS - 1) if (x, y) not in self.body]
        self.food = (self.rng.choice(free), self.card()) if free else None

    def pace(self) -> float:
        return max(0.055, 0.135 - 0.0022 * len(self.body))

    def think(self) -> Keys:
        """Shortest way to the tape; else the side with the most room."""
        head, blocked = self.body[0], set(list(self.body)[:-1])
        ok = lambda c: 0 <= c[0] < self.COLS and 0 <= c[1] < self.ROWS and c not in blocked
        goal, ways = self.food[0] if self.food else None, ((1, 0), (-1, 0), (0, 1), (0, -1))
        came, todo, found = {head: None}, collections.deque([head]), None
        while todo:
            at = todo.popleft()
            if at == goal:
                found = at
                break
            for dx, dy in ways:
                to = (at[0] + dx, at[1] + dy)
                if to not in came and ok(to):
                    came[to] = at
                    todo.append(to)
        if found:
            while came[found] != head:
                found = came[found]
            way = (found[0] - head[0], found[1] - head[1])
        else:
            way = next((w for w in ways if ok((head[0] + w[0], head[1] + w[1]))), self.way)
        return Keys(left=way == (-1, 0), right=way == (1, 0), up=way == (0, -1), down=way == (0, 1))

    def step(self, dt: float, keys: Keys | None = None):
        if not self.played and not self.over and self.wait - dt > 0:        # nothing to think about yet
            self.clock += dt
            self.wait -= dt
            self.said = max(0.0, self.said - dt)
            return
        super().step(dt, keys)

    def move(self, dt: float, keys: Keys):
        self.said = max(0.0, self.said - dt)
        last = self.turns[-1] if self.turns else self.way
        for held, way in ((keys.left, (-1, 0)), (keys.right, (1, 0)), (keys.up, (0, -1)), (keys.down, (0, 1))):
            if held and way != last and way != (-last[0], -last[1]):
                self.turns.append(way)
                break
        self.wait -= dt
        if self.wait > 0:
            return
        self.wait = self.pace()
        if self.turns:
            way = self.turns.popleft()
            if way != (-self.way[0], -self.way[1]):
                self.way = way
        head = (self.body[0][0] + self.way[0], self.body[0][1] + self.way[1])
        if not (0 <= head[0] < self.COLS and 0 <= head[1] < self.ROWS) or head in list(self.body)[:-1]:
            self.lose()
            return
        self.body.appendleft(head)
        if self.food and head == self.food[0]:
            card = self.food[1]
            self.points(50 + 5 * len(self.body))
            self.tints.append(tuple(min(255, int(c * 1.1 + 45)) for c in card.colour) if card else (255, 200, 60))
            self.eaten, self.said = card, 2.2
            self.drop()
        else:
            self.body.pop()

    def show(self):
        s, c = self.screen, self.CELL
        s.clear((4, 14, 12))
        for y in range(self.ROWS):
            s.pixels[self.TOP + y * c:self.TOP + (y + 1) * c, :] = (6, 20, 17) if y % 2 else (4, 15, 13)
        if self.food:
            (x, y), card = self.food
            tint = tuple(min(255, int(v * 1.1 + 45)) for v in card.colour) if card else (255, 200, 60)
            px, py = x * c - 3, self.TOP + y * c - 3 + round(math.sin(self.clock * 6))
            if card is not None and card.icon is not None:
                s.rect(px - 1, py - 1, 16, 16, (255, 255, 255))
                s.stamp(px, py, card.icon[1:15, 1:15])
            else:
                s.rect(px, py, 14, 10, tint)
                s.rect(px + 2, py + 3, 10, 4, (10, 10, 10))
                s.rect(px + 3, py + 4, 2, 2, (255, 255, 255))
                s.rect(px + 9, py + 4, 2, 2, (255, 255, 255))
        n = len(self.body)
        for i in range(n - 1, -1, -1):
            x, y = self.body[i]
            tint = self.tints[min(i, len(self.tints) - 1)]
            s.rect(x * c, self.TOP + y * c, c, c, tuple(v // 3 for v in tint))
            s.rect(x * c + 1, self.TOP + y * c + 1, c - 2, c - 2, tint)
            if i and i % 2:
                s.rect(x * c + 3, self.TOP + y * c + 3, 2, 2, tuple(v // 4 for v in tint))
        x, y = self.body[0]
        s.rect(x * c, self.TOP + y * c, c, c, (160, 255, 200))
        dx, dy = self.way
        for side in (-2, 2):
            s.rect(x * c + 3 + dx * 2 + dy * side, self.TOP + y * c + 3 + dy * 2 + dx * side, 2, 2, (0, 0, 0))
        s.rect(0, HEIGHT - 12, WIDTH, 12, (0, 0, 0))
        if self.said and self.eaten:
            s.text(WIDTH / 2, HEIGHT - 10, f"YUM: {plain(self.eaten.name)}"[:36], (160, 255, 200), middle=True)
        else:
            s.text(WIDTH / 2, HEIGHT - 10, f"{n} TAPES LONG", (60, 140, 110), middle=True)


class BacklogAttack(Machine):
    title, colour, help = "BACKLOG ATTACK", (110, 100, 255), "Left / Right: move     Space: shoot"
    COLS, ROWS = 8, 4

    def new(self):
        self.ship, self.shots, self.bombs, self.sparks = WIDTH / 2, [], [], []
        self.reload, self.safe, self.level, self.done, self.said = 0.0, 0.0, 0, 0, None
        self.stars = [(self.rng.randrange(WIDTH), self.rng.randrange(12, HEIGHT), self.rng.uniform(6, 34)) for _ in range(46)]
        self.wave()

    def wave(self):
        self.level += 1
        cards = [c for c in self.cards() if c.new] or self.cards()
        picked = self.rng.sample(cards, min(len(cards), self.COLS * self.ROWS)) if cards else []
        self.foes = {}
        for row in range(self.ROWS):
            for col in range(self.COLS):
                self.foes[(row, col)] = picked[(row * self.COLS + col) % len(picked)] if picked else None
        self.x, self.y, self.way, self.beat, self.leg = 14.0, 18.0 + 5 * min(4, self.level - 1), 1, 0.0, False

    def backlog(self) -> int:
        return max(0, sum(c.new for c in self.cards()) - self.done)

    def place(self, key) -> tuple:
        return self.x + key[1] * 23, self.y + key[0] * 21

    def think(self) -> Keys:
        danger = [b for b in self.bombs if abs(b[0] - self.ship) < 11 and b[1] > 95]
        if danger:
            away = 1 if danger[0][0] < self.ship else -1
            if not 16 < self.ship < WIDTH - 16:
                away = 1 if self.ship < 50 else -1
            return Keys(left=away < 0, right=away > 0, fire=True, hit=True)
        if not self.foes:
            return Keys()
        target = min((self.place(k) for k in self.foes), key=lambda p: (-p[1], abs(p[0] + 8 + self.way * 10 - self.ship)))
        goal = target[0] + 8 + self.way * 7
        return Keys(left=goal < self.ship - 2, right=goal > self.ship + 2, fire=True, hit=abs(goal - self.ship) < 12)

    def move(self, dt: float, keys: Keys):
        self.ship = max(10.0, min(WIDTH - 10.0, self.ship + (keys.right - keys.left) * 135 * dt))
        self.reload, self.safe = self.reload - dt, max(0.0, self.safe - dt)
        if (keys.hit or keys.fire) and self.reload <= 0 and len(self.shots) < 3:
            self.shots.append([self.ship, 146.0])
            self.reload = 0.30
        for shot in self.shots:
            shot[1] -= 235 * dt
        for bomb in self.bombs:
            bomb[1] += bomb[2] * dt
        for spark in self.sparks:
            spark[0] += spark[2] * dt
            spark[1] += spark[3] * dt
            spark[4] -= dt
        self.sparks = [s for s in self.sparks if s[4] > 0]
        self.shots = [s for s in self.shots if s[1] > 10]
        self.bombs = [b for b in self.bombs if b[1] < HEIGHT - 8]
        # the row goes sideways by steps, faster when it gets thin
        self.beat += dt
        pace = 0.055 + 0.50 * (len(self.foes) / (self.COLS * self.ROWS)) * max(0.45, 1 - 0.09 * (self.level - 1))
        if self.foes and self.beat >= pace:
            self.beat, self.leg = 0.0, not self.leg
            self.x += 4 * self.way
            edges = [self.place(k)[0] for k in self.foes]
            if min(edges) < 5 or max(edges) + 16 > WIDTH - 5:
                self.way, self.y = -self.way, self.y + 6
                self.x += 4 * self.way
            if self.rng.random() < 0.20 + 0.05 * self.level and len(self.bombs) < 2 + self.level:
                col = self.rng.choice(sorted({k[1] for k in self.foes}))
                px, py = self.place(max(k for k in self.foes if k[1] == col))
                self.bombs.append([px + 8, py + 17, 52 + 9 * self.level])
        for shot in list(self.shots):
            for key in list(self.foes):
                px, py = self.place(key)
                if px - 1 <= shot[0] <= px + 17 and py <= shot[1] <= py + 17:
                    card = self.foes.pop(key)
                    self.shots.remove(shot)
                    self.points(10 * (self.ROWS - key[0]) * self.level)
                    self.done += 1
                    self.said = (card, 1.8)
                    tint = tuple(min(255, int(v * 1.2 + 50)) for v in card.colour) if card else (255, 255, 255)
                    for _ in range(12):
                        a, v = self.rng.random() * math.tau, self.rng.uniform(20, 80)
                        self.sparks.append([px + 8, py + 8, math.cos(a) * v, math.sin(a) * v, self.rng.uniform(0.2, 0.55), tint])
                    break
        if self.said:
            card, t = self.said
            self.said = (card, t - dt) if t > dt else None
        hit = [b for b in self.bombs if abs(b[0] - self.ship) < 9 and 145 < b[1] < 158]
        low = self.foes and max(self.place(k)[1] for k in self.foes) + 16 > 143
        if (hit and not self.safe) or low:
            self.lose()
            self.bombs, self.safe = [], 2.0
            if low and not self.over:
                self.y = 18.0
        if not self.foes:
            self.points(200)
            self.wave()

    def show(self):
        s = self.screen
        s.clear((3, 2, 16))
        for x, y, v in self.stars:
            k = int(60 + v * 5)
            s.rect(x, 12 + (y + self.clock * v) % (HEIGHT - 12), 1, 1 + (v > 24), (k, k, min(255, k + 50)))
        for key, card in self.foes.items():
            px, py = self.place(key)
            py += 1 if self.leg else 0
            tint = tuple(min(255, int(v * 1.2 + 60)) for v in card.colour) if card else (180, 180, 255)
            s.rect(px - 1, py - 1, 18, 18, tint)
            if card is not None and card.icon is not None:
                s.stamp(px, py, card.icon)
            else:
                s.rect(px, py, 16, 16, tuple(v // 3 for v in tint))
                s.rect(px + 3, py + 5, 3, 3, (255, 255, 255))
                s.rect(px + 10, py + 5, 3, 3, (255, 255, 255))
            for foot in (2, 11):                # they walk
                s.rect(px + foot + (1 if self.leg else -1), py + 17, 3, 2, tint)
        for x, y in self.shots:
            s.rect(x - 1, y - 4, 2, 6, (120, 255, 255))
        for x, y, _ in self.bombs:
            s.rect(x - 1 + round(math.sin(y * 0.4)), y - 3, 3, 5, (255, 90, 60))
        for x, y, *_, tint in self.sparks:
            s.rect(x, y, 2, 2, tint)
        if not self.safe or self.clock * 10 % 2 < 1:
            x = self.ship
            s.rect(x - 9, 151, 18, 6, (150, 140, 255))
            s.rect(x - 6, 148, 12, 4, (200, 195, 255))
            s.rect(x - 1, 143, 3, 6, (255, 255, 255))
            s.rect(x - 7, 153, 4, 2, (30, 24, 80))
            s.rect(x + 3, 153, 4, 2, (30, 24, 80))
        s.rect(0, HEIGHT - 9, WIDTH, 9, (0, 0, 0))
        if self.said and self.said[0]:
            s.text(3, HEIGHT - 8, plain(self.said[0].name)[:22], (255, 160, 130), shade=None)
        text = f"BACKLOG {self.backlog()}"
        s.text(WIDTH - 2 - len(text) * 6, HEIGHT - 8, text, (150, 140, 255), shade=None)


GAMES = {"brick": BrickRewind, "snake": TapeEater, "shoot": BacklogAttack}


# ---------------------------------------------------------------------------
# Crane machine, in metres, in the axes of the machine
# ---------------------------------------------------------------------------

class Crane:
    """Boxes in a glass cage. The claw takes the nearest one under it, if there is one."""
    HALF, FLOOR, TOP, HOLE, SCALE = 0.34, 0.86, 1.60, (0.28, 0.29), 0.44
    SPEED, LOW = 0.34, 0.215

    def __init__(self, pick, seed=None):
        """pick(n) -> ids of the games to put inside."""
        self.pick, self.rng = pick, random.Random(seed)
        self.x, self.z = self.HOLE
        self.rope, self.open, self.state, self.clock, self.swing = 0.06, 1.0, "idle", 0.0, [0.0, 0.0, 0.0, 0.0]
        self.held: int | None = None
        self.caught: int | None = None                  # game that has just come out, taken by the shop
        self.tries = 0
        self.boxes: list[dict] = []
        self.fill()

    def fill(self):
        ids = list(self.pick(26))
        self.boxes = []
        for i, game_id in enumerate(ids):
            for _ in range(40):
                x, z = self.rng.uniform(-0.33, 0.33), self.rng.uniform(-0.31, 0.33)
                if not (x > 0.06 and z > 0.06) and all(math.hypot(x - b["x"], z - b["z"]) > 0.085 for b in self.boxes):
                    break
            else:
                continue
            level = sum(math.hypot(x - b["x"], z - b["z"]) < 0.13 for b in self.boxes)
            self.boxes.append({"id": game_id, "x": x, "z": z, "y": self.FLOOR + 0.004 + 0.021 * min(level, 3), "yaw": self.rng.uniform(-3.1, 3.1),
                               "tilt": -math.pi / 2 + self.rng.uniform(0.05, 0.50) * (1 + 0.4 * min(level, 2)), "roll": self.rng.uniform(-0.15, 0.15)})

    @property
    def busy(self) -> bool:
        return self.state != "idle"

    def press(self):
        if self.state == "idle":
            self.state, self.clock = "down", 0.0

    def floor_under(self) -> float:
        """Length of rope that brings the fingers to the boxes."""
        near = [b["y"] for b in self.boxes if math.hypot(b["x"] - self.x, b["z"] - self.z) < 0.10]
        return self.TOP - (max(near) if near else self.FLOOR) - self.LOW + 0.035

    def step(self, dt: float, keys: Keys):
        self.clock += dt
        before = (self.x, self.z)
        if self.state == "idle":
            self.x = max(-self.HALF + 0.03, min(self.HALF - 0.03, self.x + (keys.left - keys.right) * self.SPEED * dt))
            self.z = max(-self.HALF + 0.03, min(self.HALF - 0.03, self.z + (keys.down - keys.up) * self.SPEED * dt))
            if keys.hit:
                self.press()
        elif self.state == "down":
            self.rope = min(self.floor_under(), self.rope + 0.52 * dt)
            if self.rope >= self.floor_under():
                self.state, self.clock = "grab", 0.0
        elif self.state == "grab":
            self.open = max(0.0, 1.0 - self.clock / 0.45)
            if self.clock > 0.6:
                near = sorted((math.hypot(b["x"] - self.x, b["z"] - self.z), i) for i, b in enumerate(self.boxes))
                if near and near[0][0] < 0.105:
                    box = self.boxes.pop(near[0][1])
                    self.held, self.held_box = box["id"], box
                self.state, self.clock = "up", 0.0
        elif self.state == "up":
            self.rope = max(0.06, self.rope - 0.40 * dt)
            if self.rope <= 0.06:
                self.state, self.clock = "back", 0.0
        elif self.state == "back":
            hx, hz = self.HOLE
            far = math.hypot(hx - self.x, hz - self.z)
            step = self.SPEED * 1.1 * dt
            if far <= step:
                self.x, self.z = hx, hz
                self.state, self.clock = "let", 0.0
            else:
                self.x += (hx - self.x) / far * step
                self.z += (hz - self.z) / far * step
        elif self.state == "let":
            self.open = min(1.0, self.clock / 0.35)
            if self.clock > (0.95 if self.held is not None else 0.5):
                self.tries += 1
                self.caught, self.held = self.held, None
                self.state, self.clock = "idle", 0.0
                if len(self.boxes) < 8:
                    self.fill()
        # the claw swings behind its carriage
        for i, moved in enumerate((self.x - before[0], self.z - before[1])):
            pull = -moved / max(dt, 1e-4)
            angle, speed = self.swing[i], self.swing[i + 2]
            speed += (-62 * angle - 2.6 * speed + pull * 4.2 * (speed * pull >= 0 or abs(angle) < 0.16)) * dt
            self.swing[i], self.swing[i + 2] = max(-0.3, min(0.3, angle + speed * dt)), speed

    def falling(self) -> float:
        """How far the box has fallen in the hole."""
        return max(0.0, self.clock - 0.15) ** 2 * 3.2 if self.state == "let" else 0.0

    def moving(self) -> bool:
        return self.busy or any(abs(v) > 0.002 for v in self.swing)
