"""Read scenario files into fake ROS graphs over time, one `RawGraph` per frame, and the scripts of fake taps.

A scenario lists frames; each frame lists every node alive from its `at` second on.
The loader gives each node a synthetic participant and endpoint GUIDs that depend only
on the node's position among all node names in the file, or on the PID the node names, so fixtures stay
byte-stable.
"""

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from roslurk.model import RawEndpoint, RawGraph, RawNodeClaim, RawParticipant, Source, raw_graph
from roslurk.names import dds_topic, dds_type

FAKE_SOURCE = Source("fake", None)
FAKE_HOST = "fake-host"  # the host name of a scenario that names none; never a real host


def _end(direction: str, topic: str, value: str | dict) -> tuple[str, str, str, str, str]:
    # A plain type name stands for a reliable, volatile endpoint.
    spec = {"type": value} if isinstance(value, str) else value
    return (direction, dds_topic(topic), dds_type(spec["type"]), spec.get("reliability", "reliable"),
            spec.get("durability", "volatile"))


def frames(scenario: dict) -> list[tuple[float, RawGraph]]:
    """Turn a parsed scenario into `(at, RawGraph)` pairs, one per frame, in file order.

    The nodes of one frame that name one `pid` share one participant; a node without one gets its own.
    """
    host = scenario.get("host", FAKE_HOST)
    names = sorted({node["name"] for frame in scenario["frames"] for node in frame["nodes"]})
    index = {name: i for i, name in enumerate(names)}
    out = []
    for frame in scenario["frames"]:
        participants: dict[bytes, RawParticipant] = {}
        endpoints, claims = [], []
        counters: dict[bytes, int] = {}  # the last endpoint counter each participant used
        for node in frame["nodes"]:
            i = index[node["name"]]
            pid = node.get("pid")
            # The `0001` after `010f` keeps a GUID of a PID apart from every GUID of a node index.
            guid = bytes.fromhex(f"010f0000{i:08x}00000000000001c1" if pid is None
                                 else f"010f0001{pid:08x}00000000000001c1")
            namespace, _, short = node["name"].rpartition("/")
            participants.setdefault(guid, RawParticipant(guid, (
                ("__Hostname", host), ("__Pid", str(1000 + i if pid is None else pid)),
                ("__ProcessName", node.get("process", short)))))
            ends = [_end("pub", t, value) for t, value in sorted(node["pubs"].items())]
            ends += [_end("sub", t, value) for t, value in sorted(node["subs"].items())]
            # A node serves a service by reading its requests; the reply writer adds no fact to the graph.
            ends += [("sub", f"rq{name}Request", dds_type(ty + "_Request"), "reliable", "volatile")
                     for name, ty in sorted(node.get("services", {}).items())]
            owned = []
            for direction, topic, type_name, reliability, durability in ends:
                counter = counters[guid] = counters.get(guid, 0) + 1
                end_guid = guid[:12] + counter.to_bytes(3, "big") + (b"\x03" if direction == "pub" else b"\x04")
                endpoints.append(RawEndpoint(end_guid, guid, direction, topic, type_name, reliability, durability))
                owned.append(end_guid)
            claims.append(RawNodeClaim(guid, namespace or "/", short, frozenset(owned)))
        out.append((float(frame["at"]), raw_graph(participants.values(), endpoints, claims)))
    return out


@dataclass(frozen=True)
class TapScript:
    """How a fake tap on one topic behaves: its rate, the samples it cycles through and its writers."""

    hz: float
    samples: tuple[bytes, ...]  # CDR bytes with their 4-byte encapsulation header
    type_hash: str | None
    matched: int
    writers: tuple[str, ...] = ()  # node names; sample `i` comes from `writers[i % n]`
    until: Mapping[str, float] = field(default_factory=dict)  # writer node -> s after the tap opens when it stops


def taps(scenario: dict, folder: str | Path) -> dict[str, TapScript]:
    """Read the `taps` section of a parsed scenario, with each sample file relative to `folder`."""
    out = {}
    for topic, script in scenario.get("taps", {}).items():
        if "files" in script:
            samples = tuple((Path(folder) / name).read_bytes() for name in script["files"])
            if step := script.get("split"):  # a file of many samples of `step` bytes each, back to back
                samples = tuple(data[at:at + step] for data in samples for at in range(0, len(data), step))
        else:
            samples = (bytes(script["size"]),)
        out[topic] = TapScript(float(script["hz"]), samples, script.get("type_hash"), script.get("matched", 1),
                               tuple(script.get("writers", ())), dict(script.get("until", {})))
    return out


def read_scenario(path: str | Path) -> dict:
    """Parse a scenario file into the dict that `frames` and `taps` read."""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load_scenario(path: str | Path) -> list[tuple[float, RawGraph]]:
    """Read a scenario file into `(at, RawGraph)` pairs, one per frame."""
    return frames(read_scenario(path))
