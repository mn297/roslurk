"""Turn an observer's raw graphs into numbered snapshots, and watch observers for a fixed time.

`SnapshotFeed` is a plain state machine with no clock and no thread: the server calls `push` with the newest raw
graph once per throttle window, and gets the next snapshot only when its content changed. `Follower` runs an observer
and hands those snapshots to the calling thread one at a time, as `roslurk watch` and `roslurk wait` read them.
`watch_for` and `watch_all` run observers for a number of seconds in the calling thread, as `roslurk dump` does.
`History` keeps a feed's past snapshots packed, each with its time and its changes, for the
timeline of `roslurk serve`.
"""

import dataclasses
import gzip
import json
import queue
import time
import zlib
from collections import deque
from collections.abc import Iterable
from pathlib import Path
from typing import TYPE_CHECKING

from roslurk.address import parse_address
from roslurk.assemble import assemble
from roslurk.changes import Change, diff, named_participants
from roslurk.messages import ADDRESS_ECHO_MAX, READS
from roslurk.model import Participant, RawGraph, Snapshot, Source, from_wire, to_wire
from roslurk.programs import LocalPrograms
from roslurk.stale import Processes

if TYPE_CHECKING:
    from roslurk.observer import Observer


class SnapshotFeed:
    """Number the snapshots of one source: a raw graph whose content differs from the last one gets the next `seq`.

    Content is the wire text of the snapshot with `seq` 0, so two raw graphs that assemble to the same snapshot are
    equal content. Before the first change the last content is the empty graph's, so an empty raw graph never raises
    `seq`. Given the `processes` of its observer, the feed stamps each snapshot with the programs of its local
    participants before it compares content; each participant's PID is read once while it stays in the graph.
    """

    def __init__(self, source: Source, processes: Processes | None = None):
        self.source = source
        self.seq = 0
        self._programs = None if processes is None else LocalPrograms(processes)
        self.snapshot: Snapshot = self._stamp(assemble(RawGraph(), source, 0))  # the newest numbered snapshot
        self._body = to_wire(self.snapshot)  # the wire text with seq 0, to compare content

    def _stamp(self, snapshot: Snapshot) -> Snapshot:
        return snapshot if self._programs is None else self._programs.stamp(snapshot)

    def push(self, raw: RawGraph) -> Snapshot | None:
        """Return the next numbered snapshot of `raw`, or None when its content equals the last one's."""
        snapshot = self._stamp(assemble(raw, self.source, 0))
        body = to_wire(snapshot)
        if body == self._body:
            return None
        self.seq += 1
        self._body = body
        self.snapshot = dataclasses.replace(snapshot, seq=self.seq)
        return self.snapshot


PACK_LEVEL = 1  # zlib level; a 300-node snapshot packs from 734 kB to 65 kB in 1.1 ms
HISTORY_COUNT = 1000  # snapshots a history keeps by default
HISTORY_BYTES = 128 * 1024 * 1024  # packed bytes a history keeps at most


@dataclasses.dataclass(frozen=True)
class Entry:
    """One kept snapshot of a history: its number, when roslurk saw it, its packed wire text and what changed."""

    seq: int
    time: float  # s since 1970-01-01 UTC
    packed: bytes  # the wire text, packed with zlib
    changes: tuple[Change, ...]  # against the snapshot added before it; empty for the first one added
    participants: tuple[Participant, ...]  # those the node changes name, from either snapshot, sorted by id


