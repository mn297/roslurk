"""Graph records at two levels: the raw DDS graph an observer sees, and the ROS snapshot sent to the browser."""

import json
from dataclasses import asdict, dataclass

SCHEMA = 2  # the snapshot's version that `to_wire` writes
SNAPSHOT_READS = frozenset({1, 2})  # the snapshot versions `from_wire` takes; a reader of saved files keeps old ones


@dataclass(frozen=True)
class RawParticipant:
    """One DDS participant as discovery reports it, with its QoS property pairs."""

    guid: bytes  # 16 bytes
    properties: tuple[tuple[str, str], ...]  # sorted by key


@dataclass(frozen=True)
class RawEndpoint:
    """One DDS reader or writer, with its topic and type still in DDS spelling."""

    guid: bytes  # 16 bytes
    participant_guid: bytes
    direction: str  # "pub" or "sub"
    dds_topic: str  # for example "rt/chatter"
    dds_type: str  # for example "std_msgs::msg::dds_::String_"
    reliability: str  # "reliable" or "best_effort"
    durability: str  # "volatile", "transient_local", "transient" or "persistent"
    type_hash: str | None = None  # the RIHS01 hash it announces; the snapshot does not carry it


@dataclass(frozen=True)
class RawNodeClaim:
    """One ROS node name that a participant announces, with the endpoints it owns."""

    participant_guid: bytes
    namespace: str  # "/" or "/perception"
    name: str
    endpoint_guids: frozenset[bytes]


@dataclass(frozen=True)
class RawGraph:
    """Everything one observer saw at one moment, in DDS terms; equal graphs compare equal."""

    participants: tuple[RawParticipant, ...] = ()
    endpoints: tuple[RawEndpoint, ...] = ()
    node_claims: tuple[RawNodeClaim, ...] = ()


def raw_graph(participants, endpoints, node_claims) -> RawGraph:
    """Build a `RawGraph` with every tuple sorted, so that the same content always compares equal."""
    return RawGraph(
        tuple(sorted(participants, key=lambda p: p.guid)),
        tuple(sorted(endpoints, key=lambda e: e.guid)),
        tuple(sorted(node_claims, key=lambda c: (c.participant_guid, c.namespace, c.name))),
    )


@dataclass(frozen=True)
class Source:
    """The transport and domain an observer watches; the domain is None for a fake source."""

    transport: str  # "dds", "zenoh" or "fake"
    domain: int | None


@dataclass(frozen=True)
class Participant:
    id: str  # DDS GUID, 32 lowercase hex characters
    vendor: str
    host: str | None
    pid: int | None
    process_name: str | None


@dataclass(frozen=True)
class Node:
    id: str  # fully qualified name, for example "/perception/detector"
    namespace: str  # "/perception", or "/" for the root
    name: str
    participants: tuple[str, ...]  # more than one means a duplicate name


@dataclass(frozen=True)
class Endpoint:
    id: str
    participant: str
    node: str | None  # None when no node claims this endpoint
    type: str
    reliability: str
    durability: str


@dataclass(frozen=True)
class Topic:
    name: str
    types: tuple[str, ...]
    publishers: tuple[Endpoint, ...]
    subscribers: tuple[Endpoint, ...]


@dataclass(frozen=True)
class Service:
    name: str
    types: tuple[str, ...]
    servers: tuple[str, ...]  # Node ids
    clients: tuple[str, ...]


@dataclass(frozen=True)
class Action:
    name: str
    types: tuple[str, ...]
    servers: tuple[str, ...]  # Node ids
    clients: tuple[str, ...]


@dataclass(frozen=True)
class Program:
    """What the process of one participant on roslurk's host runs, as `/proc` showed it, in ASCII text."""

    participant: str  # the participant's id
    exe: str | None  # the program file; None when this user may not read it
    argv: tuple[str, ...]  # the command line words that name the program, or every word for `show --cmdline`


@dataclass(frozen=True)
class Local:
    """The programs roslurk read from the process table of the host it ran on, for one snapshot."""

    host: str
    programs: tuple[Program, ...]  # sorted by participant id


@dataclass(frozen=True)
class Snapshot:
    """The whole ROS graph of one source at one moment: the only message the server sends."""

    seq: int
    source: Source
    participants: tuple[Participant, ...]
    nodes: tuple[Node, ...]
    topics: tuple[Topic, ...]
    services: tuple[Service, ...]
    actions: tuple[Action, ...]
    local: Local | None = None  # None when roslurk read no process table for this snapshot


def to_wire(snapshot: Snapshot) -> str:
    """Serialize a snapshot as compact JSON, keys in schema order, with no trailing newline."""
    obj = {"type": "snapshot", "schema": SCHEMA, **asdict(snapshot)}
    return json.dumps(obj, separators=(",", ":"), ensure_ascii=False)


def _field(obj: dict, key: str, build):
    try:
        return build(obj[key])
    except (KeyError, TypeError, AttributeError, ValueError) as error:
        raise ValueError(f"snapshot field '{key}' is missing or malformed ({error!r})") from None


def from_wire(text: str) -> Snapshot:
    """Rebuild the `Snapshot` that `to_wire` wrote, raising `ValueError` that names the first fault."""
    try:
        obj = json.loads(text)
    except json.JSONDecodeError as error:
        raise ValueError(f"not JSON ({error})") from None
    if not isinstance(obj, dict) or obj.get("type") != "snapshot":
        raise ValueError("not a snapshot message")
    if obj.get("schema") not in SNAPSHOT_READS:
        versions = ", ".join(map(str, sorted(SNAPSHOT_READS)))
        raise ValueError(f"schema is {obj.get('schema')!r}; roslurk reads schema {versions}")

    def node(n: dict) -> Node:
        return Node(**{**n, "participants": tuple(n["participants"])})

    def topic(t: dict) -> Topic:
        ends = [tuple(Endpoint(**e) for e in t[side]) for side in ("publishers", "subscribers")]
        return Topic(t["name"], tuple(t["types"]), *ends)

    def link(kind):
        return lambda s: kind(s["name"], tuple(s["types"]), tuple(s["servers"]), tuple(s["clients"]))

    def local(section: dict | None) -> Local | None:
        if section is None:
            return None
        programs = tuple(Program(p["participant"], p["exe"], tuple(p["argv"])) for p in section["programs"])
        return Local(section["host"], programs)

    return Snapshot(
        seq=_field(obj, "seq", int),
        source=_field(obj, "source", lambda s: Source(**s)),
        participants=_field(obj, "participants", lambda ps: tuple(Participant(**p) for p in ps)),
        nodes=_field(obj, "nodes", lambda ns: tuple(map(node, ns))),
        topics=_field(obj, "topics", lambda ts: tuple(map(topic, ts))),
        services=_field(obj, "services", lambda ss: tuple(map(link(Service), ss))),
        actions=_field(obj, "actions", lambda acts: tuple(map(link(Action), acts))),
        # A schema 1 text has no `local`; any key of that name in it is unknown and ignored.
        local=_field(obj, "local", local) if obj["schema"] != 1 else None,
    )
