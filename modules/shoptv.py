"""
Television of the video shop (modules/videoshop.py). With a tape in: the animations of the game, else its pictures.
Without: what a shop shows all day, test card and "now on tape".

A thread reads and prepares the pictures (SIZE, RGB); the window only takes the last one. It stops by itself when nobody looks.
"""
import contextlib
import io
import random
import threading
import time

import numpy

from modules import (
    globals,
    toygen,
)

LOG_PREFIX = "[ShopTV]"
SIZE = (512, 384)
CLIP, STILL = 7.0, 4.5                          # seconds of an animation, of a picture
MAX_CLIPS = 24
MIN_VIDEO, MIN_PICTURE = 40_000, 90_000         # bytes: smaller ones are buttons and details


def _log(msg: str):
    print(f"{LOG_PREFIX} {msg}")


def _font(size: int, text=""):
    from PIL import ImageFont
    name = "NotoSans-Regular*.ttf" if any(ord(c) > 0x24f for c in text) else "Karla-Bold*.ttf"
    return ImageFont.truetype(str(next((globals.self_path / "resources" / "fonts").glob(name))), size)


def fill(picture, size=SIZE, zoom=1.0, across=0.5, down=0.35):
    """The part of this picture that fills the screen."""
    from PIL import Image
    w, h = picture.size
    scale = max(size[0] / w, size[1] / h) * zoom
    cw, ch = size[0] / scale, size[1] / scale
    x, y = (w - cw) * across, (h - ch) * down
    return picture.resize(size, Image.BILINEAR, box=(x, y, x + cw, y + ch))


