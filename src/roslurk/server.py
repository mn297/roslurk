"""Serve the live graph to browsers: the latest snapshot over HTTP, each new one over a WebSocket, and the web UI files.

The observer runs on its own thread and hands raw graphs to the event loop. The server builds
at most one snapshot per 250 ms, from the newest raw graph, and raises `seq` only when the
content changes. Right after each snapshot it sends the `doctor` message of that snapshot: the
findings of every check, for the page to filter. Each hub keeps a history of its snapshots: a new
socket gets the `history` message, every socket the `changes` message of each new snapshot, and
`GET /api/snapshot` and `GET /api/doctor` answer a kept snapshot by its `seq`. A page may name
topics on its socket: its selected topic (`inspect`) and the topics in its canvas window
(`watch`). The server taps those topics inside the rate budget, sends
each naming page its rates once per second, the definitions of its selected topic's type once,
and at most 10 samples per second of that topic. It answers a `define` of a service or action type
of the graph with the definitions of its parts, and a `call` with the reply of the service it names, which it
calls once. Every other inbound frame is dropped.
"""

import asyncio
import dataclasses
import errno
import ipaddress
import json
import logging
import os
import socket
import sys
import time
from collections.abc import Awaitable, Callable, Coroutine, Mapping, Sequence
from pathlib import Path
from typing import TextIO, cast

from aiohttp import WSCloseCode, WSMsgType, hdrs, web

from roslurk.address import Address, format_address, parse_address
from roslurk.assemble import announced_hashes
from roslurk.budget import Held, Request, admit, is_tf_topic, tap_topics, tf_latched
from roslurk.calls import CALL_SECONDS, CallFailed, call_form, check_request
from roslurk.definitions import find_definitions, part_types
from roslurk.doctor import CHECKS, diagnose
from roslurk.feed import HISTORY_COUNT, History, SnapshotFeed
from roslurk.host import processes_of
from roslurk.messages import (
    PAGE_TEXT_MAX,
    REFUSED_TEXT_MAX,
    Budget,
    Call,
    Define,
    Definitions,
    Inspect,
    RateEntry,
    RateState,
    Rates,
    Refused,
    RefusedReason,
    ReplyHeader,
    SampleHeader,
    Start,
    TfState,
    TfTopic,
    TfView,
    Use,
    aged_scan,
    definitions_json,
    doctor_json,
    entry_json,
    frame_json,
    history_json,
    rates_json,
    read_page_message,
    recording_json,
    refused_json,
    reply_frame,
    sample_frame,
    scan_failed_json,
    stale_json,
    start_json,
    tf_json,
)
from roslurk.model import RawGraph, Snapshot, Source, from_wire, to_wire
from roslurk.observer import Observer, ServiceCalls, TapReport, TapSpec, TopicTaps
from roslurk.query import index
from roslurk.sources import exclusive_key
from roslurk.stale import Processes, StaleLook
from roslurk.text import printable
from roslurk.tf import FrameTree, finding_text, tf_findings, tree_of

log = logging.getLogger(__name__)

THROTTLE_SECONDS = 0.25
RATES_SECONDS = 1.0  # s between two rounds of `admit` and two `rates` messages; the counters span 5 s
SAMPLE_SECONDS = 0.1  # s between two samples to one page: a person reads no faster
TF_SECONDS = 1.0  # s between two `tf` messages to a page that shows its TF tab
FOLD_SECONDS = 0.1  # s between two folds of the TF taps' samples into a hub's frame tree
DEFAULT_BUDGET = Budget(msgs=5000, bytes=4_000_000, readers=200)


def default_web_dir(package: Path) -> Path:
    """Pick the built page's folder: `web` inside `package` when the page is there, else the checkout's `web/dist`.

    `package` is the folder of this module. A wheel carries the page inside it; a checkout has it two folders up,
    where the web build writes it.
    """
    packaged = package / "web"
    return packaged if (packaged / "index.html").is_file() else package.parents[1] / "web" / "dist"


DEFAULT_WEB_DIR = default_web_dir(Path(__file__).parent)
BUILD_HINT = "Web UI not built. Run: pixi run web-build"
HUB_LINGER_SECONDS = 10.0  # s a named hub runs after its last page closes, so a reload finds it open
# s a socket waits for the page that holds its domain to close: a page that switches address opens its new socket
# while its old one still closes.
BUSY_WAIT_SECONDS = 1.0
CHANGES_BACKLOG = 100  # `changes` frames that may wait for one page; one more closes its socket
SLOW_READER = 1013  # the WebSocket close code "try again later": the page reconnects and reads the history again
HEARTBEAT_SECONDS = 30.0  # s between two pings to a page; a page that does not answer within half of it is dropped
ANNOUNCED_SOURCE = "the type the writer announces"  # the `source` of definitions spelled from a writer's type
FAKE_KEY = "fake"  # the address key of a fake source's start hub
# A page reads the reason, so each refusal closes with its own code in the 4000 to 4999 range of applications.
CLOSE_CODES: dict[RefusedReason, int] = {"busy": 4409, "bad_address": 4400, "no_address": 4404, "one_address": 4403}
NO_ADDRESS_TEXT = "this serve opens on the systems list; name an address with ?on="

LOOPBACK_NAMES = frozenset({"127.0.0.1", "localhost", "[::1]"})
WILDCARD_HOSTS = frozenset({"0.0.0.0", "::"})
OWN_PAGE_SITES = frozenset({"same-origin", "none"})  # the `Sec-Fetch-Site` values of the page's own requests
# A host name is what DNS rebinding sends, so the check stays strict and the text names the two ways in.
HOST_REFUSED = ("roslurk: refused: the Host header names no address this serve listens on. Open the page by the "
                "machine's IP address, or start serve with --host set to the name in the address bar")
ORIGIN_REFUSED = "roslurk: refused: a WebSocket from another origin"
SITE_REFUSED = "roslurk: refused: a request from another site's page"
# The page loads its scripts, its stylesheet, the ELK worker and its socket from its own origin, and sets inline
# styles through the style object, which a policy does not restrict.
CONTENT_SECURITY_POLICY = ("default-src 'self'; base-uri 'none'; object-src 'none'; form-action 'none'; "
                           "frame-ancestors 'none'")
SEQ_DIGITS_MAX = 20  # digits of a `seq` the history answers by; a 64-bit count has at most 20
UNCACHED_PATHS = frozenset({"/", "/index.html"})  # the page itself; every `/api/` answer is uncached too

SCAN_OFF_TEXT = "scan is off for this serve"
ENV_OFF_TEXT = "env is off for this serve"
SCAN_GRACE_SECONDS = 30.0  # s a scan child may run past its listening time: one Python start plus the probes
ERROR_LINES = 20  # lines of a failed scan's standard error that the page gets

SCAN_LINE_MAX = 16 * 1024 * 1024  # bytes of one line a scan child prints; 10 000 participants of a domain take 2 MB
SCAN_STREAM_TYPE = "application/x-ndjson"  # the `Accept` value that asks `/api/scan` for one JSON line per result

Opener = Callable[[Address], Observer]
Report = Callable[[str], None]
# A scanner runs one scan: it hands `report` the text of each partial result and returns the final scan message.
Scanner = Callable[[Report], Awaitable[str]]
EnvText = Callable[[Address], str]


