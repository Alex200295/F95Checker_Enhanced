"""Threads for the long jobs (toy scripts, HD & 60 fps, 3D pictures): every core used, without slowing down what you do.

The jobs were done one file at a time, the graphics card waiting for the processor and the other way round. Here the
processor prepares the next files and finishes the previous ones while the graphics card works on the current one."""
import collections
import concurrent.futures
import contextlib
import itertools
import os
import sys
import threading


def cores() -> int:
    return max(1, os.cpu_count() or 1)


def _low_priority():
    """This thread gives way to F95Checker's window, to a game or to a video."""
    with contextlib.suppress(Exception):
        if sys.platform.startswith("win"):
            import ctypes
            kernel32 = ctypes.windll.kernel32
            kernel32.GetCurrentThread.restype = ctypes.c_void_p
            kernel32.SetThreadPriority(ctypes.c_void_p(kernel32.GetCurrentThread()), -1)     # below normal
        elif sys.platform.startswith("linux"):
            os.setpriority(os.PRIO_PROCESS, threading.get_native_id(), 10)


def pool(workers: int, name: str, low=True) -> concurrent.futures.ThreadPoolExecutor:
    """low=False: for threads that only feed the graphics card. They need little of the processor, but at once."""
    return concurrent.futures.ThreadPoolExecutor(max(1, workers), thread_name_prefix=name, initializer=_low_priority if low else None)


class Line:
    """One waiting line for several threads, filled while they work. Nobody waits for the end of a group (a game)."""

    def __init__(self, size=lambda item: 0):
        self._items = collections.deque()
        self._cond = threading.Condition()
        self._closed = False
        self._size = size

    def add(self, items):
        with self._cond:
            self._items.extend(items)
            self._cond.notify_all()

    def close(self):
        """Nothing more will be added."""
        with self._cond:
            self._closed = True
            self._cond.notify_all()

    def peek(self, stop=lambda: False):
        """A middle-sized one of the next ones, left in the line. None: nothing will come."""
        with self._cond:
            if not self._wait(stop):
                return None
            near = sorted(itertools.islice(self._items, 200), key=self._size)
            return near[len(near) // 2]

    def take(self, big=False, stop=lambda: False):
        """The next one; big: the biggest of the next 200. None: finished."""
        with self._cond:
            if not self._wait(stop):
                return None
            if not big:
                return self._items.popleft()
            index = max(range(min(len(self._items), 200)), key=lambda i: self._size(self._items[i]))
            item = self._items[index]
            del self._items[index]
            return item

    def _wait(self, stop) -> bool:
        while not self._items and not stop():
            if self._closed:
                return False
            self._cond.wait(0.3)
        return bool(self._items) and not stop()


class Budget:
    """Room shared by the files being worked on (temporary files, in bytes). Served in the order asked: a big one waits
    until the others are finished, then goes alone."""

    def __init__(self, limit: float):
        self.limit = max(1.0, float(limit))
        self.used = 0.0
        self._queue: list[object] = []
        self._cond = threading.Condition()

    def take(self, size: float, stop=lambda: False) -> bool:
        ticket = object()
        with self._cond:
            self._queue.append(ticket)
            try:
                while self._queue[0] is not ticket or (self.used > 0 and self.used + size > self.limit):
                    if stop():
                        return False
                    self._cond.wait(0.3)
                self.used += size
                return True
            finally:
                self._queue.remove(ticket)
                self._cond.notify_all()

    def give(self, size: float):
        with self._cond:
            self.used = max(0.0, self.used - size)
            self._cond.notify_all()


def time_left(done: int, total: int, started: float, now: float) -> str:
    """'about 12 min left', from the pace so far ("" when it is too early to tell)."""
    if done < 3 or total <= done or now - started < 10:
        return ""
    seconds = (now - started) / done * (total - done)
    if seconds < 90:
        return "about a minute left"
    if seconds < 5400:
        return f"about {round(seconds / 60)} min left"
    return f"about {seconds / 3600:.1f} h left"
