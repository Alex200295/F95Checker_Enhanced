"""
Drawing of the video shop (modules/videoshop.py) with OpenGL 3.3: shaders, textures, and the steps of one picture.

Light is computed in real amounts (linear, high dynamic range), then brought to the screen: glow of the neons and of the screens,
dark corners where things touch (ambient occlusion), and a second view from under the floor for the shiny tiles of the entrance.
Everything here runs in the thread of the window. The light version (Painter.full = False) leaves out these three.
"""
import contextlib
import ctypes
import math

import numpy

BOX_W, BOX_H, BOX_D = 0.25, 0.31, 0.045         # metres
CEILING = 3.0
MIPS = 5
STRIDE = 14                                     # numbers of a box: place + yaw, scale + out + layer + shade, colour + light, leaning
SCREEN_SIZE, TV_SIZE, TICKER_SIZE = (224, 168), (512, 384), (2048, 16)
MAX_SPOTS = 12
BEHIND = 0.93                                   # how dark the shop gets behind the box in the hand


def _gl():
    import OpenGL.GL as gl
    return gl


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


# ---------------------------------------------------------------------------
# Shaders
# ---------------------------------------------------------------------------

LIGHT = """
uniform vec3 eye;
uniform vec4 room;                      // width, length, ceiling, where the tiles end
uniform int row_count;                  // lines of lamps, one above each aisle
uniform float rows[16];
uniform float power[16];
uniform int spot_count;                 // neons and screens: place + reach, colour
uniform vec4 spots[12];
uniform vec3 glows[12];
uniform vec4 outside;                   // colour of the daylight, rain
uniform float now;
float hash(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
float noise(vec2 p) {
    vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}
vec3 lin(vec3 c) { return pow(c, vec3(2.2)); }
const vec3 WARM = vec3(1.0, 0.95, 0.86);
float lamp(vec2 p, float soft) {
    float best = 0.0;
    for (int i = 0; i < row_count; i++) {
        float dx = abs(p.x - rows[i]), dz = abs(mod(p.y + 0.7, 2.4) - 1.2);
        best = max(best, power[i] * (1.0 - smoothstep(0.26 - soft, 0.28 + soft, dx)) * (1.0 - smoothstep(0.58 - soft, 0.60 + soft, dz)));
    }
    return best;
}
vec3 light(vec3 p, vec3 n) {
    float sum = 0.0, on = 0.0;
    float first = floor((p.z + 0.7) / 2.4);
    for (int i = 0; i < row_count; i++) {
        float dx = rows[i] - p.x;
        on += power[i];
        if (abs(dx) > 5.5 || power[i] <= 0.0) continue;
        for (int k = -1; k < 2; k++) {
            float z = (first + float(k) + 0.5) * 2.4 - 0.7;
            if (z < 0.0 || z > room.y) continue;
            vec3 to = vec3(dx, room.z - 0.03 - p.y, z - p.z);
            to.x -= clamp(to.x, -0.24, 0.24); to.z -= clamp(to.z, -0.56, 0.56);
            float d2 = dot(to, to) + 0.10; vec3 l = to / sqrt(d2);
            sum += power[i] * max(dot(n, l) * 0.86 + 0.14, 0.0) * max(l.y, 0.0) / (d2 + 0.25);
        }
    }
    on /= float(max(row_count, 1));
    vec3 c = WARM * sum * 2.75 + mix(vec3(0.190, 0.160, 0.235), vec3(0.290, 0.280, 0.280), n.y * 0.5 + 0.5) * on + vec3(0.012, 0.011, 0.022);
    for (int i = 0; i < spot_count; i++) {
        vec3 to = spots[i].xyz - p; float d2 = dot(to, to), r = spots[i].w;
        float a = clamp(1.0 - d2 / (r * r), 0.0, 1.0);
        c += glows[i] * a * a / (d2 * 1.5 + 0.30) * max(dot(n, to) / sqrt(d2 + 0.0001) * 0.75 + 0.25, 0.0);
    }
    c += outside.rgb * exp(-max(p.z, 0.0) * 0.50) * max(0.35 - 0.65 * n.z, 0.0);
    return c;
}
vec3 around(vec3 p, vec3 r, float soft) {       // what a shiny thing sees in this direction
    float on = lamp(vec2(rows[0], 0.5), 0.3);
    vec3 c = mix(vec3(0.020, 0.016, 0.040), vec3(0.19, 0.185, 0.18) * (0.25 + 0.75 * on), smoothstep(-0.35, 0.75, r.y));
    if (r.y > 0.03) {
        float t = (room.z - p.y) / r.y;
        c += WARM * 2.6 * lamp(p.xz + r.xz * t, soft * (0.4 + t)) / (1.0 + 0.04 * t * t);
    }
    for (int i = 0; i < spot_count; i++) {
        vec3 to = spots[i].xyz - p; float d = length(to);
        float a = clamp(1.0 - d / (spots[i].w * 1.4), 0.0, 1.0);
        float s = max(dot(r, to / d), 0.0);
        c += glows[i] * a * (pow(s, 60.0) * 1.6 + pow(s, 8.0) * 0.18);
    }
    return c;
}
float fresnel(vec3 p, vec3 n, float base) { return base + (1.0 - base) * pow(1.0 - clamp(dot(normalize(eye - p), n), 0.0, 1.0), 5.0); }
vec3 finish(vec3 c, vec3 p) { return mix(c, vec3(0.010, 0.008, 0.020), 1.0 - exp(-length(p - eye) * 0.010)); }
"""