class ScanFailed(Exception):
    """A scan child that failed, printed no scan message or did not end in time, with what it wrote on stderr."""


def _scan_message(line: bytes) -> tuple[str, bool] | None:
    """Read one line a scan child printed as its text and its `done`, or None when it is no scan message."""
    text = line.decode("utf-8", errors="replace").strip()
    try:
        message = json.loads(text)
    except (ValueError, RecursionError):
        return None
    if not (isinstance(message, dict) and message.get("type") == "scan"):
        return None
    return text, message.get("done") is not False


def child_scanner(command: Sequence[str], seconds: float) -> Scanner:
    """Build a scanner that runs `command` as a child process and relays the scan messages it prints, line by line.

    Each line with `done` false goes to `report` when it comes; the last other scan message is returned. The child
    is killed when it runs past `seconds` plus 30 s. An exit code other than 0 or 1, a line that is no scan
    message, an output with no final message, or a kill raises `ScanFailed`.
    """
    timeout = seconds + SCAN_GRACE_SECONDS

    async def scan(report: Report) -> str:
        child = await asyncio.create_subprocess_exec(
            *command, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE, limit=SCAN_LINE_MAX)
        assert child.stdout is not None and child.stderr is not None
        final: str | None = None
        foreign = False  # whether the child printed a line that is no scan message

        async def relay() -> None:
            nonlocal final, foreign
            assert child.stdout is not None
            while True:
                try:
                    line = await child.stdout.readline()
                except ValueError:  # A line past SCAN_LINE_MAX; the reader has dropped it.
                    foreign = True
                    continue
                if not line:
                    return
                if not line.strip():
                    continue
                message = _scan_message(line)
                if message is None:
                    foreign = True
                elif message[1]:
                    final = message[0]
                else:
                    report(message[0])

        reads = asyncio.gather(relay(), child.stderr.read())
        try:
            await asyncio.wait_for(child.wait(), timeout)
            problem = None if child.returncode in (0, 1) else f"the scan exited with code {child.returncode}"
        except asyncio.TimeoutError:
            child.kill()
            await child.wait()
            problem = f"the scan did not end within {timeout:g} s"
        _, err = await reads
        if problem is None and (foreign or final is None):
            problem = "the scan printed no scan message"
        if problem is not None:
            tail = err.decode("utf-8", errors="replace").splitlines()[-ERROR_LINES:]
            raise ScanFailed("\n".join([problem, *tail]))
        assert final is not None
        return final

    return scan


class _Scans:
    """Share one scan among every request of a `serve`, with its newest partial result and the last finished scan.

    A request joins the scan that runs, or starts one. The last scan that ended well stays in memory, with the
    `clock` time it ended, for a page to show until the next scan has something.
    """

    def __init__(self, scanner: Scanner, clock: Callable[[], float]):
        self._scanner = scanner
        self._clock = clock
        self._partial: str | None = None  # the newest partial result of the scan that runs; None before its first
        self._last: tuple[str, float] | None = None  # the last finished scan's message and the clock time it ended
        self._run: asyncio.Future[str] | None = None
        self.changed = asyncio.Event()  # set, and replaced by a new one, at each partial result and at the scan's end

    def join(self) -> "asyncio.Future[str]":
        """Return the scan that runs, starting one when none does."""
        if self._run is None or self._run.done():
            self._partial = None
            self._run = asyncio.ensure_future(self._scan())
            self._run.add_done_callback(self._ended)
        return self._run

    def partial_of(self, run: "asyncio.Future[str]") -> str | None:
        """Return the newest partial result of `run`, or None before its first and once a later scan has started."""
        return self._partial if run is self._run else None

    def remembered(self) -> str | None:
        """Return the last finished scan's message with its age, or None when no scan has ended well."""
        if self._last is None:
            return None
        text, ended = self._last
        return aged_scan(text, self._clock() - ended)

    async def _scan(self) -> str:
        text = await self._scanner(self._report)
        self._last = (text, self._clock())
        return text

    def _report(self, text: str) -> None:
        self._partial = text
        self._wake()

    def _ended(self, run: "asyncio.Future[str]") -> None:
        if not run.cancelled():
            run.exception()  # Read here, so a failed scan that no request still waits for logs no warning.
        self._wake()

    def _wake(self) -> None:
        changed, self.changed = self.changed, asyncio.Event()
        changed.set()


class _Outbox:
    """Send one page's frames in order, one at a time, holding only the newest waiting frame of each replaced kind.

    A `history`, `changes` or `recording` frame is never replaced. Each other kind, such as `snapshot` or
    `definitions std_msgs/msg/String`, holds a whole state, so a newer frame takes the waiting one's place. A
    `changes` frame that would make more than `backlog` of them wait empties the outbox and closes the socket with
    `SLOW_READER`; the page then reconnects and gets the history whole.
    """

    ORDERED = frozenset({"history", "changes", "recording"})

    def __init__(self, ws: web.WebSocketResponse, spawn: Callable[[Coroutine], asyncio.Task],
                 backlog: int = CHANGES_BACKLOG):
        self._ws = ws
        self._spawn = spawn
        self._backlog = backlog
        self._waiting: list[list] = []  # [kind, frame], in send order
        self._sender: asyncio.Task | None = None
        self.closed = False

    def put(self, kind: str, frame: str | bytes) -> None:
        """Queue a frame of a kind, in the place of a waiting one of that kind unless the kind is ordered."""
        if self.closed:
            return
        if kind not in self.ORDERED:
            for waiting in self._waiting:
                if waiting[0] == kind:
                    waiting[1] = frame
                    return
        elif kind == "changes" and sum(w[0] == "changes" for w in self._waiting) >= self._backlog:
            self.close()
            self._spawn(self._ws.close(code=SLOW_READER, message=b"slow reader"))
            return
        self._waiting.append([kind, frame])
        if self._sender is None or self._sender.done():
            self._sender = self._spawn(self._drain())

    def close(self) -> None:
        """Drop every waiting frame and take no more."""
        self.closed = True
        self._waiting.clear()

    async def _drain(self) -> None:
        while self._waiting:
            _, frame = self._waiting.pop(0)
            await _send(self._ws, frame)


@dataclasses.dataclass
class _Page:
    """What one open socket asks for, its outbox, and what the server already sent it."""

    outbox: _Outbox
    request: Request = Request()
    named: bool = False  # it sent a valid `inspect` or `watch`; only such a page gets `rates`
    sent_sample: tuple[str, float, int] | None = None  # (topic, tap opened_at, received) of the last sample
    sent_types: dict[str, Definitions] = dataclasses.field(default_factory=dict)  # by ROS type, the last sent
    sending: asyncio.Task | None = None  # the sample send in flight; a page that reads slowly skips samples


