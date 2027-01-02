"""
Furniture of the video shop (modules/videoshop.py): arcade machines, crane machine, big television, cat.

Only numbers and pictures here: triangles (13 numbers a corner: position, normal, uv + layer, colour + material) and the
artwork of the machines, all made by this file. Nothing is loaded from disk, nothing talks to the graphics card.
"""
import math

import numpy

# Materials (4th number of the colour), known by the shaders of videoshop.py
CARPET, WALL, CEILING_, PANEL, BOARD, PLAIN, SIGN, WINDOW, NEON_SIGN, SCREEN, GLOW, TICKER, GLOSS, METAL, FUR, GLASS, ART, ART_GLOW, TV, BLINK = range(20)

WHITE = (1.0, 1.0, 1.0)
DARK = (0.035, 0.035, 0.05)
CHROME = (0.72, 0.74, 0.80)
ARCADES = (                                     # key, name on the machine, its two colours
    ("brick", "BRICK REWIND", (255, 64, 120), (255, 200, 40)),
    ("snake", "TAPE EATER", (30, 200, 120), (40, 220, 255)),
    ("shoot", "BACKLOG ATTACK", (90, 80, 255), (255, 90, 60)),
)
CRANE = ("crane", "TAPE CATCHER", (255, 80, 170), (80, 220, 255))
CAB_W, CAB_D, CAB_H = 0.68, 0.80, 1.80          # an arcade machine
SCREEN_AT, SCREEN_N = (1.29, 0.105), (0.2326, 0.9726)           # middle of its screen (height, depth) and where it looks
CRANE_W, CRANE_D, CRANE_H = 0.92, 0.92, 2.02
CRANE_FLOOR, CRANE_TOP = 0.86, 1.66             # glass part
TV_W, TV_H = 0.74, 0.57                         # half of the big television
TV_BASE = 0.62


