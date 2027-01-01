"""
Picture styles in Ren'Py games: Shift+S in the game changes the look of the picture, live.

Cinema, VHS, Comic book, Neon, Film noir. Pictures, animations and videos of the story change; the text, the choices and the
menus stay sharp on top. Nothing is written in the game's files or saves: the graphics card draws it, at each picture.

Needs Ren'Py 7.4 or newer (shaders): an older game says so when the key is pressed.
Part of the Ren'Py preferences file (installdate.renpy_prefs_script). Python 2 and 3.
"""

DEFAULTS = {
    "styles": True,             # the script is added; a game starts with the style you left it in
}
NAMES = (("cinema", "Cinema"), ("vhs", "VHS"), ("comic", "Comic book"), ("neon", "Neon"), ("noir", "Film noir"))

# GLSL, for each style. v: place in the picture (0..1), s: size of a dot of a 720-line picture, c: the picture there
# (colours multiplied by the alpha, like everything in Ren'Py), L: weights of a grey. To be left in x (colours).
SHADERS = {
    "cinema": """
        vec3 g = vec3(0.0);
        for (int i = 0; i < 8; i++) {
            vec2 o = vec2(cos(float(i) * 0.7854), sin(float(i) * 0.7854)) * s;
            g += max(texture2D(tex0, v + o * 8.0).rgb - 0.6, 0.0) + max(texture2D(tex0, v + o * 20.0).rgb - 0.6, 0.0);
        }
        vec3 x = c.rgb * 0.97 + g * 0.020 * c.a;
        float l = dot(x, L);
        x += mix(vec3(-0.035, 0.008, 0.045), vec3(0.030, 0.006, -0.040), smoothstep(0.12, 0.75, l)) * c.a;
        x = clamp(x, 0.0, 1.0);
        x = mix(x, x * x * (3.0 - 2.0 * x), 0.50);
        float r = length((v - 0.5) * vec2(1.15, 1.0));
        x *= 1.0 - 0.50 * smoothstep(0.36, 0.90, r);
        x += (n - 0.5) * 0.035 * c.a;
        x *= step(0.062, v.y) * step(v.y, 0.938);
    """,
    "vhs": """
        float t = u_f95s_time;
        float line = floor(v.y * 260.0);
        float jump = fract(sin(line * 12.9898 + floor(t * 24.0) * 78.233) * 43758.5453) - 0.5;
        float track = 1.0 - smoothstep(0.0, 0.045, abs(fract(t / 13.0) * 4.5 - 0.1 - v.y));
        float foot = smoothstep(0.972, 0.990, v.y);
        float away = sin(v.y * 95.0 + t * 7.0) * 0.0005 + sin(v.y * 9.0 + t * 1.7) * 0.0010 + jump * (track * 0.014 + foot * 0.05);
        vec2 p = vec2(v.x + away, v.y);
        vec3 near = (texture2D(tex0, p).rgb * 2.0 + texture2D(tex0, p + vec2(0.0013, 0.0)).rgb + texture2D(tex0, p - vec2(0.0013, 0.0)).rgb) * 0.25;
        vec3 wide = vec3(0.0);
        for (int i = 0; i < 8; i++) wide += texture2D(tex0, p - vec2(0.0015 + float(i) * 0.0019, 0.0)).rgb;
        wide *= 0.125;
        float y = dot(near, L);
        float a = dot(wide, vec3(0.596, -0.274, -0.322)) * 1.25;
        float b = dot(wide, vec3(0.211, -0.523, 0.312)) * 1.25;
        vec3 x = vec3(y + 0.956 * a + 0.621 * b, y - 0.272 * a - 0.647 * b, y - 1.106 * a + 1.703 * b);
        x = x * 0.90 + 0.035 * c.a;
        x *= 0.94 + 0.06 * sin(v.y * 260.0 * 6.2832);
        x += ((n - 0.5) * (0.085 + foot * 0.5) + track * step(0.86, n) * 0.5) * c.a;
    """,
    "comic": """
        vec3 best = c.rgb;
        float least = 1000.0;
        for (int q = 0; q < 4; q++) {
            vec2 side = vec2(q == 0 || q == 2 ? -1.0 : 1.0, q < 2 ? -1.0 : 1.0);
            vec3 sum = vec3(0.0);
            vec3 sq = vec3(0.0);
            for (int i = 0; i < 3; i++) for (int j = 0; j < 3; j++) {
                vec3 k = texture2D(tex0, v + side * vec2(float(i), float(j)) * s * 1.7).rgb;
                sum += k;
                sq += k * k;
            }
            sum /= 9.0;
            float spread = dot(abs(sq / 9.0 - sum * sum), vec3(1.0));
            if (spread < least) { least = spread; best = sum; }
        }
        float l = dot(best, L);
        float steps = 6.0;
        float flat_ = (floor(l * steps) + smoothstep(0.35, 0.65, fract(l * steps))) / steps;
        vec3 x = best * (flat_ + 0.06) / max(l, 0.05);
        x = mix(vec3(dot(x, L)), x, 1.35);
        vec2 o = s * 1.3;
        float h1 = dot(texture2D(tex0, v + vec2(-o.x, -o.y)).rgb, L);
        float h2 = dot(texture2D(tex0, v + vec2(0.0, -o.y)).rgb, L);
        float h3 = dot(texture2D(tex0, v + vec2(o.x, -o.y)).rgb, L);
        float h4 = dot(texture2D(tex0, v + vec2(-o.x, 0.0)).rgb, L);
        float h6 = dot(texture2D(tex0, v + vec2(o.x, 0.0)).rgb, L);
        float h7 = dot(texture2D(tex0, v + vec2(-o.x, o.y)).rgb, L);
        float h8 = dot(texture2D(tex0, v + vec2(0.0, o.y)).rgb, L);
        float h9 = dot(texture2D(tex0, v + vec2(o.x, o.y)).rgb, L);
        float ex = h3 + 2.0 * h6 + h9 - h1 - 2.0 * h4 - h7;
        float ey = h7 + 2.0 * h8 + h9 - h1 - 2.0 * h2 - h3;
        float edge = sqrt(ex * ex + ey * ey);
        vec2 grid = vec2(v.x / s.x + v.y / s.y, v.x / s.x - v.y / s.y) * 0.7071 / 6.0;
        float ink = length(fract(grid) - 0.5);
        float dark = 1.0 - smoothstep(0.0, 0.50, l);
        x *= 1.0 - 0.38 * (1.0 - smoothstep(dark * 0.62 - 0.10, dark * 0.62 + 0.04, ink)) * step(0.02, dark);
        x *= vec3(1.03, 1.0, 0.93);
        x *= 1.0 - 0.80 * smoothstep(0.38, 1.10, edge);
    """,
    "neon": """
        float tube = 0.0;
        float halo = 0.0;
        for (int i = 0; i < 3; i++) {
            vec2 o = s * (i == 0 ? 1.2 : (i == 1 ? 4.0 : 9.0));
            vec3 dx = texture2D(tex0, v + vec2(o.x, 0.0)).rgb - texture2D(tex0, v - vec2(o.x, 0.0)).rgb;
            vec3 dy = texture2D(tex0, v + vec2(0.0, o.y)).rgb - texture2D(tex0, v - vec2(0.0, o.y)).rgb;
            float e = length(dx) + length(dy);
            if (i == 0) tube = smoothstep(0.30, 1.10, e);
            else halo += smoothstep(0.35, 1.60, e) * (i == 1 ? 0.45 : 0.30);
        }
        float l = dot(c.rgb, L);
        vec3 x = mix(vec3(0.030, 0.008, 0.115), vec3(0.30, 0.06, 0.58), smoothstep(0.02, 0.34, l));
        x = mix(x, vec3(0.98, 0.16, 0.66), smoothstep(0.26, 0.62, l));
        x = mix(x, vec3(0.52, 0.93, 1.00), smoothstep(0.62, 0.97, l));
        x = mix(x, c.rgb * vec3(0.95, 0.78, 1.15), 0.34) * c.a;
        vec3 light = mix(vec3(0.05, 0.85, 1.00), vec3(1.00, 0.15, 0.80), 0.5 + 0.5 * sin(v.x * 4.2 + v.y * 3.1));
        x += light * (tube * 0.75 + halo) * c.a;
        x *= 0.92 + 0.05 * sin(v.y * 720.0 * 1.5708);
    """,
    "noir": """
        float t = u_f95s_time;
        float l = dot(c.rgb, vec3(0.38, 0.47, 0.15));
        float soft = dot((texture2D(tex0, v + vec2(s.x, 0.0) * 1.5).rgb + texture2D(tex0, v - vec2(s.x, 0.0) * 1.5).rgb) * 0.5, vec3(0.38, 0.47, 0.15));
        l = mix(l, soft, 0.35);
        l = smoothstep(0.06, 0.88, l);
        l = mix(l, l * l * (3.0 - 2.0 * l), 0.45);
        float r = length((v - vec2(0.5, 0.47)) * vec2(1.25, 1.05));
        l *= 1.0 - 0.88 * smoothstep(0.26, 0.82, r);
        float beat = fract(sin(floor(t * 14.0) * 91.17) * 43758.5453);
        l *= 0.965 + 0.05 * beat;
        float where = fract(sin(floor(t * 1.5) * 37.71) * 43758.5453);
        l += 0.16 * step(0.72, where) * (1.0 - smoothstep(0.0, 0.0009, abs(v.x - fract(where * 7.3) - sin(t * 2.0) * 0.002))) * c.a;
        vec3 x = vec3(l) * vec3(1.0, 0.985, 0.95) + (n - 0.5) * 0.12 * (0.35 + l) * c.a;
    """,
}

