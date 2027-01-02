"""
Change a number (right click on a game that is not made with Ren'Py): money, points, energy... while the game runs.

Ren'Py games have a cheat menu inside the game, made from their scripts. Unity, Unreal, RPG Maker or Godot games have
nothing like it, so the number on the screen is the way in: it is searched in the memory of the running game, again after
it changed, until one place (or a few copies) is left. Then another number is written there (modules/memscan.py).
No file of the game is changed: everything is gone when it closes, except what the game saves itself.
"""
import os
import threading
import time

from common.structs import Game
from external import error
from modules import (
    globals,
    icons,
    installdate,
    memscan,
    utils,
)

LOG_PREFIX = "[Trainer]"
FEW = 20                        # places shown, and changed together
NOT_THE_GAME = ("crashhandler", "crashpad", "notification_helper", "f95checker", "unins")


def _log(msg: str):
    print(f"{LOG_PREFIX} {msg}")


def offered(game: Game) -> bool:
    """Games with a known engine that is not Ren'Py."""
    return installdate.engine_now(game) not in ("", "Ren'Py")


def game_pids(game: Game) -> list[int]:
    """The running programs of this game, the biggest first: started from F95Checker, or from the folder of the game."""
    import psutil
    pids = set()
    if game.launch_process is not None:
        from modules import toy
        pids |= toy._process_tree(game.launch_process.pid)
    exe = installdate._main_exe(game)
    folder = os.path.normcase(str(exe.parent)) + os.sep if exe is not None else None
    sizes = {}
    for proc in psutil.process_iter(("pid", "name", "exe", "memory_info")):
        info = proc.info
        path = os.path.normcase(info["exe"] or "")
        if info["pid"] == os.getpid() or not info["memory_info"]:
            continue
        if info["pid"] not in pids and not (folder and path.startswith(folder)):
            continue
        if any(w in (info["name"] or "").lower() for w in NOT_THE_GAME):
            continue
        sizes[info["pid"]] = info["memory_info"].rss
    biggest = max(sizes.values(), default=0)
    return sorted((p for p, size in sizes.items() if size >= biggest / 10), key=lambda p: -sizes[p])[:6]


class Session:
    """One game being looked at. Lives until the game closes, so that a kept number stays kept with the window closed."""

    def __init__(self, game: Game, pids: list[int]):
        self.game_id, self.pids = game.id, pids
        self.search = memscan.Search(pids, installdate.engine_now(game))
        self.searches = 0
        self.busy = self.over = False
        self.error = self.message = ""
        self.rows, self.rows_at = [], 0.0
        threading.Thread(target=self._follow, daemon=True, name="trainer").start()

    def _follow(self):
        """Writes the kept numbers again, and lets go of the game when it closes."""
        import psutil
        started, looked = {}, 0.0
        for pid in self.pids:
            try:
                started[pid] = psutil.Process(pid).create_time()
            except psutil.Error:
                pass
        while not self.over:
            if self.search.kept:
                self.search.keep_up()
            if time.monotonic() - looked > 1:
                looked, alive = time.monotonic(), False
                for pid, when in started.items():
                    try:
                        proc = psutil.Process(pid)
                        alive |= proc.create_time() == when and proc.status() != psutil.STATUS_ZOMBIE
                    except psutil.Error:
                        pass
                if not alive:
                    self.close()
            time.sleep(.1)

    def close(self):
        self.over = True
        self.search.close()

    def run(self, what, *args):
        """A search in the background: the window goes on."""
        if self.busy:
            return
        self.busy, self.error, self.message = True, "", ""

        def work():
            try:
                what(*args)
                self.searches += 1
            except memscan.GameMemoryError as exc:
                self.searches, self.error = 0, str(exc)
            except Exception as exc:
                self.searches, self.error = 0, f"The search stopped: {exc}"
                _log(error.traceback())
            self.rows_at = 0.0
            self.busy = False
        threading.Thread(target=work, daemon=True, name="trainer-search").start()

    def places(self) -> list[tuple]:
        """The places left and what they hold now, looked at twice a second."""
        if time.monotonic() - self.rows_at > .5:
            self.rows, self.rows_at = self.search.places(FEW), time.monotonic()
        return self.rows


_sessions: dict[int, Session] = {}


def session_of(game: Game) -> Session | None:
    session = _sessions.get(game.id)
    if session is not None and session.over:
        _sessions.pop(game.id, None)
        return None
    return session


def _shown(value: float) -> str:
    return f"{value:g}" if abs(value) < 1e6 and value != int(value) else f"{value:,.0f}"