class _Ledger:
    """Hold what each open hub's taps took of the `serve` caps in its last round, so the caps hold for all together."""

    def __init__(self, budget: Budget):
        self.budget = budget
        self._entries: dict["_TapDesk", tuple[Use, int]] = {}  # (use, taps) per desk, in the order the desks opened

    def open(self, desk: "_TapDesk") -> None:
        self._entries[desk] = (Use(0.0, 0), 0)

    def close(self, desk: "_TapDesk") -> None:
        self._entries.pop(desk, None)

    def write(self, desk: "_TapDesk", used: Use, taps: int) -> None:
        """Keep what one desk's last round uses and how many taps it holds."""
        self._entries[desk] = (used, taps)

    def left(self, desk: "_TapDesk") -> Budget:
        """Return the caps less what every other desk took in its last round, each floored at 0."""
        others = [entry for other, entry in self._entries.items() if other is not desk]
        return Budget(
            int(max(0.0, self.budget.msgs - sum(used.msgs for used, _ in others))),
            int(max(0, self.budget.bytes - sum(used.bytes for used, _ in others))),
            max(0, self.budget.readers - sum(taps for _, taps in others)),
        )

    def total(self, desk: "_TapDesk") -> tuple[Use, int]:
        """Return what every desk uses and the taps they hold, summed with `desk` first and the rest in open order."""
        entries = [self._entries[desk], *(entry for other, entry in self._entries.items() if other is not desk)]
        used = Use(sum(use.msgs for use, _ in entries), sum(use.bytes for use, _ in entries))
        return used, sum(taps for _, taps in entries)


class _TapDesk:
    """Choose the taps a hub's pages name inside what the ledger leaves, and pace each page's rates and samples."""

    def __init__(self, observer: Observer, snapshot: Callable[[], Snapshot], raw: Callable[[], RawGraph], ledger: _Ledger,
                 spawn: Callable[[Coroutine], asyncio.Task], msgs: Sequence[str], subscribe: bool,
                 environ: Mapping[str, str], *, rates_every: float, samples_every: float,
                 tf_every: float = TF_SECONDS, fold_every: float = FOLD_SECONDS):
        can_tap = hasattr(observer, "set_taps") and hasattr(observer, "tap_report")
        self.taps: TopicTaps | None = cast(TopicTaps, observer) if subscribe and can_tap else None
        self.tree = FrameTree()  # the samples of the TF taps, while a page shows its TF tab and 5 s after
        self.idle: TfState = "waiting" if self.taps else "off"  # what `tf` says before a sample; a replay sets it
        self._tf_every = tf_every
        self._fold_every = fold_every
        self._calls: ServiceCalls | None = cast(ServiceCalls, observer) if hasattr(observer, "call") else None
        self._calling = False  # whether a call of this hub waits for its reply
        self.pages: dict[web.WebSocketResponse, _Page] = {}  # in connection order
        self._snapshot = snapshot  # the hub's newest snapshot
        self._raw = raw  # the hub's newest raw graph, which holds the hashes the endpoints announce
        self._ledger = ledger
        self._spawn = spawn
        self._rates_every = rates_every
        self._samples_every = samples_every
        self._msgs = tuple(msgs)
        self._environ = environ
        self._definitions: dict[tuple[str, tuple[str, ...]], Definitions] = {}  # by ROS type and announced hashes
        self._held = Held()
        self._wanted: dict[str, TapSpec] = {}
        self._states: Mapping[str, RateState] = {}
        self._used = Use(0.0, 0)
        self._report = TapReport(0.0)
        ledger.open(self)

    @property
    def tapping(self) -> bool:
        """Say whether this desk opens taps: `subscribe` is on and the observer can tap."""
        return self.taps is not None

    def close(self) -> None:
        """Give back what this desk took of the caps."""
        self._ledger.close(self)

    def on_page_message(self, ws: web.WebSocketResponse, text: str) -> None:
        """Keep a valid `inspect` or `watch` as the socket's request, admit again and answer it; answer a `define`.

        A `call` starts its service call, whose reply the page gets when it comes. A `tf_view` that opens the TF tab
        admits again and gets `tf` at once.
        """
        message = read_page_message(text)
        page = self.pages.get(ws)
        if message is None or page is None:
            return
        if isinstance(message, TfView):
            page.request = dataclasses.replace(page.request, tf=message.open)
            self.round()
            if message.open:
                page.outbox.put("tf", self.tf_text())
            return
        if isinstance(message, Call):
            self._spawn(self._call(page, message))
            return
        if isinstance(message, Define):
            self._send_parts(page, message.ros_type)
            return
        if isinstance(message, Inspect):
            if message.topic != page.request.selected:
                page.sent_sample = None
            page.request = dataclasses.replace(page.request, selected=message.topic)
        else:
            page.request = dataclasses.replace(page.request, window=message.topics)
        page.named = True
        self.round()
        page.outbox.put("rates", self._rates_for(page))
        self._send_definitions(page)

    def round(self) -> None:
        """Run `admit` on every page's request and the latest tap report; pass a changed wanted set to the taps."""
        report = self.taps.tap_report() if self.taps else TapReport(0.0)
        requests = [page.request for page in self.pages.values()]
        # What the other hubs took in their last round is not this hub's to take.
        left = self._ledger.left(self)
        admission = admit(requests, tap_topics(self._snapshot()), report, self._held, left, report.at,
                          subscribe=self.tapping)
        self._report, self._held = report, admission.held
        self._states, self._used = admission.states, admission.used
        if self.taps and dict(admission.wanted) != self._wanted:
            self._wanted = dict(admission.wanted)
            self.taps.set_taps(dict(self._wanted))
        if not any(spec.every for spec in self._wanted.values()):
            self.tree.clear()  # the TF taps closed, or never opened
        self._ledger.write(self, self._used, len(self._wanted))

    def fold_tf(self) -> None:
        """Fold the samples the TF taps took since the last fold into the tree, each named by its topic's writers."""
        take_every = getattr(self.taps, "take_every", None)
        if take_every is None or not any(spec.every for spec in self._wanted.values()):
            return
        taken = take_every()
        if not taken:
            return
        publishers = {t.name: [e.id for e in t.publishers] for t in self._snapshot().topics if t.name in taken}
        for topic, every in taken.items():
            self.tree.dropped += every.dropped
            writers = publishers.get(topic, [])
            for sample in every.samples:
                self.tree.fold(topic, sample, writers)

    def tf_text(self) -> str:
        """Write the `tf` message of the tree now: the snapshot's TF topics, and the findings with their detail."""
        snapshot, now = self._snapshot(), time.time()
        topics = [TfTopic(t.name, tree_of(t.name)[0], self._states.get(t.name, "waiting" if self.tapping else "off"),
                          tf_latched(t)) for t in snapshot.topics if is_tf_topic(t)]
        nodes = {e.id: e.node for t in snapshot.topics for e in t.publishers if e.node is not None}
        findings = [(f, finding_text(f, self.tree, now, nodes)) for f in tf_findings(self.tree, now)]
        return tf_json(self.tree, now, topics, findings, self.idle)

    def send_tf(self) -> None:
        """Send `tf` to each page that shows its TF tab."""
        pages = [page for page in self.pages.values() if page.request.tf]
        if pages:
            text = self.tf_text()
            for page in pages:
                page.outbox.put("tf", text)

    def send_rates(self) -> None:
        for page in list(self.pages.values()):
            if page.named:
                page.outbox.put("rates", self._rates_for(page))
                self._send_definitions(page)

    def _rates_for(self, page: _Page) -> str:
        asked = set(page.request.window)
        if page.request.selected is not None:
            asked.add(page.request.selected)
        topics = []
        for topic in sorted(asked):
            state = self._states.get(topic, "waiting" if self.tapping else "off")
            tap = self._report.taps.get(topic) if topic in self._wanted else None
            hz = tap.hz if tap and state == "counting" else None
            rate = tap.bytes_per_s if tap and state in ("counting", "silent") else None
            topics.append(RateEntry(topic, state, hz, rate, tap.matched if tap else None))
        used, subscribed = self._ledger.total(self)
        return rates_json(Rates(self.tapping, subscribed, self._ledger.budget, used, tuple(topics)))

    def _send_definitions(self, page: _Page) -> None:
        """Send the selected topic's definitions, once, and again when the type its writer announces comes later.

        The writer's own type wins over every folder: it is the layout of the bytes, while a folder's
        `.msg` file may be an older version of the type.
        """
        topic = next((t for t in tap_topics(self._snapshot()) if t.name == page.request.selected), None)
        if topic is None or not topic.types:
            return
        ros_type = topic.types[0]
        if texts := self._report.definitions.get(ros_type):
            definitions = Definitions(ros_type, ANNOUNCED_SOURCE, texts, announced=True)
        else:
            # The hashes the topic's writers announce pick the built-in text; a Humble writer announces none.
            tap = self._report.taps.get(topic.name)
            definitions = self._find(ros_type, tap.type_hashes if tap else ())
        if page.sent_types.get(ros_type) == definitions:
            return
        page.sent_types[ros_type] = definitions
        page.outbox.put(f"definitions {ros_type}", definitions_json(definitions))

    def _send_parts(self, page: _Page, ros_type: str) -> None:
        """Send the definitions of each part of a service or action type, when the snapshot holds that type."""
        snapshot = self._snapshot()
        if not any(ros_type in item.types for item in (*snapshot.services, *snapshot.actions)):
            return
        hashes = announced_hashes(self._raw())
        for part, announced in part_types(ros_type):
            definitions = self._find(part, hashes.get(announced, ()))
            page.outbox.put(f"definitions {part}", definitions_json(definitions))

    async def _call(self, page: _Page, call: Call) -> None:
        """Send one request to a service of the newest snapshot and queue the `reply` frame for the page that asked.

        The observer's `call` blocks until the reply, so it runs in a worker thread and the loop serves every page
        meanwhile. One call runs per hub at a time: a second one is refused, never queued, so no request goes out
        later than its user pressed for it.
        """
        response = call.ros_type + "_Response"
        hashes = announced_hashes(self._raw()).get(response, ())
        started = time.monotonic()
        data, matched, error = b"", False, None
        try:
            if self._calls is None:
                raise CallFailed("this source takes no call")
            form = call_form(self._snapshot(), call.service, call.ros_type)
            check_request(call.request)
            if self._calling:
                raise CallFailed("another call runs on this system")
            self._calling = True
            try:
                reply = await asyncio.get_running_loop().run_in_executor(
                    None, self._calls.call, call.service, call.ros_type, call.request, form, CALL_SECONDS)
            finally:
                self._calling = False
            data, matched = reply.data, reply.matched
        except CallFailed as failed:
            error = str(failed)
        except Exception as failed:
            log.exception("the call of %s failed", call.service)
            error = f"the call failed: {failed}"
        header = ReplyHeader(call.id, call.service, response, hashes[0] if hashes else None, error, matched,
                             time.monotonic() - started, len(data))
        page.outbox.put(f"reply {call.id}", reply_frame(header, data))

    def _find(self, ros_type: str, hashes: tuple[str, ...]) -> Definitions:
        key = ros_type, hashes
        if key not in self._definitions:
            self._definitions[key] = find_definitions(ros_type, self._msgs, self._environ, hashes)
        return self._definitions[key]

    def send_samples(self) -> None:
        """Send each page the newest sample of its selected topic, when the tap holds one it has not sent."""
        if self.taps is None:
            return
        report = self.taps.tap_report()
        for ws, page in list(self.pages.items()):
            topic = page.request.selected
            if topic is None or topic not in self._wanted or topic not in report.newest:
                continue
            if page.sending is not None and not page.sending.done():
                continue
            state = report.taps.get(topic)
            received, data, sent, seen = report.newest[topic]
            key = (topic, state.opened_at if state else 0.0, received)
            last = page.sent_sample
            if last is not None and last[:2] == key[:2] and last[2] >= received:
                continue
            page.sent_sample = key
            hashes = state.type_hashes if state else ()
            header = SampleHeader(topic, self._wanted[topic].ros_type, hashes[0] if hashes else None, received,
                                  len(data), sent, seen)
            page.sending = self._spawn(_send(ws, sample_frame(header, data)))

    async def tick(self) -> None:
        while True:
            await asyncio.sleep(self._rates_every)
            if self.pages:
                self.round()
                self.send_rates()

    async def sample(self) -> None:
        while True:
            await asyncio.sleep(self._samples_every)
            self.send_samples()

    async def tf_rounds(self) -> None:
        """Fold the TF samples every `fold_every` s, and send `tf` every `tf_every` s."""
        loop = asyncio.get_running_loop()
        due = loop.time() + self._tf_every
        while True:
            await asyncio.sleep(self._fold_every)
            self.fold_tf()
            if loop.time() >= due:
                due = loop.time() + self._tf_every
                self.send_tf()