ROOM_VERTEX = """#version 330 core
layout(location = 0) in vec3 a_pos; layout(location = 1) in vec3 a_normal; layout(location = 2) in vec3 a_uv; layout(location = 3) in vec4 a_colour;
uniform mat4 camera; uniform mat4 model; out vec3 P; out vec3 N; out vec3 T; out vec4 C;
void main() { vec4 p = model * vec4(a_pos, 1.0); P = p.xyz; N = mat3(model) * a_normal; T = a_uv; C = a_colour; gl_Position = camera * p; }
"""
# C.a: what it is made of, see shopprops.py
ROOM_FRAGMENT = """#version 330 core
in vec3 P; in vec3 N; in vec3 T; in vec4 C; out vec4 O;
uniform sampler2DArray signs; uniform sampler2DArray art; uniform sampler2DArray screens; uniform sampler2D tv; uniform sampler2D ticker;
uniform sampler2D ground; uniform sampler2D mirror; uniform vec4 screen;    // size, tiles shine, seen in the mirror
uniform float tape;                                                         // the television plays a tape
""" + LIGHT + """
vec3 carpet(vec2 p, out float fluff) {
    vec3 base = vec3(0.100, 0.090, 0.235);
    vec2 g = p * 2.3; vec2 cell = floor(g); vec2 f = fract(g) - 0.5;
    float h = hash(cell), k = hash(cell + 7.7), a = h * 6.283;
    vec2 q = mat2(cos(a), -sin(a), sin(a), cos(a)) * (f - 0.22 * (vec2(k, hash(cell + 3.1)) - 0.5));
    float w = max(fwidth(g.x), fwidth(g.y)) + 0.002, d;
    if (h < 0.28) d = abs(length(q) - 0.17) - 0.035;
    else if (h < 0.52) d = max(abs(q.x) - 0.24, abs(q.y - 0.07 * sin(q.x * 26.0)) - 0.035);
    else if (h < 0.76) d = max(dot(abs(q), vec2(0.866, 0.5)) - 0.15, -q.y - 0.11);
    else d = max(abs(q.x) - 0.15, abs(q.y) - 0.045);
    vec3 ink = k < 0.25 ? vec3(0.95, 0.22, 0.52) : k < 0.5 ? vec3(0.10, 0.70, 0.76) : k < 0.75 ? vec3(0.98, 0.76, 0.16) : vec3(0.48, 0.30, 0.86);
    vec3 c = mix(base, ink * 0.80, 1.0 - smoothstep(-w, w, d));
    c = mix(c, base + vec3(0.07, 0.06, 0.075), smoothstep(0.35, 1.1, w));
    fluff = mix(0.5, noise(p * 260.0) * 0.6 + noise(p * 90.0) * 0.4, 1.0 - smoothstep(0.05, 0.35, w));
    return lin(c) * (0.62 + 0.76 * fluff);
}
vec3 street(vec3 p) {                           // behind the windows: a real street, further away than the glass
    vec3 d = normalize(p - eye); d.z = min(d.z, -0.02);
    float day = clamp(dot(outside.rgb, vec3(0.5)), 0.0, 1.0), t = (-13.0 - eye.z) / d.z; vec3 q = eye + d * t;
    vec3 c = mix(vec3(0.010, 0.009, 0.030), vec3(0.30, 0.52, 0.90), day) + mix(vec3(0.10, 0.03, 0.09), vec3(0.35, 0.25, 0.20), day) * exp(-max(q.y, 0.0) * 0.28);
    float block = floor(q.x / 3.4), h = 3.2 + 4.6 * hash(vec2(block, 5.0));
    if (q.y < h && q.y > 0.0) {
        c = mix(vec3(0.013, 0.012, 0.028), vec3(0.16, 0.14, 0.14) * (0.7 + 0.6 * hash(vec2(block, 8.0))), day);
        vec2 w = vec2(q.x / 0.85, (q.y - 2.2) / 0.95), g = abs(fract(w) - 0.5);
        if (q.y > 2.3 && max(g.x - 0.26, g.y - 0.32) < 0.0) {
            float lit = step(0.58, hash(floor(w) + 3.0));
            c = mix(vec3(0.02, 0.025, 0.05), vec3(1.0, 0.62, 0.26) * (0.35 + 0.5 * hash(floor(w))), lit * (1.0 - 0.8 * day));
        }
        if (q.y < 2.1 && q.y > 0.35) {
            vec3 tint = hash(vec2(block, 1.0)) < 0.4 ? vec3(1.0, 0.20, 0.45) : hash(vec2(block, 2.0)) < 0.5 ? vec3(0.20, 0.75, 1.0) : vec3(1.0, 0.70, 0.25);
            float shop = smoothstep(1.45, 1.30, abs(mod(q.x, 3.4) - 1.7));
            c += tint * shop * (0.20 + 0.9 * smoothstep(1.75, 1.95, q.y)) * (1.0 - 0.75 * day);
        }
    }
    if (q.y <= 0.0) {
        float far = (-0.1 - eye.y) / min(d.y, -0.01); vec3 g = eye + d * far;
        c = mix(vec3(0.014, 0.013, 0.024), vec3(0.20, 0.20, 0.21), day) * (0.8 + 0.4 * noise(g.xz * 6.0));
        if (abs(g.z + 7.0) < 0.07 && fract(g.x * 0.35) < 0.5) c = mix(vec3(0.20), vec3(0.75), day);
        c += vec3(0.9, 0.35, 0.30) * 0.10 * (1.0 - day) * noise(vec2(g.x * 2.0, g.z * 0.3));
    }
    float u = (-7.0 - eye.z) / d.z; vec2 r = (eye + d * u).xy;
    for (int i = 0; i < 3; i++) {               // cars
        float fi = float(i), way = i == 1 ? -1.0 : 1.0, x = way * (mod(now * (5.0 + fi * 1.3) + fi * 23.0, 64.0) - 32.0);
        vec2 a = r - vec2(x, 0.55);
        if (abs(a.x) < 1.9 && a.y > -0.35 && a.y < 0.25 + 0.45 * (1.0 - smoothstep(0.7, 1.2, abs(a.x)))) c = mix(vec3(0.03, 0.02, 0.05), vec3(0.3) + 0.4 * vec3(hash(vec2(fi, 1.0)), hash(vec2(fi, 2.0)), hash(vec2(fi, 3.0))), 0.15 + 0.7 * day);
        float front = length(a - vec2(way * 1.85, 0.0)), back = length(a + vec2(way * 1.85, 0.0));
        c += vec3(1.0, 0.92, 0.75) * (2.2 * (1.0 - smoothstep(0.06, 0.13, front)) + 0.22 * exp(-front * 2.2)) * (1.0 - 0.7 * day);
        c += vec3(1.0, 0.06, 0.05) * (1.8 * (1.0 - smoothstep(0.05, 0.11, back)) + 0.14 * exp(-back * 2.6)) * (1.0 - 0.7 * day);
    }
    if (outside.a > 0.0) {                      // rain: falling behind, running on the glass
        float fall = smoothstep(0.985, 1.0, noise(vec2(q.x * 9.0, q.y * 0.5 + now * 9.0)));
        c += vec3(0.25, 0.30, 0.42) * fall * outside.a;
        vec2 g = vec2(p.x * 16.0, p.y * 3.0 + now * (0.10 + 0.35 * hash(vec2(floor(p.x * 16.0), 2.0))));
        float drop = smoothstep(0.93, 1.0, hash(floor(g))) * (1.0 - smoothstep(0.10, 0.30, length((fract(g) - 0.5) * vec2(1.0, 0.45))));
        c = mix(c, c * 1.8 + 0.05, drop * outside.a);
    }
    return c;
}
void main() {
    vec3 n = normalize(N); int kind = int(C.a + 0.5); vec3 c = lin(C.rgb); vec3 v = normalize(P - eye);
    if (kind == 7) { O = vec4(street(P) + around(P, reflect(v, n), 0.02) * fresnel(P, n, 0.05) * 0.8, 1.0); return; }
    if (kind == 9) {                            // screen of an arcade machine
        vec2 q = T.xy * 2.0 - 1.0; q *= 1.0 + 0.045 * (q.yx * q.yx); vec2 uv = q * 0.5 + 0.5;
        float edge = (1.0 - smoothstep(0.985, 1.0, abs(q.x))) * (1.0 - smoothstep(0.98, 1.0, abs(q.y)));
        float w = fwidth(uv.y) * 168.0;
        c = texture(screens, vec3(uv, T.z)).rgb;
        c *= mix(1.0, 0.72 + 0.42 * sin(uv.y * 168.0 * 6.2832), 1.0 - smoothstep(0.25, 0.7, w));
        c *= mix(vec3(1.0), 0.86 + 0.28 * vec3(mod(gl_FragCoord.x, 3.0) < 1.0, mod(gl_FragCoord.x + 1.0, 3.0) < 1.0, mod(gl_FragCoord.x + 2.0, 3.0) < 1.0), 1.0 - smoothstep(0.15, 0.5, w));
        c = (c * 1.5 + 0.002) * edge * (1.0 - 0.28 * dot(q, q) * 0.5) * (0.97 + 0.03 * sin(now * 50.0));
        O = vec4(finish(c + around(P, reflect(v, n), 0.03) * 0.016, P), 1.0); return;
    }
    if (kind == 18) {                           // television, through an old tape
        vec2 uv = T.xy; float line = floor(uv.y * 288.0);
        float band = smoothstep(0.05, 0.0, abs(fract(uv.y + now * 0.07) - 0.5) - 0.02) * tape;
        uv.x += (hash(vec2(line, floor(now * 24.0))) - 0.5) * (0.0015 + 0.010 * band) * tape;
        c = vec3(texture(tv, uv + vec2(0.0035 * tape, 0)).r, texture(tv, uv).g, texture(tv, uv - vec2(0.0035 * tape, 0)).b);
        c += (hash(vec2(line * 1.7 + floor(uv.x * 380.0), floor(now * 24.0))) - 0.5) * (0.012 + 0.10 * band) * tape;
        float w = fwidth(uv.y) * 288.0;
        c *= mix(1.0, 0.80 + 0.28 * sin(uv.y * 288.0 * 6.2832), 1.0 - smoothstep(0.25, 0.7, w));
        O = vec4(finish(max(c, 0.0) * 1.30 + 0.003 + around(P, reflect(v, n), 0.03) * 0.025, P), 1.0); return;
    }
    if (kind == 11) {                           // letters made of lamps
        vec2 g = vec2(T.x * T.z, T.y * 16.0), f = fract(g) - 0.5; float w = fwidth(g.x) + fwidth(g.y);
        vec2 at = vec2((floor(g.x) + floor(now * 16.0) + 0.5) / 2048.0, (floor(g.y) + 0.5) / 16.0);
        float on = texture(ticker, at).r, dot_ = mix(1.0 - smoothstep(0.28, 0.46, length(f)), 0.55, smoothstep(0.5, 1.4, w));
        O = vec4(finish(mix(vec3(0.010, 0.006, 0.010), vec3(2.6, 0.55, 0.10), on * dot_), P), 1.0); return;
    }
    if (kind == 10) { O = vec4(finish(c * (2.4 + 0.5 * sin(now * 2.6 + P.x * 31.0 + P.z * 17.0)) + c * 0.3, P), 1.0); return; }
    if (kind == 17) { O = vec4(finish(texture(art, T).rgb * (1.65 + 0.06 * sin(now * 37.0 + T.z)), P), 1.0); return; }
    if (kind == 19) { O = vec4(finish(texture(art, T).rgb * (fract(now * 0.9) < 0.55 ? 2.2 : 0.06), P), 1.0); return; }
    if (kind == 8) {
        O = vec4(finish(texture(signs, T).rgb * 2.3, P), 1.0); return;
    }
    if (kind == 15) {                           // glass
        vec3 r = around(P, reflect(v, n), 0.02); float f = fresnel(P, n, 0.07);
        float smear = smoothstep(0.06, 0.0, abs(fract((P.x + P.y * 0.6 + P.z) * 0.9) - 0.5) - 0.05) * 0.035;
        O = vec4(r * f + vec3(smear) + vec3(0.006, 0.008, 0.010), 0.06 + 0.5 * f); return;
    }
    if (kind == 0 && screen.w > 0.5) discard;   // the mirror is the floor itself
    vec3 lit = light(P, n);
    if (kind == 0) {
        float shade = texture(ground, P.xz / room.xy).r, w = fwidth(P.x) + fwidth(P.z);
        if (P.z < room.w) {                     // shiny tiles of the entrance
            vec2 g = P.xz / 0.46; vec2 f = abs(fract(g) - 0.5); vec2 cell = floor(g);
            bool dark = mod(cell.x + cell.y, 2.0) < 1.0;
            vec3 tile = lin(dark ? vec3(0.13, 0.11, 0.20) : vec3(0.74, 0.70, 0.67)) * (0.90 + 0.20 * hash(cell)) * (0.92 + 0.16 * noise(P.xz * 7.0 + cell * 3.0));
            float joint = smoothstep(0.484 - w, 0.492, max(f.x, f.y)) * (1.0 - smoothstep(0.1, 0.5, w));
            c = mix(tile, vec3(0.02), joint * 0.7) * lit * shade;
            vec3 m = normalize(n + vec3(noise(P.xz * 5.0) - 0.5, 0.0, noise(P.zx * 5.0 + 9.0) - 0.5) * 0.030);
            float k = (dark ? 0.20 : 0.11) + 0.62 * pow(1.0 - clamp(-v.y, 0.0, 1.0), 4.0); k *= 1.0 - 0.8 * joint;
            vec3 seen = around(P, reflect(v, m), 0.10) * 0.55;
            if (screen.z > 0.5) seen = textureLod(mirror, gl_FragCoord.xy / screen.xy + m.xz * 0.22, 1.3 + 1.2 * noise(P.xz * 3.0)).rgb;
            c = c * (1.0 - 0.5 * k) + seen * k * mix(0.75, 1.0, shade);
        } else if (P.z < room.w + 0.05) {
            c = lin(vec3(0.80, 0.62, 0.30)) * lit * shade + around(P, reflect(v, n), 0.1) * 0.25;
        } else {
            float fluff; c = carpet(P.xz, fluff) * lit * 1.55 * shade;
            c += lit * 0.020 * pow(1.0 - abs(v.y), 3.0) * fluff;
        }
    } else if (kind == 1) {
        float y = P.y, along = abs(n.x) > 0.5 ? P.z : P.x;
        c = y < 0.95 ? vec3(0.15, 0.15, 0.32) : vec3(0.80, 0.755, 0.655);
        if (y > 2.02 && y < 2.10) c = vec3(0.98, 0.76, 0.16);
        if (y > 2.12 && y < 2.20) c = vec3(0.90, 0.20, 0.46);
        if (y > 2.22 && y < 2.30) c = vec3(0.12, 0.66, 0.72);
        c = lin(c) * (0.93 + 0.10 * noise(vec2(along, y) * 34.0));
        float groove = y < 0.95 ? smoothstep(0.47, 0.50, abs(fract(along / 0.16) - 0.5)) * (1.0 - smoothstep(0.02, 0.12, fwidth(along))) : 0.0;
        float rail = smoothstep(0.05, 0.03, abs(y - 0.95));
        c = mix(c * (1.0 - 0.45 * groove), lin(vec3(0.70, 0.68, 0.66)), rail);
        c *= lit * (0.50 + 0.50 * smoothstep(0.0, 0.35, y)) * (0.66 + 0.34 * smoothstep(0.0, 0.6, room.z - y));
    } else if (kind == 2) {
        vec2 g = abs(fract(P.xz / 0.6) - 0.5); float w = fwidth(P.x / 0.6) + fwidth(P.z / 0.6);
        float line = smoothstep(0.478 - w, 0.488, max(g.x, g.y)) * (1.0 - smoothstep(0.1, 0.5, w));
        float l = lamp(P.xz, 0.01), near = lamp(P.xz, 1.0);
        vec2 holes = fract(P.xz * 26.0) - 0.5;
        float dots = (1.0 - smoothstep(0.10, 0.18, length(holes))) * step(0.45, hash(floor(P.xz * 26.0))) * (1.0 - smoothstep(0.15, 0.6, fwidth(P.x * 26.0) + fwidth(P.z * 26.0)));
        c = lin(vec3(0.70, 0.69, 0.66)) * (0.20 + 0.34 * near + 0.55 * dot(lit, vec3(0.33))) * (1.0 - 0.45 * line) * (1.0 - 0.35 * dots);
        vec2 cells = abs(fract(P.xz * 12.0) - 0.5);
        float grid = 1.0 - 0.28 * smoothstep(0.40, 0.48, max(cells.x, cells.y)) * (1.0 - smoothstep(0.2, 0.8, fwidth(P.x * 12.0) + fwidth(P.z * 12.0)));
        c = mix(c, vec3(1.0, 0.965, 0.90) * 2.7 * grid, l);
    } else if (kind == 3) {
        vec2 g = fract(T.xy * 20.0) - 0.5; float w = fwidth(T.x * 20.0) + fwidth(T.y * 20.0);
        float hole = (1.0 - smoothstep(0.16 - w, 0.16 + w, length(g))) * (1.0 - smoothstep(0.3, 1.0, w));
        c *= lit * (1.0 - 0.60 * hole);
        float under = 1.0;
        for (int i = 1; i < 5; i++) { float top = 0.24 + 0.40 * float(i); under = min(under, 1.0 - 0.62 * (1.0 - smoothstep(0.0, 0.24, top - P.y)) * step(P.y, top)); }
        c *= under * 0.55;
    } else if (kind == 6 || kind == 16) {
        c = kind == 6 ? texture(signs, T).rgb : texture(art, T).rgb;
        c = c * (lit * 0.85 + 0.10) + around(P, reflect(v, n), 0.05) * fresnel(P, n, 0.04);
    } else if (kind == 13) {
        vec3 r = reflect(v, n); c = c * (around(P, r, 0.05) * 1.25 + lit * 0.16);
    } else if (kind == 14) {                    // fur: stripes, and light through its edge
        float s = sin(T.x * 13.0 + 1.6 * sin(T.y * 5.0) + T.z * 2.0) * 0.5 + 0.5;
        float hair = noise(vec2(T.x * 60.0, T.y * 60.0 + T.z * 25.0)) * 0.5 + noise(vec2(T.x, T.z) * 130.0) * 0.5;
        c *= mix(1.0, 0.42, smoothstep(0.62, 0.85, s) * smoothstep(-0.2, 0.5, T.z) * step(C.b, 0.3)) * (0.72 + 0.5 * hair);
        c = c * lit * 1.15 + c * lit * pow(1.0 - abs(dot(v, n)), 2.5) * 0.9;
    } else {                                    // boards, painted things, plastic
        float gloss = kind == 12 ? 0.05 : kind == 4 ? 0.035 : 0.022;
        c = c * lit + around(P, reflect(v, n), kind == 12 ? 0.03 : 0.16) * fresnel(P, n, gloss) * (kind == 12 ? 1.0 : 0.55);
    }
    O = vec4(finish(c, P), 1.0);
}
"""