class History:
    """Keep the newest snapshots of one feed as packed wire text, each with its time and its changes.

    Only the newest snapshot stays unpacked, for the next diff. The oldest entries go first while the history holds
    more than `max_count` entries or more than `max_bytes` packed bytes; the newest entry always stays.
    """

    def __init__(self, max_count: int = HISTORY_COUNT, max_bytes: int = HISTORY_BYTES):
        self.max_count = max_count
        self.max_bytes = max_bytes
        self._entries: deque[Entry] = deque()
        self._bytes = 0
        self._last: Snapshot | None = None

    @property
    def entries(self) -> tuple[Entry, ...]:
        """Return the kept entries, oldest first."""
        return tuple(self._entries)

    @property
    def oldest(self) -> Entry | None:
        """Return the oldest kept entry, or None while the history keeps none."""
        return self._entries[0] if self._entries else None

    def add(self, snapshot: Snapshot, text: str, time: float) -> Entry | None:
        """Keep `snapshot`, whose wire text is `text`, seen at `time`; return its entry, or None when keeping none."""
        if self.max_count <= 0:
            return None
        changes = () if self._last is None else diff(self._last, snapshot)
        participants = () if self._last is None else named_participants(changes, self._last, snapshot)
        entry = Entry(snapshot.seq, time, zlib.compress(text.encode("utf-8"), PACK_LEVEL), changes, participants)
        self._last = snapshot
        self._entries.append(entry)
        self._bytes += len(entry.packed)
        while len(self._entries) > 1 and (len(self._entries) > self.max_count or self._bytes > self.max_bytes):
            self._bytes -= len(self._entries.popleft().packed)
        return entry

    def text(self, seq: int) -> str | None:
        """Return the wire text of the kept entry `seq`, byte for byte as added, or None when none is kept."""
        entry = next((e for e in self._entries if e.seq == seq), None)
        return None if entry is None else zlib.decompress(entry.packed).decode("utf-8")


def _frame(line: str) -> tuple[float, Snapshot] | None:
    """Read one `frame` line as its time and snapshot, or None when it is not a whole frame of a version read here."""
    try:
        obj = json.loads(line)
    except (ValueError, RecursionError):
        return None
    if not (isinstance(obj, dict) and obj.get("type") == "frame" and obj.get("schema") in READS["frame"]):
        return None
    seen, snapshot = obj.get("time"), obj.get("snapshot")
    if isinstance(seen, bool) or not isinstance(seen, int | float) or not isinstance(snapshot, dict):
        return None
    try:
        return float(seen), from_wire(json.dumps(snapshot, separators=(",", ":"), ensure_ascii=False))
    except ValueError:
        return None


GZIP_MAGIC = b"\x1f\x8b"  # the first two bytes of every gzip file (RFC 1952)


def recording_lines(path: str | Path) -> list[str]:
    """Read a recording's lines, unpacking the file first when `gzip` packed it."""
    data = Path(path).read_bytes()
    if data.startswith(GZIP_MAGIC):
        data = gzip.decompress(data)
    return data.decode("utf-8").splitlines()


def _newer(obj: object, kind: str) -> str | None:
    """Name a line of `kind` whose integer schema this roslurk does not read, or None for any other line."""
    if not (isinstance(obj, dict) and obj.get("type") == kind):
        return None
    schema = obj.get("schema")
    if isinstance(schema, bool) or not isinstance(schema, int) or schema in READS[kind]:
        return None
    known = ", ".join(map(str, sorted(READS[kind])))
    return f"a {kind} of schema {schema}; this roslurk reads schema {known}"


def _bad_address(head: dict) -> str | None:
    """Say why the address of a `recording` line is not one `parse_address` takes, or None when it is, or is null."""
    address = head.get("address")
    if address is None:
        return None
    if not isinstance(address, str):
        return f"{type(address).__name__}, not a string"
    try:
        parse_address(address)
    except ValueError as error:
        return str(error)
    return None


def read_recording(path: str | Path) -> list[tuple[float, Snapshot]]:
    """Read a recording's frames as `(time, snapshot)` pairs in file order; skip a last line that is cut off.

    A file that `gzip` packed is read unpacked. Raise `ValueError` that names the line number for a first line that
    is not a `recording` line or names a bad address, and for any other line that is not a whole frame; a line of a
    schema this roslurk does not read names that schema.
    """
    lines = recording_lines(path)
    try:
        head = json.loads(lines[0]) if lines else None
    except (ValueError, RecursionError):
        head = None
    if (newer := _newer(head, "recording")) is not None:
        raise ValueError(f"{path}: line 1 is {newer}; a newer roslurk wrote it")
    if not (isinstance(head, dict) and head.get("type") == "recording" and head.get("schema") in READS["recording"]):
        raise ValueError(f"{path}: line 1 is not the recording line of roslurk serve --record")
    if (bad := _bad_address(head)) is not None:
        raise ValueError(f"{path}: line 1 names a bad address: {bad[:ADDRESS_ECHO_MAX]}")
    frames = []
    for number, line in enumerate(lines[1:], 2):
        frame = _frame(line)
        if frame is None:
            if number == len(lines):
                break  # The last line of a recording cut off mid-write.
            try:
                newer = _newer(json.loads(line), "frame")
            except (ValueError, RecursionError):
                newer = None
            raise ValueError(f"{path}: line {number} is {newer or 'not a whole frame'}")
        frames.append(frame)
    return frames