class _Recorder:
    """Write one hub's recording: the `recording` line when the hub starts, then one `frame` line per snapshot."""

    def __init__(self, path: str):
        self.path = path
        self._file: TextIO | None = None

    def open(self, source: Source, address: str | None, started: float) -> None:
        """Create the file, which must not exist, and write its first line."""
        self._file = open(self.path, "x", encoding="utf-8")
        self._write(recording_json(source, address, started))

    def frame(self, text: str, seen: float) -> None:
        if self._file is not None:
            self._write(frame_json(text, seen))

    def close(self) -> None:
        if self._file is not None:
            self._file.close()
            self._file = None

    def _write(self, line: str) -> None:
        assert self._file is not None
        self._file.write(line + "\n")
        self._file.flush()  # A crash of serve loses at most the line being written; `read_recording` skips it.


class _Replay:
    """Give a replay's start hub the recording's source; it watches nothing and marks no process stale."""

    def __init__(self, source: Source):
        self.source = source
        self.processes = Processes("", lambda pid: True)  # A recording's participants are never stale.

    def start(self, on_change: Callable[[RawGraph], None]) -> None:
        pass

    def stop(self) -> None:
        pass


class _Hub:
    """Hold one observer's latest snapshot, its history and the sockets of the pages that show it; push each change.

    After each new snapshot a page gets the snapshot, its doctor message and, while the history keeps entries, the
    entry's `changes` message. A new socket gets the `history` message after its first snapshot and doctor message.
    Every frame but a sample goes out through the page's outbox.
    """

    def __init__(self, observer: Observer, address: Address | None, ledger: _Ledger, msgs: Sequence[str] = (),
                 subscribe: bool = True, environ: Mapping[str, str] = os.environ, *,
                 throttle: float = THROTTLE_SECONDS, rates_every: float = RATES_SECONDS,
                 samples_every: float = SAMPLE_SECONDS, history: int = HISTORY_COUNT,
                 clock: Callable[[], float] = time.time, processes: Processes | None = None,
                 backlog: int = CHANGES_BACKLOG, tf_every: float = TF_SECONDS, fold_every: float = FOLD_SECONDS):
        self.observer = observer
        self._backlog = backlog
        self._throttle = throttle
        self.address = address  # None for a fake source's start hub
        self.stopped = False
        self.stopping: asyncio.TimerHandle | None = None  # the linger timer after the last socket closed
        self.loops: list[asyncio.Task] = []  # the rates and samples rounds; the app's cleanup awaits them
        # A fake source names its own host, ended processes and programs; every other observer's run on this host.
        processes = processes or processes_of(observer)
        self.feed = SnapshotFeed(observer.source, processes)
        self.snapshot: Snapshot = self.feed.snapshot
        self.text = to_wire(self.snapshot)
        self.doctor = page_doctor_json(self.snapshot)
        self.history = History(max_count=history)
        self._clock = clock  # s since 1970, the time each history entry and each stale note carries
        self.stale = StaleLook(processes)
        self._stale_every = rates_every
        self.recorder: _Recorder | None = None  # the start hub's, with `serve --record`
        self.recording: str | None = None  # the `recording` line a replay's pages get, with `serve --from`
        self._raw = RawGraph()
        self._timer: asyncio.TimerHandle | None = None
        self._tasks: set[asyncio.Task] = set()
        self.desk = _TapDesk(observer, lambda: self.snapshot, lambda: self._raw, ledger, self._spawn, msgs, subscribe, environ,
                             rates_every=rates_every, samples_every=samples_every, tf_every=tf_every,
                             fold_every=fold_every)

    def replay(self, recording: str, frames: Sequence[tuple[float, Snapshot]]) -> None:
        """Fill the history with a recording's frames, each at its own time, and hold the last one as the snapshot."""
        self.history = History(max_count=max(len(frames), 1))
        for seen, snapshot in frames:
            self.history.add(snapshot, to_wire(snapshot), seen)
        last = frames[-1][1]
        self.snapshot, self.text, self.doctor = last, to_wire(last), page_doctor_json(last)
        self.recording = recording
        self.desk.idle = "replay"

    @property
    def key(self) -> str:
        """Return the text a page names this hub by: its address in full form, or `fake` for a fake source."""
        return _key(self.address)

    @property
    def pages(self) -> dict[web.WebSocketResponse, _Page]:
        """Return the open sockets of this hub, in connection order, with what each page asks for."""
        return self.desk.pages

    def start(self) -> None:
        """Start the observer, which hands each raw graph to this loop, and the rates and samples rounds."""
        loop = asyncio.get_running_loop()
        if self.recorder is not None:
            self.recorder.open(self.observer.source, None if self.address is None else self.key, self._clock())
        self.observer.start(lambda raw: loop.call_soon_threadsafe(self.on_raw, raw))
        self.loops.append(asyncio.create_task(self.desk.tick()))
        self.loops.append(asyncio.create_task(self._stale_rounds()))
        self.loops.append(asyncio.create_task(self.desk.tf_rounds()))
        if self.desk.tapping:
            self.loops.append(asyncio.create_task(self.desk.sample()))

    def stop(self) -> None:
        """Cancel the rounds and the throttle timer, give back the caps, then stop the observer."""
        self.stopped = True
        for task in self.loops:
            task.cancel()
        self.cancel()
        self.desk.close()
        self.observer.stop()
        if self.recorder is not None:
            self.recorder.close()

    def on_raw(self, raw: RawGraph) -> None:
        if self.stopped:
            return  # handed over by the observer thread just before it stopped
        self._raw = raw
        if self._timer is None:
            self._timer = asyncio.get_running_loop().call_later(self._throttle, self.flush)

    def flush(self) -> None:
        """Number the newest raw graph's snapshot when its content changed, keep it, and send it to every page."""
        self._timer = None
        snapshot = self.feed.push(self._raw)
        if snapshot is None:
            return
        self.snapshot = snapshot
        self.text = to_wire(snapshot)
        self.doctor = page_doctor_json(self.snapshot)
        seen = self._clock()
        entry = self.history.add(snapshot, self.text, seen)
        if self.recorder is not None:
            self.recorder.frame(self.text, seen)
        changes = None if entry is None else entry_json(entry, snapshot.source)
        for page in list(self.pages.values()):
            page.outbox.put("snapshot", self.text)
            page.outbox.put("doctor", self.doctor)
            if changes is not None:
                page.outbox.put("changes", changes)
        if self.pages:
            self.desk.round()

    def history_text(self) -> str | None:
        """Write the `history` message a new socket gets, or None while the hub keeps no history."""
        return history_json(self.history, self.snapshot.source) if self.history.max_count > 0 else None

    def stale_text(self) -> str | None:
        """Write the `stale` message a new socket gets, or None while no participant is stale and no note is kept."""
        if not (self.stale.stale or self.stale.notes):
            return None
        return stale_json(self.snapshot.source, self.stale.stale, self.stale.notes)

    def look_stale(self) -> None:
        """Look once at the PIDs of the newest snapshot, and send `stale` to every page when the stale set changed."""
        oldest = self.history.oldest
        if not self.stale.look(self.snapshot, self._clock(), None if oldest is None else oldest.time):
            return
        text = stale_json(self.snapshot.source, self.stale.stale, self.stale.notes)
        for page in list(self.pages.values()):
            page.outbox.put("stale", text)

    async def _stale_rounds(self) -> None:
        # Every round, with or without a page, so a process that ends while no page is open still gets its note.
        while True:
            await asyncio.sleep(self._stale_every)
            self.look_stale()

    def open_page(self, ws: web.WebSocketResponse) -> _Page:
        """Take a socket as a page of this hub and queue its first frames: snapshot, doctor, history, stale, recording.

        The last three go only when the hub holds them.
        """
        page = self.pages[ws] = _Page(_Outbox(ws, self._spawn, self._backlog))
        page.outbox.put("snapshot", self.text)
        page.outbox.put("doctor", self.doctor)
        for kind, text in (("history", self.history_text()), ("stale", self.stale_text()),
                           ("recording", self.recording)):
            if text is not None:
                page.outbox.put(kind, text)
        return page

    def _spawn(self, coroutine: Coroutine) -> asyncio.Task:
        task = asyncio.create_task(coroutine)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return task

    def cancel(self) -> None:
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None


