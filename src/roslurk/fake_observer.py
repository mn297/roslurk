"""Replay a scenario file like a running ROS system, delivering one `RawGraph` per frame as its time comes.

Its taps follow the scenario's `taps` scripts on the same clock: a scripted topic receives its
samples at its `hz` from the moment it is asked for, so a test reads exact rates and never sleeps.
Its processes run on `fake-host`, and a PID in the scenario's `ended` section stops running at its
second, while the frames may still list it, as a hard-killed node stays announced. A PID in its
`programs` section runs the program that section names, as `/proc` would show it.
"""

import math
import threading
import time
from collections.abc import Callable, Mapping
from pathlib import Path

from roslurk.model import RawGraph
from roslurk.observer import TapReport, TapSpec, TapState
from roslurk.scenario import FAKE_HOST, FAKE_SOURCE, TapScript, frames, read_scenario, taps
from roslurk.stale import ProcFacts, Processes

POLL_SECONDS = 0.05
_SILENT = TapScript(0.0, (b"",), None, 1)  # an unscripted topic: one matched writer that never sends


class FakeObserver:
    """Play the frames of a scenario on a clock, looping every `loop_seconds` when the file gives a number."""

    def __init__(self, path: str | Path, clock: Callable[[], float] = time.monotonic):
        scenario = read_scenario(path)
        self.address = None  # a scenario file names no domain and no interface
        self.source = FAKE_SOURCE
        self._loop_seconds = scenario["loop_seconds"]
        self._frames = frames(scenario)
        self._scripts = taps(scenario, Path(path).parent)
        self._ended = {int(pid): float(at) for pid, at in scenario.get("ended", {}).items()}  # PID -> s after start
        self._programs = {  # PID -> what the fake host's process table says about it
            int(pid): ProcFacts(entry.get("exe"), tuple(entry.get("argv", ())), entry.get("comm"))
            for pid, entry in scenario.get("programs", {}).items()
        }
        self.processes = Processes(FAKE_HOST, self._alive, self._programs.get)
        self._opened: dict[str, float] = {}
        self._clock = clock
        self._started_at = 0.0
        self._on_change: Callable[[RawGraph], None] = lambda graph: None
        self._last = RawGraph()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self, on_change: Callable[[RawGraph], None], *, thread: bool = True) -> None:
        """Start the clock; with `thread=False` the caller drives delivery through `poll()`."""
        self._on_change = on_change
        self._started_at = self._clock()
        self._stop.clear()
        if thread:
            self._thread = threading.Thread(target=self._run, name="fake-observer", daemon=True)
            self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join()
            self._thread = None

    def poll(self) -> None:
        """Deliver the frame the clock says is current, if it differs from the last one delivered."""
        elapsed = self._clock() - self._started_at
        if self._loop_seconds:
            elapsed %= self._loop_seconds
        current = RawGraph()
        for at, graph in self._frames:
            if at <= elapsed:
                current = graph
        if current != self._last:
            self._last = current
            self._on_change(current)

    def _alive(self, pid: int) -> bool:
        ended = self._ended.get(pid)
        return ended is None or self._clock() - self._started_at < ended

    def set_taps(self, wanted: Mapping[str, TapSpec]) -> None:
        """Open a scripted tap for each newly wanted topic at the clock's time, and forget the rest."""
        now = self._clock()
        self._opened = {topic: self._opened.get(topic, now) for topic in wanted}

    def tap_report(self) -> TapReport:
        """Report every open tap as its script says it would read at the clock's time."""
        now = self._clock()
        states, newest = {}, {}
        for topic, opened_at in self._opened.items():
            script = self._scripts.get(topic, _SILENT)
            received = math.floor((now - opened_at) * script.hz + 1e-9) if script.matched else 0
            hz = script.hz if received >= 2 else None
            sample = script.samples[(received - 1) % len(script.samples)] if received else b""
            states[topic] = TapState(hz, (hz or 0.0) * len(sample), float(len(sample)), received,
                                     script.matched, (script.type_hash,) if script.type_hash else (), opened_at)
            if received:
                newest[topic] = (received, sample)
        return TapReport(now, states, newest)

    def _run(self) -> None:
        while True:
            self.poll()
            if self._stop.wait(POLL_SECONDS):
                return
