"""Watch one DDS domain like a silent extra participant, reporting the raw graph every 200 ms when it changes.

The observer reads the three builtin discovery topics and `ros_discovery_info`. It creates no
writer and no node. When a caller names topics with `set_taps`, its taps (`dds_taps.py`) also read
those topics with one best-effort reader each, on its own participant; with no tap the watched ROS
system sees no new subscription. No rclpy is needed: the `ros_discovery_info` types are declared here.
"""

import logging
import threading
from collections.abc import Callable, Collection, Iterable, Mapping
from dataclasses import dataclass

from cyclonedds.builtin import (
    BuiltinDataReader,
    BuiltinTopicDcpsParticipant,
    BuiltinTopicDcpsPublication,
    BuiltinTopicDcpsSubscription,
)
from cyclonedds.core import InstanceState, Policy, Qos, ReadCondition, SampleState, ViewState
from cyclonedds.domain import Domain, DomainParticipant
from cyclonedds.idl import IdlStruct
from cyclonedds.idl.types import array, bounded_str, sequence, uint8
from cyclonedds.internal import InvalidSample
from cyclonedds.topic import Topic

from roslurk.address import Address
from roslurk import dds_calls
from roslurk.calls import CallFailed, Reply
from roslurk.dds_readers import name_matched_reader
from roslurk.dds_taps import _DdsTaps, takes_announced_type, type_hash
from roslurk.model import RawEndpoint, RawGraph, RawNodeClaim, RawParticipant, Source, raw_graph
from roslurk.observer import Every, TapReport, TapSpec

log = logging.getLogger(__name__)

TICK_SECONDS = 0.2  # A node stopped with SIGINT left the alive set within 0.2 s on the bench.
_MAX_SAMPLES = 20000
# `ros_discovery_info` samples kept; past it the longest-kept samples of gone participants go first. The scale target
# is 300 nodes, and a sender that makes up a new participant in each packet would otherwise grow the dict forever.
CLAIMS_MAX = 4096


@dataclass
class Gid(IdlStruct, typename="rmw_dds_common::msg::dds_::Gid_"):
    data: array[uint8, 16]


@dataclass
class NodeEntitiesInfo(IdlStruct, typename="rmw_dds_common::msg::dds_::NodeEntitiesInfo_"):
    node_namespace: bounded_str[256]
    node_name: bounded_str[256]
    reader_gid_seq: sequence[Gid]
    writer_gid_seq: sequence[Gid]


@dataclass
class _Gid24(IdlStruct, typename="rmw_dds_common::msg::dds_::Gid_"):
    data: array[uint8, 24]

    def cut(self) -> Gid:
        return Gid(self.data[:16])


@dataclass
class _NodeEntitiesInfo24(IdlStruct, typename="rmw_dds_common::msg::dds_::NodeEntitiesInfo_"):
    node_namespace: bounded_str[256]
    node_name: bounded_str[256]
    reader_gid_seq: sequence[_Gid24]
    writer_gid_seq: sequence[_Gid24]


@dataclass
class _ParticipantEntitiesInfo24(IdlStruct, typename="rmw_dds_common::msg::dds_::ParticipantEntitiesInfo_"):
    gid: _Gid24
    node_entities_info_seq: sequence[_NodeEntitiesInfo24]


def _has_24_byte_gids(data: bytes) -> bool:
    # `data` starts with the 4-byte CDR header. With 16-byte Gids, bytes 20 to 23 are the node count, and a message
    # with no node ends there, at 24 bytes. With 24-byte Gids, bytes 20 to 27 are the zero tail of the first Gid, and
    # the shortest message has 32 bytes.
    return len(data) >= 32 and not any(data[20:28])


@dataclass
class ParticipantEntitiesInfo(IdlStruct, typename="rmw_dds_common::msg::dds_::ParticipantEntitiesInfo_"):
    """One process's `ros_discovery_info` message: its participant GUID and its nodes, every Gid a 16-byte DDS GUID.

    ROS 2 Iron and later send 16-byte Gids. Humble and older send 24 bytes, a GUID and a zero tail, under the same
    type name, so `deserialize` tells the two apart by the bytes and cuts each Gid to its GUID.
    """

    gid: Gid
    node_entities_info_seq: sequence[NodeEntitiesInfo]

    @classmethod
    def deserialize(cls, data, has_header=True, use_version_2=None):
        if not _has_24_byte_gids(data):
            return super().deserialize(data, has_header, use_version_2)
        info = _ParticipantEntitiesInfo24.deserialize(data, has_header, use_version_2)
        return cls(info.gid.cut(), [
            NodeEntitiesInfo(node.node_namespace, node.node_name,
                             [gid.cut() for gid in node.reader_gid_seq], [gid.cut() for gid in node.writer_gid_seq])
            for node in info.node_entities_info_seq
        ])