class _Hubs:
    """Keep one hub per address key, one domain per hub: the start hub, and one per address that a page names.

    Two addresses with one `sources.exclusive_key` cannot both be open. A hub with no socket gives its domain to the
    next address a page names on it; the start hub too, until a socket names the start key again.
    """

    def __init__(self, opener: Opener | None, make_hub: Callable[[Observer, Address | None], _Hub], linger: float,
                 busy_wait: float = BUSY_WAIT_SECONDS, budget: Budget = DEFAULT_BUDGET):
        self.opener = opener
        self.ledger = _Ledger(budget)  # the caps hold for every open hub together
        self.linger = linger
        self.busy_wait = busy_wait
        self.start_key: str | None = None
        self.start: _Hub | None = None  # None before the start or after the start hub gave its domain away
        self.open: dict[str, _Hub] = {}  # by address key, the start hub included
        self._make_hub = make_hub
        self._freed: set[asyncio.Future] = set()  # sockets that wait for a hub to lose its last socket

    def add_start(self, observer: Observer, text: str) -> None:
        """Open the start hub on the address that `text` names, or on no address for `fake`, a fake source's key."""
        address = None if text == FAKE_KEY else parse_address(text)
        self.start_key = _key(address)
        self.start = self.open[self.start_key] = self._make_hub(observer, address)

    def address_of(self, on: str) -> Address | None:
        """Return the address that `on` names, None for a fake start hub's key; raise `ValueError` for no address."""
        if on == FAKE_KEY and self.start_key == FAKE_KEY:
            return None
        return parse_address(on)

    def find(self, on: str | None) -> _Hub | None:
        if on is None:
            return self.start
        try:
            return self.open.get(_key(self.address_of(on)))
        except ValueError:
            return None

    async def join_soon(self, on: str | None) -> _Hub | Refused:
        """Join as `join` does; while the domain is busy, wait up to `busy_wait` s for its last socket to close."""
        loop = asyncio.get_running_loop()
        deadline = loop.time() + self.busy_wait
        joined = self.join(on)
        while isinstance(joined, Refused) and joined.reason == "busy" and (left := deadline - loop.time()) > 0:
            freed = loop.create_future()
            self._freed.add(freed)
            try:
                await asyncio.wait_for(freed, left)
            except asyncio.TimeoutError:
                pass
            finally:
                self._freed.discard(freed)
            joined = self.join(on)
        return joined

    def join(self, on: str | None) -> _Hub | Refused:
        """Pick the hub a socket opens on, opening a new one for a new address, or say why the socket is refused."""
        if on is None:
            if self.start_key is None:
                return Refused("", "no_address", None, NO_ADDRESS_TEXT)
            on = self.start_key
        try:
            address = self.address_of(on)
        except ValueError as error:
            return Refused(on, "bad_address", None, str(error))
        key = _key(address)
        if key in self.open:
            hub = self.open[key]
            if hub.stopping is not None:
                hub.stopping.cancel()
                hub.stopping = None
            return hub
        if self.opener is None or address is None:
            text = f"this serve shows {self.start_key} only" if self.start_key else "this serve opens no address"
            return Refused(on, "one_address", None, text)
        # Two open observers must not share an exclusive key, so a second address on one waits for its pages.
        shared = exclusive_key(address)
        if held := next((hub for hub in self.open.values()
                         if hub.address is not None and exclusive_key(hub.address) == shared), None):
            if held.pages:
                return Refused(on, "busy", held.key, f"domain {address.domain} is open as {held.key} in another page")
            self._close(held)
        try:
            observer = self.opener(address)
        except ValueError as error:
            return Refused(on, "bad_address", None, str(error))
        hub = self._make_hub(observer, address)
        try:
            hub.start()
        except Exception as error:  # a DDS failure goes to the page; the domain stays free for the next address
            hub.stop()
            return Refused(on, "bad_address", None, f"cannot open {key}: {error}")
        self.open[key] = hub
        if key == self.start_key:
            self.start = hub
        return hub

    def leave(self, hub: _Hub) -> None:
        """Stop a named hub `linger` s after its last socket closes; a socket that names it meanwhile keeps it."""
        if hub.pages:
            return
        for freed in self._freed:
            if not freed.done():
                freed.set_result(None)
        if hub is self.start or hub.stopping is not None:
            return
        hub.stopping = asyncio.get_running_loop().call_later(self.linger, self._expire, hub)

    def _close(self, hub: _Hub) -> None:
        if hub.stopping is not None:
            hub.stopping.cancel()
            hub.stopping = None
        if hub.recorder is not None:
            print(printable(f"roslurk: the recording {hub.recorder.path} stopped: {hub.key} gave its domain to another "
                            "address"), file=sys.stderr, flush=True)
        del self.open[hub.key]
        if hub is self.start:
            self.start = None
        hub.stop()

    def _expire(self, hub: _Hub) -> None:
        hub.stopping = None
        if not hub.pages and self.open.get(hub.key) is hub:
            del self.open[hub.key]
            hub.stop()


