"""Replay a scenario file like a running ROS system, delivering one `RawGraph` per frame as its time comes.

Its taps follow the scenario's `taps` scripts on the same clock: a scripted topic receives its
samples at its `hz` from the moment it is asked for, so a test reads exact rates and never sleeps. An `every` tap
hands those samples to `take_every`, each from the script's writers in turn.
Its processes run on the scenario's `host`, `fake-host` by default, and a PID in the scenario's `ended`
section stops running at its second of each loop, while the frames may still list it, as a hard-killed
node stays announced; a topic whose writers have all stopped so sends its taps nothing. A PID in its
`programs` section runs the program that section names, as `/proc` would show it.
"""

import math
import threading
import time
from collections.abc import Callable, Mapping
from pathlib import Path

from roslurk.calls import Reply
from roslurk.model import RawGraph
from roslurk.observer import EVERY_MAX, Every, TapReport, TapSample, TapSpec, TapState
from roslurk.names import dds_topic
from roslurk.scenario import FAKE_HOST, FAKE_SOURCE, TapScript, frames, read_scenario, taps
from roslurk.stale import ProcFacts, Processes

POLL_SECONDS = 0.05
_SILENT = TapScript(0.0, (b"",), None, 1)  # an unscripted topic: one matched writer that never sends
# The CDR header, then enough zero bytes for the fixed fields of any response of the built-in set.
_ZERO_RESPONSE = b"\x00\x01\x00\x00" + bytes(64)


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
        self.processes = Processes(scenario.get("host", FAKE_HOST), self._alive, self._programs.get)
        self._opened: dict[str, float] = {}
        self._specs: dict[str, TapSpec] = {}
        self._taken: dict[str, int] = {}  # topic -> the samples `take_every` handed since its tap opened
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

    def _elapsed(self) -> float:
        elapsed = self._clock() - self._started_at
        return elapsed % self._loop_seconds if self._loop_seconds else elapsed

    def poll(self) -> None:
        """Deliver the frame the clock says is current, if it differs from the last one delivered."""
        elapsed = self._elapsed()
        current = RawGraph()
        for at, graph in self._frames:
            if at <= elapsed:
                current = graph
        if current != self._last:
            self._last = current
            self._on_change(current)

    def _alive(self, pid: int) -> bool:
        ended = self._ended.get(pid)
        return ended is None or self._elapsed() < ended

    def _stopped_topics(self) -> set[str]:
        """Name the DDS topics of the last frame whose every writer runs in a process that has ended."""
        pids = {p.guid: int(dict(p.properties)["__Pid"]) for p in self._last.participants}
        writing: dict[str, bool] = {}  # DDS topic -> whether one of its writers still runs
        for end in self._last.endpoints:
            if end.direction == "pub":
                writing[end.dds_topic] = writing.get(end.dds_topic, False) or self._alive(pids[end.participant_guid])
        return {topic for topic, alive in writing.items() if not alive}

    def set_taps(self, wanted: Mapping[str, TapSpec]) -> None:
        """Open a scripted tap for each newly wanted topic at the clock's time, and forget the rest."""
        now = self._clock()
        self._opened = {topic: self._opened.get(topic, now) for topic in wanted}
        self._specs = dict(wanted)
        self._taken = {topic: count for topic, count in self._taken.items() if topic in wanted}

    def _script(self, topic: str, stopped: set[str]) -> TapScript:
        script = self._scripts.get(topic, _SILENT)
        if dds_topic(topic) in stopped:  # still announced, so still matched, but nothing arrives
            script = TapScript(0.0, script.samples, script.type_hash, script.matched, script.writers, script.until)
        return script

    @staticmethod
    def _received(script: TapScript, opened_at: float, now: float) -> int:
        return math.floor((now - opened_at) * script.hz + 1e-9) if script.matched else 0

    def tap_report(self) -> TapReport:
        """Report every open tap as its script says it would read at the clock's time."""
        now = self._clock()
        stopped = self._stopped_topics()
        states, newest = {}, {}
        for topic, opened_at in self._opened.items():
            script = self._script(topic, stopped)
            received = self._received(script, opened_at, now)
            hz = script.hz if received >= 2 else None
            sample = script.samples[(received - 1) % len(script.samples)] if received else b""
            states[topic] = TapState(hz, (hz or 0.0) * len(sample), float(len(sample)), received,
                                     script.matched, (script.type_hash,) if script.type_hash else (), opened_at)
            if received:
                newest[topic] = (received, sample, None, time.time())  # a scenario's sample has no send time
        return TapReport(now, states, newest)

    def take_every(self) -> dict[str, Every]:
        """Hand each `every` tap the samples its count rose by since the last take, at most `EVERY_MAX`.

        Sample `i` since the tap opened is the script's sample `i`, sent by its writer `i`, both counted round; a
        writer is the endpoint id of that node's writer of the topic in the current frame. A writer's sample later than
        its `until` never comes. A scenario's sample has no send time; it is seen on the wall clock when the script
        sends it, `(i + 1) / hz` s after the tap opened.
        """
        now, wall = self._clock(), time.time()
        stopped = self._stopped_topics()
        out = {}
        for topic, opened_at in self._opened.items():
            if not self._specs[topic].every:
                continue
            script = self._script(topic, stopped)
            received, taken = self._received(script, opened_at, now), self._taken.get(topic, 0)
            first = max(taken, received - EVERY_MAX)
            names = script.writers or (None,)
            writers = {name: self._writer_id(name, topic) for name in names if name is not None}
            samples = []
            for i in range(first, received):
                name, at = names[i % len(names)], (i + 1) / script.hz
                if name is not None and at > script.until.get(name, math.inf):
                    continue
                samples.append(TapSample(script.samples[i % len(script.samples)], None, wall - (now - opened_at - at),
                                         None if name is None else writers[name]))
            out[topic] = Every(tuple(samples), max(0, first - taken))
            self._taken[topic] = max(taken, received)
        return out

    def _writer_id(self, node: str, topic: str) -> str | None:
        """Give the endpoint id of `node`'s writer of `topic` in the last frame, or None when it has none."""
        guids = {end.guid for end in self._last.endpoints if end.direction == "pub" and end.dds_topic == dds_topic(topic)}
        for claim in self._last.node_claims:
            if f"{claim.namespace.rstrip('/')}/{claim.name}" == node:
                for guid in sorted(claim.endpoint_guids & guids):
                    return guid.hex()
        return None

    def call(self, service: str, ros_type: str, request: bytes, form: str, seconds: float) -> Reply:
        """Answer any call at once with a response whose every field reads zero, false or empty."""
        return Reply(_ZERO_RESPONSE, True)

    def _run(self) -> None:
        while True:
            self.poll()
            if self._stop.wait(POLL_SECONDS):
                return
