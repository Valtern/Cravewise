"""Independent Colab lease guard; no keep-alive or provider credentials."""

import time
from threading import Event, Thread


def expired(now, started, last_idle, busy, maximum=2700, idle_limit=600):
    return now - started >= maximum or (not busy and now - last_idle >= idle_limit)


class Lease:
    def __init__(self, release, *, maximum=2700, idle_limit=600):
        self.release = release
        self.started = self.last_idle = time.monotonic()
        self.maximum, self.idle_limit = maximum, idle_limit
        self.busy = False
        self.stopped = Event()
        self.thread = Thread(target=self.watch, daemon=True)
        self.thread.start()

    def watch(self):
        while not self.stopped.wait(5):
            if expired(
                time.monotonic(),
                self.started,
                self.last_idle,
                self.busy,
                self.maximum,
                self.idle_limit,
            ):
                self.release()
                return

    def begin(self):
        if time.monotonic() - self.started >= self.maximum:
            raise RuntimeError("Colab lease expired")
        self.busy = True

    def end(self):
        self.last_idle = time.monotonic()
        self.busy = False
