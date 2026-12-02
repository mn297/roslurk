"""Turn a raw DDS graph into a sorted ROS snapshot of nodes, topics, services and actions."""

from collections import defaultdict

from roslurk.host import host_name
from roslurk.model import (
    Action,
    Endpoint,
    Node,
    Participant,
    RawGraph,
    RawParticipant,
    Service,
    Snapshot,
    Source,
    Topic,
)
from roslurk.names import FEEDBACK, REQUEST, TOPIC, classify_topic, ros_type

# RTPS vendor ids, the first two bytes of a GUID.
VENDORS = {"010f": "Fast DDS", "0110": "Cyclone DDS", "0101": "RTI Connext"}

_ACTION_TOPICS = {"feedback", "status"}
_ACTION_SERVICES = {"send_goal", "cancel_goal", "get_result"}


def assemble(raw: RawGraph, source: Source, seq: int) -> Snapshot:
    """Build the ROS snapshot of one raw graph; equal graphs give equal snapshots in any input order."""
    node_of: dict[bytes, str] = {}
    node_participants: dict[str, set[str]] = defaultdict(set)
    node_names: dict[str, tuple[str, str]] = {}
    for claim in sorted(raw.node_claims, key=lambda c: (c.participant_guid, c.namespace, c.name)):
        namespace = claim.namespace.rstrip("/")
        node_id = namespace + "/" + claim.name
        node_participants[node_id].add(claim.participant_guid.hex())
        node_names[node_id] = (namespace or "/", claim.name)
        for guid in claim.endpoint_guids:
            node_of.setdefault(guid, node_id)

    topic_types: dict[str, set[str]] = defaultdict(set)
    topic_ends: dict[str, tuple[list[Endpoint], list[Endpoint]]] = defaultdict(lambda: ([], []))
    # Services and actions keep three sets each: types, server node ids, client node ids.
    services: dict[str, tuple[set, set, set]] = defaultdict(lambda: (set(), set(), set()))
    actions: dict[str, tuple[set, set, set]] = defaultdict(lambda: (set(), set(), set()))

    for ep in raw.endpoints:
        kind, name = classify_topic(ep.dds_topic)
        if name is None:
            continue
        node = node_of.get(ep.guid)
        action, _, part = name.rpartition("/_action/")
        if kind == TOPIC:
            if action and part in _ACTION_TOPICS:
                types, servers, clients = actions[action]
                if part == "feedback":
                    types.add(ros_type(ep.dds_type, FEEDBACK))
                    if node is not None:
                        (servers if ep.direction == "pub" else clients).add(node)
                continue
            end = Endpoint(
                ep.guid.hex(), ep.participant_guid.hex(), node,
                ros_type(ep.dds_type), ep.reliability, ep.durability,
            )
            topic_types[name].add(end.type)
            topic_ends[name][0 if ep.direction == "pub" else 1].append(end)
            continue
        # A server reads requests and writes replies; a client does the opposite.
        is_server = (kind == REQUEST) == (ep.direction == "sub")
        if action and part in _ACTION_SERVICES:
            types, servers, clients = actions[action]
            if part == "send_goal" and node is not None:
                (servers if is_server else clients).add(node)
            continue
        types, servers, clients = services[name]
        types.add(ros_type(ep.dds_type, kind))
        if node is not None:
            (servers if is_server else clients).add(node)

    def by_id(ends):
        return tuple(sorted(ends, key=lambda e: e.id))

    return Snapshot(
        seq=seq,
        source=source,
        participants=tuple(sorted((participant(p) for p in raw.participants), key=lambda p: p.id)),
        nodes=tuple(
            Node(node_id, *node_names[node_id], tuple(sorted(node_participants[node_id])))
            for node_id in sorted(node_names)
        ),
        topics=tuple(
            Topic(name, tuple(sorted(topic_types[name])), by_id(pubs), by_id(subs))
            for name, (pubs, subs) in sorted(topic_ends.items())
        ),
        services=tuple(
            Service(name, *(tuple(sorted(s)) for s in sets)) for name, sets in sorted(services.items())
        ),
        actions=tuple(
            Action(name, *(tuple(sorted(s)) for s in sets)) for name, sets in sorted(actions.items())
        ),
    )


def announced_hashes(raw: RawGraph) -> dict[str, tuple[str, ...]]:
    """Map each endpoint's ROS type, such as `pkg/srv/X_Request`, to the RIHS01 hashes announced for it, sorted."""
    found: dict[str, set[str]] = defaultdict(set)
    for ep in raw.endpoints:
        if ep.type_hash is not None:
            found[ros_type(ep.dds_type)].add(ep.type_hash)
    return {name: tuple(sorted(hashes)) for name, hashes in found.items()}


def participant(raw: RawParticipant) -> Participant:
    props = dict(raw.properties)
    host = props.get("__Hostname")
    if host is None and "fastdds.physical_data.host" in props:
        host = host_name(props["fastdds.physical_data.host"].split(":", 1)[0])
    pid_text = props.get("__Pid", props.get("fastdds.physical_data.process", ""))
    pid = int(pid_text) if pid_text.isdecimal() else None
    guid = raw.guid.hex()
    # A Zenoh session id is random from its first byte, so its observer names the vendor itself.
    vendor = props.get("roslurk.vendor") or VENDORS.get(guid[:4], f"unknown 0x{guid[:4]}")
    return Participant(guid, vendor, host, pid, props.get("__ProcessName"))
