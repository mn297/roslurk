"""Every JSON document beside the snapshot: what a page sends, what the server sends back, and what `--json` prints.

A page sends `inspect` (its selected topic), `watch` (the topics in its canvas window),
`define` (a service or action type it shows) and `call` (one service call its user asked for) as JSON text. The
server answers with `rates` and `definitions` as JSON text, and with each sample of
the selected topic as one binary frame: a 4-byte header length, a JSON header and the message's
CDR bytes untouched. The answer to a `call` is a `reply` frame of the same layout. Before it opens, a page reads `start` from `GET /api/start`; a socket the
server will not serve gets one `refused` frame, then closes. The command line prints `summary`,
`selection`, `graph`, `paths`, `changes`, `scan` and `doctor`; the server also sends `scan`,
`doctor`, `history` and `changes` to the page, and `scan_failed` as the last line of a scan stream
that failed. Every message carries `type` and `schema`, written by
`message` at the type's own version in `SCHEMAS`; the JSON is compact, with keys in field order, as
`model.to_wire` writes the snapshot.
"""

import base64
import binascii
import json
import re
import struct
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass, field
from typing import TYPE_CHECKING, Literal

from roslurk.address import ECHO_MAX, format_address
from roslurk.changes import OPS, Change, named_participants
from roslurk.doctor import Finding, Report, finding_detail, severity_counts
from roslurk.model import SCHEMA, SNAPSHOT_READS, Snapshot, Source
from roslurk.query import GraphIndex, Selection, Summary
from roslurk.tf import FrameTree
from roslurk.trace import Paths, Walk

# The scan module pulls in sockets and Cyclone, and `feed` imports this module; the writers need only their types.
if TYPE_CHECKING:
    from roslurk.feed import Entry, History
    from roslurk.scan import ScanResult
    from roslurk.stale import Note

# The version roslurk writes of each message type. A change to one type raises that type's number only.
SCHEMAS: dict[str, int] = {
    "snapshot": SCHEMA, "rates": 1, "definitions": 2, "sample": 2, "reply": 1, "start": 1, "refused": 1, "summary": 1,
    "selection": 1, "scan": 2, "graph": 1, "paths": 1, "changes": 1, "doctor": 1, "history": 1, "stale": 1,
    "recording": 1, "frame": 1, "scan_failed": 1, "tf": 1,
}
# The versions roslurk takes of each message type it reads: a saved file or a page may be older than this roslurk.
READS: dict[str, frozenset[int]] = {
    "snapshot": SNAPSHOT_READS, "inspect": frozenset({1}), "watch": frozenset({1}), "define": frozenset({1}), "call": frozenset({1}),
    "frame": frozenset({1}),
    "recording": frozenset({1}),
    "tf_view": frozenset({1}),
}

WATCH_MAX = 1000  # names per `watch`: the scale target's topic count
PAGE_TEXT_MAX = 256 * 1024  # bytes of one page message
NAME_MAX = 1024  # characters of one topic name
CALL_MAX = 64 * 1024  # bytes of one call's request
CALL_ID_MAX = 2**31 - 1  # the largest number a page gives a call

# What a page's row of one asked topic says about its tap.
RateState = Literal["waiting", "counting", "silent", "unmatched", "over_budget", "large", "no_writer", "off"]
# Why the server closes a page's `/ws` socket.
RefusedReason = Literal["busy", "bad_address", "no_address", "one_address"]
# The checks of `roslurk doctor`, then the four TF checks, which only the TF tab of `serve` runs; the page adds `silent`,
# which needs rates.
CheckName = Literal["reliability", "durability", "types", "duplicate", "no-server", "unclaimed", "near-name", "dead-end",
                    "tf-two-writers", "tf-two-parents", "tf-roots", "tf-stale"]
# What the `tf` message says of the tree: counting once a sample came, else why none came.
TfState = Literal["counting", "waiting", "no_topic", "off", "replay"]


@dataclass(frozen=True)
class Inspect:
    """The topic a page selects, or None when it selects none."""

    topic: str | None


@dataclass(frozen=True)
class Watch:
    """The topics drawn in a page's canvas window, nearest its centre first."""

    topics: tuple[str, ...]


@dataclass(frozen=True)
class Define:
    """A service or action type whose parts a page shows."""

    ros_type: str


@dataclass(frozen=True)
class Call:
    """One service call a page's user asked for, with the request as the page wrote it."""

    id: int  # the page's own number of the call, which the reply repeats
    service: str
    ros_type: str  # the service type, such as `example_interfaces/srv/AddTwoInts`
    request: bytes  # CDR with its 4-byte encapsulation header