def _key(address: Address | None) -> str:
    return FAKE_KEY if address is None else format_address(address)


async def _send(ws: web.WebSocketResponse, data: str | bytes) -> None:
    try:
        if isinstance(data, bytes):
            await ws.send_bytes(data)
        else:
            await ws.send_str(data)
    except ConnectionError:
        pass  # The socket closed between the snapshot and the send; its handler cleans up.


def split_host(header: str) -> tuple[str, int] | None:
    """Split a `Host` header into its lower-case host part and its port, 80 when it names none, or None if malformed.

    An IPv6 host part keeps its brackets, as `[::1]`.
    """
    text = header.strip().lower()
    if text.startswith("["):
        end = text.find("]")
        if end < 0:
            return None
        name, rest = text[:end + 1], text[end + 1:]
    else:
        name, colon, port = text.partition(":")
        rest = colon + port
    if not name:
        return None
    if not rest:
        return name, 80
    port = rest[1:]
    # A port has at most 5 digits; Python refuses to read an integer of more than 4300 digits.
    if not (rest[0] == ":" and port.isascii() and port.isdecimal() and len(port) <= 5):
        return None
    return name, int(port)


def _bracketed(host: str) -> str:
    return f"[{host}]" if ":" in host and not host.startswith("[") else host


def _is_ip_literal(name: str) -> bool:
    """Tell whether a `Host` header's host part is an IPv4 address, or an IPv6 address in brackets."""
    try:
        if name.startswith("[") and name.endswith("]"):
            ipaddress.IPv6Address(name[1:-1])
        else:
            ipaddress.IPv4Address(name)
    except ValueError:
        return False
    return True


def _local_port(request: web.Request) -> int | None:
    sockname = request.transport.get_extra_info("sockname") if request.transport is not None else None
    return sockname[1] if sockname else None


def request_guard(host: str | None, port: int | None) -> Callable:
    """Build the middleware that refuses, with 403, every request not meant for this serve and its own pages.

    The `Host` must name `port` and a loopback name or `host`; with no `port`, or 0, the port the request came in on.
    With a wildcard `host` any IP address literal passes too, since a DNS rebinding attack always names a domain. A
    `/ws` request's `Origin`, when sent, must be `http://` plus its `Host`; an `/api/` request's `Sec-Fetch-Site`, when
    sent, must be `same-origin` or `none`. A browser sends both headers; a program such as `curl` sends neither.
    """
    names = LOOPBACK_NAMES | ({_bracketed(host.lower())} if host else set())
    wildcard = host in WILDCARD_HOSTS

    @web.middleware
    async def guard(request: web.Request, handler: Callable[[web.Request], Awaitable[web.StreamResponse]]):
        header = request.headers.get(hdrs.HOST, "")
        found = split_host(header)
        if found is None or found[1] != (port or _local_port(request)) or not (
                found[0] in names or wildcard and _is_ip_literal(found[0])):
            raise web.HTTPForbidden(text=HOST_REFUSED)
        if request.path == "/ws":
            origin = request.headers.get(hdrs.ORIGIN)
            if origin is not None and origin.lower() != f"http://{header.strip().lower()}":
                raise web.HTTPForbidden(text=ORIGIN_REFUSED)
        elif request.path.startswith("/api/"):
            site = request.headers.get("Sec-Fetch-Site")
            if site is not None and site.lower() not in OWN_PAGE_SITES:
                raise web.HTTPForbidden(text=SITE_REFUSED)
        return await handler(request)

    return guard


