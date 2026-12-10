"""Read the messages of the topics a caller names, one reader each, on the observer's own participant.

A reader is best effort and volatile, except a latched one, which is reliable and transient local so that it gets the
sample its writer keeps. An `every` tap also keeps each sample with the endpoint id of its writer, until
`take_every`.

A tap keeps each message's received bytes, so it needs no message definition. Its reader type declares no field, so
Cyclone's layout check passes a message of any type, and its reader announces no type, so it matches a writer by
name. A writer that announces its XTypes type and no ROS type hash, as a plain DDS program such as the Unitree SDK
does, gets a tap of that very type, fetched from the writer, and the type's `.msg` texts go into the tap report.
"""

import logging
import re
import threading
import time
from collections.abc import Mapping

from cyclonedds.core import Policy, Qos
from cyclonedds.dynamic import get_types_for_typeid
from cyclonedds.idl import IdlStruct
from cyclonedds.sub import DataReader
from cyclonedds.topic import Topic

from roslurk.dds_readers import name_matched_reader
from roslurk.names import dds_topic, dds_type
from roslurk.observer import (
    LARGE_DEPTH, LARGE_TYPES, TAP_DEPTH, TAP_SECONDS, Every, EveryBuffer, TapReport, TapSample, TapSpec, TapState,
)
from roslurk.rates import RateCounter
from roslurk.xtypes_msg import msg_texts

log = logging.getLogger(__name__)

MATCH_SECONDS = 1.0  # s between two reads of a tap's matched writers
# s a tap waits for the type a writer announces; the 19 types of a Unitree B2 each came back in under 0.01 s.
FETCH_SECONDS = 2.0


_RIHS01 = re.compile(r"RIHS01_[0-9a-f]{64}")


def type_hash(user_data: bytes) -> str | None:
    """Read the RIHS01 type hash that a ROS writer announces in its USER_DATA, as `typehash=RIHS01_<hex>;`."""
    for pair in user_data.decode("utf-8", errors="replace").split(";"):
        key, _, value = pair.partition("=")
        if key == "typehash" and _RIHS01.fullmatch(value):
            return value
    return None


def takes_announced_type(type_id: object, user_data: bytes | None) -> bool:
    """Tell whether a tap reads a writer with the XTypes type it announces: it announces one, and no ROS type hash.

    A ROS 2 writer names its type by its hash, and a definition checked against that hash decodes it, so
    its type is not fetched. From Kilted on the Fast DDS writers of ROS 2 also announce an XTypes type:
    Lyrical's took 2.0 s to fetch, each, and Cyclone refuses Kilted's when it holds a sequence.
    """
    return type_id is not None and type_hash(user_data or b"") is None


class _RawBytes(bytes):
    """One message's bytes as the reader received them, CDR with its 4-byte encapsulation header."""


def _keep_bytes(cls, data, has_header=True, use_version_2=None):
    return _RawBytes(data)


_raw_types: dict[str, type] = {}


def _raw_type(dds_type_name: str) -> type:
    """Return the reader type that matches a ROS type by its DDS name and hands back each sample's bytes untouched.

    It declares no field. Cyclone checks every received message against the reader type's layout
    before Python sees it, and drops one that does not fit; a layout with no field reads no byte,
    so a message of any type fits. A reader that announced this type would not match a writer that
    announces its own XTypes type, since Cyclone then checks the two types field by field; so its reader
    is one that announces no type (`dds_readers.py`). One class per DDS type name, kept for the life of
    the process.
    """
    if dds_type_name not in _raw_types:

        # A `sequence<uint8>` field makes Cyclone read a Header stamp of 1795446452 s as the sequence
        # length and drop the message: of two stamped topics at 20 Hz, 0 messages arrived in 8 s.
        class Raw(IdlStruct, typename=dds_type_name):
            deserialize = classmethod(_keep_bytes)

        _raw_types[dds_type_name] = Raw
    return _raw_types[dds_type_name]


def plan_taps(
    wanted: Mapping[str, TapSpec], opened: Mapping[str, tuple[TapSpec, object]], announced: Mapping[str, object]
) -> tuple[list[str], dict[str, TapSpec]]:
    """Return the open taps to drop and the wanted taps to open, so each reader fits its spec and its writer's type.

    `opened` holds each open tap's spec and the XTypes type id its reader was made for, `announced` the type id each
    DDS topic's writer announces. A tap is dropped when its topic is no longer wanted, when the wanted ROS type or
    `latched` is not the one it was opened for, or when its type id is not the announced one; a dropped tap still
    wanted opens again. A change of `selected` alone keeps the tap and its counts.
    """
    def kind(spec: TapSpec) -> tuple[str, bool]:
        return spec.ros_type, spec.latched

    drop = [topic for topic, (spec, type_id) in opened.items()
            if topic not in wanted or kind(wanted[topic]) != kind(spec) or type_id != announced.get(dds_topic(topic))]
    opening = {topic: spec for topic, spec in wanted.items() if topic not in opened or topic in drop}
    return drop, opening