@dataclass(frozen=True)
class ReplyHeader:
    """What a page learns about one call's outcome, ahead of the response bytes."""

    id: int
    service: str
    ros_type: str  # the type of the bytes: the service type with `_Response`
    type_hash: str | None  # the RIHS01 hash the service's endpoints announce for that type
    error: str | None  # what went wrong; then no bytes follow
    matched: bool  # False when the reply is only the first that came after the request
    seconds: float  # from the request to the reply
    size: int  # bytes of the response


@dataclass(frozen=True)
class Budget:
    """The caps of `serve`: messages per second, bytes per second and readers."""

    msgs: int
    bytes: int
    readers: int


@dataclass(frozen=True)
class Use:
    """What the counted window topics of every page take of the caps."""

    msgs: float  # msg/s
    bytes: int  # bytes/s


@dataclass(frozen=True)
class RateEntry:
    """One asked topic's state and rate, as the page shows it on a row."""

    topic: str
    state: RateState
    hz: float | None
    bytes_per_s: float | None
    matched: int | None  # None when no tap is open


@dataclass(frozen=True)
class Rates:
    """The rates of the topics one page asks for, with what roslurk subscribes to for every page together."""

    subscribing: bool
    subscribed: int
    budget: Budget
    used: Use
    topics: tuple[RateEntry, ...]  # sorted by topic


@dataclass(frozen=True)
class Texts:
    """One more candidate for a type's definition: the `.msg` texts of the type and its nested types, and their source."""

    source: str
    texts: tuple[tuple[str, str], ...]  # (ROS type, .msg text), sorted by type


@dataclass(frozen=True)
class Definitions:
    """The `.msg` texts of one ROS type and its nested types, and where they came from: a folder or the writer.

    With an announced type hash, `others` holds the further candidates in the order the page tries them.
    """

    ros_type: str
    source: str | None
    texts: tuple[tuple[str, str], ...]  # (ROS type, .msg text), sorted by type
    announced: bool = False  # true when the texts spell the type the topic's writer announces
    others: tuple[Texts, ...] = ()


@dataclass(frozen=True)
class SampleHeader:
    """What a page needs beside a sample's bytes to decode it and to say whether the definition was checked."""

    topic: str
    ros_type: str
    type_hash: str | None
    received: int
    size: int
    sent: float | None = None  # s since 1970 on the writer's clock when it wrote the sample; None when unknown
    seen: float | None = None  # s since 1970 on roslurk's clock when its tap took the sample


@dataclass(frozen=True)
class Interface:
    """One network interface of the host, and whether a device backs it."""

    name: str
    physical: bool


def installed_version() -> str:
    """Name the installed roslurk's version, such as "0.4.0", or "unknown" when no distribution is installed."""
    # Loading importlib.metadata takes 22 ms, half as long as every other import of the CLI together.
    from importlib import metadata

    try:
        return metadata.version("roslurk")
    except metadata.PackageNotFoundError:
        return "unknown"  # A source tree on PYTHONPATH has no installed distribution to ask.


@dataclass(frozen=True)
class Start:
    """What a page reads before it opens: the address it shows without `on`, the shell's address and the host's NICs."""

    address: str | None  # None when serve opens on the systems list
    shell: str
    interfaces: tuple[Interface, ...]  # physical ones first, then lo, then the others by name
    scan: bool  # false when GET /api/scan answers 503
    scan_seconds: float
    version: str = field(default_factory=installed_version)


@dataclass(frozen=True)
class Refused:
    """Why the server closes a page's `/ws` socket, and the address that holds the domain when it is busy."""

    address: str
    reason: RefusedReason
    held_by: str | None
    text: str


ADDRESS_ECHO_MAX = ECHO_MAX  # characters of a page's `on` text that `refused` sends back
# Characters of a refusal's text: an address cut to 200 and its reason fit, while an error that names every
# interface entry a page sent stays bounded.
REFUSED_TEXT_MAX = 400


@dataclass(frozen=True)
class TfView:
    """Whether a page shows its TF tab, which keeps the hub's TF topics tapped."""

    open: bool


@dataclass(frozen=True)
class TfTopic:
    """One TF topic as the `tf` message lists it: its tree, its tap's state, and whether the tap is latched."""

    name: str
    tree: str
    state: RateState
    latched: bool