BOX_VERTEX = """#version 330 core
layout(location = 0) in vec3 a_pos; layout(location = 1) in vec3 a_normal; layout(location = 2) in vec2 a_uv;
layout(location = 3) in vec4 i_place; layout(location = 4) in vec4 i_look; layout(location = 5) in vec4 i_colour; layout(location = 6) in vec2 i_lean;
uniform mat4 camera; out vec3 P; out vec3 N; out vec3 T; flat out vec4 K; flat out vec2 S; out vec3 L;
mat3 turn(vec2 lean) {
    float a = cos(lean.x), b = sin(lean.x), c = cos(lean.y), d = sin(lean.y);
    return mat3(1, 0, 0, 0, a, b, 0, -b, a) * mat3(c, d, 0, -d, c, 0, 0, 0, 1);
}
void main() {
    float s = i_look.x, out_ = i_look.y, c = cos(i_place.w), n = sin(i_place.w);
    mat3 m = turn(i_lean + vec2(0.0, 0.05 * out_ * sign(i_lean.y + 0.0001))); vec3 middle = vec3(0.0, 0.155 * s, 0.0);
    vec3 p = m * (a_pos * s * (1.0 + 0.09 * out_) - middle) + middle + vec3(0.0, 0.012 * out_, out_ * 0.085);
    vec3 q = m * a_normal;
    P = vec3(p.x * c + p.z * n, p.y, -p.x * n + p.z * c) + i_place.xyz;
    N = vec3(q.x * c + q.z * n, q.y, -q.x * n + q.z * c);
    T = vec3(a_uv, i_look.z); K = i_colour; S = vec2(out_, i_look.w); L = a_normal; gl_Position = camera * vec4(P, 1.0);
}
"""
BOX_FRAGMENT = """#version 330 core
in vec3 P; in vec3 N; in vec3 T; flat in vec4 K; flat in vec2 S; in vec3 L; out vec4 O;
uniform sampler2DArray covers; uniform float hand;
""" + LIGHT + """
void main() {
    vec3 n = normalize(N), v = normalize(P - eye), c; float gloss = 0.0;
    bool front = L.z > 0.72, back = L.z < -0.72;
    if (front || (back && hand > 1.5)) {                        // hand: 1 taken, not printed in big yet; 2: printed
        float layer = hand > 1.5 ? (front ? 0.0 : 1.0) : T.z;
        c = layer < 0.0 ? lin(K.rgb) * 0.7 : texture(covers, vec3(T.xy, layer)).rgb;
        gloss = 1.0;
    } else if (hand > 1.5 && abs(L.x) > 0.72) {
        c = texture(covers, vec3(T.xy, 2.0)).rgb; gloss = 0.8;
    } else {
        c = lin(K.rgb) * 0.8;
        if (abs(L.x) > 0.72) { float h = T.y; c = h < 0.16 ? lin(vec3(0.95, 0.80, 0.18)) : (h > 0.86 ? vec3(0.006) : c); }
        else c = c * 0.45 + 0.006;
        gloss = 0.7;
    }
    c *= K.a;                                                   // tapes without a film stay in the dark
    if (hand > 0.5) {
        vec3 r = reflect(v, n);
        float a = abs(r.x + r.y * 0.55 - 0.30), b = abs(r.x + r.y * 0.55 - 0.08), rim = pow(1.0 - abs(dot(v, n)), 4.0);
        c = c * (0.86 + 0.16 * n.y + 0.12 * clamp(-n.z, 0.0, 1.0)) + vec3(1.0) * gloss * (0.20 * (1.0 - smoothstep(0.0, 0.05, a)) + 0.06 * (1.0 - smoothstep(0.0, 0.11, b)) + 0.25 * rim);
        O = vec4(c, 1.0); return;
    }
    vec3 lit = light(P, n);
    c *= lit * (front ? 1.0 - 0.45 * smoothstep(0.55, 1.0, 1.0 - T.y) * (1.0 - S.x) * S.y : 1.0);
    // plastic sleeve, never quite flat
    float id = K.r * 31.0 + K.g * 57.0 + T.z;
    vec3 m = normalize(n + 0.055 * (vec3(noise(P.xy * 13.0 + id), noise(P.yz * 13.0 + id), noise(P.zx * 13.0 + id)) - 0.5));
    c += around(P, reflect(v, m), 0.05) * fresnel(P, m, 0.045) * gloss * (0.35 + 0.65 * K.a);
    c += S.x * 0.045 * (1.0 + c * 5.0);
    O = vec4(finish(c, P), 1.0);
}
"""
DUST_VERTEX = """#version 330 core
uniform mat4 camera; uniform vec3 eye; uniform vec4 room; uniform float now; uniform float high; out float A;
float hash(float p) { p = fract(p * 0.1031); p *= p + 33.33; p *= p + p; return fract(p); }
void main() {
    float i = float(gl_VertexID); vec3 p = vec3(hash(i + 0.5), hash(i + 91.7), hash(i + 17.3)) * vec3(room.x, room.z, room.y);
    p += vec3(sin(now * 0.13 + i), 0.5 * sin(now * 0.09 + i * 1.7), cos(now * 0.11 + i * 0.6)) * 0.35;
    float d = length(p - eye); A = (1.0 - smoothstep(2.0, 5.0, d)) * smoothstep(0.35, 0.9, d) * (0.5 + 0.5 * sin(now * 0.8 + i * 3.0));
    gl_Position = camera * vec4(p, 1.0); gl_PointSize = clamp(high * 0.0016 / d * 2.2, 1.0, 6.0);
}
"""
DUST_FRAGMENT = """#version 330 core
in float A; out vec4 O; void main() { float d = length(gl_PointCoord - 0.5); O = vec4(vec3(0.9, 0.85, 0.75) * 0.20 * A * (1.0 - smoothstep(0.1, 0.5, d)), 0.0); }
"""
FULL_VERTEX = """#version 330 core
out vec2 U; void main() { vec2 p = vec2(gl_VertexID == 1 ? 3.0 : -1.0, gl_VertexID == 2 ? 3.0 : -1.0); U = p * 0.5 + 0.5; gl_Position = vec4(p, 0.0, 1.0); }
"""
DARK_FRAGMENT = """#version 330 core
uniform float dark; out vec4 O; void main() { O = vec4(0.004, 0.003, 0.010, dark); }
"""
CORNERS_FRAGMENT = """#version 330 core
in vec2 U; out vec4 O; uniform sampler2D depth; uniform vec4 lens;      // tan x, tan y, near, far
vec3 place(vec2 u) { float z = texture(depth, u).r * 2.0 - 1.0; z = 2.0 * lens.z * lens.w / (lens.w + lens.z - z * (lens.w - lens.z)); return vec3((u * 2.0 - 1.0) * lens.xy, 1.0) * z; }
void main() {
    vec2 px = 1.0 / vec2(textureSize(depth, 0)); vec3 p = place(U);
    if (p.z > 24.0) { O = vec4(1.0, p.z, 0.0, 1.0); return; }
    vec3 a = place(U + vec2(px.x, 0)) - p, b = p - place(U - vec2(px.x, 0)), c = place(U + vec2(0, px.y)) - p, d = p - place(U - vec2(0, px.y));
    vec3 n = normalize(cross(abs(a.z) < abs(b.z) ? a : b, abs(c.z) < abs(d.z) ? c : d)); if (dot(n, p) > 0.0) n = -n;
    float turn = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715)))) * 6.2832, sum = 0.0;
    for (int i = 0; i < 14; i++) {
        float k = (float(i) + 0.5) / 14.0, t = float(i) * 2.39996 + turn;
        vec2 at = U + vec2(cos(t), sin(t)) * sqrt(k) * 0.34 / p.z / lens.xy * 0.5;
        vec3 w = place(at) - p; float d2 = dot(w, w);
        sum += max(dot(w, n) / sqrt(d2 + 0.0004) - 0.16, 0.0) * (1.0 - smoothstep(0.02, 0.13, d2));
    }
    O = vec4(clamp(1.0 - 1.35 * sum / 14.0, 0.0, 1.0), p.z, 0.0, 1.0);
}
"""
SOFTEN_FRAGMENT = """#version 330 core
in vec2 U; out vec4 O; uniform sampler2D source; uniform vec2 way;
void main() {
    vec2 mid = texture(source, U).rg; float sum = mid.r, all = 1.0;
    for (int i = -3; i <= 3; i++) { if (i == 0) continue; vec2 s = texture(source, U + way * float(i)).rg; float w = exp(-float(i * i) * 0.14) * max(0.0, 1.0 - abs(s.g - mid.g) * 7.0 / (1.0 + mid.g * 0.4)); sum += s.r * w; all += w; }
    O = vec4(sum / all, mid.g, 0.0, 1.0);
}
"""
DOWN_FRAGMENT = """#version 330 core
in vec2 U; out vec4 O; uniform sampler2D source; uniform vec2 px; uniform float first;
vec3 s(float x, float y) { vec3 c = min(texture(source, U + vec2(x, y) * px).rgb, vec3(12.0)); if (first > 0.5) { float l = max(c.r, max(c.g, c.b)); c *= smoothstep(0.85, 1.9, l); } return c; }
void main() { O = vec4(s(0, 0) * 0.25 + (s(-1, -1) + s(1, -1) + s(-1, 1) + s(1, 1)) * 0.125 + (s(-2, 0) + s(2, 0) + s(0, 2) + s(0, -2)) * 0.0625, 1.0); }
"""
UP_FRAGMENT = """#version 330 core
in vec2 U; out vec4 O; uniform sampler2D source; uniform vec2 px; uniform float first;
vec3 s(float x, float y) { return texture(source, U + vec2(x, y) * px).rgb; }
void main() { O = vec4((s(0, 0) * 4.0 + (s(-1, 0) + s(1, 0) + s(0, 1) + s(0, -1)) * 2.0 + s(-1, -1) + s(1, -1) + s(-1, 1) + s(1, 1)) / 16.0 * first, 1.0); }
"""
LAST_FRAGMENT = """#version 330 core
in vec2 U; out vec4 O; uniform sampler2D source; uniform sampler2D glow; uniform sampler2D corners; uniform vec3 effects;   // glow, corners, time
void main() {
    vec3 c = texture(source, U).rgb; float l = max(c.r, max(c.g, c.b));
    c *= mix(1.0, texture(corners, U).r, effects.y * (1.0 - smoothstep(0.8, 1.6, l)));
    c += texture(glow, U).rgb * effects.x;
    vec2 q = U - 0.5; c *= 1.0 - 0.42 * dot(q, q);
    l = max(c.r, max(c.g, c.b));
    if (l > 0.62) { float t = 0.62 + 0.38 * (1.0 - exp(-(l - 0.62) / 0.38 * 0.72)); c = mix(c * (t / l), vec3(t), smoothstep(1.2, 7.0, l) * 0.65); }
    c = pow(max(c, 0.0), vec3(1.0 / 2.2));
    c += (fract(sin(dot(gl_FragCoord.xy + effects.z, vec2(12.9898, 78.233))) * 43758.5453) - 0.5) * 0.010;
    O = vec4(c, 1.0);
}
"""