def tap_qos(spec: TapSpec, depth: int) -> Qos:
    """Give a tap's reader QoS: reliable and transient local for a latched tap, which then gets the stored sample.

    Every other tap is best effort and volatile, so it never asks a writer to keep or resend a sample for it.
    """
    if spec.latched:
        return Qos(Policy.Reliability.Reliable(1_000_000_000), Policy.Durability.TransientLocal,
                   Policy.History.KeepLast(depth))
    return Qos(Policy.Reliability.BestEffort, Policy.Durability.Volatile, Policy.History.KeepLast(depth))


class WriterIds:
    """Name the writer of each sample a reader takes by its publication handle, as the snapshot spells its endpoint id.

    One handle is looked up once, with the reader's `get_matched_publication_data`, whose `key` is the writer's GUID.
    A lookup that raises or finds no writer names no one, and is not tried again for that handle.
    """

    def __init__(self, reader):
        self._reader = reader
        self._ids: dict[int, str | None] = {}

    def of(self, handle: int) -> str | None:
        if handle not in self._ids:
            try:
                endpoint = self._reader.get_matched_publication_data(handle)
                self._ids[handle] = None if endpoint is None else endpoint.key.bytes.hex()
            except Exception:
                log.debug("no writer for publication handle %d", handle, exc_info=True)
                self._ids[handle] = None
        return self._ids[handle]


class _Tap:
    """One open reader on one ROS topic, with what it has read so far."""

    def __init__(self, reader, opened_at: float, spec: TapSpec, type_id=None):
        self.reader = reader
        self.opened_at = opened_at
        self.spec = spec  # what the reader was opened for
        self.type_id = type_id  # the XTypes type id the reader was made for; None for the type with no field
        self.counter = RateCounter()
        self.received = 0
        self.newest: tuple[int, bytes, float | None, float] | None = None  # as `TapReport.newest` holds it
        self.matched = 0
        self.hashes: tuple[str, ...] = ()
        self.matched_at = float("-inf")
        self.every: EveryBuffer | None = None  # each sample since the last take, while the spec asks for every one
        self.writers = WriterIds(reader)


