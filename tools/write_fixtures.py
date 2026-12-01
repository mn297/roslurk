"""Write the generated fixtures both test suites read: two snapshots, the 300-node scenario, two scans and a recording.

Run it as `pixi run goldens`. It writes `snapshot_small.json`, `scenario_300.json`, `snapshot_300.json`,
`recording_old.ndjson`, `scan_networks.json` and `scan_early.ndjson` into the folder it names.
`scenario_small.json` is hand-written input that must already be in that folder; this never rewrites it. The same
code gives the same bytes, so the committed files must equal fresh output.
"""

import argparse
import json
import random
from dataclasses import replace
from pathlib import Path

from roslurk.address import Address
from roslurk.assemble import assemble
from roslurk.messages import frame_json, recording_json, scan_json
from roslurk.model import Participant, to_wire
from roslurk.scan import NOT_CHECKED, Holder, ScanResult, Server, Tranche, Unread
from roslurk.scenario import FAKE_SOURCE, frames, load_scenario

TOP_NAMESPACES = ("perception", "navigation", "manipulation", "base", "simulation", "diagnostics")
_TYPES = (
    "std_msgs/msg/String",
    "sensor_msgs/msg/Image",
    "sensor_msgs/msg/PointCloud2",
    "geometry_msgs/msg/Twist",
    "nav_msgs/msg/Odometry",
)
SCAN_FIXTURE = "scan_networks.json"
EARLY_FIXTURE = "scan_early.ndjson"


def generate_scenario(nodes: int = 300, topics: int = 1000, seed: int = 1) -> dict:
    """Generate a one-frame scenario shaped like a large robot: 25 namespaces under 6 top namespaces.

    Each topic has one publisher. About 8% of topics have no subscriber, 70% one, 20% two to
    four and 2% fifteen to forty. About 75% of subscribers sit in the publisher's namespace,
    15% in its top namespace, and the rest anywhere.
    """
    rng = random.Random(seed)
    spaces = [f"/{TOP_NAMESPACES[k % 6]}/unit{k // 6}" for k in range(25)]
    names = [f"{spaces[j % 25]}/node_{j}" for j in range(nodes)]
    in_space = {s: [n for n in names if n.startswith(s + "/")] for s in spaces}
    in_top = {t: [n for n in names if n.startswith(f"/{t}/")] for t in TOP_NAMESPACES}
    pubs: dict[str, dict[str, str]] = {n: {} for n in names}
    subs: dict[str, dict[str, str]] = {n: {} for n in names}

    for t in range(topics):
        topic, type_name, publisher = f"/topic_{t}", rng.choice(_TYPES), rng.choice(names)
        pubs[publisher][topic] = type_name
        r = rng.random()
        count = 0 if r < 0.08 else 1 if r < 0.78 else rng.randint(2, 4) if r < 0.98 else rng.randint(15, 40)
        space = publisher.rpartition("/")[0]
        chosen: list[str] = []
        while len(chosen) < count:
            r = rng.random()
            pool = in_space[space] if r < 0.75 else in_top[space.split("/")[1]] if r < 0.90 else names
            free = [n for n in pool if n != publisher and n not in chosen]
            if not free:
                free = [n for n in names if n != publisher and n not in chosen]
            chosen.append(rng.choice(free))
        for name in chosen:
            subs[name][topic] = type_name

    return {
        "loop_seconds": None,
        "frames": [
            {
                "at": 0,
                "nodes": [
                    {"name": n, "pubs": dict(sorted(pubs[n].items())), "subs": dict(sorted(subs[n].items()))}
                    for n in sorted(names)
                ],
            }
        ],
    }


RECORDING_FIXTURE = "recording_old.ndjson"
RECORDED_AT = 1779960000.0  # s since 1970, 2026-05-28 09:20 UTC: a recording weeks older than any test run
RECORDED_EVERY = 60.0  # s between two frames of the recording