def box_mesh(width=BOX_W, height=BOX_H, depth=BOX_D, edge=0.0035) -> numpy.ndarray:
    """One box, standing, its middle at z = 0: position, normal, uv (top of the picture at the top). Its edges are rounded a little:
    they catch the light."""
    half = numpy.array((width / 2, height / 2, depth / 2))
    out = []

    def uv(p, axis, sign):
        across = (p[0] / width, p[0] / width, p[2] / depth)
        if axis == 2:
            return 0.5 - sign * across[0], 1 - p[1] / height
        if axis == 0:
            return 0.5 + sign * across[2], 1 - p[1] / height
        return 0.5 - across[0], 0.5 - p[2] / depth

    def corner(signs, axis):
        """Point of the corner nearest to one of its three sides."""
        p = half * signs - edge * numpy.array(signs) * (numpy.arange(3) != axis)
        p[1] += height / 2
        n = numpy.zeros(3)
        n[axis] = signs[axis]
        return p, n

    def triangle(points):
        for (p, n), t in points:
            out.append((*p, *n, *t))
    for axis in range(3):
        b, c = (axis + 1) % 3, (axis + 2) % 3
        for sign in (-1, 1):
            four = []
            for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                signs = [0, 0, 0]
                signs[axis], signs[b], signs[c] = sign, i, j
                point = corner(signs, axis)
                four.append((point, uv(point[0], axis, sign)))
            triangle((four[0], four[1], four[2]))
            triangle((four[0], four[2], four[3]))
    for axis in range(3):                       # the twelve edges, between two sides
        b, c = (axis + 1) % 3, (axis + 2) % 3
        for i in (-1, 1):
            for j in (-1, 1):
                ends = []
                for k in (-1, 1):
                    signs = [0, 0, 0]
                    signs[axis], signs[b], signs[c] = k, i, j
                    for side in (b, c):
                        point = corner(signs, side)
                        ends.append((point, uv(point[0], side, signs[side])))
                triangle((ends[0], ends[1], ends[3]))
                triangle((ends[0], ends[3], ends[2]))
    for i in (-1, 1):
        for j in (-1, 1):
            for k in (-1, 1):
                signs = (i, j, k)
                points = [corner(signs, side) for side in range(3)]
                triangle([(point, uv(point[0], side, signs[side])) for side, point in enumerate(points)])
    return numpy.array(out, dtype=numpy.float32)