class _DdsTaps:
    """Hold one observer's taps: a reader per wanted topic, which a thread of its own polls every 20 ms.

    The lock guards the wanted set, the open taps, the announced type ids and the `.msg` texts: the caller's
    `set_taps` and `tap_report`, the observer's graph thread and the taps thread all reach them. The fetched reader
    types belong to the taps thread alone.
    """

    def __init__(self):
        self._stop = threading.Event()
        self._participant = None
        self._lock = threading.Lock()
        self._wanted: dict[str, TapSpec] = {}
        self._taps: dict[str, _Tap] = {}
        self._taps_thread: threading.Thread | None = None
        self._announced: dict[str, object] = {}  # DDS topic -> the XTypes type id its writer announces
        self._fetched: dict[object, type] = {}  # type id -> the reader type made from it; taps thread only
        self._texts: dict[str, tuple[tuple[str, str], ...]] = {}  # ROS type -> `.msg` texts of its announced type

    def start(self, participant) -> None:
        """Read through the observer's participant, and open the taps a caller asked for before it existed."""
        self._participant = participant
        self._stop.clear()
        self.set_taps(self._wanted)

    def stop(self) -> None:
        """Stop the taps thread and drop every reader, so the observer can drop its participant after them."""
        self._stop.set()
        if self._taps_thread is not None:
            self._taps_thread.join()
        self._taps_thread = None
        with self._lock:
            self._taps = {}
            self._wanted = {}
            self._announced = {}
        self._fetched = {}
        self._participant = None

    def announce(self, announced: dict[str, object]) -> None:
        """Keep the type id each DDS topic's writer announces, as the graph thread read it on its last tick."""
        with self._lock:
            self._announced = announced

    def set_taps(self, wanted: Mapping[str, TapSpec]) -> None:
        """Ask for exactly these taps, ROS topic to spec; the taps thread opens and drops readers within 20 ms."""
        with self._lock:
            self._wanted = {topic: spec for topic, spec in wanted.items() if "/msg/" in spec.ros_type}
            start = self._wanted and self._taps_thread is None and self._participant is not None
            if start:
                self._taps_thread = threading.Thread(target=self._run_taps, name="dds-taps", daemon=True)
        if start:
            self._taps_thread.start()

    def tap_report(self) -> TapReport:
        """Copy what every open tap has read, with each rate taken over the last 5 s."""
        now = time.monotonic()
        with self._lock:
            taps, newest = {}, {}
            for topic, tap in self._taps.items():
                rate = tap.counter.state(now, tap.opened_at)
                taps[topic] = TapState(rate.hz, rate.bytes_per_s, rate.mean_size, tap.received,
                                       tap.matched, tap.hashes, tap.opened_at)
                if tap.newest is not None:
                    newest[topic] = tap.newest
            return TapReport(now, taps, newest, dict(self._texts))

    def take_every(self) -> dict[str, Every]:
        """Return and clear the samples of each open `every` tap, in take order, by ROS topic."""
        with self._lock:
            return {topic: tap.every.take() for topic, tap in self._taps.items() if tap.every is not None}

    def _run_taps(self) -> None:
        while not self._stop.is_set():
            try:
                self._poll_taps()
            except Exception:
                log.exception("tap poll failed")
            if self._stop.wait(TAP_SECONDS):
                return

    def _poll_taps(self) -> None:
        with self._lock:
            wanted = dict(self._wanted)
            announced = self._announced
            # A tap opened before its writer's type was known reopens with that type, or it never matches.
            dropped, opening = plan_taps(wanted, {t: (tap.spec, tap.type_id) for t, tap in self._taps.items()},
                                         announced)
            for topic in dropped:
                del self._taps[topic]
        for topic, spec in opening.items():
            qos = tap_qos(spec, LARGE_DEPTH if spec.ros_type in LARGE_TYPES else TAP_DEPTH)
            type_id = announced.get(dds_topic(topic))
            reader_type = self._reader_type(spec.ros_type, type_id)
            reader_topic = Topic(self._participant, dds_topic(topic), reader_type)
            # A reader of the writer's own type passes Cyclone's type check; the type with no field would fail it.
            if reader_type is self._fetched.get(type_id):
                reader = DataReader(self._participant, reader_topic, qos=qos)
            else:
                reader = name_matched_reader(self._participant, reader_topic, qos)
            with self._lock:
                current = self._wanted.get(topic)
                if current is not None and current.ros_type == spec.ros_type:
                    self._taps[topic] = _Tap(reader, time.monotonic(), spec, type_id)
        with self._lock:
            taps = list(self._taps.items())
        for topic, tap in taps:
            samples = [s for s in tap.reader.take(N=TAP_DEPTH) if isinstance(s, _RawBytes)]
            at, seen = time.monotonic(), time.time()
            matched = None
            if at - tap.matched_at >= MATCH_SECONDS:
                matched = _matched_writers(tap.reader)
            every = wanted.get(topic, tap.spec).every
            # ns on the writer's clock at the write; a stored sample keeps the time of its first write.
            kept = [TapSample(bytes(s), s.sample_info.source_timestamp / 1e9, seen,
                              tap.writers.of(s.sample_info.publication_handle)) for s in samples] if every else []
            with self._lock:
                for sample in samples:
                    tap.received += 1
                    tap.counter.add(at, len(sample))
                if samples:
                    sent = samples[-1].sample_info.source_timestamp / 1e9
                    tap.newest = (tap.received, bytes(samples[-1]), sent, seen)
                if every and tap.every is None:
                    tap.every = EveryBuffer()
                elif not every:
                    tap.every = None
                for sample in kept:
                    tap.every.add(sample)
                if matched is not None:
                    tap.matched, tap.hashes = matched
                    tap.matched_at = at

    def _reader_type(self, ros_name: str, type_id) -> type:
        """Return a tap's reader type: the type its writer announces, else the type that declares no field.

        A reader of the writer's own type passes Cyclone's type check, and its `deserialize` still
        hands back the received bytes. Fetching the type sends the writer's process a DDS type
        lookup request, as Cyclone already does to check any typed reader against it.
        """
        if type_id is None:
            return _raw_type(dds_type(ros_name))
        if type_id not in self._fetched:
            try:
                struct, _ = get_types_for_typeid(self._participant, type_id, int(FETCH_SECONDS * 1e9))
            except Exception:
                log.warning("no type from the writer of %s; the tap reads it with no field", ros_name, exc_info=True)
                return _raw_type(dds_type(ros_name))
            struct.deserialize = classmethod(_keep_bytes)
            self._fetched[type_id] = struct
            texts = msg_texts(struct)
            if texts is not None and ros_name in dict(texts):
                with self._lock:
                    self._texts[ros_name] = texts
        return self._fetched[type_id]


def _matched_writers(reader) -> tuple[int, tuple[str, ...]]:
    """Count the writers a tap's reader matched, and collect the RIHS01 hashes they announce."""
    handles = reader.get_matched_publications()
    hashes = set()
    for handle in handles:
        endpoint = reader.get_matched_publication_data(handle)
        if endpoint is None or Policy.Userdata not in endpoint.qos:
            continue
        found = type_hash(bytes(endpoint.qos[Policy.Userdata].data))
        if found:
            hashes.add(found)
    return len(handles), tuple(sorted(hashes))
