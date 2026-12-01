"""Read scenario files into fake ROS graphs over time, one `RawGraph` per frame, and the scripts of fake taps.

A scenario lists frames; each frame lists every node alive from its `at` second on.
The loader gives each node a synthetic participant and endpoint GUIDs that depend only
on the node's position among all node names in the file, so fixtures stay byte-stable.
"""

import json
from dataclasses import dataclass
from pathlib import Path

from roslurk.model import RawEndpoint, RawGraph, RawNodeClaim, RawParticipant, Source, raw_graph
from roslurk.names import dds_topic, dds_type

FAKE_SOURCE = Source("fake", None)
FAKE_HOST = "fake-host"  # the host name of every participant of a scenario; never a real host


def frames(scenario: dict) -> list[tuple[float, RawGraph]]:
    """Turn a parsed scenario into `(at, RawGraph)` pairs, one per frame, in file order."""
    names = sorted({node["name"] for frame in scenario["frames"] for node in frame["nodes"]})
    index = {name: i for i, name in enumerate(names)}
    out = []
    for frame in scenario["frames"]:
        participants, endpoints, claims = [], [], []
        for node in frame["nodes"]:
            i = index[node["name"]]
            guid = bytes.fromhex(f"010f0000{i:08x}00000000000001c1")
            namespace, _, short = node["name"].rpartition("/")
            participants.append(
                RawParticipant(guid, (("__Hostname", FAKE_HOST), ("__Pid", str(1000 + i)), ("__ProcessName", short)))
            )
            ends = [("pub", dds_topic(t), dds_type(ty)) for t, ty in sorted(node["pubs"].items())]
            ends += [("sub", dds_topic(t), dds_type(ty)) for t, ty in sorted(node["subs"].items())]
            # A node serves a service by reading its requests; the reply writer adds no fact to the graph.
            ends += [("sub", f"rq{name}Request", dds_type(ty + "_Request"))
                     for name, ty in sorted(node.get("services", {}).items())]
            owned = []
            for counter, (direction, topic, type_name) in enumerate(ends, start=1):
                end_guid = guid[:12] + counter.to_bytes(3, "big") + (b"\x03" if direction == "pub" else b"\x04")
                endpoints.append(RawEndpoint(end_guid, guid, direction, topic, type_name,
                                             "reliable", "volatile"))
                owned.append(end_guid)
            claims.append(RawNodeClaim(guid, namespace or "/", short, frozenset(owned)))
        out.append((float(frame["at"]), raw_graph(participants, endpoints, claims)))
    return out


@dataclass(frozen=True)
class TapScript:
    """How a fake tap on one topic behaves: its rate, the samples it cycles through and its writers."""

    hz: float
    samples: tuple[bytes, ...]  # CDR bytes with their 4-byte encapsulation header
    type_hash: str | None
    matched: int


def taps(scenario: dict, folder: str | Path) -> dict[str, TapScript]:
    """Read the `taps` section of a parsed scenario, with each sample file relative to `folder`."""
    out = {}
    for topic, script in scenario.get("taps", {}).items():
        if "files" in script:
            samples = tuple((Path(folder) / name).read_bytes() for name in script["files"])
        else:
            samples = (bytes(script["size"]),)
        out[topic] = TapScript(float(script["hz"]), samples, script.get("type_hash"), script.get("matched", 1))
    return out


def read_scenario(path: str | Path) -> dict:
    """Parse a scenario file into the dict that `frames` and `taps` read."""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load_scenario(path: str | Path) -> list[tuple[float, RawGraph]]:
    """Read a scenario file into `(at, RawGraph)` pairs, one per frame."""
    return frames(read_scenario(path))
