"""
Hands-free reading in Ren'Py games: Shift+H in the game, the text goes on by itself.

Part of the Ren'Py preferences file (installdate.renpy_prefs_script), so it is added at each scan like the rest.

Different from the game's own "Auto":
 - works in every game, also those without an Auto button;
 - each line stays the time needed to read it: its length, its punctuation, its language, the end of slow text, the voice;
 - while the animation on screen moves the toy (modules/toy.py says so in its answer to the sync script), lines stay longer;
 - waits at choices, popups and menus, and when the game is not in front;
 - a click still goes to the next line at once, and does not stop it.

The game's preferences and saves are not touched: only the timer of Ren'Py's "wait for a click" is completed
(renpy.display.behavior.SayBehavior.event), and only while the mode is on.
"""

SPEEDS = (0.5, 2.5)
HOLDS = (0, 60)
DEFAULTS = {
    "handsfree": True,          # the script is added; the mode itself is always off when a game starts
    "hf_speed": 1.0,            # 1 = about 17 characters per second
    "hf_hold": 10,              # seconds a line stays at least while the toy moves with the animation (0 = no difference)
    "hf_front": True,           # waits while the game's window is not in front
}

SCRIPT = '''
# Hands-free reading (Library tools > Ren'Py preferences). In the game: Shift+H starts / stops it, Shift+Up / Shift+Down
# change the speed. Each line stays the time needed to read it. Stops at choices. Saves and preferences are not affected.
init 999 python:
    import re as _f95_hf_re, sys as _f95_hf_sys, time as _f95_hf_time

    def _f95_hf_state():
        """Holder of the state: attributes of a function are neither saved nor rolled back."""
    _f95_hf_state.on = False
    _f95_hf_state.since = 0.0       # last moment the reading had to wait (started, popup, other window...)
    _f95_hf_state.seen = 0.0        # last time Ren'Py asked
    _f95_hf_state.saver = None
    _f95_hf_state.renpy = _f95_hf_sys.modules["renpy"]
    _f95_hf_state.event = _f95_hf_state.renpy.display.behavior.SayBehavior.event

    def _f95_hf_speed():
        try:
            value = float(persistent._f95_handsfree_speed or @SPEED@)
        except Exception:
            value = @SPEED@
        return max(0.5, min(2.5, value))

    def _f95_hf_line(say):
        """(text of the line, seconds its slow display takes)"""
        texts = getattr(say, "text_tuple", None)
        if texts is None:
            texts = [getattr(say, "text", None)]
        line, shown = u"", 0.0
        for text in texts:
            if text is None:
                continue
            try:
                shown = max(shown, float(text.get_time()))
            except Exception:
                pass
            try:
                start = getattr(text, "afm_start", None)
                if start is None:
                    start = text.start
                line += _f95_hf_re.sub(u"\\\\{[^{}]*\\\\}", u"", text.text[0][start:text.end])     # without {b}, {color=...}
            except Exception:
                line += u"x" * int(getattr(say, "afm_length", 1) or 1)
        return line, shown

    def _f95_hf_seconds(line, speed):
        """Time to read a line. 17 characters per second, plus a breath at the punctuation."""
        if not line.strip():
            return 3.0 / speed                              # a picture without text
        size, breath, last = 0.0, 0.0, u""
        for c in line:
            size += 2.5 if ord(c) >= 0x2e80 else 1.0        # a Chinese or Japanese character says more
            if c in u".!?\\u2026\\u3002\\uff01\\uff1f":
                if last not in u".!?\\u2026" or not last:
                    breath += 0.35
            elif c in u",;:\\u3001\\uff0c":
                breath += 0.2
            last = c
        return max(1.4, 0.7 + size / 17.0 + breath) / speed

    def _f95_hf_toy_moves():
        """The toy follows the animation on screen (said by F95Checker in the last 3 seconds)."""
        moving = getattr(globals().get("_f95toy_state"), "moving", None)
        return bool(moving and moving[1] and _f95_hf_time.time() - moving[0] < 3)

    def _f95_hf_waits():
        """Something else than reading is going on."""
        R = _f95_hf_state.renpy
        if @FRONT@ and not getattr(R.display.interface, "keyboard_focused", True):
            return True
        try:
            for shown in R.game.context().scene_lists.layers.get("screens", []):
                modal = getattr(getattr(shown, "displayable", None), "modal", False)
                if modal and not callable(modal):
                    return True                             # cheat menu, settings of the game...
        except Exception:
            pass
        try:
            if R.display.tts.is_active():
                return True
        except Exception:
            pass
        return False

    def _f95_hf_awake(on):
        """Nobody touches the PC while the text goes on: the screen must not turn off."""
        state, config_ = _f95_hf_state, _f95_hf_state.renpy.config
        if on and getattr(config_, "allow_screensaver", False):
            state.saver = True
            config_.allow_screensaver = False
        elif not on and state.saver:
            state.saver = None
            config_.allow_screensaver = True

    def _f95_hf_event(say, ev, x, y, st):
        state, R = _f95_hf_state, _f95_hf_state.renpy
        length = getattr(say, "afm_length", None)           # None: not text (choices, screens...)
        if not state.on or not length or R.config.skipping:
            return state.event(say, ev, x, y, st)
        try:
            now = _f95_hf_time.time()
            if now - state.seen > 1.0 or _f95_hf_waits():   # not asked for a while: a popup kept the events for itself
                state.since = now
            state.seen = now
            line, shown = _f95_hf_line(say)
            seconds = max(_f95_hf_seconds(line, _f95_hf_speed()), shown + 0.4)
            if getattr(say, "dialogue_pause", None):
                seconds += float(say.dialogue_pause)
            if _f95_hf_toy_moves():
                seconds = max(seconds, @HOLD@)
            left = seconds - min(st, now - state.since)
            if left <= 0:
                voice = R.config.afm_callback                # the game's voice is over (if the player wants to wait for it)
                if ev.type == R.display.core.TIMEEVENT and (not voice or voice()):
                    return True
                left = 0.1
            R.game.interface.timeout(max(0.02, min(left, 0.5)))
        except Exception:
            state.on = False
            _f95_hf_awake(False)
            return state.event(say, ev, x, y, st)
        say.afm_length = None                               # not the game's own Auto at the same time
        try:
            return state.event(say, ev, x, y, st)
        finally:
            say.afm_length = length

    _f95_hf_state.renpy.display.behavior.SayBehavior.event = _f95_hf_event

    def _f95_hf_toggle():
        state = _f95_hf_state
        state.on = not state.on
        state.since = _f95_hf_time.time()
        try:
            p = _f95_hf_state.renpy.game.preferences
            if state.on and getattr(p, "using_afm_enable", False):
                p.afm_enable = False                        # it takes over from the game's own Auto
        except Exception:
            pass
        _f95_hf_awake(state.on)
        renpy.notify("Hands-free reading: on. Shift+H stops it, Shift+Up / Down: speed" if state.on else "Hands-free reading: off")
        renpy.restart_interaction()

    def _f95_hf_change(step):
        if not _f95_hf_state.on:
            return
        speed = max(0.5, min(2.5, round(_f95_hf_speed() + step, 1)))
        persistent._f95_handsfree_speed = speed
        renpy.notify("Hands-free reading: speed x%.1f" % speed)
        renpy.restart_interaction()

    def _f95_hf_faster():
        _f95_hf_change(0.1)

    def _f95_hf_slower():
        _f95_hf_change(-0.1)

    config.keymap["f95_handsfree"] = ["shift_K_h"]
    config.keymap["f95_handsfree_up"] = ["shift_K_UP"]
    config.keymap["f95_handsfree_down"] = ["shift_K_DOWN"]
    config.underlay.append(renpy.Keymap(f95_handsfree=_f95_hf_toggle, f95_handsfree_up=_f95_hf_faster,
                                        f95_handsfree_down=_f95_hf_slower))
    config.overlay_screens.append("f95_handsfree")

screen f95_handsfree():
    zorder 1400
    if _f95_hf_state.on:
        textbutton ("Hands-free x%.1f" % _f95_hf_speed()):
            action Function(_f95_hf_toggle)
            xalign 1.0
            yalign 0.0
            padding (8, 3)
            background "#00000060"
            hover_background "#000000c0"
            text_size max(12, int(config.screen_height * 0.018))
            text_color "#ffffffb0"
            text_hover_color "#ffffff"
'''


def script(rp: dict) -> str | None:
    """The part of the preferences file for these settings, None if turned off. Python 2 and 3 (Ren'Py 6.99 to 8)."""
    if not rp.get("handsfree", DEFAULTS["handsfree"]):
        return None

    def number(key, low, high):
        try:
            value = float(rp.get(key, DEFAULTS[key]))
        except (TypeError, ValueError):
            value = float(DEFAULTS[key])
        return repr(round(max(low, min(high, value)), 1))
    return (SCRIPT.replace("@SPEED@", number("hf_speed", *SPEEDS)).replace("@HOLD@", number("hf_hold", *HOLDS))
            .replace("@FRONT@", repr(bool(rp.get("hf_front", True)))))