SCRIPT = '''
# Picture styles (Library tools > Ren'Py preferences). In the game: Shift+S goes through Cinema, VHS, Comic book, Neon, Film noir
# and back to normal. Only the picture changes: the text and the menus stay as they are. Ren'Py 7.4 or newer.
init 999 python:
    import sys as _f95_st_sys, time as _f95_st_time

    _f95_st_names = (@NAMES@)
    _f95_st_renpy = _f95_st_sys.modules["renpy"]

    def _f95_st_state():
        """Holder of the state: neither saved nor rolled back."""
    _f95_st_state.ready = False
    _f95_st_state.began = _f95_st_time.time()

    def _f95_st_can():
        """This game's engine draws with shaders (known once the window is open)."""
        try:
            return _f95_st_state.ready and bool(renpy.get_renderer_info().get("models"))
        except Exception:
            return False

    def _f95_st_now():
        style = persistent._f95_style
        if style and _f95_st_can() and persistent._f95_depth_mode != "3d":      # 3D side by side: two pictures in one
            return style
        return None

    if hasattr(renpy, "register_shader") and hasattr(_f95_st_renpy.display.core.SceneLists, "transform_layer") and not hasattr(_f95_st_renpy, "_f95_styles_on"):
        try:
            for _f95_st_key, _f95_st_code in (
@SHADERS@
            ):
                renpy.register_shader("f95.style_" + _f95_st_key, variables="""
                    uniform sampler2D tex0;
                    uniform float u_f95s_time;
                    uniform vec2 u_f95s_size;
                    attribute vec2 a_tex_coord;
                    varying vec2 v_tex_coord;
                """, vertex_200="v_tex_coord = a_tex_coord;", fragment_200="""
                    vec2 v = v_tex_coord;
                    vec4 c = texture2D(tex0, v);
                    vec3 L = vec3(0.299, 0.587, 0.114);
                    vec2 s = vec2(u_f95s_size.y / u_f95s_size.x, 1.0) / 720.0;
                    float n = fract(sin(dot(floor(v * u_f95s_size * 0.75), vec2(12.9898, 78.233)) + fract(u_f95s_time * 3.7) * 61.7) * 43758.5453);
                """ + _f95_st_code + """
                    gl_FragColor = vec4(clamp(x, 0.0, c.a), c.a);
                """)
            _f95_st_state.ready = True
        except Exception:
            pass

    class _F95Style(renpy.Displayable):
        """A layer of the picture, drawn with the style."""
        def __init__(self, child, style, **kwargs):
            super(_F95Style, self).__init__(**kwargs)
            self.child = child
            self.look = style

        def render(self, w, h, st, at):
            cr = renpy.render(self.child, w, h, st, at)
            try:
                cw, ch = cr.get_size()
                if cw < 1 or ch < 1:
                    return cr
                from renpy.gl2.gl2mesh2 import Mesh2
                rv = renpy.Render(cw, ch)
                rv.blit(cr, (0, 0))
                rv.mesh = Mesh2.texture_rectangle(0.0, 0.0, cw, ch, 0.0, 0.0, 1.0, 1.0)
                rv.add_shader("f95.style_" + self.look)
                rv.add_uniform("u_f95s_time", (_f95_st_time.time() - _f95_st_state.began) % 3600.0)
                rv.add_uniform("u_f95s_size", (float(cw), float(ch)))
            except Exception:
                return cr                       # drawn as usual
            if self.look in ("vhs", "noir", "cinema"):
                renpy.redraw(self, 0.042)       # the grain moves, 24 times per second
            return rv

        def event(self, ev, x, y, st):
            return self.child.event(ev, x, y, st)

        def visit(self):
            return [self.child]

    if _f95_st_state.ready:
        _f95_st_renpy._f95_styles_on = True
        _f95_st_state.transform_layer = _f95_st_renpy.display.core.SceneLists.transform_layer

        def _f95_st_layer(lists, layer, d, *args, **kwargs):
            rv = _f95_st_state.transform_layer(lists, layer, d, *args, **kwargs)
            style = _f95_st_now()
            layers = config.layers
            if not style or layer not in layers or layer in ("transient", "screens", "overlay"):
                return rv
            if "screens" in layers and layers.index(layer) > layers.index("screens"):
                return rv                       # above the text: not part of the picture
            box = _f95_st_renpy.display.layout.MultiBox(layout="fixed")
            box.add(_F95Style(rv, style))
            box.layer_name = layer
            box.untransformed_layer = d
            return box
        _f95_st_renpy.display.core.SceneLists.transform_layer = _f95_st_layer

    def _f95_st_next():
        if not _f95_st_can():
            renpy.notify("Picture styles need a game made with Ren'Py 7.4 or newer." if not _f95_st_state.ready else "Picture styles: not with this renderer.")
            return
        if persistent._f95_depth_mode == "3d":
            renpy.notify("Picture styles: not with 3D side by side (Shift+P).")
            return
        keys = [None] + [entry[0] for entry in _f95_st_names]
        now = persistent._f95_style if persistent._f95_style in keys else None
        now = keys[(keys.index(now) + 1) % len(keys)]
        persistent._f95_style = now
        renpy.notify("Style: " + dict(_f95_st_names).get(now, "normal"))
        renpy.restart_interaction()

    config.keymap["f95_style"] = ["shift_K_s"]
    config.underlay.append(renpy.Keymap(f95_style=_f95_st_next))
'''


def script(rp: dict) -> str | None:
    """The part of the preferences file for these settings, None if turned off."""
    if not rp.get("styles", DEFAULTS["styles"]):
        return None
    shaders = "\n".join(f'                ("{key}", """{SHADERS[key].rstrip()}\n                """),' for key, _ in NAMES)
    return SCRIPT.replace("@NAMES@", ", ".join(f'("{k}", "{n}")' for k, n in NAMES)).replace("@SHADERS@", shaders)
