"""
The screen as a window, in Ren'Py games: Shift+W in the game, and the picture follows your head, seen by the webcam.

Two parts:
 - here: the webcam is read by the ffmpeg shipped with F95Checker, a tiny face detector (YuNet, 320 KB, ONNX Runtime, on the
   processor) finds the eyes, and the place of the head goes to the game 30 times per second, by a local message (UDP,
   127.0.0.1). The webcam is on only while a game asks for it: it stops 3 seconds after the last game.
   The pictures stay in memory, one at a time. Nothing is recorded, nothing leaves the PC.
 - in the game (SCRIPT, part of the Ren'Py preferences file): the picture is drawn with depth, as if it was behind the screen.
   Games with 3D & living pictures (modules/depth.py) use their depth maps, the others a simple relief. Ren'Py 7.4 or newer.

Messages, text: game -> F95Checker  "F95HEAD 1" (every second: I am listening), "F95HEAD C" (sit here: this is the middle),
"F95HEAD 0" (stop). F95Checker -> game  "P x y z" (x right, y up, -1..1 around the middle; z: nearer > 1) or "S reason".
"""
import contextlib
import functools
import math
import os
import pathlib
import re
import socket
import subprocess
import sys
import threading
import time

from modules import (
    globals,
    installdate,
    toygen,
)

LOG_PREFIX = "[Head]"
DEFAULT_AMP = 5.0               # % of the picture width the background moves, to one side (installdate.RENPY_PREFS_DEFAULT)
AMPS = (2.0, 9.0)
WIDTH, HEIGHT = 320, 240        # of the webcam pictures looked at
HELD = 3.0                      # seconds without news from the game: the webcam stops
REASONS = {
    "starting": "the webcam is starting",
    "nocamera": "no webcam found",
    "busy": "the webcam does not answer (used by another program?)",
    "noface": "your face is not seen",
    "missing": "this F95Checker has no ffmpeg or ONNX Runtime",
}


def _log(msg: str):
    print(f"{LOG_PREFIX} {msg}")


def _no_window() -> dict:
    return dict(creationflags=subprocess.CREATE_NO_WINDOW) if os.name == "nt" else {}


# ---------------------------------------------------------------------------
# Webcams
# ---------------------------------------------------------------------------

def parse_cameras(text: str) -> list[str]:
    """Names of the video devices in the answer of 'ffmpeg -list_devices true -f dshow -i dummy'."""
    out, video = [], False
    for line in text.splitlines():
        if "DirectShow video devices" in line:          # ffmpeg 4 and older: two lists
            video = True
        elif "DirectShow audio devices" in line:
            video = False
        elif (m := re.search(r'\]\s+"(.+)"(?:\s+\((video|audio|none)[^)]*\))?\s*$', line)) and "Alternative name" not in line:
            if m.group(2) == "video" or (m.group(2) is None and video):
                out.append(m.group(1))
    return list(dict.fromkeys(out))


_cameras: tuple[float, list[str]] = (float("-inf"), [])


def cameras(again=False) -> list[str]:
    """Blocking. Webcams of this PC (names on Windows, /dev/video* on Linux)."""
    global _cameras
    if not again and time.monotonic() - _cameras[0] < 30:
        return _cameras[1]
    found = []
    if os.name == "nt":
        if ffmpeg := toygen.find_ffmpeg():
            with contextlib.suppress(Exception):
                proc = subprocess.run([ffmpeg, "-hide_banner", "-list_devices", "true", "-f", "dshow", "-i", "dummy"],
                                      capture_output=True, timeout=15, stdin=subprocess.DEVNULL, **_no_window())
                found = parse_cameras(proc.stderr.decode("utf-8", "replace"))
    elif sys.platform.startswith("linux"):
        found = sorted(str(p) for p in pathlib.Path("/dev").glob("video*"))
    _cameras = (time.monotonic(), found)
    return found


def chosen_camera(found: list[str]) -> str:
    """The one of the settings if it is there, else the first real one (virtual cameras last)."""
    wanted = installdate.prefs().get("head_camera", "")
    if wanted in found:
        return wanted
    real = [name for name in found if not re.search(r"virtual|obs|droidcam|snap camera|nvidia broadcast", name, re.IGNORECASE)]
    return (real or found or [""])[0]