def whole(picture, size=SIZE):
    """All of a wide picture, on a blurred copy of itself."""
    from PIL import Image, ImageEnhance, ImageFilter
    back = ImageEnhance.Brightness(fill(picture, (size[0] // 8, size[1] // 8)).filter(ImageFilter.GaussianBlur(3)).resize(size, Image.BILINEAR)).enhance(0.45)
    w, h = picture.size
    scale = min(size[0] / w, size[1] / h)
    small = picture.resize((max(1, round(w * scale)), max(1, round(h * scale))), Image.LANCZOS)
    back.paste(small, ((size[0] - small.width) // 2, (size[1] - small.height) // 2))
    return back


def test_card(text: str):
    from PIL import Image, ImageDraw
    im = Image.new("RGB", SIZE, (16, 16, 20))
    d = ImageDraw.Draw(im)
    w, h = SIZE
    bars = ((192, 192, 192), (192, 192, 0), (0, 192, 192), (0, 192, 0), (192, 0, 192), (192, 0, 0), (0, 0, 192))
    for i, c in enumerate(bars):
        d.rectangle((i * w / 7, 0, (i + 1) * w / 7, h * 0.66), fill=c)
        d.rectangle((i * w / 7, h * 0.66, (i + 1) * w / 7, h * 0.74), fill=bars[6 - i] if i % 2 == 0 else (12, 12, 16))
    font = _font(40)
    d.rectangle((w * 0.14, h * 0.30, w * 0.86, h * 0.47), fill=(8, 8, 12))
    d.text(((w - d.textlength(text, font=font)) / 2, h * 0.385 - 25), text, font=font, fill=(240, 240, 240))
    return im


class Television:
    def __init__(self, banners, media_of, pictures_of):
        """banners(n) -> [(name, PIL picture)] of some games; media_of(game) -> game folder or None; pictures_of(game) -> [PIL pictures]."""
        self.banners, self.media_of, self.pictures_of = banners, media_of, pictures_of
        self.lock = threading.Lock()
        self.frame: numpy.ndarray | None = None
        self.serial = self.shown = 0
        self.looked = 0.0                       # last time the window took a picture
        self.game, self.change = None, 0        # the tape inside
        self.thread: threading.Thread | None = None
        self.blank = False                      # Library tools > Safe screen
        self.say = ""
        self.since = 0.0

    # ---- window ---------------------------------------------------------
    def insert(self, game):
        """A tape, or None to take it out."""
        if game is not self.game:
            self.game, self.change, self.since = game, self.change + 1, time.monotonic()
            self.say = "Reading the tape..." if game else ""

    def take(self):
        """New picture since the last time, or None."""
        self.looked = time.monotonic()
        if self.thread is None or not self.thread.is_alive():
            self.thread = threading.Thread(target=self._run, name="videoshop-tv", daemon=True)
            self.thread.start()
        with self.lock:
            if self.serial == self.shown:
                return None
            self.shown = self.serial
            return self.frame

    # ---- thread ----------------------------------------------------------
    def _watched(self, change: int) -> bool:
        return change == self.change and time.monotonic() - self.looked < 3

    def _show(self, picture):
        pixels = picture if isinstance(picture, numpy.ndarray) else numpy.asarray(picture, dtype=numpy.uint8)
        with self.lock:
            self.frame, self.serial = pixels, self.serial + 1

    def _wait(self, until: float, change: int) -> bool:
        while (left := until - time.monotonic()) > 0:
            if not self._watched(change):
                return False
            time.sleep(min(0.05, left))
        return self._watched(change)

    def _run(self):
        while time.monotonic() - self.looked < 3:
            change, game = self.change, self.game
            try:
                if game is None or self.blank:
                    self._shop_channel(change)
                else:
                    self._tape(game, change)
            except Exception as exc:
                _log(f"{game.name if game else 'shop'}: {exc!r}")
                self._show(test_card("TRACKING..."))
                self._wait(time.monotonic() + 3, change)

    def _shop_channel(self, change: int):
        while self._watched(change):
            self._show(test_card("F95 VIDEO"))
            if not self._wait(time.monotonic() + 5, change):
                return
            for name, picture in ([] if self.blank else self.banners(6)):
                if not self._still(picture, change, name):
                    return

    def _still(self, picture, change: int, caption="") -> bool:
        """A picture, slowly travelled. False when it is time to do something else."""
        from PIL import Image, ImageDraw
        start, wide = time.monotonic(), picture.width / max(1, picture.height)
        if wide > 1.9:                          # banners have their name on them: whole
            base = whole(picture, (SIZE[0] * 5 // 4, SIZE[1] * 5 // 4))
        else:
            base = fill(picture, (SIZE[0] * 5 // 4, SIZE[1] * 5 // 4))
        label = None
        if caption:
            text = caption[:34]
            font = _font(26, text)
            w = int(font.getlength(text)) + 28
            label = Image.new("RGB", (w, 42), (214, 30, 110))
            ImageDraw.Draw(label).text((14, 5), text, font=font, fill=(255, 255, 255))
        way = random.choice((-1, 1))
        while (t := (time.monotonic() - start) / STILL) < 1:
            k = 0.5 + way * (t - 0.5)
            im = fill(base, zoom=1.02 + 0.10 * k, across=k, down=0.5)
            if label:
                im.paste(label, (24, SIZE[1] - 76))
            self._show(im)
            if not self._wait(time.monotonic() + 1 / 15, change):
                return False
        return True

    def _tape(self, game, change: int):
        """Blue screen, then the game, again and again."""
        from PIL import Image, ImageDraw
        im = Image.new("RGB", SIZE, (16, 30, 190))
        d = ImageDraw.Draw(im)
        d.text((34, 26), "PLAY  >", font=_font(38), fill=(235, 235, 235))
        d.text((34, SIZE[1] - 72), game.name[:28], font=_font(30, game.name), fill=(235, 235, 235))
        self._show(im)
        folder = self.media_of(game)
        videos, pictures = [], []
        if folder is not None:
            videos = [v for v in toygen.list_videos(folder) if v.size >= MIN_VIDEO and not v.key.startswith(("gui/", "audio/"))]
            if not videos:
                pictures = self._pictures(folder)
        stills = [] if videos or pictures else list(self.pictures_of(game))
        if not self._wait(time.monotonic() + 1.2, change):
            return
        if not (videos or pictures or stills):
            self._show(test_card("BLANK TAPE"))
            self.say = "Nothing to show on this tape"
            self._wait(time.monotonic() + 60, change)
            return
        self.say = f"{len(videos)} animations" if videos else f"{len(pictures)} pictures" if pictures else "Pictures of its thread"
        failed = 0
        while self._watched(change):
            chosen = sorted(random.sample(range(len(videos or pictures or stills)), min(MAX_CLIPS, len(videos or pictures or stills))))
            for i in chosen:
                try:
                    if videos:
                        go_on = self._clip(videos[i], change)
                    else:
                        go_on = self._still(pictures[i]() if pictures else stills[i], change)
                    failed = 0
                except Exception as exc:
                    _log(f"{game.name}: {exc!r}")
                    failed += 1
                    go_on = self._watched(change)
                    if failed > 8:
                        self._show(test_card("BAD TAPE"))
                        self._wait(time.monotonic() + 20, change)
                        return
                if not go_on:
                    return

    @staticmethod
    def _pictures(folder) -> list:
        """Big pictures of a game without animations, read one by one when their turn comes."""
        from PIL import Image
        from modules import remaster
        found = []
        for media in remaster.list_images(folder):
            size = media.entry[1] if media.entry else 0
            if not media.entry:
                with contextlib.suppress(OSError):
                    size = media.path.stat().st_size
            if size >= MIN_PICTURE and not media.key.lower().startswith("gui/"):
                found.append(media)

        def read(media):
            def go():
                with Image.open(io.BytesIO(media.read())) as im:
                    return im.convert("RGB")
            return go
        return [read(m) for m in found]

    def _clip(self, video, change: int) -> bool:
        """Some seconds of an animation, at its own speed; a short one is played again."""
        import av
        start, end = time.monotonic(), time.monotonic() + CLIP
        with toygen.open_video(video) as source:
            while time.monotonic() < end:
                if hasattr(source, "seek"):
                    source.seek(0)
                began, first, count, last = time.monotonic(), None, 0, -1.0
                with av.open(source if hasattr(source, "read") else str(source)) as container:
                    if not container.streams.video:
                        raise ValueError("no picture in it")
                    stream = container.streams.video[0]
                    stream.thread_type = "AUTO"
                    stream.codec_context.thread_count = 2
                    for frame in container.decode(stream):
                        at = float(frame.pts * stream.time_base) if frame.pts is not None else count / 30
                        first = at if first is None else first
                        at -= first
                        count += 1
                        if at - last < 1 / 31:                  # 60 pictures a second are not needed here
                            continue
                        last = at
                        w, h = frame.width, frame.height
                        if began + at < time.monotonic() - 0.15:
                            continue                            # late: this one is left out
                        scale = max(SIZE[0] / w, SIZE[1] / h)
                        tw, th = max(SIZE[0], round(w * scale)) // 2 * 2, max(SIZE[1], round(h * scale)) // 2 * 2
                        pixels = frame.reformat(width=tw, height=th, format="rgb24").to_ndarray()
                        x, y = (tw - SIZE[0]) // 2, int((th - SIZE[1]) * 0.4)
                        if not self._wait(began + at, change):
                            return False
                        self._show(pixels[y:y + SIZE[1], x:x + SIZE[0]].copy())
                        if time.monotonic() > end:
                            return True
                if count < 2:                                   # a still picture in a video
                    return self._wait(min(end, start + STILL), change)
        return self._watched(change)