class DdsObserver:
    """Join one DDS domain as a read-only participant and deliver each changed `RawGraph` from a daemon thread.

    `instance` is the domain id Cyclone holds this observer under inside the process, for a second observer of a
    domain the process already watches; `config` must then name `domain` as its `ExternalDomainId`.
    """

    def __init__(self, domain: int, config: str | None = None, interfaces: tuple[str, ...] = (),
                 instance: int | None = None):
        self.address = Address("dds", domain, tuple(interfaces))  # the interface entries that `config` binds
        self.source = Source(self.address.transport, self.address.domain)
        self.instance = instance
        self.guid: bytes | None = None  # set by start()
        self._config = config
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._participant = None
        # A participant's sample stays after it leaves the alive set: a Fast DDS process that DDS drops and hears again
        # does not resend it. `prune_claims` bounds the dict at CLAIMS_MAX, dropping gone participants' samples only.
        self._claims: dict[bytes, ParticipantEntitiesInfo] = {}
        self._dds_taps = _DdsTaps()

    def start(self, on_change: Callable[[RawGraph], None]) -> None:
        domain_id = self.address.domain if self.instance is None else self.instance
        # Created before the participant, so the participant takes this config.
        self._domain = Domain(domain_id, self._config) if self._config else None
        self._participant = DomainParticipant(domain_id)
        self.guid = self._participant.guid.bytes
        self._builtin = []
        for kind in (BuiltinTopicDcpsParticipant, BuiltinTopicDcpsPublication, BuiltinTopicDcpsSubscription):
            reader = BuiltinDataReader(self._participant, kind)
            alive = ReadCondition(reader, InstanceState.Alive | SampleState.Any | ViewState.Any)
            self._builtin.append((reader, alive))
        info_qos = Qos(
            Policy.Reliability.Reliable(1_000_000_000),  # ns of blocking time
            Policy.Durability.TransientLocal,
            Policy.History.KeepAll,
        )
        info_topic = Topic(self._participant, "ros_discovery_info", ParticipantEntitiesInfo, qos=info_qos)
        self._info_reader = name_matched_reader(self._participant, info_topic, info_qos)
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, args=(on_change,), name="dds-observer", daemon=True)
        self._thread.start()
        self._dds_taps.start(self._participant)  # opens the taps a caller asked for before the start

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join()
        self._thread = None
        # Dropping the last references deletes the DDS entities; the tap readers go before their participant.
        self._dds_taps.stop()
        self._builtin = []
        self._info_reader = self._participant = self._domain = None

    def set_taps(self, wanted: Mapping[str, TapSpec]) -> None:
        """Ask for exactly these taps, ROS topic to spec; the taps thread opens and drops readers within 20 ms."""
        self._dds_taps.set_taps(wanted)

    def call(self, service: str, ros_type: str, request: bytes, form: str, seconds: float) -> Reply:
        """Send one request to a service from this observer's participant, and wait for the reply on the caller's thread."""
        participant = self._participant
        if participant is None:
            raise CallFailed("the observer is stopped")
        return dds_calls.call(participant, service, ros_type, request, form, seconds)

    def tap_report(self) -> TapReport:
        """Copy what every open tap has read, with each rate taken over the last 5 s."""
        return self._dds_taps.tap_report()

    def take_every(self) -> dict[str, Every]:
        """Return and clear the samples of each open `every` tap, each with its writer's endpoint id."""
        return self._dds_taps.take_every()

    def _run(self, on_change: Callable[[RawGraph], None]) -> None:
        last = RawGraph()
        while True:
            try:
                graph = self._read_graph()
                if graph != last:
                    last = graph
                    on_change(graph)
            except Exception:
                log.exception("observer tick failed")
            if self._stop.wait(TICK_SECONDS):
                return

    def _read_graph(self) -> RawGraph:
        for sample in self._info_reader.take(N=1000):
            # A writer that leaves or loses its lease shows up as one sample with no data.
            if not isinstance(sample, InvalidSample):
                keep_claim(self._claims, bytes(sample.gid.data), sample)
        (part_reader, part_alive), (pub_reader, pub_alive), (sub_reader, sub_alive) = self._builtin
        own = self.guid
        participants = [
            RawParticipant(s.key.bytes, _properties(s.qos))
            for s in part_reader.read(N=_MAX_SAMPLES, condition=part_alive)
            if s.key.bytes != own
        ]
        endpoints = []
        typed = []
        for direction, reader, alive in (("pub", pub_reader, pub_alive), ("sub", sub_reader, sub_alive)):
            for s in reader.read(N=_MAX_SAMPLES, condition=alive):
                if s.participant_key.bytes == own:
                    continue
                reliability, durability = _qos(s.qos, direction)
                user_data = _user_data(s.qos)
                endpoints.append(
                    RawEndpoint(s.key.bytes, s.participant_key.bytes, direction,
                                s.topic_name, s.type_name, reliability, durability, type_hash(user_data or b""))
                )
                if direction == "pub" and takes_announced_type(s.type_id, user_data):
                    typed.append((s.key.bytes, s.topic_name, s.type_id))
        self._dds_taps.announce(announced_types(typed))
        alive = {p.guid for p in participants}
        prune_claims(self._claims, alive)
        claims = claims_of(self._claims, alive)
        return raw_graph(participants, endpoints, claims)