def capture_command(ffmpeg: str, camera: str, plain=False) -> list[str]:
    """plain: without asking for a size and a speed, for the webcams that refuse them."""
    asked = [] if plain else ["-video_size", "640x480", "-framerate", "30"]
    if os.name == "nt":
        source = ["-f", "dshow", "-rtbufsize", "8M", *asked, "-i", f"video={camera}"]
    elif sys.platform == "darwin":
        source = ["-f", "avfoundation", "-framerate", "30", "-i", camera or "0"]
    else:
        source = ["-f", "v4l2", *asked, "-i", camera]
    fit = f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=decrease:flags=area,pad={WIDTH}:{HEIGHT}:-1:-1"
    return [ffmpeg, "-hide_banner", "-loglevel", "error", "-fflags", "nobuffer", "-flags", "low_delay", *source,
            "-an", "-vf", fit, "-pix_fmt", "bgr24", "-f", "rawvideo", "-"]


# ---------------------------------------------------------------------------
# Face
# ---------------------------------------------------------------------------

def model_path() -> pathlib.Path:
    return globals.self_path / "resources" / "face" / "yunet_n.onnx"


@functools.lru_cache(maxsize=4)
def _grid(rows: int, cols: int):
    import numpy
    y, x = numpy.mgrid[0:rows, 0:cols]
    return x.ravel().astype(numpy.float32), y.ravel().astype(numpy.float32)