def page_doctor_json(snapshot: Snapshot) -> str:
    """Write the `doctor` message a page gets: every check over the snapshot, infrastructure names included."""
    return doctor_json(diagnose(snapshot, CHECKS, show_hidden=True), index(snapshot))


def _default_start(observer: Observer | None) -> Start:
    if observer is None:
        address = None
    elif observer.source.transport == "fake" or observer.source.domain is None:
        address = FAKE_KEY
    else:
        address = format_address(Address(observer.source.transport, observer.source.domain, ()))
    return Start(address, "dds:0", (), False, 10)


def make_app(
    observer: Observer | None,
    web_dir: Path = DEFAULT_WEB_DIR,
    *,
    start: Start | None = None,
    opener: Opener | None = None,
    scanner: Scanner | None = None,
    env: EnvText | None = None,
    linger: float = HUB_LINGER_SECONDS,
    busy_wait: float = BUSY_WAIT_SECONDS,
    throttle: float = THROTTLE_SECONDS,
    rates_every: float = RATES_SECONDS,
    samples_every: float = SAMPLE_SECONDS,
    budget: Budget = DEFAULT_BUDGET,
    msgs: Sequence[str] = (),
    subscribe: bool = True,
    environ: Mapping[str, str] = os.environ,
    history: int = HISTORY_COUNT,
    clock: Callable[[], float] = time.time,
    processes: Processes | None = None,
    record: str | None = None,
    replay: tuple[str, Sequence[tuple[float, Snapshot]]] | None = None,
    host: str | None = None,
    port: int | None = None,
    heartbeat: float = HEARTBEAT_SECONDS,
    backlog: int = CHANGES_BACKLOG,
    tf_every: float = TF_SECONDS,
    fold_every: float = FOLD_SECONDS,
) -> web.Application:
    """Build the aiohttp app; it starts the start hub's observer on startup and stops every hub on cleanup.

    `observer` is the start hub's, shown to a page that names no address, or None when the app opens on
    the systems list. `opener` builds an observer for each other address a page names; without it a page
    sees only the start hub. Such a hub stops `linger` s after its last page closes. A hub with no page gives its
    domain at once to another address on it; a socket whose domain a page holds waits `busy_wait` s for that page to
    close before it is refused. Each hub builds at most one snapshot per `throttle` s, runs `admit` and sends
    `rates` every `rates_every` s, and sends each page at most one sample every `samples_every` s. `scanner` runs one
    scan for `/api/scan`, which every request meanwhile shares: the route answers its final scan message, or, asked
    for `application/x-ndjson`, one line per partial result and then the final one. The last finished scan stays in
    memory and opens the next stream with its age, by `clock`. `env` gives the shell lines of an address for
    `/api/env`. The `budget` caps
    hold for every hub together. With `subscribe` false, or an observer without taps, the server taps
    nothing and every asked topic reads `off`. `msgs` names extra `share/` folders to read definitions from. Each hub
    keeps its last `history` snapshots, 0 for none, each stamped with `clock`, the wall clock in seconds since 1970.
    Once per `rates_every` s each hub marks the participants whose process ended, by `processes` when given, else by
    its observer's own `processes`, else by this host's name and `/proc`. With `record`, the start hub writes its
    recording to that new file. With `replay`, a recording's first line and its frames, the start hub opens no
    observer, holds the frames as its history and their last as its snapshot, and sends the line to each page.
    `host` and `port` are the address `serve` binds: a request whose `Host` names neither a loopback name nor `host`,
    with `port`, gets 403, as `request_guard` says. Each socket pings its page every `heartbeat` s and takes frames of
    at most `PAGE_TEXT_MAX` bytes, and is closed when more than `backlog` `changes` frames wait for it. Each hub folds
    its TF taps' samples into its frame tree every `fold_every` s and sends `tf` to each page that shows its TF tab
    every `tf_every` s.
    """
    replay_address = None
    if replay is not None:
        observer = _Replay(replay[1][-1][1].source)
        replay_address = json.loads(replay[0]).get("address") or FAKE_KEY
        start = start or Start(replay_address, "dds:0", (), False, 10)
    start = start or _default_start(observer)

    def make_hub(watched: Observer, address: Address | None) -> _Hub:
        return _Hub(watched, address, hubs.ledger, msgs, subscribe, environ, throttle=throttle,
                    rates_every=rates_every, samples_every=samples_every, history=history, clock=clock,
                    processes=processes, backlog=backlog, tf_every=tf_every, fold_every=fold_every)

    hubs = _Hubs(opener, make_hub, linger, busy_wait, budget)
    if observer is not None:
        hubs.add_start(observer, replay_address or start.address or _default_start(observer).address or FAKE_KEY)
        assert hubs.start is not None
        if replay is not None:
            hubs.start.replay(*replay)
        if record is not None:
            hubs.start.recorder = _Recorder(record)
    web_root = Path(web_dir).resolve()

    scans = None if scanner is None else _Scans(scanner, clock)

    async def start_message(request: web.Request) -> web.Response:
        return web.Response(text=start_json(start), content_type="application/json")

    async def scan_stream(request: web.Request, scans: _Scans) -> web.StreamResponse:
        """Answer one JSON line per result of the scan that runs: the remembered one, each partial one, the last."""
        run = scans.join()
        response = web.StreamResponse(headers={hdrs.CONTENT_TYPE: SCAN_STREAM_TYPE})
        await response.prepare(request)
        sent = None
        try:
            # Also for a request that joins a scan with a partial result: until that scan has a row, the page keeps
            # the remembered rows.
            if (old := scans.remembered()) is not None:
                await response.write(old.encode() + b"\n")
            while True:
                # Taken before the state is read, so a change between the read and the wait still wakes this request.
                changed = scans.changed
                partial = scans.partial_of(run)
                if partial is not None and partial is not sent:
                    sent = partial
                    await response.write(partial.encode() + b"\n")
                elif run.done():
                    break
                else:
                    await changed.wait()
            try:
                last = run.result().strip()
            except Exception as error:  # the scanner's failure goes to the page as text
                last = scan_failed_json(str(error))
            await response.write(last.encode() + b"\n")
            await response.write_eof()
        except ConnectionError:
            pass  # The page left. The scan runs on, for the next request to join or to find remembered.
        return response

    async def scan(request: web.Request) -> web.StreamResponse:
        if scans is None:
            return web.Response(status=503, text=SCAN_OFF_TEXT)
        if SCAN_STREAM_TYPE in request.headers.get(hdrs.ACCEPT, ""):
            return await scan_stream(request, scans)
        try:
            text = await asyncio.shield(scans.join())
        except Exception as error:  # the scanner's failure goes to the page as text
            return web.Response(status=502, text=str(error))
        return web.Response(text=text, content_type="application/json")

    async def env_lines(request: web.Request) -> web.Response:
        if env is None:
            return web.Response(status=503, text=ENV_OFF_TEXT)
        try:
            return web.Response(text=env(parse_address(request.query.get("on", ""))))
        except ValueError as error:
            return web.Response(status=400, text=str(error)[:REFUSED_TEXT_MAX])

    def kept_text(request: web.Request) -> tuple[_Hub, str | None]:
        """Find the hub of the request's `on` and the wire text of its `seq`, None with no `seq`; else answer 404."""
        hub = hubs.find(request.query.get("on"))
        if hub is None:
            raise web.HTTPNotFound(text="no open hub for this address")
        seq = request.query.get("seq")
        if seq is None:
            return hub, None
        # Python refuses to read an integer of more than 4300 digits, and no `seq` needs more than 20.
        readable = seq.isascii() and seq.isdecimal() and len(seq) <= SEQ_DIGITS_MAX
        text = hub.history.text(int(seq)) if readable else None
        if text is None:
            raise web.HTTPNotFound(text=f"the history of {hub.key} does not hold seq {seq[:20]}")
        return hub, text

    async def snapshot(request: web.Request) -> web.Response:
        hub, text = kept_text(request)
        return web.Response(text=hub.text if text is None else text, content_type="application/json")

    async def past_doctor(request: web.Request) -> web.Response:
        hub, text = kept_text(request)
        doctor = hub.doctor if text is None else page_doctor_json(from_wire(text))
        return web.Response(text=doctor, content_type="application/json")

    async def socket(request: web.Request) -> web.WebSocketResponse:
        ws = web.WebSocketResponse(max_msg_size=PAGE_TEXT_MAX, heartbeat=heartbeat)
        await ws.prepare(request)
        hub = await hubs.join_soon(request.query.get("on"))
        if isinstance(hub, Refused):
            await ws.send_str(refused_json(hub))
            await ws.close(code=CLOSE_CODES[hub.reason], message=hub.reason.encode())
            return ws
        page = hub.open_page(ws)
        try:
            async for message in ws:
                if message.type == WSMsgType.TEXT:
                    hub.desk.on_page_message(ws, message.data)  # every other frame is discarded
        finally:
            page.outbox.close()
            hub.pages.pop(ws, None)
            hubs.leave(hub)
        return ws

    async def files(request: web.Request) -> web.StreamResponse:
        if not (web_root / "index.html").is_file():
            return web.Response(text=BUILD_HINT)
        try:
            target = (web_root / (request.match_info["tail"] or "index.html")).resolve()
            found = target.is_relative_to(web_root) and target.is_file()
        except ValueError:  # A NUL character in the path.
            found = False
        if not found:
            raise web.HTTPNotFound()
        # aiohttp guesses a type from Python's own table, which in Python 3.12 has no entry for the page's fonts.
        font = {hdrs.CONTENT_TYPE: "font/woff2"} if target.suffix == ".woff2" else None
        return web.FileResponse(target, headers=font)

    async def add_headers(request: web.Request, response: web.StreamResponse) -> None:
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = CONTENT_SECURITY_POLICY
        if request.path in UNCACHED_PATHS or request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-cache"

    async def on_startup(app: web.Application) -> None:
        if hubs.start is not None:
            hubs.start.start()

    async def on_shutdown(app: web.Application) -> None:
        for hub in list(hubs.open.values()):
            for ws in list(hub.pages):
                await ws.close(code=WSCloseCode.GOING_AWAY, message=b"server shutdown")

    async def on_cleanup(app: web.Application) -> None:
        # A loop left running here makes aiohttp run the event loop once more after the cleanup, where a second
        # Ctrl-C (a signal to the process group reaches pixi and roslurk both) ends `serve` with a RuntimeError.
        for hub in hubs.open.values():
            if hub.stopping is not None:
                hub.stopping.cancel()
        stopping = list(hubs.open.values())
        for hub in stopping:
            hub.stop()
        hubs.open.clear()
        await asyncio.gather(*(task for hub in stopping for task in hub.loops), return_exceptions=True)

    app = web.Application(middlewares=[request_guard(host, port)])
    app.router.add_get("/api/start", start_message)
    app.router.add_get("/api/scan", scan)
    app.router.add_get("/api/env", env_lines)
    app.router.add_get("/api/snapshot", snapshot)
    app.router.add_get("/api/doctor", past_doctor)
    app.router.add_get("/ws", socket)
    app.router.add_get("/{tail:.*}", files)
    app.on_response_prepare.append(add_headers)
    app.on_startup.append(on_startup)
    app.on_shutdown.append(on_shutdown)
    app.on_cleanup.append(on_cleanup)
    return app