def _name(value) -> bool:
    return isinstance(value, str) and value.startswith("/") and len(value) <= NAME_MAX


def read_page_message(text: str) -> Inspect | Watch | Define | Call | TfView | None:
    """Read one text frame from a page as `Inspect`, `Watch`, `Define`, `Call` or `TfView`, or None for anything else.

    It never raises.

    Strict on every field it reads, lax on unknown keys: a page message steers subscriptions.
    """
    if len(text) > PAGE_TEXT_MAX or len(text.encode("utf-8", errors="replace")) > PAGE_TEXT_MAX:
        return None
    try:
        obj = json.loads(text)
    except (ValueError, RecursionError):
        return None
    if not isinstance(obj, dict) or type(obj.get("schema")) is not int:
        return None
    if obj["schema"] not in READS.get(str(obj.get("type")), frozenset()):
        return None
    if obj.get("type") == "inspect":
        if "topic" not in obj or not (obj["topic"] is None or _name(obj["topic"])):
            return None
        return Inspect(obj["topic"])
    if obj.get("type") == "watch":
        topics = obj.get("topics")
        if not isinstance(topics, list) or len(topics) > WATCH_MAX or not all(_name(t) for t in topics):
            return None
        if len(set(topics)) != len(topics):
            return None
        return Watch(tuple(topics))
    if obj.get("type") == "define":
        ros_type = obj.get("ros_type")
        return Define(ros_type) if isinstance(ros_type, str) and 0 < len(ros_type) <= NAME_MAX else None
    if obj.get("type") == "call":
        number, ros_type, request = obj.get("id"), obj.get("ros_type"), obj.get("request")
        if type(number) is not int or not 0 <= number <= CALL_ID_MAX or not _name(obj.get("service")):
            return None
        if not isinstance(ros_type, str) or not 0 < len(ros_type) <= NAME_MAX or not isinstance(request, str):
            return None
        try:
            data = base64.b64decode(request, validate=True)
        except (binascii.Error, ValueError):
            return None
        return Call(number, obj["service"], ros_type, data) if len(data) <= CALL_MAX else None
    if obj.get("type") == "tf_view":
        return TfView(obj["open"]) if type(obj.get("open")) is bool else None
    return None


_NOT_ASCII = re.compile("[\x7f-\U0010ffff]")


def _json_escape(match: re.Match[str]) -> str:
    code = ord(match.group())
    if code <= 0xFFFF:
        return f"\\u{code:04x}"
    code -= 0x10000
    return f"\\u{0xD800 | code >> 10:04x}\\u{0xDC00 | code & 0x3FF:04x}"  # a UTF-16 surrogate pair


def ascii_json(text: str) -> str:
    """Escape every character past `~` of a JSON text, as `json.dumps(..., ensure_ascii=True)` would have written it.

    Outside its strings a JSON text is ASCII, and `json.dumps` escapes the characters below a space already, so the
    result parses back to the same values.
    """
    return _NOT_ASCII.sub(_json_escape, text)


def message(kind: str, **fields) -> str:
    """Write one JSON document of the given `type` at that type's version, in the compact form that `to_wire` uses."""
    return json.dumps({"type": kind, "schema": SCHEMAS[kind], **fields}, separators=(",", ":"), ensure_ascii=False)


def rates_json(rates: Rates) -> str:
    """Write `rates` as compact JSON, with each rate rounded to 0.1 Hz and each byte rate to 1 B/s."""
    body = asdict(rates)
    body["used"] = {"msgs": round(rates.used.msgs, 1), "bytes": round(rates.used.bytes)}
    body["topics"] = [
        {
            "topic": e.topic,
            "state": e.state,
            "hz": None if e.hz is None else round(e.hz, 1),
            "bytes_per_s": None if e.bytes_per_s is None else round(e.bytes_per_s),
            "matched": e.matched,
        }
        for e in rates.topics
    ]
    return message("rates", **body)


def definitions_json(definitions: Definitions) -> str:
    """Write `definitions` as compact JSON, its texts and each further candidate's an object sorted by type name."""
    return message(
        "definitions",
        ros_type=definitions.ros_type,
        source=definitions.source,
        texts=dict(sorted(definitions.texts)),
        announced=definitions.announced,
        others=[{"source": other.source, "texts": dict(sorted(other.texts))} for other in definitions.others],
    )