def old_recording(small: list) -> str:
    """Write a `serve --record` file of four frames of the small scenario, 60 s apart, made long before today.

    The frames alternate the scenario's two graphs, so the strip gets three marks; `serve --from` of it is the browser
    test of a replay's axis.
    """
    lines = [recording_json(FAKE_SOURCE, None, RECORDED_AT)]
    for seq in range(1, 5):
        snapshot = assemble(small[(seq - 1) % 2][1], FAKE_SOURCE, seq)
        lines.append(frame_json(to_wire(snapshot), RECORDED_AT + (seq - 1) * RECORDED_EVERY))
    return "".join(line + "\n" for line in lines)


def write_fixtures(folder: str | Path) -> None:
    """Write `snapshot_small.json`, `scenario_300.json`, `snapshot_300.json` and `recording_old.ndjson` into `folder`.

    `scenario_small.json` is hand-written input and must already be in `folder`; this never rewrites it.
    """
    folder = Path(folder)
    small = load_scenario(folder / "scenario_small.json")
    big = generate_scenario()
    files = {
        "snapshot_small.json": to_wire(assemble(small[0][1], FAKE_SOURCE, 1)) + "\n",
        "scenario_300.json": json.dumps(big, indent=1) + "\n",
        "snapshot_300.json": to_wire(assemble(frames(big)[0][1], FAKE_SOURCE, 1)) + "\n",
        RECORDING_FIXTURE: old_recording(small),
    }
    for name, text in files.items():
        (folder / name).write_text(text, encoding="utf-8")


def fixture_result() -> ScanResult:
    """Build one fixed scan of a made-up host, with every kind of row and line the scan can print.

    The web tests read its JSON from `tests/fixtures/scan_networks.json`; no real host name or PID is in it.
    """

    def member(vendor: str, pid: int, name: str, host: str = "fake-host") -> Participant:
        prefix = {"Fast DDS": "010f", "Cyclone DDS": "0110"}[vendor]
        return Participant(f"{prefix}000000000000{pid:04x}0000000001c1", vendor, host, pid, name)

    return ScanResult(
        10.0, ("eno1", "lo", "docker0"), (), (0, 74),
        (
            Tranche(Address("dds", 0, ("eno1",)), (member("Cyclone DDS", 1001, "foxglove_bridge"),),
                    ("multicast", "probe")),
            Tranche(Address("dds", 0, ("lo",)), tuple(member("Cyclone DDS", pid, "sim") for pid in (1002, 1003, 1004)),
                    ("probe",)),
            Tranche(Address("dds", 71, ("eno1",)),
                    (member("Fast DDS", 1005, "talker"), member("Cyclone DDS", 1006, "listener", "fake-robot")),
                    ("multicast",)),
        ),
        NOT_CHECKED,
        (Unread(74, (Holder(1007, "listener"), Holder(1008, "talker"))),),
        (Server("socket table", None, 1009, "fast-discovery-", (7411, 11811)),
         Server("environment", "127.0.0.1:11811", None, None, ())),
    )


def early_scan() -> str:
    """Write the fixed scan as a running scan prints it: no row yet, then its first row, then the finished scan.

    Each line is one scan message, the first two with `done` false. This scan also probed the shell's domain, 5, on
    `eth0` and `lo`, the names the browser tests give the shell and the host.
    """
    final = replace(fixture_result(), quick=Address("dds", 5, ("eth0", "lo")))
    steps = (replace(final, tranches=(), unread=(), done=False),
             replace(final, tranches=final.tranches[:1], unread=(), done=False), final)
    return "".join(scan_json(step) + "\n" for step in steps)


def main(argv: list[str] | None = None) -> None:
    """Write the generated snapshot fixtures, the scan message of `fixture_result()` and the lines of `early_scan()`."""
    parser = argparse.ArgumentParser(prog="python tools/write_fixtures.py")
    parser.add_argument("folder", metavar="DIR", help="the fixture folder, which holds scenario_small.json")
    folder = Path(parser.parse_args(argv).folder)
    write_fixtures(folder)
    (folder / SCAN_FIXTURE).write_text(scan_json(fixture_result()) + "\n", encoding="utf-8")
    (folder / EARLY_FIXTURE).write_text(early_scan(), encoding="utf-8")


if __name__ == "__main__":
    main()