def ground_shade(width: float, length: float, solids, size=256) -> numpy.ndarray:
    """Soft dark around what stands on the floor (walls included), seen from above: size x size, 0..255."""
    xs, zs = (numpy.arange(size) + 0.5) / size * width, (numpy.arange(size) + 0.5) / size * length
    shade = numpy.ones((size, size))
    for x0, z0, x1, z1, high in solids:
        dx = numpy.maximum(numpy.maximum(x0 - xs, xs - x1), 0)[None, :]
        dz = numpy.maximum(numpy.maximum(z0 - zs, zs - z1), 0)[:, None]
        reach = 0.10 + 0.22 * min(high, 1.5)
        shade *= 1 - 0.62 * numpy.exp(-numpy.hypot(dx, dz) / reach)
    for d in (xs[None, :], width - xs[None, :], zs[:, None], length - zs[:, None]):
        shade *= 1 - 0.35 * numpy.exp(-d / 0.30)
    return (numpy.clip(shade, 0, 1) * 255).astype(numpy.uint8)


# ---------------------------------------------------------------------------
# The painter
# ---------------------------------------------------------------------------

class Painter:
    SAMPLES = 4
    UNITS = {"covers": 0, "signs": 0, "art": 1, "screens": 2, "tv": 3, "ticker": 4, "ground": 5, "mirror": 6, "source": 0, "glow": 1, "corners": 2, "depth": 0}

    def __init__(self, full=True):
        gl = _gl()
        self.full = full
        self.size = (0, 0)
        self.frames: dict[str, tuple] = {}              # name -> (framebuffer, texture or None, width, height)
        self.owned: list[tuple] = []                    # what goes with the size of the picture
        self.texture = None
        self.programs = {name: self._program(*sources) for name, sources in (
            ("room", (ROOM_VERTEX, ROOM_FRAGMENT)), ("box", (BOX_VERTEX, BOX_FRAGMENT)), ("dust", (DUST_VERTEX, DUST_FRAGMENT)), ("dark", (FULL_VERTEX, DARK_FRAGMENT)),
            ("corners", (FULL_VERTEX, CORNERS_FRAGMENT)), ("soften", (FULL_VERTEX, SOFTEN_FRAGMENT)), ("down", (FULL_VERTEX, DOWN_FRAGMENT)),
            ("up", (FULL_VERTEX, UP_FRAGMENT)), ("last", (FULL_VERTEX, LAST_FRAGMENT)))}
        self.places: dict[tuple, int] = {}
        self.room_vao, self.room_vbo, self.room_count = gl.glGenVertexArrays(1), gl.glGenBuffers(1), 0
        self.prop_vao, self.prop_vbo = gl.glGenVertexArrays(1), gl.glGenBuffers(1)
        self.ranges: dict[str, tuple] = {}              # name -> (first corner, corners) of a thing that moves
        for vao, vbo in ((self.room_vao, self.room_vbo), (self.prop_vao, self.prop_vbo)):
            gl.glBindVertexArray(vao)
            gl.glBindBuffer(gl.GL_ARRAY_BUFFER, vbo)
            self._layout(((0, 3), (1, 3), (2, 3), (3, 4)), 13)
        mesh = box_mesh()
        self.box_vao, self.box_vbo, self.box_instances, self.box_count = gl.glGenVertexArrays(1), gl.glGenBuffers(1), gl.glGenBuffers(1), len(mesh)
        gl.glBindVertexArray(self.box_vao)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.box_vbo)
        gl.glBufferData(gl.GL_ARRAY_BUFFER, mesh.nbytes, mesh, gl.GL_STATIC_DRAW)
        self._layout(((0, 3), (1, 3), (2, 2)), 8)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.box_instances)
        self._layout(((3, 4), (4, 4), (5, 4), (6, 2)), STRIDE, 1)
        self.empty_vao = gl.glGenVertexArrays(1)
        gl.glBindVertexArray(0)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, 0)
        self.covers, self.capacity, self.cover_size = None, 0, (0, 0)
        self.sharp = 0.0
        with contextlib.suppress(Exception):            # covers seen from the side stay readable
            extensions = {gl.glGetStringi(gl.GL_EXTENSIONS, i).decode() for i in range(gl.glGetIntegerv(gl.GL_NUM_EXTENSIONS))}
            if "GL_EXT_texture_filter_anisotropic" in extensions or "GL_ARB_texture_filter_anisotropic" in extensions:
                self.sharp = min(8.0, float(gl.glGetFloatv(0x84FF)))
        self.signs = self.hand = self.art = None
        self.screens = self._array(*SCREEN_SIZE, 4, 1)
        self.tv, self.ticker, self.ground = self._flat(*TV_SIZE), self._flat(*TICKER_SIZE, near=True), self._flat(256, 256)
        black = numpy.zeros(TV_SIZE[0] * TV_SIZE[1] * 3, dtype=numpy.uint8)
        for layer in range(4):
            self.screen(layer, black[:SCREEN_SIZE[0] * SCREEN_SIZE[1] * 3])
        self.television(black)
        self.timer, self.waiting, self.cost = None, False, []       # milliseconds of the last pictures on the graphics card
        with contextlib.suppress(Exception):
            self.timer = int(gl.glGenQueries(1)[0]) if hasattr(gl.glGenQueries(1), "__len__") else int(gl.glGenQueries(1))

    # ---- programs, textures ---------------------------------------------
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
        gl.glUseProgram(program)
        for name, unit in self.UNITS.items():
            if (at := gl.glGetUniformLocation(program, name)) >= 0:
                gl.glUniform1i(at, unit)
        gl.glUseProgram(0)
        return program

    def _at(self, program: str, uniform: str) -> int:
        key = (program, uniform)
        if key not in self.places:
            self.places[key] = _gl().glGetUniformLocation(self.programs[program], uniform)
        return self.places[key]

    @staticmethod
    def _layout(parts, stride: int, divisor=0):
        gl = _gl()
        offset = 0
        for where, count in parts:
            gl.glEnableVertexAttribArray(where)
            gl.glVertexAttribPointer(where, count, gl.GL_FLOAT, gl.GL_FALSE, stride * 4, ctypes.c_void_p(offset * 4))
            if divisor:
                gl.glVertexAttribDivisor(where, divisor)
            offset += count

    def _array(self, width: int, height: int, layers: int, mips: int):
        """Empty pile of pictures of the same size (their colours are read in real amounts of light)."""
        gl = _gl()
        texture = gl.glGenTextures(1)
        gl.glBindTexture(gl.GL_TEXTURE_2D_ARRAY, texture)
        for level in range(mips):
            gl.glTexImage3D(gl.GL_TEXTURE_2D_ARRAY, level, gl.GL_SRGB8, max(1, width >> level), max(1, height >> level), layers, 0, gl.GL_RGB, gl.GL_UNSIGNED_BYTE, None)
        for name, value in ((gl.GL_TEXTURE_MAX_LEVEL, mips - 1), (gl.GL_TEXTURE_MIN_FILTER, gl.GL_LINEAR_MIPMAP_LINEAR if mips > 1 else gl.GL_LINEAR), (gl.GL_TEXTURE_MAG_FILTER, gl.GL_LINEAR),
                            (gl.GL_TEXTURE_WRAP_S, gl.GL_CLAMP_TO_EDGE), (gl.GL_TEXTURE_WRAP_T, gl.GL_CLAMP_TO_EDGE)):
            gl.glTexParameteri(gl.GL_TEXTURE_2D_ARRAY, name, value)
        if getattr(self, "sharp", 0) and mips > 1:
            gl.glTexParameterf(gl.GL_TEXTURE_2D_ARRAY, 0x84FE, self.sharp)
        gl.glBindTexture(gl.GL_TEXTURE_2D_ARRAY, 0)
        return texture

    @staticmethod
    def _flat(width: int, height: int, near=False):
        gl = _gl()
        texture = gl.glGenTextures(1)
        gl.glBindTexture(gl.GL_TEXTURE_2D, texture)
        for name, value in ((gl.GL_TEXTURE_MIN_FILTER, gl.GL_NEAREST if near else gl.GL_LINEAR), (gl.GL_TEXTURE_MAG_FILTER, gl.GL_NEAREST if near else gl.GL_LINEAR),
                            (gl.GL_TEXTURE_WRAP_S, gl.GL_REPEAT if near else gl.GL_CLAMP_TO_EDGE), (gl.GL_TEXTURE_WRAP_T, gl.GL_CLAMP_TO_EDGE)):
            gl.glTexParameteri(gl.GL_TEXTURE_2D, name, value)
        gl.glBindTexture(gl.GL_TEXTURE_2D, 0)
        return texture

    @staticmethod
    def put(texture, layer: int, size: tuple, levels: list[bytes]):
        gl = _gl()
        gl.glBindTexture(gl.GL_TEXTURE_2D_ARRAY, texture)
        gl.glPixelStorei(gl.GL_UNPACK_ALIGNMENT, 1)
        w, h = size
        for level, data in enumerate(levels):
            gl.glTexSubImage3D(gl.GL_TEXTURE_2D_ARRAY, level, 0, 0, layer, max(1, w >> level), max(1, h >> level), 1, gl.GL_RGB, gl.GL_UNSIGNED_BYTE, data)
        gl.glPixelStorei(gl.GL_UNPACK_ALIGNMENT, 4)
        gl.glBindTexture(gl.GL_TEXTURE_2D_ARRAY, 0)

    def _paint(self, texture, size: tuple, data, inner, outer):
        gl = _gl()
        gl.glBindTexture(gl.GL_TEXTURE_2D, texture)
        gl.glPixelStorei(gl.GL_UNPACK_ALIGNMENT, 1)
        gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, inner, *size, 0, outer, gl.GL_UNSIGNED_BYTE, data)
        gl.glPixelStorei(gl.GL_UNPACK_ALIGNMENT, 4)
        gl.glBindTexture(gl.GL_TEXTURE_2D, 0)

    def screen(self, layer: int, pixels):
        """Picture of an arcade machine: SCREEN_SIZE, RGB."""
        self.put(self.screens, layer, SCREEN_SIZE, [pixels.tobytes() if hasattr(pixels, "tobytes") else pixels])

    def television(self, pixels):
        gl = _gl()
        self._paint(self.tv, TV_SIZE, pixels.tobytes() if hasattr(pixels, "tobytes") else pixels, gl.GL_SRGB8, gl.GL_RGB)

    def message(self, pixels):
        """What the luminous band says: TICKER_SIZE, one byte a lamp."""
        gl = _gl()
        self._paint(self.ticker, TICKER_SIZE, pixels.tobytes(), gl.GL_R8, gl.GL_RED)

    def room_for(self, covers: int, size: tuple) -> bool:
        """Makes the pile of covers again if it is too small or of another size. True: everything in it has to be put back."""
        gl = _gl()
        most = int(gl.glGetIntegerv(gl.GL_MAX_ARRAY_TEXTURE_LAYERS))
        if self.covers is not None and self.cover_size == size and self.capacity >= min(covers, most):
            return False
        if self.covers is not None:
            gl.glDeleteTextures([self.covers])
        self.capacity, self.cover_size = min(most, covers + 64), size
        self.covers = self._array(*size, self.capacity, MIPS)
        return True

    def build(self, mesh: numpy.ndarray, signs: list[list], shade: numpy.ndarray):
        """What does not move. signs: levels of each sign, 1024 x 128."""
        gl = _gl()
        if self.signs is not None:
            gl.glDeleteTextures([self.signs])
        self.signs = self._array(1024, 128, len(signs), MIPS)
        for i, levels in enumerate(signs):
            self.put(self.signs, i, (1024, 128), levels)
        self._paint(self.ground, shade.shape[::-1], shade.tobytes(), gl.GL_R8, gl.GL_RED)
        self.room_count = len(mesh)
        self._fill(self.room_vbo, mesh)

    def furnish(self, parts: dict[str, numpy.ndarray], art: list[list], art_size: int, hand_size: tuple):
        """Once: the things that move, the artwork of the machines, the box in the hand."""
        self.hand = self._array(*hand_size, 3, 4)
        self.art = self._array(art_size, art_size, len(art), MIPS)
        for i, levels in enumerate(art):
            self.put(self.art, i, (art_size, art_size), levels)
        first, all_ = 0, []
        for name, mesh in parts.items():
            self.ranges[name] = (first, len(mesh))
            first += len(mesh)
            all_.append(mesh)
        self._fill(self.prop_vbo, numpy.concatenate(all_))

    @staticmethod
    def _fill(buffer, mesh):
        gl = _gl()
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, buffer)
        gl.glBufferData(gl.GL_ARRAY_BUFFER, mesh.nbytes, mesh, gl.GL_STATIC_DRAW)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, 0)

    # ---- pictures of this size -------------------------------------------
    def _frame(self, name: str, width: int, height: int, inner=None, outer=None, kind=None, depth=False, mips=False, filter_=None):
        """Framebuffer with a texture to read it. depth: with a depth of its own, not read."""
        gl = _gl()
        width, height = max(1, width), max(1, height)
        frame, texture = int(gl.glGenFramebuffers(1)), int(gl.glGenTextures(1))
        gl.glBindTexture(gl.GL_TEXTURE_2D, texture)
        gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, inner or gl.GL_RGBA16F, width, height, 0, outer or gl.GL_RGBA, kind or gl.GL_FLOAT, None)
        filter_ = filter_ or gl.GL_LINEAR
        for key, value in ((gl.GL_TEXTURE_MIN_FILTER, gl.GL_LINEAR_MIPMAP_LINEAR if mips else filter_), (gl.GL_TEXTURE_MAG_FILTER, filter_),
                           (gl.GL_TEXTURE_WRAP_S, gl.GL_CLAMP_TO_EDGE), (gl.GL_TEXTURE_WRAP_T, gl.GL_CLAMP_TO_EDGE)):
            gl.glTexParameteri(gl.GL_TEXTURE_2D, key, value)
        if mips:
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MAX_LEVEL, 4)
            gl.glGenerateMipmap(gl.GL_TEXTURE_2D)
        gl.glBindTexture(gl.GL_TEXTURE_2D, 0)
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, frame)
        where = gl.GL_DEPTH_ATTACHMENT if outer == gl.GL_DEPTH_COMPONENT else gl.GL_COLOR_ATTACHMENT0
        gl.glFramebufferTexture2D(gl.GL_FRAMEBUFFER, where, gl.GL_TEXTURE_2D, texture, 0)
        if depth:
            buffer = int(gl.glGenRenderbuffers(1))
            gl.glBindRenderbuffer(gl.GL_RENDERBUFFER, buffer)
            gl.glRenderbufferStorage(gl.GL_RENDERBUFFER, gl.GL_DEPTH_COMPONENT24, width, height)
            gl.glBindRenderbuffer(gl.GL_RENDERBUFFER, 0)
            gl.glFramebufferRenderbuffer(gl.GL_FRAMEBUFFER, gl.GL_DEPTH_ATTACHMENT, gl.GL_RENDERBUFFER, buffer)
            self.owned.append(("buffer", buffer))
        self.owned += [("frame", frame), ("texture", texture)]
        self.frames[name] = (frame, texture, width, height)

    def resize(self, width: int, height: int):
        if self.size == (width, height):
            return
        gl = _gl()
        for kind, thing in self.owned:
            {"frame": gl.glDeleteFramebuffers, "buffer": gl.glDeleteRenderbuffers}.get(kind, lambda n, x: gl.glDeleteTextures(x))(1, [thing])
        self.owned, self.frames, self.size = [], {}, (width, height)
        samples = min(self.SAMPLES, int(gl.glGetIntegerv(gl.GL_MAX_SAMPLES)))
        frame = int(gl.glGenFramebuffers(1))
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, frame)
        for where, inner in ((gl.GL_COLOR_ATTACHMENT0, gl.GL_RGBA16F), (gl.GL_DEPTH_ATTACHMENT, gl.GL_DEPTH_COMPONENT24)):
            buffer = int(gl.glGenRenderbuffers(1))
            gl.glBindRenderbuffer(gl.GL_RENDERBUFFER, buffer)
            gl.glRenderbufferStorageMultisample(gl.GL_RENDERBUFFER, samples, inner, width, height)
            gl.glFramebufferRenderbuffer(gl.GL_FRAMEBUFFER, where, gl.GL_RENDERBUFFER, buffer)
            self.owned.append(("buffer", buffer))
        gl.glBindRenderbuffer(gl.GL_RENDERBUFFER, 0)
        self.owned.append(("frame", frame))
        self.frames["scene"] = (frame, None, width, height)
        self._frame("light", width, height)
        self._frame("depth", width, height, gl.GL_DEPTH_COMPONENT24, gl.GL_DEPTH_COMPONENT, gl.GL_UNSIGNED_INT, filter_=gl.GL_NEAREST)
        self._frame("mirror", width // 2, height // 2, depth=True, mips=True)
        for name in ("corners", "corners2"):
            self._frame(name, width // 2, height // 2, gl.GL_RG16F, gl.GL_RG)
        w, h = width, height
        for i in range(5):
            w, h = w // 2, h // 2
            self._frame(f"glow{i}", w, h)
        self._frame("final", width, height, gl.GL_RGBA8, gl.GL_RGBA, gl.GL_UNSIGNED_BYTE)
        self.texture = self.frames["final"][1]
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)

    # ---- one picture -----------------------------------------------------
    def _use(self, name: str, camera, scene: dict, **numbers):
        gl = _gl()
        gl.glUseProgram(self.programs[name])
        gl.glUniformMatrix4fv(self._at(name, "camera"), 1, gl.GL_TRUE, numpy.asarray(camera, dtype=numpy.float32))
        gl.glUniform3f(self._at(name, "eye"), *(float(x) for x in scene["eye"]))
        gl.glUniform4f(self._at(name, "room"), *(float(x) for x in scene["room"]))
        gl.glUniform1f(self._at(name, "now"), float(scene["now"]))
        if name != "dust":
            rows, spots = scene["rows"][:16], scene["spots"][:MAX_SPOTS]
            gl.glUniform1i(self._at(name, "row_count"), len(rows))
            gl.glUniform1fv(self._at(name, "rows"), len(rows), numpy.array(rows, dtype=numpy.float32))
            gl.glUniform1fv(self._at(name, "power"), len(rows), numpy.array(scene["power"][:16], dtype=numpy.float32))
            gl.glUniform1i(self._at(name, "spot_count"), len(spots))
            if spots:
                gl.glUniform4fv(self._at(name, "spots"), len(spots), numpy.array([s[:4] for s in spots], dtype=numpy.float32))
                gl.glUniform3fv(self._at(name, "glows"), len(spots), numpy.array([s[4:7] for s in spots], dtype=numpy.float32))
            gl.glUniform4f(self._at(name, "outside"), *(float(x) for x in scene["outside"]))
        for key, value in numbers.items():
            gl.glUniform1f(self._at(name, key), value)

    @staticmethod
    def _bind(unit: int, texture, array=False):
        gl = _gl()
        gl.glActiveTexture(gl.GL_TEXTURE0 + unit)
        gl.glBindTexture(gl.GL_TEXTURE_2D_ARRAY if array else gl.GL_TEXTURE_2D, texture)

    def _world(self, camera, scene: dict, size: tuple, mirror: bool, shiny: bool):
        """The shop, then the boxes, then the glass."""
        gl = _gl()
        self._use("room", camera, scene, tape=float(scene.get("tape", 0.0)))
        gl.glUniform4f(self._at("room", "screen"), *size, 1.0 if shiny else 0.0, 1.0 if mirror else 0.0)
        for name, texture, array in (("signs", self.signs, True), ("art", self.art, True), ("screens", self.screens, True), ("tv", self.tv, False),
                                     ("ticker", self.ticker, False), ("ground", self.ground, False), ("mirror", 0 if mirror else self.frames["mirror"][1], False)):
            self._bind(self.UNITS[name], texture, array)
        model = self._at("room", "model")
        still = numpy.eye(4, dtype=numpy.float32)
        gl.glUniformMatrix4fv(model, 1, gl.GL_TRUE, still)
        gl.glBindVertexArray(self.room_vao)
        gl.glDrawArrays(gl.GL_TRIANGLES, 0, self.room_count)
        gl.glBindVertexArray(self.prop_vao)
        late = []
        for name, matrix in scene["props"]:
            if name.startswith("glass"):
                late.append((name, matrix))
                continue
            gl.glUniformMatrix4fv(model, 1, gl.GL_TRUE, numpy.asarray(matrix, dtype=numpy.float32))
            gl.glDrawArrays(gl.GL_TRIANGLES, *self.ranges[name])
        self._use("box", camera, scene, hand=0.0)
        self._bind(0, self.covers, True)
        self._boxes(scene["boxes"])
        if late:
            self._use("room", camera, scene)
            gl.glEnable(gl.GL_BLEND)
            gl.glBlendFunc(gl.GL_ONE, gl.GL_ONE_MINUS_SRC_ALPHA)
            gl.glDepthMask(gl.GL_FALSE)
            gl.glBindVertexArray(self.prop_vao)
            for name, matrix in late:
                gl.glUniformMatrix4fv(model, 1, gl.GL_TRUE, numpy.asarray(matrix, dtype=numpy.float32))
                gl.glDrawArrays(gl.GL_TRIANGLES, *self.ranges[name])
            gl.glDepthMask(gl.GL_TRUE)
            gl.glDisable(gl.GL_BLEND)

    def _step(self, program: str, target: str, *textures, **numbers):
        """One pass over a whole picture."""
        gl = _gl()
        frame, _, width, height = self.frames[target]
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, frame)
        gl.glViewport(0, 0, width, height)
        gl.glUseProgram(self.programs[program])
        for unit, texture in enumerate(textures):
            self._bind(unit, texture)
        for key, value in numbers.items():
            value = value if isinstance(value, tuple) else (value,)
            getattr(gl, f"glUniform{len(value)}f")(self._at(program, key), *(float(v) for v in value))
        gl.glBindVertexArray(self.empty_vao)
        gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)

    def _clear(self, name: str):
        gl = _gl()
        frame, _, width, height = self.frames[name]
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, frame)
        gl.glViewport(0, 0, width, height)
        gl.glClearColor(0.002, 0.002, 0.004, 1.0)
        gl.glClear(gl.GL_COLOR_BUFFER_BIT | gl.GL_DEPTH_BUFFER_BIT)

    def _measure(self):
        """Time of the pictures before, without waiting for them."""
        gl = _gl()
        if self.timer and self.waiting and gl.glGetQueryObjectiv(self.timer, gl.GL_QUERY_RESULT_AVAILABLE):
            self.cost = [*self.cost[-19:], float(gl.glGetQueryObjectuiv(self.timer, gl.GL_QUERY_RESULT)) / 1e6]
            self.waiting = False

    def draw(self, scene: dict, hand: dict | None = None, dark=0.0):
        """scene: eye, yaw, pitch, fov, room, rows, power, spots, outside, now, boxes, props, tape.
        hand: matrix (in front of the eye), fov, colour, draft (its cover in the pile, None once printed in big), dark."""
        gl = _gl()
        width, height = self.size
        before = [int(x) for x in gl.glGetIntegerv(gl.GL_VIEWPORT)]
        scissor = gl.glIsEnabled(gl.GL_SCISSOR_TEST)
        full, timed = self.full, False
        try:
            with contextlib.suppress(Exception):
                self._measure()
                if self.timer and not self.waiting:
                    gl.glBeginQuery(gl.GL_TIME_ELAPSED, self.timer)
                    timed = True
            for state in (gl.GL_SCISSOR_TEST, gl.GL_BLEND, gl.GL_CULL_FACE):
                gl.glDisable(state)
            gl.glEnable(gl.GL_DEPTH_TEST)
            aspect = width / max(1, height)
            view, proj = view_matrices(scene["eye"], scene["yaw"], scene["pitch"], aspect, scene["fov"])
            camera = proj @ view
            shiny = full and scene["shiny"]
            if shiny:                                   # the same shop, from under the floor
                self._clear("mirror")
                self._world(camera @ numpy.diag((1.0, -1.0, 1.0, 1.0)), scene, self.frames["mirror"][2:], True, False)
                self._bind(0, self.frames["mirror"][1])
                gl.glGenerateMipmap(gl.GL_TEXTURE_2D)
            self._clear("scene")
            self._world(camera, scene, self.size, False, shiny)
            if full:
                gl.glEnable(gl.GL_BLEND)
                gl.glBlendFunc(gl.GL_ONE, gl.GL_ONE)
                gl.glDepthMask(gl.GL_FALSE)
                gl.glEnable(gl.GL_PROGRAM_POINT_SIZE)
                self._use("dust", camera, scene, high=float(height))
                gl.glBindVertexArray(self.empty_vao)
                gl.glDrawArrays(gl.GL_POINTS, 0, 400)
                gl.glDisable(gl.GL_PROGRAM_POINT_SIZE)
                gl.glDepthMask(gl.GL_TRUE)
                gl.glDisable(gl.GL_BLEND)
                gl.glBindFramebuffer(gl.GL_READ_FRAMEBUFFER, self.frames["scene"][0])
                gl.glBindFramebuffer(gl.GL_DRAW_FRAMEBUFFER, self.frames["depth"][0])
                gl.glBlitFramebuffer(0, 0, width, height, 0, 0, width, height, gl.GL_DEPTH_BUFFER_BIT, gl.GL_NEAREST)
            gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self.frames["scene"][0])
            gl.glViewport(0, 0, width, height)
            shade = max(dark, hand["dark"] if hand else 0.0)
            if shade > 0:
                gl.glEnable(gl.GL_BLEND)
                gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)
                gl.glDisable(gl.GL_DEPTH_TEST)
                gl.glUseProgram(self.programs["dark"])
                gl.glUniform1f(self._at("dark", "dark"), shade)
                gl.glBindVertexArray(self.empty_vao)
                gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)
                gl.glDisable(gl.GL_BLEND)
                gl.glEnable(gl.GL_DEPTH_TEST)
            if hand:
                gl.glClear(gl.GL_DEPTH_BUFFER_BIT)
                view, proj = view_matrices((0.0, 0.0, 0.0), 0.0, 0.0, aspect, hand["fov"])
                own = {**scene, "eye": numpy.linalg.inv(hand["matrix"])[:3, 3]}
                printed = hand["draft"] is None
                self._use("box", proj @ view @ hand["matrix"], own, hand=2.0 if printed else 1.0)
                self._bind(0, self.hand if printed else self.covers, True)
                self._boxes(numpy.array([[0, 0, 0, 0, 1, 0, hand["draft"] or 0, 0, *hand["colour"], 1, 0, 0]], dtype=numpy.float32))
            gl.glBindFramebuffer(gl.GL_READ_FRAMEBUFFER, self.frames["scene"][0])
            gl.glBindFramebuffer(gl.GL_DRAW_FRAMEBUFFER, self.frames["light"][0])
            gl.glBlitFramebuffer(0, 0, width, height, 0, 0, width, height, gl.GL_COLOR_BUFFER_BIT, gl.GL_NEAREST)
            gl.glDisable(gl.GL_DEPTH_TEST)
            if full:
                half = self.frames["corners"][2:]
                tan = math.tan(math.radians(scene["fov"]) / 2)
                self._step("corners", "corners", self.frames["depth"][1], lens=(tan * aspect, tan, 0.05, 60.0))
                self._step("soften", "corners2", self.frames["corners"][1], way=(1 / half[0], 0.0))
                self._step("soften", "corners", self.frames["corners2"][1], way=(0.0, 1 / half[1]))
                source = self.frames["light"]
                for i in range(5):
                    self._step("down", f"glow{i}", source[1], px=(1 / source[2], 1 / source[3]), first=float(i == 0))
                    source = self.frames[f"glow{i}"]
                gl.glEnable(gl.GL_BLEND)
                gl.glBlendFunc(gl.GL_ONE, gl.GL_ONE)
                for i in range(4, 0, -1):
                    source = self.frames[f"glow{i}"]
                    self._step("up", f"glow{i - 1}", source[1], px=(1 / source[2], 1 / source[3]), first=0.85)
                gl.glDisable(gl.GL_BLEND)
            fade = 1.0 - (hand["dark"] / BEHIND if hand else 0.0)
            self._step("last", "final", self.frames["light"][1], self.frames["glow0"][1], self.frames["corners"][1],
                       effects=(0.16 if full else 0.0, max(0.0, fade) if full else 0.0, (scene["now"] * 60) % 97))
        finally:
            if timed:
                with contextlib.suppress(Exception):
                    gl.glEndQuery(gl.GL_TIME_ELAPSED)
                    self.waiting = True
            gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)
            gl.glBindVertexArray(0)
            gl.glBindBuffer(gl.GL_ARRAY_BUFFER, 0)
            for unit in range(6, -1, -1):
                gl.glActiveTexture(gl.GL_TEXTURE0 + unit)
                gl.glBindTexture(gl.GL_TEXTURE_2D_ARRAY, 0)
                gl.glBindTexture(gl.GL_TEXTURE_2D, 0)
            gl.glUseProgram(0)
            gl.glDepthMask(gl.GL_TRUE)
            gl.glDisable(gl.GL_DEPTH_TEST)
            gl.glDisable(gl.GL_BLEND)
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