def sample_frame(header: SampleHeader, data: bytes) -> bytes:
    """Build one binary frame: the header's length as big-endian uint32, the JSON header, then `data` untouched.

    The two times are rounded to 1 us, the resolution a page's clock reads.
    """
    times = {key: None if value is None else round(value, 6) for key, value in (("sent", header.sent),
                                                                                  ("seen", header.seen))}
    head = message("sample", **{**asdict(header), **times}).encode("utf-8")
    return struct.pack(">I", len(head)) + head + data


def reply_frame(header: ReplyHeader, data: bytes) -> bytes:
    """Build the binary frame that answers one call, laid out as `sample_frame`, with `seconds` rounded to 1 ms."""
    head = message("reply", **{**asdict(header), "seconds": round(header.seconds, 3)}).encode("utf-8")
    return struct.pack(">I", len(head)) + head + data


def start_json(start: Start) -> str:
    """Write `start` as compact JSON, the body of `GET /api/start`."""
    return message("start", **asdict(start))


def refused_json(refused: Refused) -> str:
    """Write `refused` as compact JSON, the page's address text cut to 200 characters and the reason's to 400."""
    body = asdict(refused)
    body["address"] = refused.address[:ADDRESS_ECHO_MAX]
    body["text"] = refused.text[:REFUSED_TEXT_MAX]
    return message("refused", **body)


def summary_json(summary: Summary) -> str:
    """Write the overview of a snapshot as one `summary` JSON document, as `roslurk --json` prints it."""
    return message("summary", **asdict(summary))


def selection_json(selection: Selection, source: Source) -> str:
    """Write what `ls` or `show` kept as one `selection` JSON document, with the snapshot's source first."""
    return message("selection", source=asdict(source), **asdict(selection))


def scan_json(result: "ScanResult") -> str:
    """Write the scan result as one `scan` JSON document, each tranche with its address in text form.

    `done` is false for the result so far of a scan that still runs; `quick` names the shell's domain and the
    entries the scan probed from its first moment, or is null for a scan that probed none.
    """
    quick = None if result.quick is None else {"domain": result.quick.domain, "interfaces": result.quick.interfaces}
    return message(
        "scan", seconds=result.seconds, interfaces=result.interfaces, skipped=result.skipped, probed=result.probed,
        tranches=[
            {"address": format_address(t.address), "domain": t.address.domain, "interfaces": t.address.interfaces,
             "found_by": t.found_by, "participants": [asdict(p) for p in t.participants]}
            for t in result.tranches
        ],
        unread=[{"domain": u.domain, "processes": [asdict(h) for h in u.processes]} for u in result.unread],
        servers=[asdict(server) for server in result.servers],
        not_checked=result.not_checked, quick=quick, done=result.done,
    )


def aged_scan(text: str, age: float) -> str:
    """Return a scan message's text with `age` as one more key at its end: the s since that scan ended.

    `text` is one JSON object, as `scan_json` writes it; the age is written with one decimal and never below 0.
    """
    return f'{text.rstrip().removesuffix("}")},"age":{max(0.0, round(age, 1))}}}'


def scan_failed_json(text: str) -> str:
    """Write the line that ends the stream of a scan that failed, with the scan's error as its text."""
    return message("scan_failed", text=text)


def graph_json(walk: Walk, source: Source, pattern: str | None) -> str:
    """Write what `roslurk graph` walked as one `graph` JSON document, each link with the hop it is in."""
    return message(
        "graph", source=asdict(source), pattern=pattern, up=walk.up, down=walk.down, seeds=walk.seeds,
        nodes=[asdict(n) for n in walk.nodes],
        links=[{**asdict(s.link), "up": s.up, "down": s.down} for s in walk.steps],
    )


def paths_json(found: Paths, source: Source) -> str:
    """Write what `roslurk path` found as one `paths` JSON document, with the links between listed neighbours."""
    ends = {"from": found.source, "to": found.target}  # `from` is a Python keyword, so it cannot be a keyword argument.
    return message("paths", source=asdict(source), **ends, hops=found.hops, count=found.count, paths=found.paths,
                   links=[asdict(link) for link in found.links])


def _counts(changes: tuple[Change, ...]) -> dict[str, int]:
    return {op: sum(c.op == op for c in changes) for op in OPS}


def _changes(changes: tuple[Change, ...]) -> list[dict]:
    return [{**asdict(c), "key": c.key} for c in changes]


def _time(time: float | None) -> float | None:
    return None if time is None else round(time, 3)