WAIT_SECONDS = 1.0  # s, longest single wait of `Follower.next`, so that a Ctrl-C ends it soon


class Follower:
    """Run an observer inside a `with` block and hand out each changed snapshot, at most one per `throttle` seconds.

    The observer's thread only puts raw graphs in a queue; `next` assembles in the calling thread. The window opens
    when the first raw graph after a snapshot arrives, and the newest one at its end makes the next snapshot, so the
    first snapshot of a burst comes `throttle` seconds late.
    """

    def __init__(self, observer: "Observer", throttle: float = 0.25):
        self._observer = observer
        self._throttle = throttle
        self._feed = SnapshotFeed(observer.source)
        self._queue: queue.SimpleQueue[tuple[float, RawGraph]] = queue.SimpleQueue()  # (monotonic s, raw graph)
        self._newest: RawGraph | None = None  # the newest raw graph of the open window, None when none is open
        self._due = 0.0  # monotonic s at which the open window ends

    @property
    def snapshot(self) -> Snapshot:
        """Return the snapshot that `next` gave last, or the empty graph's before the first one."""
        return self._feed.snapshot

    def __enter__(self) -> "Follower":
        try:
            self._observer.start(lambda raw: self._queue.put((time.monotonic(), raw)))
        except BaseException:
            self._observer.stop()  # Python calls no __exit__ after a failed __enter__.
            raise
        return self

    def __exit__(self, *exc) -> None:
        self._observer.stop()

    def next(self, timeout: float | None) -> Snapshot | None:
        """Wait for the next snapshot whose content changed; return None when `timeout` seconds pass first.

        With None it waits with no limit. A window that is still open at the timeout stays open for the next call.
        """
        end = None if timeout is None else time.monotonic() + timeout
        while True:
            self._drain()
            now = time.monotonic()
            if self._newest is not None and now >= self._due:
                raw, self._newest = self._newest, None
                if (snapshot := self._feed.push(raw)) is not None:
                    return snapshot
                continue
            if end is not None and now >= end:
                return None
            wait = min([WAIT_SECONDS, *([end - now] if end is not None else []),
                        *([self._due - now] if self._newest is not None else [])])
            try:
                self._take(*self._queue.get(timeout=wait))
            except queue.Empty:
                pass

    def _drain(self) -> None:
        try:
            while True:
                self._take(*self._queue.get_nowait())
        except queue.Empty:
            pass

    def _take(self, at: float, raw: RawGraph) -> None:
        if self._newest is None:
            self._due = at + self._throttle
        self._newest = raw


def watch_all(observers: Iterable["Observer"], seconds: float) -> list[RawGraph | None]:
    """Run every observer at once for `seconds`, then stop each; return each one's last raw graph, None for none.

    The observers start one by one, in order. If one fails to start, the ones already started stop and the error
    rises; the rest never start.
    """
    started: list[tuple["Observer", list[RawGraph]]] = []
    try:
        for observer in observers:
            graphs: list[RawGraph] = []
            observer.start(graphs.append)
            started.append((observer, graphs))
        time.sleep(seconds)
    finally:
        for observer, _ in started:
            observer.stop()
    return [graphs[-1] if graphs else None for _, graphs in started]


def watch_for(observer: "Observer", seconds: float) -> RawGraph | None:
    """Run one observer for `seconds`, then stop it; return the last raw graph it delivered, or None for none."""
    return watch_all([observer], seconds)[0]