def decode_faces(outputs: dict, height: int, width: int, least=0.6) -> list[tuple]:
    """YuNet's answer -> [(score, x, y, w, h, eyes' x, eyes' y)], best first, in pixels."""
    import numpy
    faces = []
    for stride in (8, 16, 32):
        x, y = _grid(height // stride, width // stride)
        score = numpy.sqrt(numpy.clip(outputs[f"cls_{stride}"].ravel(), 0, 1) * numpy.clip(outputs[f"obj_{stride}"].ravel(), 0, 1))
        for i in numpy.nonzero(score >= least)[0]:
            box, points = outputs[f"bbox_{stride}"][0, i], outputs[f"kps_{stride}"][0, i]
            w, h = math.exp(min(8.0, box[2])) * stride, math.exp(min(8.0, box[3])) * stride
            cx, cy = (x[i] + box[0]) * stride, (y[i] + box[1]) * stride
            faces.append((float(score[i]), float(cx - w / 2), float(cy - h / 2), float(w), float(h),
                          float((x[i] + (points[0] + points[2]) / 2) * stride), float((y[i] + (points[1] + points[3]) / 2) * stride)))
    return sorted(faces, reverse=True)


class Finder:
    def __init__(self):
        import onnxruntime
        options = onnxruntime.SessionOptions()
        options.log_severity_level = 3
        options.intra_op_num_threads = 2
        options.add_session_config_entry("session.intra_op.allow_spinning", "0")        # 2 cores would stay busy for nothing
        self.session = onnxruntime.InferenceSession(str(model_path()), sess_options=options, providers=["CPUExecutionProvider"])
        self.names = [o.name for o in self.session.get_outputs()]
        self.last = None

    def __call__(self, picture):
        """BGR picture (numpy, HEIGHT x WIDTH x 3) -> (x, y, size) of the head, 0..1 of the picture, None if there is none."""
        import numpy
        height = -(-HEIGHT // 32) * 32
        padded = numpy.zeros((height, WIDTH, 3), dtype=numpy.float32)
        padded[:HEIGHT] = picture
        outputs = dict(zip(self.names, self.session.run(None, {"input": padded.transpose(2, 0, 1)[None]})))
        faces = decode_faces(outputs, height, WIDTH)
        if not faces:
            self.last = None
            return None

        def worth(face):
            score, x, y, w, h, ex, ey = face
            far = math.hypot(ex - self.last[0], ey - self.last[1]) / WIDTH if self.last else 0
            return score + h / HEIGHT - 2 * far                 # the nearest person, and always the same one
        score, x, y, w, h, ex, ey = max(faces, key=worth)
        near = [f for f in faces if abs(f[5] - ex) < w * .3 and abs(f[6] - ey) < h * .3]        # several answers for one face
        total = sum(f[0] for f in near)
        ex, ey, h = (sum(f[0] * f[k] for f in near) / total for k in (5, 6, 4))
        self.last = (ex, ey)
        return ex / WIDTH, ey / HEIGHT, h / HEIGHT


class Smooth:
    """One Euro filter: no trembling when the head is still, no delay when it moves."""

    def __init__(self, still=1.1, quick=9.0):
        self.still, self.quick = still, quick
        self.value = self.speed = None

    def __call__(self, value: float, dt: float) -> float:
        if self.value is None:
            self.value, self.speed = value, 0.0
            return value
        dt = min(0.2, max(0.001, dt))

        def share(cut):
            return 1.0 - math.exp(-2.0 * math.pi * cut * dt)
        self.speed += (((value - self.value) / dt) - self.speed) * share(1.0)
        self.value += (value - self.value) * share(self.still + self.quick * abs(self.speed))
        return self.value


class Head:
    """Places seen by the webcam -> what the game gets: -1..1 around the place where you sit."""
    REACH = 0.22                # share of the webcam picture from the middle to -1 / 1

    def __init__(self):
        self.centre()

    def centre(self):
        self.middle = None
        self.first = []
        self.filters = [Smooth(), Smooth(), Smooth(0.5, 2.0)]

    def __call__(self, seen, dt: float):
        x, y, size = seen
        x = 1.0 - x                                                 # the webcam looks at you: your right is its left
        if self.middle is None:
            self.first.append((x, y, size))
            if len(self.first) < 8:
                return 0.0, 0.0, 1.0
            self.middle = [sorted(v)[len(v) // 2] for v in zip(*self.first)]
        for i, (value, slow) in enumerate(((x, 60.0), (y, 40.0), (size, 30.0))):       # you sit differently: the middle follows, slowly
            self.middle[i] += (value - self.middle[i]) * min(1.0, dt / slow)
        mx, my, ms = self.middle
        out = ((x - mx) / self.REACH, (my - y) / self.REACH, size / max(ms, 0.01))
        x, y, z = (f(v, dt) for f, v in zip(self.filters, out))
        return max(-1.5, min(1.5, x)), max(-1.5, min(1.5, y)), max(0.5, min(2.0, z))


# ---------------------------------------------------------------------------
# Webcam thread, and the games listening
# ---------------------------------------------------------------------------

class Tracker:
    def __init__(self):
        self.listeners: dict[tuple, float] = {}             # address of a game -> last time it asked
        self.lock = threading.Lock()
        self.thread: threading.Thread | None = None
        self.sock: socket.socket | None = None
        self.head = Head()
        self.status = ""                                    # key of REASONS, "" when a face is followed
        self.place = (0.0, 0.0, 1.0)
        self.seen = None                                    # where the face is in the webcam's picture (settings)
        self.per_second = 0.0
        self.trying = 0.0                                   # "Try" of the settings: until
        self.camera = ""

    def wanted(self) -> bool:
        now = time.monotonic()
        with self.lock:
            for address, asked in list(self.listeners.items()):
                if now - asked > HELD:
                    del self.listeners[address]
            return bool(self.listeners) or now < self.trying

    def hold(self, seconds: float):
        """The settings want to show it for a while."""
        self.trying = time.monotonic() + seconds
        self._run()

    def message(self, data: bytes, address: tuple):
        if not data.startswith(b"F95HEAD ") or not installdate.renpy_prefs().get("window3d", True):
            return
        order = data[8:9]
        if order == b"0":
            with self.lock:
                self.listeners.pop(address, None)
            return
        if order == b"C":
            self.head.centre()
        elif order != b"1":
            return
        with self.lock:
            self.listeners[address] = time.monotonic()
        if not self._run():
            self._say(f"S {self.status or 'starting'}" if self.status else None)

    def _run(self) -> bool:
        with self.lock:
            if self.thread and self.thread.is_alive():
                return False
            self.status = "starting"
            self.thread = threading.Thread(target=self._work, name="headtrack", daemon=True)
            self.thread.start()
        self._say("S starting")
        return True

    def _say(self, text: str | None):
        if not text or self.sock is None:
            return
        with self.lock:
            addresses = list(self.listeners)
        for address in addresses:
            with contextlib.suppress(OSError):
                self.sock.sendto(text.encode("ascii"), address)

    def _fail(self, reason: str):
        self.status = reason
        _log(REASONS[reason])
        end = time.monotonic() + 2                          # said several times: a message can be lost
        while time.monotonic() < end and self.wanted():
            self._say(f"S {reason}")
            time.sleep(0.4)
        with self.lock:
            self.listeners.clear()
        self.trying = 0.0

    def _work(self):
        ffmpeg = toygen.find_ffmpeg()
        try:
            finder = Finder()
        except Exception as exc:
            _log(f"face detector: {exc!r}")
            return self._fail("missing")
        if not ffmpeg:
            return self._fail("missing")
        self.camera = chosen_camera(cameras(again=True))
        if not self.camera and sys.platform != "darwin":
            return self._fail("nocamera")
        self.head.centre()
        for plain in (False, True):
            if self._watch(capture_command(ffmpeg, self.camera, plain), finder):
                break
        else:
            return self._fail("busy")
        self.status, self.seen, self.per_second = "", None, 0.0
        _log("webcam off")

    def _watch(self, command: list[str], finder) -> bool:
        """Follows the head until nobody wants it any more. False: no picture came."""
        import numpy
        size = WIDTH * HEIGHT * 3
        proc = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **_no_window())
        latest = {"picture": None, "count": 0}
        fresh = threading.Event()

        def read():
            """Always the last picture: one that came while the previous was looked at is not waited for."""
            with contextlib.suppress(Exception):
                while len(data := proc.stdout.read(size)) == size:
                    latest["picture"] = data
                    latest["count"] += 1
                    fresh.set()
            latest["picture"] = None
            fresh.set()
        threading.Thread(target=read, name="headtrack-webcam", daemon=True).start()
        errors = []
        complaints = threading.Thread(target=lambda: errors.append(proc.stderr.read(4000)), name="headtrack-errors", daemon=True)
        complaints.start()
        began = before = time.monotonic()
        lost, done = began, 0
        try:
            while self.wanted():
                if not fresh.wait(0.5):
                    if not done and time.monotonic() - began > 8:
                        break
                    continue
                fresh.clear()
                picture = latest["picture"]
                if picture is None:
                    break                                   # unplugged, or refused
                now = time.monotonic()
                dt, before = now - before, now
                if not done:
                    _log(f"webcam on: {self.camera} ({(now - began):.1f} s)")
                done += 1
                self.per_second += (1.0 / max(dt, 0.001) - self.per_second) * 0.05 if done > 1 else 0.0
                self.seen = finder(numpy.frombuffer(picture, dtype=numpy.uint8).reshape(HEIGHT, WIDTH, 3))
                if self.seen is None:
                    if now - lost > 1.5:
                        self.status = "noface"
                        self._say("S noface")
                    continue
                lost, self.status = now, ""
                self.place = self.head(self.seen, dt)
                self._say("P %.4f %.4f %.3f" % self.place)
        finally:
            with contextlib.suppress(Exception):
                proc.kill()
            with contextlib.suppress(Exception):
                proc.wait(3)
        if not done:
            complaints.join(1)
            _log(f"no picture from {self.camera}: {b' '.join(errors).decode('utf-8', 'replace').strip()[:300]}")
        return done > 0


tracker = Tracker()
_listening: threading.Thread | None = None


def start():
    """Listens to the games. Nothing else happens until one asks."""
    global _listening
    if _listening and _listening.is_alive():
        return

    def listen():
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.bind(("127.0.0.1", globals.rpc_port))
        except OSError as exc:
            _log(f"cannot listen: {exc}")
            return
        tracker.sock = sock
        while True:
            try:
                data, address = sock.recvfrom(64)
            except ConnectionResetError:
                continue                                    # Windows: the game we wrote to has just closed
            except OSError:
                break
            with contextlib.suppress(Exception):
                tracker.message(data, address)
    _listening = threading.Thread(target=listen, name="headtrack-listen", daemon=True)
    _listening.start()


@contextlib.contextmanager
def setup():
    """main.py: listens while F95Checker is open; the webcam goes off with it."""
    try:
        start()
    except Exception as exc:
        _log(f"Setup error: {exc!r}")
    try:
        yield
    finally:
        tracker.trying = 0.0
        with tracker.lock:
            tracker.listeners.clear()
        if tracker.thread and tracker.thread.is_alive():
            tracker.thread.join(4)


_found: list[str] | None = None


def draw_settings(imgui, width: float):
    """Settings: which webcam, and a try without a game."""
    global _found
    if _found is None:
        _found = []
        threading.Thread(target=lambda: _found.extend(cameras(again=True)), name="headtrack-list", daemon=True).start()
    p = installdate.prefs()
    names = ["First webcam found", *_found]
    wanted = p.get("head_camera", "")
    if wanted and wanted not in names:
        names.append(wanted)
    imgui.set_next_item_width(width * 0.5)
    changed, index = imgui.combo("Webcam###lt_head_cam", names.index(wanted) if wanted in names else 0, names)
    if changed:
        p["head_camera"] = names[index] if index else ""
        installdate.save_prefs()
    now = time.monotonic()
    if now >= tracker.trying:
        if imgui.small_button("Try the webcam###lt_head_try"):
            _found = None
            tracker.hold(20)
        if tracker.status in ("nocamera", "busy", "missing"):
            imgui.same_line()
            imgui.text_disabled(REASONS[tracker.status])
        return
    if imgui.small_button(f"Stop ({tracker.trying - now:.0f} s)###lt_head_stop"):
        tracker.trying = 0.0
    imgui.same_line()
    if tracker.status:
        imgui.text_disabled(REASONS[tracker.status])
    else:
        x, y, z = tracker.place
        imgui.text(f"{'left' if x < -0.25 else 'right' if x > 0.25 else 'middle'} {x:+.2f}   {'down' if y < -0.25 else 'up' if y > 0.25 else 'level'} {y:+.2f}"
                   f"   {tracker.per_second:.0f} per second")
    size, dot = 110.0, imgui.get_window_draw_list()
    left, top = imgui.get_cursor_screen_pos()
    dot.add_rect(left, top, left + size * 1.6, top + size, imgui.get_color_u32_rgba(0.5, 0.5, 0.5, 0.8))
    if not tracker.status:
        x, y, z = tracker.place
        dot.add_circle_filled(left + size * (0.8 + x * 0.5), top + size * (0.5 - y * 0.35), 7 * z + 3, imgui.get_color_u32_rgba(1.0, 0.7, 0.2, 1.0))
    imgui.dummy(size * 1.6, size)


# ---------------------------------------------------------------------------
# In the game
# ---------------------------------------------------------------------------

SCRIPT = '''
# The screen as a window (Library tools > Ren'Py preferences). In the game: Shift+W, and the picture follows your head, seen by
# the webcam (F95Checker has to be open). Shift+W again stops it, and the webcam with it. Ren'Py 7.4 or newer.
init 999 python:
    import socket as _f95_w_socket, sys as _f95_w_sys, time as _f95_w_time, math as _f95_w_math

    _f95_w_renpy = _f95_w_sys.modules["renpy"]

    def _f95_w():
        """Holder of the state: neither saved nor rolled back."""
    _f95_w.on = False
    _f95_w.ready = False
    _f95_w.sock = None
    _f95_w.asked = 0.0                  # last message to F95Checker
    _f95_w.heard = 0.0                  # last place received
    _f95_w.since = 0.0
    _f95_w.target = (0.0, 0.0, 1.0)
    _f95_w.place = (0.0, 0.0, 1.0)
    _f95_w.time = 0.0
    _f95_w.said = None
    _f95_w.answered = False
    _f95_w.reasons = @REASONS@

    if hasattr(renpy, "register_shader") and hasattr(_f95_w_renpy.display.core.SceneLists, "transform_layer"):
        try:
            renpy.register_shader("f95.window", variables="""
                uniform sampler2D tex0;
                uniform sampler2D tex1;
                uniform vec3 u_f95w_head;
                uniform float u_f95w_amp;
                uniform float u_f95w_kind;
                attribute vec2 a_tex_coord;
                varying vec2 v_tex_coord;
            """, vertex_200="v_tex_coord = a_tex_coord;", fragment_200="""
                vec2 v = v_tex_coord;
                vec2 way = vec2(u_f95w_head.x, -u_f95w_head.y * 1.1) * u_f95w_amp;
                vec2 base = 0.5 + (v - 0.5) * (1.0 - 2.0 * u_f95w_amp) * (1.0 - (u_f95w_head.z - 1.0) * 0.10);
                vec2 uv = base;
                for (int i = 0; i < 6; i++) {
                    float d = 0.55;
                    if (u_f95w_kind < 0.5) {
                        vec4 m = texture2D(tex1, clamp(uv, 0.0, 1.0));
                        d = m.a > 0.0 ? m.r / m.a : 0.5;
                    } else if (u_f95w_kind < 1.5) {
                        vec2 p = (uv - vec2(0.5, 0.56)) / vec2(0.28, 0.66);
                        d = 0.14 + 0.52 * exp(-dot(p, p)) + 0.18 * smoothstep(0.55, 1.0, uv.y);
                    }
                    uv = base - (0.85 - d) * way;
                }
                vec4 c = texture2D(tex0, clamp(uv, 0.0, 1.0));
                vec2 wall = max(vec2(u_f95w_head.x, -u_f95w_head.y), 0.0) * vec2(0.012, 0.020) + 0.0012;
                vec2 back = max(vec2(-u_f95w_head.x, u_f95w_head.y), 0.0) * vec2(0.012, 0.020) + 0.0012;
                float shade = min(smoothstep(wall.x * 0.7, wall.x * 2.2, v.x), smoothstep(back.x * 0.7, back.x * 2.2, 1.0 - v.x));
                shade = min(shade, min(smoothstep(wall.y * 0.7, wall.y * 2.2, v.y), smoothstep(back.y * 0.7, back.y * 2.2, 1.0 - v.y)));
                gl_FragColor = vec4(c.rgb * (0.10 + 0.90 * shade), c.a);
            """)
            _f95_w.ready = True
        except Exception:
            pass

    def _f95_w_can():
        try:
            return _f95_w.ready and bool(renpy.get_renderer_info().get("models"))
        except Exception:
            return False

    def _f95_w_send(order):
        try:
            if _f95_w.sock is None:
                _f95_w.sock = _f95_w_socket.socket(_f95_w_socket.AF_INET, _f95_w_socket.SOCK_DGRAM)
                _f95_w.sock.setblocking(False)
            _f95_w.sock.sendto(b"F95HEAD " + order, ("127.0.0.1", @PORT@))
        except Exception:
            pass

    def _f95_w_listen():
        """The messages of F95Checker received since the last picture, and the head a little nearer to where it is."""
        state, now = _f95_w, _f95_w_time.time()
        if now - state.asked > 1.0:
            state.asked = now
            _f95_w_send(b"1")
        for _unused in range(64):
            try:
                text = state.sock.recv(256).decode("ascii").split()
            except Exception:
                break                                       # nothing more
            if text[:1] == ["P"] and len(text) == 4:
                state.target = tuple(float(x) for x in text[1:])
                if not state.heard:
                    renpy.notify("3D window: move your head. Shift+W stops it, sit straight and press it twice to centre.")
                state.heard, state.said, state.answered = now, None, True
            elif text[:1] == ["S"] and len(text) == 2:
                if text[1] != state.said and text[1] != "starting":
                    state.said = text[1]
                    renpy.notify("3D window: " + state.reasons.get(text[1], text[1]) + ".")
                    if text[1] in ("nocamera", "busy", "missing"):
                        _f95_w_stop()
                        return
                state.answered = True
        if not state.answered and now - state.since > 3.0:
            renpy.notify("3D window: open F95Checker first (it reads the webcam).")
            _f95_w_stop()
            return
        target = state.target if now - state.heard < 2.0 else (0.0, 0.0, 1.0)      # nobody there: back to the middle
        k = 1.0 - _f95_w_math.exp(-min(0.1, max(0.0, now - state.time)) * (16.0 if now - state.heard < 2.0 else 2.0))
        state.place = tuple(a + (b - a) * k for a, b in zip(state.place, target))
        state.time = now

    def _f95_w_stop():
        _f95_w.on = False
        _f95_w_send(b"0")
        try:
            _f95_w_renpy.display.render.render_cache.clear()
        except Exception:
            pass
        renpy.restart_interaction()

    class _F95Window(renpy.Displayable):
        """A layer of the picture, seen through the screen."""
        def __init__(self, child, main, **kwargs):
            super(_F95Window, self).__init__(**kwargs)
            self.child = child
            self.main = main

        def render(self, w, h, st, at):
            cr = renpy.render(self.child, w, h, st, at)
            if not _f95_w.on:
                return cr
            try:
                if self.main:
                    _f95_w_listen()
                renpy.redraw(self, 0)
                cw, ch = cr.get_size()
                if cw < 1 or ch < 1:
                    return cr
                from renpy.gl2.gl2mesh2 import Mesh2
                maps, dr = globals().get("_f95d_state"), None
                if maps is not None:                        # depth maps made by F95Checker (3D & living pictures)
                    R = _f95_w_renpy.display.render
                    old = R.render_cache
                    try:
                        R.render_cache = old.__class__(old.default_factory)
                        maps.pass_depth = True
                        dr = renpy.render(self.child, w, h, st, at)
                    except Exception:
                        dr = None
                    finally:
                        maps.pass_depth = False
                        R.render_cache = old
                rv = renpy.Render(cw, ch)
                rv.blit(cr, (0, 0))
                rv.blit(dr if dr is not None else cr, (0, 0))
                rv.mesh = Mesh2.texture_rectangle(0.0, 0.0, cw, ch, 0.0, 0.0, 1.0, 1.0)
                rv.add_shader("f95.window")
                rv.add_uniform("u_f95w_head", _f95_w.place)
                rv.add_uniform("u_f95w_amp", @AMP@)
                rv.add_uniform("u_f95w_kind", 0.0 if dr is not None else (1.0 if self.main else 2.0))
                return rv
            except Exception:
                return cr

        def event(self, ev, x, y, st):
            return self.child.event(ev, x, y, st)

        def visit(self):
            return [self.child]

    if _f95_w.ready:
        _f95_w.transform_layer = _f95_w_renpy.display.core.SceneLists.transform_layer

        def _f95_w_layer(lists, layer, d, *args, **kwargs):
            rv = _f95_w.transform_layer(lists, layer, d, *args, **kwargs)
            layers = config.layers
            if not _f95_w.on or layer not in layers or layer in ("transient", "screens", "overlay") or persistent._f95_depth_mode == "3d":
                return rv
            if "screens" in layers and layers.index(layer) > layers.index("screens"):
                return rv
            box = _f95_w_renpy.display.layout.MultiBox(layout="fixed")
            box.add(_F95Window(rv, layer == "master"))
            box.layer_name = layer
            box.untransformed_layer = d
            return box
        _f95_w_renpy.display.core.SceneLists.transform_layer = _f95_w_layer

    def _f95_w_toggle():
        state = _f95_w
        if state.on:
            _f95_w_stop()
            renpy.notify("3D window: off")
            return
        if not _f95_w_can():
            renpy.notify("The 3D window needs a game made with Ren'Py 7.4 or newer." if not state.ready else "3D window: not with this renderer.")
            return
        if persistent._f95_depth_mode == "3d":
            renpy.notify("3D window: not with 3D side by side (Shift+P).")
            return
        maps = globals().get("_f95d_state")
        if maps is not None and not getattr(maps, "f95_w", False):      # living pictures follow the mouse: one movement at a time
            maps.f95_w, usual = True, maps.mode
            maps.mode = lambda: "off" if _f95_w.on else usual()
        state.on, state.answered, state.said = True, False, None
        state.since = state.time = _f95_w_time.time()
        state.heard = state.asked = 0.0
        state.target = state.place = (0.0, 0.0, 1.0)
        _f95_w_send(b"C")
        renpy.notify("3D window: looking for you with the webcam...")
        renpy.restart_interaction()

    config.keymap["f95_window"] = ["shift_K_w"]
    config.underlay.append(renpy.Keymap(f95_window=_f95_w_toggle))
'''


def script(rp: dict) -> str | None:
    """The part of the preferences file for these settings, None if turned off."""
    if not rp.get("window3d", True):
        return None
    try:
        amp = max(AMPS[0], min(AMPS[1], float(rp.get("window3d_amp", DEFAULT_AMP))))
    except (TypeError, ValueError):
        amp = DEFAULT_AMP
    return (SCRIPT.replace("@PORT@", str(int(globals.rpc_port))).replace("@AMP@", repr(round(amp / 100.0, 4)))
            .replace("@REASONS@", repr(REASONS)))