def changes_json(changes: tuple[Change, ...], old: Snapshot, new: Snapshot, time: float | None = None,
                 hidden: int = 0) -> str:
    """Write what differs between two snapshots as one `changes` JSON document, with the participants it names.

    `time` is when the new snapshot was seen, in seconds since 1970, and is written to 3 decimals.
    """
    return message(
        "changes", source=asdict(new.source), seq=new.seq, time=_time(time), counts=_counts(changes), hidden=hidden,
        participants=[asdict(p) for p in named_participants(changes, old, new)], changes=_changes(changes),
    )


def entry_json(entry: "Entry", source: Source) -> str:
    """Write one history entry as the `changes` message of its snapshot, every change listed and none hidden."""
    return message(
        "changes", source=asdict(source), seq=entry.seq, time=_time(entry.time), counts=_counts(entry.changes),
        hidden=0, participants=[asdict(p) for p in entry.participants], changes=_changes(entry.changes),
    )


def history_json(history: "History", source: Source) -> str:
    """Write a hub's history as one `history` message, its entries oldest first, each by the `changes` rules."""
    return message(
        "history", source=asdict(source), limit=history.max_count,
        entries=[{"seq": e.seq, "time": _time(e.time), "counts": _counts(e.changes),
                  "participants": [asdict(p) for p in e.participants], "changes": _changes(e.changes)}
                 for e in history.entries],
    )


def recording_json(source: Source, address: str | None, started: float) -> str:
    """Write the first line of a recording: the source, the address in full form or None, and when it started."""
    return message("recording", source=asdict(source), address=address, started=_time(started))


def frame_json(text: str, time: float) -> str:
    """Write one later line of a recording: the time roslurk saw a snapshot, then its wire text in place, unchanged."""
    head = message("frame", time=_time(time), snapshot=None)
    return head.removesuffix("null}") + text + "}"


def stale_json(source: Source, stale: Iterable[str], notes: Iterable["Note"]) -> str:
    """Write the `stale` message: the participants stale now, sorted, and every kept note, oldest first."""
    return message("stale", source=asdict(source), participants=sorted(stale),
                   notes=[{**asdict(n), "time": _time(n.time)} for n in notes])


def _r6(value: float | None) -> float | None:
    return None if value is None else round(value, 6)


def tf_json(tree: FrameTree, now: float, topics: Sequence[TfTopic], findings: Sequence[tuple[Finding, str]],
            idle: TfState) -> str:
    """Write the `tf` message of a hub's frame tree at `now`, its TF topics and its findings with their detail.

    `state` is `counting` once a sample came since the tree was cleared; before that, `idle`, or `no_topic` when
    `idle` is `waiting` and the snapshot holds no TF topic.
    """
    state = "counting" if tree.counted else "no_topic" if idle == "waiting" and not topics else idle
    trees = []
    for name in tree.trees():
        kept = sorted((k for k in tree.transforms.values() if k.tree == name), key=lambda k: (k.parent, k.child))
        trees.append({"name": name, "roots": tree.roots(name), "transforms": [{
            "parent": k.parent, "child": k.child, "topic": k.topic, "static": k.static, "stamp": _r6(k.stamp),
            "seen": _r6(k.seen), "sent": _r6(k.sent), "age": _r6(now - k.seen),
            "delay": None if k.static or k.sent is None else _r6(k.sent - k.stamp),
            "xyz": [_r6(v) for v in k.xyz], "q": [_r6(v) for v in k.q],
            "writers": [{"endpoint": w, "hz": _writer_hz(count, now), "last": _r6(count.last)}
                        for w, count in sorted(k.writers.items(), key=lambda item: (item[0] is None, item[0] or ""))],
        } for k in kept]})
    return message(
        "tf", at=_r6(now), state=state, topics=[asdict(t) for t in sorted(topics, key=lambda t: t.name)], trees=trees,
        findings=[{**asdict(f), "detail": detail} for f, detail in findings], undecoded=tree.undecoded,
        refused=tree.refused, dropped=tree.dropped,
    )


def _writer_hz(count, now: float) -> float | None:
    """Read one writer's rate of one transform, to 0.1 Hz; None under two samples."""
    hz = count.counter.state(now, count.first).hz if count.count >= 2 else None
    return None if hz is None else round(hz, 1)


def doctor_json(report: Report, graph: GraphIndex) -> str:
    """Write the report as one `doctor` JSON document, each finding with its fields and its `detail` text."""
    return message(
        "doctor", source=asdict(report.source), checks=report.checks, counts=severity_counts(report),
        hidden=report.hidden, findings=[{**asdict(f), "detail": finding_detail(f, graph)} for f in report.findings],
    )