class Mesh:
    """Triangles, in the axes of the object: it faces +z, and who looks at it has its +x on the left."""

    def __init__(self, x=0.0, y=0.0, z=0.0, yaw=0.0):
        self.out: list[tuple] = []
        self.at(x, y, z, yaw)

    def at(self, x=0.0, y=0.0, z=0.0, yaw=0.0):
        self.x, self.y, self.z, self.s, self.c = x, y, z, math.sin(yaw), math.cos(yaw)
        return self

    def _corner(self, p, n, t, layer, colour, kind):
        px, py, pz = p
        nx, ny, nz = n
        s, c = self.s, self.c
        self.out.append((px * c + pz * s + self.x, py + self.y, -px * s + pz * c + self.z,
                         nx * c + nz * s, ny, -nx * s + nz * c, t[0], t[1], layer, *colour, kind))

    def tri(self, points, normals, colour, kind, uvs=((0, 0), (0, 0), (0, 0)), layer=0.0):
        for p, n, t in zip(points, normals, uvs):
            self._corner(p, n, t, layer, colour, kind)

    def quad(self, a, b, c, d, normal, colour, kind, uv=((0, 1), (1, 1), (1, 0), (0, 0)), layer=0.0):
        """a b c d: bottom left, bottom right, top right, top left, for who looks at it."""
        for p, t in ((a, uv[0]), (b, uv[1]), (c, uv[2]), (a, uv[0]), (c, uv[2]), (d, uv[3])):
            self._corner(p, normal, t, layer, colour, kind)

    def front(self, x0, x1, y0, y1, z, colour, kind, layer=0.0, uv=((0, 1), (1, 1), (1, 0), (0, 0))):
        """Upright rectangle facing +z, x0 < x1."""
        self.quad((x1, y0, z), (x0, y0, z), (x0, y1, z), (x1, y1, z), (0, 0, 1), colour, kind, uv, layer)

    def block(self, x0, y0, z0, x1, y1, z1, colour, kind=PLAIN, faces="+x-x+y-y+z-z", layer=0.0):
        sides = (
            ("+x", (x1, y0, z0), (x1, y0, z1), (x1, y1, z1), (x1, y1, z0), (1, 0, 0)),
            ("-x", (x0, y0, z1), (x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (-1, 0, 0)),
            ("+z", (x1, y0, z1), (x0, y0, z1), (x0, y1, z1), (x1, y1, z1), (0, 0, 1)),
            ("-z", (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (0, 0, -1)),
            ("+y", (x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1), (0, 1, 0)),
            ("-y", (x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1), (0, -1, 0)),
        )
        for name, a, b, c, d, n in sides:
            if name in faces:
                self.quad(a, b, c, d, n, colour, kind, layer=layer)

    def tube(self, a, b, r0, r1, colour, kind=PLAIN, sides=12, caps=True):
        """Cylinder or cone from a to b."""
        a, b = numpy.array(a, dtype=float), numpy.array(b, dtype=float)
        axis = b - a
        length = numpy.linalg.norm(axis) or 1.0
        axis /= length
        u = numpy.cross(axis, (0.0, 0.0, 1.0) if abs(axis[2]) < 0.9 else (1.0, 0.0, 0.0))
        u /= numpy.linalg.norm(u)
        v = numpy.cross(axis, u)
        slope = (r0 - r1) / length
        ring = [u * math.cos(i / sides * math.tau) + v * math.sin(i / sides * math.tau) for i in range(sides + 1)]
        for i in range(sides):
            n0, n1 = ring[i] + axis * slope, ring[i + 1] + axis * slope
            p = (a + ring[i] * r0, a + ring[i + 1] * r0, b + ring[i + 1] * r1, b + ring[i] * r1)
            self.tri((p[0], p[1], p[2]), (n0, n1, n1), colour, kind)
            self.tri((p[0], p[2], p[3]), (n0, n1, n0), colour, kind)
            if caps and r1 > 0:
                self.tri((b, p[3], p[2]), (axis,) * 3, colour, kind)
            if caps and r0 > 0:
                self.tri((a, p[1], p[0]), (-axis,) * 3, colour, kind)

    def ball(self, centre, radius, colour, kind=PLAIN, sides=16, rings=10, shape=None):
        """Ellipsoid. shape(direction) -> factor: bumps of the cat. Its uv are the direction: stripes of the fur."""
        cx, cy, cz = centre
        rx, ry, rz = radius if hasattr(radius, "__len__") else (radius,) * 3

        def point(i, j):
            lat, lon = math.pi * (j / rings - 0.5), math.tau * i / sides
            d = (math.cos(lat) * math.sin(lon), math.sin(lat), math.cos(lat) * math.cos(lon))
            k = shape(d) if shape else 1.0
            n = numpy.array((d[0] / rx, d[1] / ry, d[2] / rz))
            return (cx + d[0] * rx * k, cy + d[1] * ry * k, cz + d[2] * rz * k), n / numpy.linalg.norm(n), (d[0], d[2]), d[1]
        for i in range(sides):
            for j in range(rings):
                corners = (point(i, j), point(i + 1, j), point(i + 1, j + 1), point(i, j + 1))
                for three in ((0, 1, 2), (0, 2, 3)):
                    for k in three:
                        p, n, t, up = corners[k]
                        self._corner(p, n, t, up, colour, kind)

    def extrude(self, profile, x0, x1, colours, side_colour, side_kind, side_layer=0.0):
        """Side view (z, y), turning from the back bottom to the front, drawn from x0 to x1.
        colours: [(colour, kind)] of the strip after each corner, None to leave it open."""
        for (z0, y0), (z1, y1), look in zip(profile, profile[1:] + profile[:1], colours):
            if look is None:
                continue
            length = math.hypot(z1 - z0, y1 - y0) or 1.0
            n = (0.0, -(z1 - z0) / length, (y1 - y0) / length)
            self.quad((x1, y0, z0), (x0, y0, z0), (x0, y1, z1), (x1, y1, z1), n, look[0], look[1])
        if side_colour is None:
            return
        zs, ys = [p[0] for p in profile], [p[1] for p in profile]
        box = (min(zs), min(ys), max(zs) - min(zs), max(ys) - min(ys))
        for three in triangles(profile):
            for x, side in ((x1, 1), (x0, -1)):
                points = [(x, profile[i][1], profile[i][0]) for i in three]
                uvs = [((profile[i][0] - box[0]) / box[2], 1 - (profile[i][1] - box[1]) / box[3]) for i in three]
                self.tri(points, ((side, 0, 0),) * 3, side_colour, side_kind, uvs, side_layer)

    def array(self) -> numpy.ndarray:
        return numpy.array(self.out, dtype=numpy.float32).reshape(-1, 13)


def triangles(polygon) -> list[tuple]:
    """Ear clipping: indices of the triangles of a simple polygon."""
    def area(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
    left = list(range(len(polygon)))
    if sum(polygon[i][0] * polygon[(i + 1) % len(polygon)][1] - polygon[(i + 1) % len(polygon)][0] * polygon[i][1] for i in left) < 0:
        left.reverse()
    out = []
    while len(left) > 3:
        for k in range(len(left)):
            i, j, l = left[k - 1], left[k], left[(k + 1) % len(left)]
            a, b, c = polygon[i], polygon[j], polygon[l]
            if area(a, b, c) <= 1e-12:
                continue
            if any(area(a, b, polygon[m]) >= 0 and area(b, c, polygon[m]) >= 0 and area(c, a, polygon[m]) >= 0 for m in left if m not in (i, j, l)):
                continue
            out.append((i, j, l))
            del left[k]
            break
        else:
            break
    return [*out, tuple(left)] if len(left) == 3 else out


def rgb(colour, gain=1.0) -> tuple:
    return tuple(min(1.0, c / 255 * gain) for c in colour)


# ---------------------------------------------------------------------------
# Machines
# ---------------------------------------------------------------------------

def arcade(mesh: Mesh, number: int):
    """One machine. Layers of the artwork: 2 * number = its name, + 1 = its sides; layer of the screens: number."""
    _, _, one, two = ARCADES[number]
    one, two = rgb(one), rgb(two)
    body = tuple(c * 0.22 for c in one)
    h = CAB_W / 2
    shape = [(-0.40, 0.0), (0.27, 0.0), (0.27, 0.84), (0.40, 0.93), (0.40, 0.985), (0.16, 1.06), (0.05, 1.52), (0.24, 1.56), (0.24, 1.80), (-0.40, 1.80)]
    for x in (-h, h - 0.022):
        mesh.extrude(shape, x, x + 0.022, [(two, GLOSS)] * len(shape), WHITE, ART, 2 * number + 1)
    inside = [None, (body, GLOSS), (body, GLOSS), (DARK, GLOSS), (DARK, GLOSS), (DARK, PLAIN), (DARK, PLAIN), (DARK, PLAIN), (body, PLAIN), (body, PLAIN)]
    mesh.extrude([(z - 0.012 if 1 <= i <= 8 else z, y) for i, (z, y) in enumerate(shape)], -h + 0.022, h - 0.022, inside, None, 0)
    # screen, in its frame
    low, high = (0.16 - 0.006, 1.06 + 0.028), (0.05 - 0.006 + 0.012, 1.52 - 0.022)
    n = (0.0, SCREEN_N[0], SCREEN_N[1])
    mesh.quad((0.285, low[1], low[0]), (-0.285, low[1], low[0]), (-0.285, high[1], high[0]), (0.285, high[1], high[0]), n, WHITE, SCREEN, layer=number)
    # name, lit from behind
    mesh.front(-h + 0.026, h - 0.026, 1.572, 1.788, 0.2405, WHITE, ART_GLOW, 2 * number)
    # stick and buttons, on the sloping panel
    up, z0 = numpy.array((0.0, 0.954, 0.298)), 0.29
    at = lambda x, z: numpy.array((x, 0.985 + (0.40 - z) * 0.3125, z - 0.010))
    p = at(0.15, z0)
    mesh.tube(p, p + up * 0.008, 0.030, 0.028, DARK, GLOSS, 14)
    mesh.tube(p, p + up * 0.060, 0.006, 0.006, CHROME, METAL, 8)
    mesh.ball(p + up * 0.068, 0.019, two, GLOSS, 12, 8)
    for i, (x, z) in enumerate(((0.0, 0.31), (-0.062, 0.285), (-0.124, 0.30), (-0.186, 0.33))):
        q = at(x, z)
        mesh.tube(q, q + up * 0.006, 0.020, 0.019, DARK, GLOSS, 14)
        mesh.tube(q, q + up * 0.013, 0.0145, 0.0135, tuple(c * 0.9 for c in (two if i % 2 else one)), GLOW, 14)
    # coins
    mesh.block(-0.12, 0.42, 0.25, 0.12, 0.70, 0.264, (0.10, 0.10, 0.13), METAL, "+x-x+y-y+z")
    for x in (-0.055, 0.055):
        mesh.block(x - 0.030, 0.56, 0.26, x + 0.030, 0.64, 0.270, (0.9, 0.12, 0.10), GLOW, "+z+x-x+y-y")
        mesh.front(x - 0.004, x + 0.004, 0.575, 0.625, 0.2712, (0.02, 0.0, 0.0), PLAIN)
        mesh.front(x - 0.026, x + 0.026, 0.45, 0.50, 0.2650, (0.02, 0.02, 0.02), PLAIN)
    mesh.block(-h + 0.022, 0.0, -0.39, h - 0.022, 0.07, 0.262, DARK, PLAIN, "+z")


def crane(mesh: Mesh):
    """Crane machine without its claw (moves) nor its glass (drawn last)."""
    _, _, one, two = CRANE
    one, two = rgb(one), rgb(two)
    w, d = CRANE_W / 2, CRANE_D / 2
    body = tuple(c * 0.55 for c in one)
    mesh.block(-w, 0.05, -d, w, CRANE_FLOOR - 0.06, d, body, GLOSS, "+x-x+z-z")
    mesh.block(-w + 0.03, 0.0, -d + 0.03, w - 0.03, 0.05, d - 0.03, DARK, PLAIN, "+x-x+z-z")
    for y, colour in ((0.14, two), (0.20, rgb((255, 210, 60)))):
        mesh.block(-w - 0.003, y, -d - 0.003, w + 0.003, y + 0.03, d + 0.003, colour, GLOSS, "+x-x+z-z")
    mesh.block(-w - 0.01, CRANE_FLOOR - 0.06, -d - 0.01, w + 0.01, CRANE_FLOOR, d + 0.01, CHROME, METAL, "+x-x+z-z")
    mesh.block(-w, CRANE_FLOOR - 0.03, -d, w, CRANE_FLOOR - 0.012, d, (0.30, 0.16, 0.42), PLAIN, "+y")
    # the hole, in front on the left, and where the box comes out
    mesh.front(0.13, 0.41, 0.30, 0.56, d + 0.002, (0.008, 0.008, 0.012), PLAIN)
    for x0, y0, x1, y1 in ((0.11, 0.28, 0.43, 0.30), (0.11, 0.56, 0.43, 0.58), (0.11, 0.30, 0.13, 0.56), (0.41, 0.30, 0.43, 0.56)):
        mesh.block(x0, y0, d, x1, y1, d + 0.015, CHROME, METAL, "+x-x+y-y+z")
    mesh.block(0.14, CRANE_FLOOR - 0.012, 0.14, 0.42, CRANE_FLOOR + 0.07, 0.15, two, GLOSS)
    mesh.block(0.13, CRANE_FLOOR - 0.012, 0.14, 0.14, CRANE_FLOOR + 0.07, 0.43, two, GLOSS)
    mesh.quad((0.14, CRANE_FLOOR - 0.010, 0.43), (0.42, CRANE_FLOOR - 0.010, 0.43), (0.42, CRANE_FLOOR - 0.010, 0.15), (0.14, CRANE_FLOOR - 0.010, 0.15), (0, 1, 0), (0.01, 0.01, 0.015), PLAIN)
    # back of the glass part: a mirror of the time, with two lamps
    mesh.front(-w + 0.02, w - 0.02, CRANE_FLOOR, CRANE_TOP, -d + 0.02, (0.34, 0.14, 0.44), GLOSS)
    for x in (-w + 0.045, w - 0.045):
        mesh.block(x - 0.008, CRANE_FLOOR + 0.03, -d + 0.02, x + 0.008, CRANE_TOP - 0.03, -d + 0.035, two, GLOW, "+x-x+z")
    for x in (-w, w - 0.028):
        for z in (-d, d - 0.028):
            mesh.block(x, CRANE_FLOOR, z, x + 0.028, CRANE_TOP, z + 0.028, CHROME, METAL, "+x-x+z-z")
    # top, its name in front
    mesh.block(-w - 0.01, CRANE_TOP, -d - 0.01, w + 0.01, CRANE_H, d + 0.01, body, GLOSS)
    mesh.front(-w + 0.03, w - 0.03, CRANE_TOP + 0.03, CRANE_H - 0.03, d + 0.012, WHITE, ART_GLOW, 6)
    mesh.block(-0.30, CRANE_TOP - 0.012, -0.30, 0.30, CRANE_TOP - 0.004, 0.30, (1.0, 0.94, 0.82), GLOW, "-y+x-x+z-z")
    # controls
    mesh.extrude([(d, 0.72), (d + 0.17, 0.80), (d + 0.17, 0.845), (d, 0.90)], -0.34, 0.34, [(body, GLOSS), (body, GLOSS), (DARK, GLOSS), None], body, GLOSS)
    p, up = numpy.array((0.14, 0.870, d + 0.09)), numpy.array((0.0, 0.951, 0.308))
    mesh.tube(p, p + up * 0.01, 0.034, 0.031, DARK, GLOSS, 14)
    mesh.tube(p, p + up * 0.075, 0.007, 0.007, CHROME, METAL, 8)
    mesh.ball(p + up * 0.085, 0.022, (0.95, 0.10, 0.12), GLOSS, 12, 8)
    q = numpy.array((-0.14, 0.870, d + 0.09))
    mesh.tube(q, q + up * 0.008, 0.050, 0.048, CHROME, METAL, 18)
    mesh.tube(q, q + up * 0.022, 0.038, 0.035, (1.0, 0.72, 0.10), GLOW, 18)


def crane_glass(mesh: Mesh):
    w, d = CRANE_W / 2 - 0.006, CRANE_D / 2 - 0.006
    y0, y1 = CRANE_FLOOR, CRANE_TOP
    mesh.front(-w, w, y0, y1, d, WHITE, GLASS)
    mesh.quad((w, y0, -d), (w, y0, d), (w, y1, d), (w, y1, -d), (1, 0, 0), WHITE, GLASS)
    mesh.quad((-w, y0, d), (-w, y0, -d), (-w, y1, -d), (-w, y1, d), (-1, 0, 0), WHITE, GLASS)


def claw_parts() -> dict[str, numpy.ndarray]:
    """Carriage and hub hang at their origin; a finger turns around its own top."""
    parts = {}
    m = Mesh()
    m.block(-0.045, -0.012, -0.045, 0.045, 0.022, 0.045, CHROME, METAL)
    parts["carriage"] = m.array()
    m = Mesh()
    m.tube((0, -1, 0), (0, 0, 0), 0.004, 0.004, (0.25, 0.25, 0.28), METAL, 6, False)
    parts["cable"] = m.array()
    m = Mesh()
    m.tube((0, -0.052, 0), (0, 0, 0), 0.026, 0.020, CHROME, METAL, 16)
    m.ball((0, -0.056, 0), 0.024, rgb(CRANE[2]), GLOSS, 14, 8)
    parts["hub"] = m.array()
    m = Mesh()
    path = [(0.0, 0.0), (0.040, -0.030), (0.052, -0.070), (0.036, -0.110), (0.014, -0.128)]
    for (r0, y0), (r1, y1) in zip(path, path[1:]):
        m.tube((0, y0, r0), (0, y1, r1), 0.0055, 0.0050, CHROME, METAL, 8)
        m.ball((0, y1, r1), 0.0060, CHROME, METAL, 8, 6)
    parts["finger"] = m.array()
    return parts


def television(mesh: Mesh):
    """The big television, on its stand. The tape goes in the recorder below."""
    w = TV_W + 0.012
    mesh.block(-w - 0.03, 0.0, -0.30, w + 0.03, 0.05, 0.28, DARK, PLAIN)
    mesh.block(-w, 0.05, -0.28, w, 0.44, 0.22, (0.14, 0.15, 0.30), GLOSS)
    for y, colour in ((0.11, (0.10, 0.62, 0.70)), (0.16, (0.90, 0.20, 0.46)), (0.21, (0.98, 0.74, 0.14))):
        mesh.block(-w - 0.003, y, -0.27, w + 0.003, y + 0.028, 0.224, colour, GLOSS, "+x-x+z")
    mesh.block(-w - 0.02, 0.44, -0.30, w + 0.02, 0.47, 0.27, (0.62, 0.60, 0.56), BOARD)
    # recorder: its clock was never set
    mesh.block(-0.24, 0.47, -0.16, 0.24, 0.56, 0.22, (0.055, 0.055, 0.065), GLOSS)
    mesh.front(-0.02, 0.20, 0.515, 0.545, 0.2212, (0.006, 0.006, 0.008), PLAIN)
    mesh.front(-0.20, -0.06, 0.512, 0.548, 0.2212, WHITE, BLINK, 7)
    for i in range(5):
        mesh.block(0.01 + i * 0.038, 0.485, 0.22, 0.036 + i * 0.038, 0.497, 0.224, CHROME, METAL, "+z+y-y+x-x")
    mesh.block(-w, TV_BASE - 0.05, -0.26, w, TV_BASE - 0.02, 0.24, (0.62, 0.60, 0.56), BOARD)
    for x in (-w + 0.02, w - 0.05):
        mesh.block(x, 0.47, -0.24, x + 0.03, TV_BASE - 0.05, 0.20, CHROME, METAL, "+x-x+z-z")
    x0, x1, y0, y1, case = -TV_W, TV_W, TV_BASE - 0.02, TV_BASE - 0.02 + 2 * TV_H, (0.050, 0.050, 0.060)
    mesh.block(x0, y0, -0.05, x1, y1, 0.205, case, GLOSS, "+x-x+y-y")
    mesh.block(x0 + 0.16, y0 + 0.10, -0.29, x1 - 0.16, y1 - 0.14, -0.05, case, PLAIN, "+x-x+y-y-z")
    mesh.quad((x0, y0, -0.05), (x1, y0, -0.05), (x1, y1, -0.05), (x0, y1, -0.05), (0, 0, -1), case, PLAIN)
    e, foot = 0.045, 0.085                      # frame around the tube, wider below
    low, high = y0 + foot, y1 - e
    for a, b, n in (
        (((x1, y0), (x0, y0)), ((x0 + e, low), (x1 - e, low)), (0, 0.30, 0.95)), (((x0, y1), (x1, y1)), ((x1 - e, high), (x0 + e, high)), (0, -0.40, 0.92)),
        (((x0, y0), (x0, y1)), ((x0 + e, high), (x0 + e, low)), (0.40, 0, 0.92)), (((x1, y1), (x1, y0)), ((x1 - e, low), (x1 - e, high)), (-0.40, 0, 0.92)),
    ):
        mesh.quad((*a[0], 0.205), (*a[1], 0.205), (*b[0], 0.188), (*b[1], 0.188), n, case, GLOSS)
    for i in range(6):                          # knobs, and the lamp that says it is on
        mesh.block(0.40 + i * 0.045, y0 + 0.030, 0.19, 0.428 + i * 0.045, y0 + 0.044, 0.210, CHROME, METAL, "+z+x-x+y-y")
    mesh.ball((-0.62, y0 + 0.036, 0.202), 0.0065, (1.0, 0.10, 0.08), GLOW, 10, 6)
    steps = 14

    def on(i, j):                               # the tube is a little round
        a, b = i / steps, j / steps
        px, py = 2 * a - 1, 2 * b - 1
        bulge = 0.030 * (1 - px * px) + 0.024 * (1 - py * py)
        return (x0 + e + (x1 - x0 - 2 * e) * a, low + (high - low) * b, 0.172 + bulge), (0.10 * px, 0.10 * py, 0.99), (1 - a, 1 - b)
    for i in range(steps):
        for j in range(steps):
            four = (on(i + 1, j), on(i, j), on(i, j + 1), on(i + 1, j + 1))
            for three in ((0, 1, 2), (0, 2, 3)):
                mesh.tri([four[k][0] for k in three], [four[k][1] for k in three], WHITE, TV, [four[k][2] for k in three])


def cat_parts() -> dict[str, numpy.ndarray]:
    """The cat of the shop, lying on its paws. Body at the origin; the head and the tail move."""
    ginger, cream = (0.86, 0.42, 0.13), (0.95, 0.84, 0.68)
    parts = {}
    m = Mesh()
    m.ball((0, 0.082, -0.01), (0.098, 0.086, 0.165), ginger, FUR, 24, 14, lambda d: 1.0 - 0.10 * max(0.0, -d[1]) + 0.05 * max(0.0, d[2]))
    m.ball((0, 0.072, -0.095), (0.108, 0.076, 0.090), ginger, FUR, 20, 12)
    m.ball((0, 0.080, 0.115), (0.060, 0.062, 0.050), cream, FUR, 16, 10)
    for x in (-0.042, 0.042):
        m.ball((x, 0.022, 0.150), (0.026, 0.022, 0.046), cream, FUR, 14, 8)
        m.ball((x * 2.1, 0.036, -0.09), (0.030, 0.036, 0.070), ginger, FUR, 14, 8)
    parts["cat_body"] = m.array()
    m = Mesh()                                  # turns around the neck
    m.ball((0, 0.030, 0.028), (0.063, 0.055, 0.056), ginger, FUR, 22, 14)
    m.ball((0, 0.014, 0.074), (0.030, 0.021, 0.022), cream, FUR, 14, 8)
    m.ball((0, 0.026, 0.093), (0.0075, 0.0055, 0.005), (0.90, 0.38, 0.42), PLAIN, 10, 6)
    for x in (-1, 1):
        m.tri(((x * 0.060, 0.056, 0.022), (x * 0.018, 0.078, 0.030), (x * 0.050, 0.112, 0.014)), ((x * 0.2, 0.2, 0.95),) * 3, ginger, FUR)
        m.tri(((x * 0.052, 0.062, 0.025), (x * 0.025, 0.078, 0.032), (x * 0.047, 0.101, 0.018)), ((0, 0.2, 0.97),) * 3, (0.85, 0.45, 0.42), PLAIN)
        m.tri(((x * 0.060, 0.056, 0.022), (x * 0.050, 0.112, 0.014), (x * 0.034, 0.066, -0.008)), ((x * 0.8, 0.2, -0.5),) * 3, ginger, FUR)
        m.tri(((x * 0.018, 0.078, 0.030), (x * 0.034, 0.066, -0.008), (x * 0.050, 0.112, 0.014)), ((-x * 0.6, 0.3, -0.7),) * 3, ginger, FUR)
        for k in (-1, 0, 1):                    # whiskers
            m.tube((x * 0.018, 0.016, 0.088), (x * 0.085, 0.016 + k * 0.014, 0.078), 0.0007, 0.0003, (0.95, 0.95, 0.95), PLAIN, 4, False)
    parts["cat_head"] = m.array()
    m = Mesh()
    for x in (-1, 1):
        m.ball((x * 0.025, 0.038, 0.0735), (0.0125, 0.0115, 0.0085), (0.42, 0.85, 0.30), GLOSS, 14, 8)
        m.ball((x * 0.025, 0.038, 0.0800), (0.0036, 0.0098, 0.0036), (0.005, 0.005, 0.005), PLAIN, 10, 6)
    parts["cat_eyes"] = m.array()
    m = Mesh()
    last = None
    for i in range(15):
        a = i / 14
        p = (0.105 * math.sin(a * 2.3), 0.030 + 0.006 * math.sin(a * 5), -0.16 + 0.20 * a - 0.035 * math.sin(a * 3.1))
        p = (p[0] + 0.02, p[1], p[2])
        r = 0.020 * (1 - 0.35 * a)
        if last:
            m.tube(last, p, r, r, ginger if i % 4 < 2 else tuple(c * 0.55 for c in ginger), FUR, 10, False)
        m.ball(p, r, ginger if i % 4 < 2 else tuple(c * 0.55 for c in ginger), FUR, 10, 6)
        last = p
    parts["cat_tail"] = m.array()
    return parts


# ---------------------------------------------------------------------------
# Artwork (PIL): names and sides of the machines
# ---------------------------------------------------------------------------

ART_SIZE = 512
ART_LAYERS = 8              # 0-5: name and sides of each arcade machine, 6: crane machine, 7: clock of the recorder


def _chrome_text(size, text, font_of, one, two, lean=0.0):
    """Letters of the time: a gradient, a dark line, a thick outline and a glow."""
    from PIL import Image, ImageChops, ImageDraw, ImageFilter
    W, H = size
    words = text.split()
    lines = [text] if W / H > 4.2 or len(words) == 1 else [words[0], " ".join(words[1:])]
    size_ = H
    while size_ > 10:
        font = font_of(size_)
        if max(font.getlength(l) for l in lines) <= W * 0.86 and size_ * 0.98 * len(lines) <= H * 0.92:
            break
        size_ -= 2
    mask = Image.new("L", size, 0)
    thick = Image.new("L", size, 0)
    edge = max(2, size_ // 13)
    y = (H - size_ * 0.98 * len(lines)) / 2 - size_ * 0.09
    for line in lines:
        x = (W - font.getlength(line)) / 2
        ImageDraw.Draw(mask).text((x, y), line, font=font, fill=255)
        ImageDraw.Draw(thick).text((x, y), line, font=font, fill=255, stroke_width=edge, stroke_fill=255)
        y += size_ * 0.98
    if lean:
        move = (1, lean, -lean * H / 2, 0, 1, 0)
        mask, thick = (m.transform(size, Image.AFFINE, move, Image.BICUBIC) for m in (mask, thick))
    ramp = numpy.zeros((H, W, 3), dtype=float)
    for row in range(H):
        t = (row / H * len(lines)) % 1.0
        if t < 0.52:
            k = t / 0.52
            c = [255 * (1 - k) + v * k for v in two]
        else:
            k = (t - 0.52) / 0.48
            c = [v * (0.35 + 0.65 * k) + 255 * 0.35 * k for v in one]
        ramp[row] = c
    letters = Image.fromarray(numpy.clip(ramp, 0, 255).astype(numpy.uint8))
    glow = thick.filter(ImageFilter.GaussianBlur(H * 0.06))
    out = Image.new("RGB", size, (0, 0, 0))
    out = ImageChops.add(out, Image.merge("RGB", [glow.point(lambda v, c=c: int(v * c / 255 * 0.9)) for c in one]))
    return out, thick, mask, letters


def _sky(size, one, two, seed=1):
    """Sunset and grid: what every machine had painted on it."""
    from PIL import Image, ImageDraw
    W, H = size
    k = numpy.linspace(0, 1, H)[:, None, None]
    top, low = numpy.array((10, 6, 40.0)), numpy.array(one, dtype=float) * 0.62
    im = Image.fromarray(numpy.clip(numpy.broadcast_to(top * (1 - k) + low * k, (H, W, 3)), 0, 255).astype(numpy.uint8).copy())
    d = ImageDraw.Draw(im)
    rng = numpy.random.default_rng(seed)
    for x, y, r in zip(rng.integers(0, W, 70), rng.integers(0, int(H * 0.6), 70), rng.random(70)):
        v = int(120 + 135 * r)
        d.ellipse((x, y, x + 1 + 2 * (r > 0.8), y + 1 + 2 * (r > 0.8)), fill=(v, v, v))
    horizon = int(H * 0.72)
    sun = H * 0.34
    for row in range(int(horizon - sun), horizon):
        half = math.sqrt(max(0.0, sun * sun - (horizon - row) ** 2))
        t = (row - (horizon - sun)) / sun
        if t > 0.45 and int(t * 22) % 3 == 0:
            continue
        d.line((W / 2 - half, row, W / 2 + half, row), fill=tuple(int(a * (1 - t) + b * t) for a, b in zip((255, 230, 120), two)))
    d.rectangle((0, horizon, W, H), fill=(12, 6, 34))
    for i in range(1, 9):
        y = horizon + (H - horizon) * (i / 8) ** 2.0
        d.line((0, y, W, y), fill=tuple(two), width=2)
    for i in range(-14, 15):
        d.line((W / 2 + i * W / 22, horizon, W / 2 + i * W / 4.2, H), fill=tuple(two), width=2)
    return im


def _lay(im, parts):
    out, thick, mask, letters = parts
    from PIL import Image, ImageChops
    im = ImageChops.add(im, out)
    im.paste((8, 4, 24), mask=thick)
    im.paste(letters, mask=mask)
    return im


def art(font_of) -> list:
    """ART_LAYERS pictures of ART_SIZE x ART_SIZE. font_of(size) -> bold font of F95Checker."""
    from PIL import Image, ImageDraw
    out = []
    for number, (key, name, one, two) in enumerate(ARCADES):
        size = (1180, 400)
        im = _lay(_sky(size, one, two, number), _chrome_text(size, name, font_of, one, two, 0.16))
        out.append(im.resize((ART_SIZE, ART_SIZE), Image.LANCZOS))
        # sides: 0.80 x 1.80 m
        W, H = 800, 1800
        im = Image.new("RGB", (W, H), tuple(int(c * 0.16) for c in one))
        d = ImageDraw.Draw(im)
        for i, colour in enumerate((one, (250, 250, 250), two, tuple(int(c * 0.5) for c in two))):
            y = 1500 - i * 92
            d.polygon([(0, y), (W, y - 760), (W, y - 680), (0, y + 80)], fill=tuple(colour))
        d.ellipse((120, 780, 680, 1340), fill=(12, 8, 30), outline=(250, 250, 250), width=14)
        if key == "brick":
            for r in range(4):
                for c in range(4):
                    if (r, c) not in ((3, 1), (3, 2), (2, 2)):
                        x, y = 200 + c * 102, 880 + r * 62
                        d.rounded_rectangle((x, y, x + 92, y + 52), 8, fill=tuple(int(v * (1 - r * 0.15)) for v in (one if (r + c) % 2 else two)))
            d.ellipse((370, 1165, 430, 1225), fill=(255, 255, 255))
            d.rounded_rectangle((290, 1255, 510, 1285), 14, fill=(255, 255, 255))
        elif key == "snake":
            for i in range(44):
                a = i / 43
                x, y = 250 + 300 * a, 1060 + 120 * math.sin(a * 9.5)
                r = 30 + 18 * a
                d.ellipse((x - r, y - r, x + r, y + r), fill=tuple(int(p * (1 - a) + q * a) for p, q in zip(two, one)))
            d.ellipse((540, 1010, 570, 1040), fill=(255, 255, 255))
            d.ellipse((549, 1018, 565, 1034), fill=(0, 0, 0))
        else:
            for i in range(9):
                a = i * math.tau / 9 + 0.2
                d.line((400 + 70 * math.cos(a), 1060 + 70 * math.sin(a), 400 + 250 * math.cos(a), 1060 + 250 * math.sin(a)), fill=two, width=26)
            d.rounded_rectangle((270, 970, 530, 1150), 18, fill=(30, 30, 44), outline=(255, 255, 255), width=10)
            for x in (345, 455):
                d.ellipse((x - 34, 1026, x + 34, 1094), fill=(240, 240, 240))
                d.ellipse((x - 12, 1048, x + 12, 1072), fill=(30, 30, 44))
        label = Image.new("RGB", (1500, 300), (0, 0, 0))
        label = _lay(label, _chrome_text((1500, 300), name, font_of, one, two, 0.14)).rotate(63, expand=True, resample=Image.BICUBIC)
        label = label.resize((int(label.width * 0.56), int(label.height * 0.56)), Image.LANCZOS)
        im.paste(label, (60, 30), label.convert("L").point(lambda v: min(255, v * 4)))
        out.append(im.resize((ART_SIZE, ART_SIZE), Image.LANCZOS))
    size = (1160, 400)
    out.append(_lay(_sky(size, CRANE[2], CRANE[3], 9), _chrome_text(size, CRANE[1], font_of, CRANE[2], CRANE[3], 0.12)).resize((ART_SIZE, ART_SIZE), Image.LANCZOS))
    im = Image.new("RGB", (560, 144), (0, 6, 8))
    d = ImageDraw.Draw(im)
    on = (40, 255, 190)
    x = 60
    for glyph in "12:00":                       # seven segments
        if glyph == ":":
            for y in (48, 88):
                d.ellipse((x + 2, y, x + 16, y + 14), fill=on)
            x += 40
            continue
        for lit, box in zip({"1": "0110000", "2": "1101101", "0": "1111110"}[glyph],
                            ((8, 18, 62, 28), (58, 26, 68, 70), (58, 76, 68, 120), (8, 118, 62, 128), (2, 76, 12, 120), (2, 26, 12, 70), (8, 68, 62, 78))):
            d.rounded_rectangle((x + box[0], box[1], x + box[2], box[3]), 4, fill=on if lit == "1" else (0, 26, 22))
        x += 92
    out.append(im.resize((ART_SIZE, ART_SIZE), Image.LANCZOS))
    return out