def is_loopback(host: str) -> bool:
    """Tell whether a bind host reaches this machine only: `localhost`, or an address in `127.0.0.0/8` or `::1`."""
    if host.lower() == "localhost":
        return True
    try:
        return ipaddress.ip_address(host.removeprefix("[").removesuffix("]")).is_loopback
    except ValueError:
        return False


LISTEN_BACKLOG = 128  # connections the kernel queues before the server accepts them, aiohttp's own default


class ListenFailed(Exception):
    """A host and port that `serve` cannot listen on, with one line that says why."""


def _listen_failure(host: str, port: int, error: OSError) -> str:
    if isinstance(error, socket.gaierror):
        return f"--host {host} names no address: {error.strerror}"
    if error.errno == errno.EADDRINUSE:
        return f"port {port} on {host} is in use; stop the program that holds it, or pass another --port"
    if error.errno == errno.EADDRNOTAVAIL:
        return f"--host {host} is no address of this machine"
    return f"cannot listen on {host} port {port}: {error.strerror or error}"


def listen(host: str, port: int) -> list[socket.socket]:
    """Bind and listen on one TCP socket per address that `host` resolves to, with the options aiohttp would set.

    Each socket reuses a recent address, and an IPv6 one takes IPv6 only, as `loop.create_server` does. With `port`
    0 the first socket takes a free port and the others take the same. Raise `ListenFailed` for a name that resolves
    to nothing, an address taken or not of this machine, after closing every socket bound before.
    """
    sockets: list[socket.socket] = []
    try:
        found = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM, flags=socket.AI_PASSIVE)
        for family, kind, proto, _, address in dict.fromkeys((f, k, p, "", a) for f, k, p, _, a in found):
            sock = socket.socket(family, kind, proto)
            sockets.append(sock)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            if family == socket.AF_INET6:
                sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
            sock.bind((address[0], sockets[0].getsockname()[1] if len(sockets) > 1 else port, *address[2:]))
            sock.listen(LISTEN_BACKLOG)
    except OSError as error:
        for sock in sockets:
            sock.close()
        raise ListenFailed(_listen_failure(host, port, error)) from None
    return sockets


def run(observer: Observer | None, host: str, port: int, web_dir: Path = DEFAULT_WEB_DIR, *, label: str,
        **options) -> None:
    """Listen on `host` and `port`, print the ready line `roslurk: LABEL, URL`, serve until Ctrl-C, then stop every hub.

    `listen` binds first, so a failed bind raises `ListenFailed` before anything is printed. The ready line names the
    port the first socket holds, which differs from `port` when that is 0. A `host` that is not loopback also gets
    one warning line on standard error, since `serve` has no login. `options` go to `make_app`, with `host` and the
    bound port.
    """
    sockets = listen(host, port)
    if sockets:
        port = sockets[0].getsockname()[1]
    print(printable(f"roslurk: {label}, http://{host}:{port}", keep_newline=False), flush=True)
    if not is_loopback(host):
        print(printable(f"roslurk: serve listens on {host} with no login; anyone who can reach port {port} can read "
                        "the graph, subscribe to its topics and call its services", keep_newline=False), file=sys.stderr, flush=True)
    web.run_app(make_app(observer, web_dir, host=host, port=port, **options), sock=sockets, print=None)