def open_popup(game: Game):
    import imgui
    from modules import callbacks
    state = {"now": "", "wanted": "", "keep": False, "error": "", "pids": [], "pids_at": 0.0}

    def field(name: str, hint: str, button: str) -> bool:
        """A number and its button. True when asked for (button or Enter)."""
        imgui.set_next_item_width(globals.gui.scaled(160) if globals.gui else 160)
        entered, state[name] = imgui.input_text_with_hint(f"###tr_{name}", hint, state[name], 32, imgui.INPUT_TEXT_ENTER_RETURNS_TRUE)
        imgui.same_line()
        return imgui.button(f"{button}###tr_go_{name}") or entered

    def number(name: str) -> tuple[float, int] | None:
        parsed = memscan.parse(state[name])
        state["error"] = "" if parsed else "Type a number first, as the game shows it."
        return parsed

    def look(first: bool):
        parsed = number("now")
        if parsed is None:
            return
        session = session_of(game)
        if session is None:
            try:
                session = _sessions[game.id] = Session(game, state["pids"])
            except memscan.GameMemoryError as exc:
                state["error"] = str(exc)
                return
            first = True
        session.run(session.search.first if first else session.search.next, *parsed)
        state["now"] = ""

    def change(only: set | None = None):
        parsed, session = number("wanted"), session_of(game)
        if parsed is None or session is None:
            return
        done = session.search.change(parsed[0], state["keep"], only)
        session.rows_at = 0.0
        session.message = (f"{_shown(parsed[0])} written" + (" and kept" if state["keep"] else "") + ". Look at the game: some only show it after the "
                           "next change." if done else "Nothing could be written there.")

    def content():
        session = session_of(game)
        if session is None and time.monotonic() - state["pids_at"] > 1:
            state["pids"], state["pids_at"] = game_pids(game), time.monotonic()
        imgui.text(f"{game.name}  ({installdate.engine_now(game) or 'unknown engine'})")
        if session is None and not state["pids"]:
            imgui.text_colored("The game is not running.", 1.0, 0.6, 0.2)
            imgui.text("Start it, go to a place where the number is on the screen (money, points, energy...), then come back here.")
            if imgui.button(f"{icons.play} Play###tr_play"):
                callbacks.launch_game(game)
            return
        if session is None or not session.searches:
            imgui.text("1.  Look at the number in the game, and type it here as it is now:")
            if session is not None and session.busy:
                imgui.progress_bar(min(1.0, session.search.done / (session.search.total or 1)), (globals.gui.scaled(360) if globals.gui else 360, 0))
            elif field("now", "1,250", f"{icons.magnify} Search"):
                look(True)
            imgui.text_disabled("Save in the game first. Numbers such as 0, 1 or 100 are everywhere: change them a little before.")
        else:
            count = session.search.count
            # several places after one search only: other things that hold the same number by chance, never to be changed
            sure = count == 1 or 0 < count <= FEW and session.searches > 1
            if session.busy:
                imgui.text("Searching...")
            elif count and not sure:
                imgui.text(f"{count:,} places hold this number.")
                imgui.text("2.  Go back to the game, make the number change (spend or earn a little), then type the new one:")
            elif count:
                imgui.text("Found." if count == 1 else f"{count} places left (a game often keeps copies).")
            else:
                imgui.text_colored("No place followed this number.", 1.0, 0.6, 0.2)
                imgui.text("It may have moved while you were typing. Go one search back and try again, or start over.")
            if not session.busy:
                if count > 1:
                    if sure:
                        imgui.text("2.  Fewer places: make it change once more and type the new one. Or go on with step 3.")
                    if field("now", "the new number", f"{icons.magnify} Search again"):
                        look(False)
                if session.search.last is not None:
                    if count > 1:
                        imgui.same_line()
                    if imgui.button("One search back###tr_back"):
                        session.search.back()
                        session.searches = max(1, session.searches - 1)
                        session.rows_at = 0.0
                    imgui.same_line()
                elif count > 1:
                    imgui.same_line()
                if imgui.button(f"{icons.reload} Start over###tr_over"):
                    session.searches, session.message, state["now"] = 0, "", ""
                    session.search.found, session.search.last = [], None
            if sure and not session.busy:
                imgui.spacing()
                imgui.text("3.  The number you want:")
                if field("wanted", "99999", f"{icons.cheese} Change" + (f" the {count}" if count > 1 else "")):
                    change()
                imgui.same_line()
                _, state["keep"] = imgui.checkbox("Keep it###tr_keep", state["keep"])
                if globals.gui:
                    imgui.same_line()
                    globals.gui.draw_hover_text("Written again all the time, until the game closes: energy or time that never goes down.")
                for process, kind, address, value in session.places():
                    if count > 1:
                        if imgui.small_button(f"Only this one###tr_one_{process.pid}_{address}"):
                            change({address})
                        imgui.same_line()
                    kept = (process, address) in session.search.kept
                    imgui.text_disabled(f"{kind.name}, now {_shown(value)}" + ("  (kept)" if kept else ""))
            if session.search.before and not session.busy:
                if imgui.button(f"{icons.restore} Put the old number back###tr_undo"):
                    session.message = "The old number is back." if session.search.put_back() else "The game does not have it any more."
                    session.rows_at = 0.0
        if session is not None and session.message:
            imgui.text_colored(session.message, 0.4, 0.85, 0.4)
        if problem := (state["error"] or (session.error if session is not None else "")):
            imgui.text_colored(problem, 0.95, 0.45, 0.35)
        imgui.spacing()
        imgui.text_disabled("Only the memory of the running game changes, none of its files. Search again each time you start it.")

    utils.push_popup(utils.popup, "Change a number", content, buttons=True, closable=True, outside=False, popup_uuid=f"trainer_{game.id}")
