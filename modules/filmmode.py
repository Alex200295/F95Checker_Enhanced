"""
Film mode in Ren'Py games: Shift+F in the game, pick the character of the lead (kind, bold, chaotic) and watch.

The text goes on by itself (modules/handsfree.py) and the choices too. For each choice, the game's own script is read on the
spot (what it changes: love, lust, trust..., and where it goes), then its words. A little chance is added, so two films of the
same game are never quite the same.

 - the choice about to be made is written on screen before it is made; a click on another one wins;
 - the saves are left alone: no automatic save during the film. The place where it started is kept in a slot of its own
   (_f95film-1), to go back to it when it stops;
 - a screen with a single way on is passed, a name is given; what really needs a player (maps, minigames) is left to him: "your turn".

Part of the Ren'Py preferences file, right after hands-free reading which it needs. Python 2 and 3 (Ren'Py 6.99 to 8).
"""

SLOT = "_f95film-1"             # not shown in the game's pages, nor taken for your last save
DEFAULTS = {
    "film": True,               # the script is added; the mode itself is always off when a game starts
}

SCRIPT = '''
# Film mode (Library tools > Ren'Py preferences). In the game: Shift+F, then the character of the lead. The game makes the
# choices, you watch. Shift+F again to stop, or to go back to where the film started. No automatic save during the film.
init 999 python:
    import random as _f95_film_random

    _f95_film_leads = (
        ("kind", u"Kind", u"Helps, reassures, tells the truth."),
        ("bold", u"Bold", u"Goes for it, flirts, takes risks."),
        ("chaotic", u"Chaotic", u"Anything can happen."),
    )

    def _f95_film():
        """Holder of the state: attributes of a function are neither saved nor rolled back."""
    _f95_film.lead = None               # "kind" / "bold" / "chaotic"; None: no film
    _f95_film.begun = False             # seen outside the main menu since it started
    _f95_film.start = False             # the place where it started is kept
    _f95_film.forget = False            # back at that place: its save is not needed any more
    _f95_film.reading = False           # hands-free reading was already on
    _f95_film.pick = None               # (value, text, seconds, number of contexts) while a choice is on screen
    _f95_film.since = 0.0               # the choice is on screen, in front, since
    _f95_film.asked = 0.0               # start of this interaction
    _f95_film.turn = False              # the player has something to do
    _f95_film.count = 0
    _f95_film.taken = {}                # choices made in this film (talking in circles is avoided)
    _f95_film.visits = {}
    _f95_film.chance = _f95_film_random.Random()
    _f95_film.autosave = _f95_hf_state.renpy.loadsave.force_autosave

    _f95_film_love = _f95_hf_re.compile(u"love|affect|affin|relation|friend|trust|respect|happy|happi|mood|romance|heart|bond|like|good|karma|amour|amiti|confiance")
    _f95_film_lust = _f95_hf_re.compile(u"lust|corrupt|desire|arous|horny|slut|perv|naughty|lewd|kink|libido|dom(?!ain|estic)|excit|flirt")
    _f95_film_dark = _f95_hf_re.compile(u"hate|anger|angry|evil|jealous|suspic|fear|guilt|stress|danger|haine|colere")
    _f95_film_over = _f95_hf_re.compile(u"game_?over|bad_?end|_dead|death|gameover")
    _f95_film_words = {
        "kind": (
            _f95_hf_re.compile(u"\\\\b(help|sorry|apolog|thank|hug|comfort|listen|truth|honest|gentl|slow|agree|yes|sure|of course|promise|stay|care|compliment|reassur|forgiv|smile|support|ask|talk|polite|nice|friend|love|protect|save|aide|d\\u00e9sol|excus|merci|c\\u00e2lin|consol|\\u00e9cout|v\\u00e9rit|honn\\u00eat|douce|accord|oui|promet|promis|reste|rassur|pardon|souri|souten|demande|parle|poli|gentil|ami|aime|prot\\u00e9g|sauv)"),
            _f95_hf_re.compile(u"\\\\b(lie|lying|steal|hit|punch|kill|insult|threat|force|spy|peek|cheat|ignor|refuse|mock|laugh at|blackmail|betray|slap|mens|ment(ir|eur)|vole|voler|frapp|tue|insult|menac|forc|espion|mate|tromp|refus|moqu|chantage|trahi|gifl)")),
        "bold": (
            _f95_hf_re.compile(u"\\\\b(kiss|touch|grab|flirt|teas|push|more|continue|keep going|go on|go for|dare|take|follow|peek|spy|strip|undress|hard|faster|attack|fight|confront|yes|join|bed|deep|invite|drink|now|fuck|sex|embrass|attrap|taquin|pouss|encore|continu|vas-y|ose|prend|suis|suivre|d\\u00e9shabill|plus (fort|vite)|attaqu|affront|oui|rejoin|lit|invit|bois|baise)"),
            _f95_hf_re.compile(u"\\\\b(wait|leave|stop|no|not|don.?t|do not|refuse|ignor|go home|sleep|nothing|later|sorry|back|attend|partir|pars|arr\\u00eat|non|pas|refus|rentr|dor(s|mir)|rien|plus tard|d\\u00e9sol|retour)")),
    }
    _f95_film_meta = _f95_hf_re.compile(u"patreon|discord|subscribestar|itch\\\\.io|website|https?:|donat|quit (the )?game|exit (the )?game|main menu|load a|restart|start over|menu principal|quitter le jeu|site web")
    _f95_film_bad = _f95_hf_re.compile(u"bad end|game over|mauvaise fin")
    _f95_film_out = _f95_hf_re.compile(u"\\\\b(leave|back|done|nothing|never ?mind|enough|finish|goodbye|bye|that.s all|go home|exit|partir|retour|fini|rien|assez|au revoir|c.est tout)")
    _f95_film_set = _f95_hf_re.compile(u"^\\\\s*([A-Za-z_][\\\\w.]*(?:\\\\[[^\\\\]]*\\\\])?)\\\\s*(\\\\+=|-=|=)(?!=)\\\\s*(.+?)\\\\s*$")
    _f95_film_call = _f95_hf_re.compile(u"^\\\\s*([A-Za-z_][\\\\w.]*)\\\\((.*)\\\\)\\\\s*$")
    _f95_film_number = _f95_hf_re.compile(u"-?\\\\d+(?:\\\\.\\\\d+)?")

    def _f95_film_family(name):
        """(love, lust, dark) said by a name of the script"""
        name = name.lower()
        return (1.0 if _f95_film_love.search(name) else 0.0, 1.0 if _f95_film_lust.search(name) else 0.0,
                1.0 if _f95_film_dark.search(name) else 0.0)

    def _f95_film_effects(block):
        """What a choice does in the next lines of the script: [love, lust, dark, bad end]"""
        rv, script, left, seen = [0.0, 0.0, 0.0, 0.0], _f95_hf_state.renpy.game.script, [80], set()

        def note(name, value):
            for i, weight in enumerate(_f95_film_family(name)):
                rv[i] += weight * max(-1.5, min(1.5, value))

        def source(text):
            for line in (u"%s" % (text or u"")).splitlines()[:40]:
                found = _f95_film_set.match(line)
                if found:
                    name, sign, value = found.groups()
                    number = _f95_film_number.match(value)
                    if sign == u"=":
                        if value in (u"True", u"False"):
                            note(name, 0.6 if value == u"True" else -0.3)
                        else:                                       # love = love + 1
                            again = _f95_hf_re.match(_f95_hf_re.escape(name) + u"\\\\s*([+-])\\\\s*(\\\\d+)", value)
                            if again:
                                note(name, 1.0 if again.group(1) == u"+" else -1.0)
                    elif number:
                        amount = float(number.group(0))
                        amount = 0.0 if not amount else (1.0 if abs(amount) < 5 else 1.5) * (1 if amount > 0 else -1)
                        note(name, amount if sign == u"+=" else -amount)
                    continue
                found = _f95_film_call.match(line)
                if found and not found.group(1).startswith(u"renpy."):
                    numbers = _f95_film_number.findall(found.group(2))
                    if numbers:
                        note(found.group(1) + u" " + found.group(2), 1.0 if float(numbers[-1]) > 0 else -1.0)

        def walk(nodes, depth):
            for first in nodes or ():
                node = first
                while node is not None and left[0] > 0 and id(node) not in seen:
                    seen.add(id(node))
                    left[0] -= 1
                    kind = type(node).__name__
                    if kind in ("Menu", "Return"):
                        return
                    if kind == "Python":
                        source(getattr(node.code, "source", None))
                    elif kind == "If" and depth < 3:
                        for entry in node.entries[:3]:
                            walk(entry[1][:1], depth + 2)
                    elif kind in ("Jump", "Call") and not getattr(node, "expression", False):
                        name = node.target if kind == "Jump" else node.label
                        if _f95_film_over.search((u"%s" % (name,)).lower()):
                            rv[3] = 1.0
                        try:
                            target = script.lookup(name)
                        except Exception:
                            target = None
                        if kind == "Jump":
                            if depth < 3:
                                walk([target], depth + 1)
                            return
                        if depth < 2 and target is not None:
                            walk([target], depth + 2)
                    node = getattr(node, "next", None)
                return                                              # the nodes of a block follow each other (next)
        try:
            walk(block, 0)
        except Exception:
            pass
        return rv

    def _f95_film_text(label):
        """Words of a choice, as shown."""
        text = u"%s" % (label,)
        try:
            text = _f95_hf_state.renpy.substitutions.substitute(text)
            text = text[0] if isinstance(text, tuple) else text
        except Exception:
            pass
        return _f95_hf_re.sub(u"\\\\s+", u" ", _f95_hf_re.sub(u"\\\\{[^{}]*\\\\}", u"", text)).strip()

    def _f95_film_score(lead, text, effects, taken, visits):
        """How much this lead wants this choice."""
        low = text.lower()
        love, lust, dark, over = effects
        score = -3.0 * taken
        if _f95_film_meta.search(low):
            score -= 12.0                                           # not part of the story
        if visits and _f95_film_out.search(low):
            score += 1.5 * visits                                   # seen around here already: time to go
        if lead == "chaotic":
            return score - (1.0 if over else 0.0) + _f95_film.chance.uniform(0.0, 4.0)
        over = over or _f95_film_bad.search(low) is not None
        if lead == "kind":
            score += 1.6 * love + 0.2 * lust - 1.5 * dark
        else:
            score += 0.7 * love + 1.6 * lust + 0.2 * dark
        yes, no = _f95_film_words[lead]
        score += (1.0 if yes.search(low) else 0.0) - (1.0 if no.search(low) else 0.0)
        score += 0.8 * (_f95_hf_re.search(u"\\\\(?[^()]{0,24}\\\\+\\\\s*\\\\d", low) is not None)      # "(Lily +1)" written by the game
        return score - (5.0 if over else 0.0) + _f95_film.chance.gauss(0.0, 0.7)

    def _f95_film_choose(items):
        """(value, text) of the choice made by the lead, None if there is nothing to choose."""
        R, ui = _f95_hf_state.renpy, _f95_hf_state.renpy.ui
        where = R.game.context().current
        blocks = {}
        try:
            node = R.game.script.lookup(where)
            if type(node).__name__ == "Menu":
                blocks = dict((i, item[2]) for i, item in enumerate(node.items) if len(item) > 2)
        except Exception:
            pass
        key = u"%s" % (where,)
        best, size = None, 0
        for item in items:
            label, value = item[0], item[1]
            if value is None or not label:
                continue
            if isinstance(value, ui.ChoiceReturn):
                try:
                    if not value.get_sensitive():
                        continue
                except Exception:
                    pass
            value = getattr(value, "value", value)                  # renpy.Choice, ui.ChoiceReturn
            if value is None:
                continue
            text = _f95_film_text(label)
            size += len(text)
            block = blocks.get(value) if isinstance(value, int) and not isinstance(value, bool) else None
            score = _f95_film_score(_f95_film.lead, text, _f95_film_effects(block[:1] if block else None),
                                    _f95_film.taken.get((key, text), 0), _f95_film.visits.get(key, 0))
            if best is None or score > best[0]:
                best = (score, value, text)
        if best is None:
            return None
        return best[1], best[2], key, size

    def _f95_film_wrap(inner):
        def _f95_film_menu(items, *args, **kwargs):
            R, state = _f95_hf_state.renpy, _f95_film
            if not state.lead or state.pick or kwargs.get("predict_only") or kwargs.get("interact") is False:
                return inner(items, *args, **kwargs)
            try:
                items = list(items)
                chosen = _f95_film_choose(items)
            except Exception:
                chosen = None
            if chosen is None:
                return inner(items, *args, **kwargs)
            value, text, key, size = chosen
            state.pick = (value, text, max(2.5, min(8.0, 1.5 + size / 25.0)) / _f95_hf_speed(), len(R.game.contexts))
            state.since = _f95_hf_time.time()
            try:
                rv = inner(items, *args, **kwargs)
            finally:
                state.pick = None
            if state.lead:
                state.count += 1
                state.taken[(key, text)] = state.taken.get((key, text), 0) + (rv == value)
                state.visits[key] = state.visits.get(key, 0) + 1
            return rv
        return _f95_film_menu

    def _f95_film_input_wrap(inner):
        def _f95_film_input(prompt, default=u"", *args, **kwargs):
            """Something to type: the game's suggestion, or a name, or nothing (most games have one ready). Asked again: the player."""
            R, state = _f95_hf_state.renpy, _f95_film
            if not state.lead or state.pick:
                return inner(prompt, default, *args, **kwargs)
            answer = default
            try:
                key = (u"%s" % (R.game.context().current,), u"input")
                if not answer:
                    low = (u"%s" % (prompt,)).lower()
                    if _f95_hf_re.search(u"last name|surname|family name|nom de famille", low):
                        answer = u"Morgan"
                    elif _f95_hf_re.search(u"name|\\bnom\\b|pr\u00e9nom|nombre|call you|who are you", low):
                        answer = u"Alex"
                if state.taken.get(key, 0) > 1:
                    return inner(prompt, default, *args, **kwargs)
                state.taken[key] = state.taken.get(key, 0) + 1
            except Exception:
                return inner(prompt, default, *args, **kwargs)
            state.pick = (answer or u"", u"%s" % (answer or u"(nothing)",), 3.0 / _f95_hf_speed(), len(R.game.contexts))
            state.since = _f95_hf_time.time()
            try:
                return inner(prompt, default, *args, **kwargs)
            finally:
                state.pick = None
        return _f95_film_input

    def _f95_film_away():
        """The player is somewhere else: another window, this panel, the cheat menu."""
        if @FRONT@ and not getattr(_f95_hf_state.renpy.display.interface, "keyboard_focused", True):
            return True
        return any(renpy.get_screen(name) is not None for name in ("f95_film_panel", "f95_cheat_menu"))

    def _f95_film_way():
        """A screen with a single way on ("I understand", "Continue"...): its action. None: the player has to choose."""
        R, ways = _f95_hf_state.renpy, []
        try:
            for spot in R.display.focus.focus_list:
                action = getattr(spot.widget, "clicked", None)
                if not action:
                    continue
                parts = list(action) if isinstance(action, (list, tuple)) else [action]
                if any(type(part).__name__ in ("Return", "Jump", "Call") for part in parts) and R.display.behavior.is_sensitive(action):
                    ways.append(action)
        except Exception:
            return None
        return ways[0] if len(ways) == 1 else None

    def _f95_film_tick():
        """Four times per second during the film. A value: the choice is made."""
        state, now = _f95_film, _f95_hf_time.time()
        if not state.lead:
            return None
        R = _f95_hf_state.renpy
        if state.pick and len(R.game.contexts) == state.pick[3] and renpy.get_screen("f95_film_panel") is None:
            kind = getattr(R.game.context().info, "_current_interact_type", None)
            if _f95_hf_waits() or kind not in ("menu", "nvl", "input", "misc"):
                state.since = now
            elif now - state.since >= state.pick[2]:
                return state.pick[0]
        elif not state.turn and now - state.asked > 4.0:
            kind = getattr(R.game.context().info, "_current_interact_type", None)
            if kind in ("screen", "input", "imagemap") and len(R.game.contexts) == 1 and not _f95_film_away():
                state.turn = True
                way = _f95_film_way() if kind != "input" else None
                if way is not None:
                    return R.display.behavior.run(way)
                renpy.restart_interaction()
        return None

    def _f95_film_interact():
        """At each new interaction."""
        state = _f95_film
        state.asked, state.turn = _f95_hf_time.time(), False
        if state.forget:
            state.forget = False
            _f95_film_unlink()
        if not state.lead:
            return
        if not main_menu:
            state.begun = True
        elif state.begun:                                           # the end of the story
            text = _f95_film_summary()
            _f95_film_off()
            _f95_film_unlink()
            renpy.notify(text)

    def _f95_film_autosave(*args, **kwargs):
        """The film leaves your automatic saves as they were."""
        if not _f95_film.lead:
            return _f95_film.autosave(*args, **kwargs)

    def _f95_film_unlink():
        try:
            if _f95_film.start:
                _f95_film.start = False
                renpy.unlink_save("@SLOT@")
        except Exception:
            pass

    def _f95_film_name(lead):
        return dict((entry[0], entry[1]) for entry in _f95_film_leads).get(lead, u"")

    def _f95_film_summary():
        return u"End of the film (%s): %d choices made." % (_f95_film_name(_f95_film.lead).lower(), _f95_film.count)

    def _f95_film_off():
        _f95_film.lead = _f95_film.pick = None
        _f95_film.begun = False
        if _f95_hf_state.on and not _f95_film.reading:
            _f95_hf_state.on = False
            _f95_hf_awake(False)

    def _f95_film_on(lead):
        state = _f95_film
        renpy.hide_screen("f95_film_panel")
        if state.lead:                                              # same film, other character
            state.lead = lead
            renpy.restart_interaction()
            return None
        state.start = state.forget = False
        if not main_menu:
            try:
                renpy.save("@SLOT@", "Film mode: where it started")
                state.start = True
            except Exception:
                pass
        state.count, state.taken, state.visits, state.begun, state.turn = 0, {}, {}, False, False
        state.reading = _f95_hf_state.on
        if not _f95_hf_state.on:
            _f95_hf_toggle()
        state.lead = lead
        if main_menu:
            return Start()()
        renpy.notify(u"Film mode: sit back. Shift+F to stop.")
        renpy.restart_interaction()

    def _f95_film_stop(back=False):
        text = _f95_film_summary()
        renpy.hide_screen("f95_film_panel")
        _f95_film_off()
        if back and _f95_film.start:
            _f95_film.forget = True
            renpy.load("@SLOT@")
        _f95_film_unlink()
        renpy.notify(text + u" Your turn now.")
        renpy.restart_interaction()

    def _f95_film_toggle():
        if renpy.get_screen("f95_film_panel") is not None:
            renpy.hide_screen("f95_film_panel")
        else:
            renpy.show_screen("f95_film_panel")
        renpy.restart_interaction()

    def _f95_film_badge():
        text = u"Film, " + _f95_film_name(_f95_film.lead).lower()
        if _f95_film.pick:
            shown = _f95_film.pick[1]
            text += u": " + (shown[:60] + u"..." if len(shown) > 60 else shown)
        elif _f95_film.turn:
            text += u": your turn"
        return text.replace(u"{", u"{{").replace(u"[", u"[[")

    menu = _f95_film_wrap(menu)
    if "nvl_menu" in globals():
        nvl_menu = _f95_film_wrap(nvl_menu)
    _f95_hf_state.renpy.exports.display_menu = _f95_film_wrap(_f95_hf_state.renpy.exports.display_menu)
    _f95_hf_state.renpy.exports.input = _f95_film_input_wrap(_f95_hf_state.renpy.exports.input)
    _f95_hf_state.renpy.loadsave.force_autosave = _f95_film_autosave
    _f95_hf_state.renpy.exports.force_autosave = _f95_film_autosave
    config.start_interact_callbacks.append(_f95_film_interact)
    config.keymap["f95_film"] = ["shift_K_f"]
    config.underlay.append(renpy.Keymap(f95_film=_f95_film_toggle))
    config.overlay_screens.append("f95_film")

screen f95_film():
    zorder 1401
    if _f95_film.lead:
        timer 0.25 repeat True action _f95_film_tick
        textbutton _f95_film_badge():
            action _f95_film_toggle
            xalign 0.5
            yalign 0.0
            padding (8, 3)
            background "#00000080"
            hover_background "#000000c0"
            text_size max(12, int(config.screen_height * (0.024 if _f95_film.pick else 0.018)))
            text_color ("#ffd27f" if _f95_film.pick or _f95_film.turn else "#ffffffb0")
            text_hover_color "#ffffff"

screen f95_film_panel():
    zorder 1500
    modal True
    key "game_menu" action Hide("f95_film_panel")
    $ _f95_film_size = max(13, int(config.screen_height * 0.024))
    frame:
        xalign 0.5
        yalign 0.5
        xsize int(config.screen_width * 0.5)
        background "#101216f0"
        padding (24, 18)
        vbox:
            spacing 10
            text "Film mode" size int(_f95_film_size * 1.35) color "#ffffff"
            text ("The game makes the choices, you watch. Your saves stay as they are." if not _f95_film.lead else "%d choices made so far. Change the lead, or stop:" % _f95_film.count) size _f95_film_size color "#ffffffb0"
            for entry in _f95_film_leads:
                textbutton (entry[1] + ":  " + entry[2]):
                    action Function(_f95_film_on, entry[0])
                    xfill True
                    padding (12, 8)
                    background ("#ffd27f40" if _f95_film.lead == entry[0] else "#ffffff18")
                    hover_background "#ffffff40"
                    text_size _f95_film_size
                    text_color "#ffffff"
            if _f95_film.lead:
                textbutton "Stop, I go on from here":
                    action Function(_f95_film_stop)
                    xfill True
                    padding (12, 8)
                    background "#7fd7ff30"
                    hover_background "#7fd7ff60"
                    text_size _f95_film_size
                    text_color "#ffffff"
                if _f95_film.start:
                    textbutton "Stop, and back to where the film started":
                        action Function(_f95_film_stop, True)
                        xfill True
                        padding (12, 8)
                        background "#7fd7ff30"
                        hover_background "#7fd7ff60"
                        text_size _f95_film_size
                        text_color "#ffffff"
            textbutton "Close" action Hide("f95_film_panel") xalign 1.0 padding (10, 4) background "#ffffff18" hover_background "#ffffff40" text_size _f95_film_size text_color "#ffffff"
'''


def script(rp: dict) -> str | None:
    """The part of the preferences file for these settings. None: turned off, or hands-free reading is."""
    if not rp.get("film", DEFAULTS["film"]) or not rp.get("handsfree", True):
        return None
    return SCRIPT.replace("@SLOT@", SLOT).replace("@FRONT@", repr(bool(rp.get("hf_front", True))))