def _user_data(qos) -> bytes | None:
    return bytes(qos[Policy.Userdata].data) if Policy.Userdata in qos else None


def _properties(qos) -> tuple[tuple[str, str], ...]:
    # `roslurk.*` keys are roslurk's own, such as the vendor the Zenoh observer names; a participant does not set them.
    return tuple(sorted((p.key, p.value) for p in qos
                        if isinstance(p, Policy.Property) and not p.key.startswith("roslurk.")))


def _qos(qos, direction: str) -> tuple[str, str]:
    # DDS defaults when the policy is absent: a reader is best effort, a writer reliable.
    reliability = "reliable" if direction == "pub" else "best_effort"
    durability = "volatile"
    # The library mixes policy classes and instances, so the text is the one stable handle.
    for policy in qos:
        text = str(policy)
        if text.startswith("Policy.Reliability.Reliable"):
            reliability = "reliable"
        elif text.startswith("Policy.Reliability.BestEffort"):
            reliability = "best_effort"
        elif text.startswith("Policy.Durability.TransientLocal"):
            durability = "transient_local"
        elif text.startswith("Policy.Durability.Transient"):
            durability = "transient"
        elif text.startswith("Policy.Durability.Persistent"):
            durability = "persistent"
        elif text.startswith("Policy.Durability.Volatile"):
            durability = "volatile"
    return reliability, durability


def announced_types(typed: Iterable[tuple[bytes, str, object]]) -> dict[str, object]:
    """Map each DDS topic to the XTypes type id that its writer with the smallest GUID announces.

    `typed` holds one `(writer GUID, DDS topic, type id)` for each alive writer that announces a type.
    """
    announced: dict[str, object] = {}
    for _, topic_name, type_id in sorted(typed, key=lambda t: t[0]):
        announced.setdefault(topic_name, type_id)  # the writer with the smallest GUID names the type
    return announced


def keep_claim[S](claims: dict[bytes, S], guid: bytes, sample: S) -> None:
    """Keep a participant's newest `ros_discovery_info` sample as the most recently kept one."""
    claims.pop(guid, None)
    claims[guid] = sample


def prune_claims[S](claims: dict[bytes, S], alive: Collection[bytes], limit: int = CLAIMS_MAX) -> None:
    """Drop the longest-kept samples of participants not in `alive` until at most `limit` remain.

    The sample of an alive participant always stays, so more than `limit` remain while more participants are alive.
    """
    over = len(claims) - limit
    if over <= 0:
        return
    for guid in [guid for guid in claims if guid not in alive][:over]:
        del claims[guid]


def claims_of(claims: Mapping[bytes, ParticipantEntitiesInfo], alive: Collection[bytes]) -> list[RawNodeClaim]:
    """Give one node claim per node entry of each alive participant's kept `ros_discovery_info` sample.

    `claims` keeps the sample of a participant that left the alive set, so its claims come back when DDS hears it
    again. A claim's endpoints are the node's reader and writer GIDs.
    """
    return [
        RawNodeClaim(
            guid, node.node_namespace, node.node_name,
            frozenset(bytes(g.data) for g in [*node.reader_gid_seq, *node.writer_gid_seq]),
        )
        for guid, info in claims.items()
        if guid in alive
        for node in info.node_entities_info_seq
    ]
