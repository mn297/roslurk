import ast
import hashlib
import json
import time
from dataclasses import fields

import pytest

from roslurk import trace
from roslurk.assemble import assemble
from roslurk.cli import main
from roslurk.doctor import CHECKS, diagnose, finding_detail
from roslurk.messages import paths_json
from roslurk.model import Action, Endpoint, Node, Participant, Service, Snapshot, Source, Topic, to_wire
from roslurk.query import GraphIndex, index
from roslurk.scenario import FAKE_SOURCE, load_scenario
from roslurk.text import graph_text, mermaid_text, paths_text
from roslurk.trace import Link, Paths, Reach, Step, Walk, links, shortest_paths, walk
from tests.helpers import BIG_FILE, FIXTURES, SMALL_FILE, run_main

IMAGE, STRING = "sensor_msgs/msg/Image", "std_msgs/msg/String"
DETECTIONS = "vision_msgs/msg/Detection2DArray"
IMAGE_LINK = Link("topic", "/camera/image_raw", (IMAGE,), "/camera/driver", "/perception/detector")
CHATTER_LINK = Link("topic", "/chatter", (STRING,), "/demo/talker", "/demo/listener")
DETECTIONS_LINK = Link("topic", "/detections", (DETECTIONS,), "/perception/detector", "/perception/tracker")


def topic_link(source: str, target: str, name: str) -> Link:
    return Link("topic", name, ("T",), source, target)


def test_f701_index_holds_each_entry_by_its_id(small, big):
    graph = index(small)
    assert graph.snapshot is small
    tables = (graph.participants, graph.nodes, graph.topics, graph.endpoints)
    assert [len(t) for t in tables] == [5, 5, 4, 8]
    assert graph.published["/demo/talker"] == ("/chatter", "/rosout")
    assert graph.subscribed["/perception/detector"] == ("/camera/image_raw",)
    assert graph.subscribed["/camera/driver"] == ()  # a node with no reader still has an entry
    assert None not in graph.published and None not in graph.subscribed
    (driver,) = graph.nodes["/camera/driver"].participants
    assert graph.label(driver) == "driver[1000] on fake-host"
    assert graph.label("f" * 32) == "ffffffff"
    assert len(index(big).endpoints) == 2749


def test_c704_index_of_300_nodes_is_fast(big, budget_scale):
    start = time.perf_counter()
    for _ in range(10):
        index(big)
    mean_ms = (time.perf_counter() - start) * 100  # 10 runs: seconds to mean milliseconds
    print(f"C704: index on snapshot_300.json took {mean_ms:.2f} ms, mean of 10")
    assert mean_ms < 20 * budget_scale


def test_c704_the_details_of_74_findings_are_fast(big, budget_scale):
    findings = diagnose(big, CHECKS, show_hidden=True).findings
    graph = index(big)
    start = time.perf_counter()
    for _ in range(10):
        details = [finding_detail(f, graph) for f in findings]
    mean_ms = (time.perf_counter() - start) * 100  # 10 runs: seconds to mean milliseconds
    print(f"C704: the details of {len(details)} findings on snapshot_300.json took {mean_ms:.2f} ms, mean of 10")
    assert len(details) == 74 and mean_ms < 5 * budget_scale


def test_f702_a_link_is_a_topic_or_an_action_between_two_nodes(small):
    assert links(index(small)) == (IMAGE_LINK, CHATTER_LINK, DETECTIONS_LINK)

    def ends(*nodes):
        return tuple(Endpoint(f"{i}{node}", "p", node, "T", "reliable", "volatile") for i, node in enumerate(nodes))

    snapshot = Snapshot(
        1, Source("fake", None), (),
        tuple(Node(n, "/", n[1:], ("p",)) for n in ("/_tool", "/a", "/b")),
        (Topic("/t", ("T",), ends("/a", "/a"), ends("/b", "/a", None, "/_tool")),
         Topic("/tf", ("T",), ends("/a"), ends("/b"))),
        (Service("/s", ("S",), ("/a",), ("/b",)),),
        (Action("/act", ("A",), ("/a",), ("/b",)),),
    )
    shown = (topic_link("/a", "/b", "/t"), Link("action", "/act", ("A",), "/b", "/a"))
    assert links(index(snapshot)) == shown
    assert links(index(snapshot), show_hidden=True) == (
        topic_link("/a", "/_tool", "/t"), shown[0], topic_link("/a", "/b", "/tf"), shown[1],
    )


def test_c701_links_and_a_walk_of_300_nodes_are_fast(big, budget_scale):
    start = time.perf_counter()
    for _ in range(10):
        all_links = links(index(big))
    links_ms = (time.perf_counter() - start) * 100  # 10 runs: seconds to mean milliseconds
    start = time.perf_counter()
    for _ in range(10):
        walked = walk(all_links, {"/simulation/unit1/node_210"}, 0, None)
    walk_ms = (time.perf_counter() - start) * 100
    print(f"C701: links {links_ms:.2f} ms, walk {walk_ms:.2f} ms on snapshot_300.json, mean of 10 each")
    assert len(all_links) == 1749 and len(walked.nodes) == 300
    assert max(n.down for n in walked.nodes) == 12 and max(s.down for s in walked.steps) == 13
    assert links_ms + walk_ms < 100 * budget_scale


def test_f703_a_walk_numbers_each_link_by_its_hop(small):
    all_links = links(index(small))

    def hops(walked):
        return [(s.link, s.up, s.down) for s in walked.steps]

    detector = walk(all_links, ["/perception/detector"], 1, 1)
    assert (detector.seeds, detector.up, detector.down) == (("/perception/detector",), 1, 1)
    assert hops(detector) == [(IMAGE_LINK, 1, None), (DETECTIONS_LINK, None, 1)]
    assert detector.nodes == (Reach("/camera/driver", 1, None), Reach("/perception/detector", 0, 0),
                              Reach("/perception/tracker", None, 1))

    tracker = walk(all_links, ["/perception/tracker"], None, 0)
    assert hops(tracker) == [(IMAGE_LINK, 2, None), (DETECTIONS_LINK, 1, None)]

    both = walk(all_links, ["/perception/tracker", "/perception/detector"], 1, 1)
    assert both.seeds == ("/perception/detector", "/perception/tracker")
    assert hops(both) == [(IMAGE_LINK, 1, None), (DETECTIONS_LINK, 0, 0)]

    every = walk(all_links, [n.id for n in small.nodes], 0, 0)
    assert hops(every) == [(link, 0, 0) for link in all_links]
    assert len(every.nodes) == 5

    cycle = (topic_link("/a", "/b", "/ab"), topic_link("/b", "/c", "/bc"), topic_link("/c", "/a", "/ca"))
    around = walk(cycle, ["/a"], 0, None)
    assert hops(around) == [(cycle[0], None, 1), (cycle[1], None, 2), (cycle[2], None, 3)]
    assert around.nodes == (Reach("/a", 0, 0), Reach("/b", None, 1), Reach("/c", None, 2))


def test_f708_shortest_paths_lists_every_path_with_the_fewest_hops(small):
    all_links = links(index(small))
    there = shortest_paths(all_links, "/camera/driver", "/perception/tracker")
    assert (there.source, there.target, there.hops, there.count) == ("/camera/driver", "/perception/tracker", 2, 1)
    assert there.paths == (("/camera/driver", "/perception/detector", "/perception/tracker"),)
    assert there.links == (IMAGE_LINK, DETECTIONS_LINK)
    back = shortest_paths(all_links, "/perception/tracker", "/camera/driver")
    assert (back.hops, back.count, back.paths, back.links) == (None, 0, (), ())

    diamond = (
        topic_link("/a", "/b", "/ab"), topic_link("/a", "/b", "/ab2"), topic_link("/a", "/c", "/ac"),
        topic_link("/a", "/e", "/ae"), topic_link("/b", "/d", "/bd"), topic_link("/c", "/d", "/cd"),
        topic_link("/e", "/f", "/ef"), topic_link("/f", "/d", "/fd"),
    )
    found = shortest_paths(diamond, "/a", "/d")
    assert (found.hops, found.count) == (2, 2)
    assert found.paths == (("/a", "/b", "/d"), ("/a", "/c", "/d"))
    assert found.links == (diamond[0], diamond[1], diamond[2], diamond[4], diamond[5])
    here = shortest_paths(diamond, "/a", "/a")
    assert (here.hops, here.count, here.paths, here.links) == (0, 1, (("/a",),), ())


def test_f708_shortest_paths_lists_at_most_paths_max_and_counts_them_all(monkeypatch):
    monkeypatch.setattr(trace, "PATHS_MAX", 3)
    fan = tuple(topic_link("/a", f"/m{i}", "/x") for i in range(5)) + tuple(
        topic_link(f"/m{i}", "/z", "/y") for i in range(5))
    found = shortest_paths(fan, "/a", "/z")
    assert found.count == 5 and found.paths == tuple(("/a", f"/m{i}", "/z") for i in range(3))
    assert len(found.links) == 6  # only the links of the listed paths


def test_c702_shortest_paths_of_300_nodes_is_fast(big, budget_scale):
    all_links = links(index(big))
    start = time.perf_counter()
    for _ in range(10):
        found = shortest_paths(all_links, "/simulation/unit1/node_210", "/navigation/unit2/node_238")
    mean_ms = (time.perf_counter() - start) * 100  # 10 runs: seconds to mean milliseconds
    print(f"C702: shortest_paths on snapshot_300.json took {mean_ms:.2f} ms, mean of 10")
    assert (found.hops, found.count, len(found.paths)) == (12, 9, 9)
    assert mean_ms < 100 * budget_scale


def test_f704_graph_command_exits_by_what_it_found(capsys, no_network, empty_file):
    code, out, err = run_main(["graph", "/perception/detector", "--from", SMALL_FILE], capsys)
    assert code == 0 and out.startswith("fake  3 nodes") and err == ""
    code, out, err = run_main(["graph", "nosuch", "--from", SMALL_FILE], capsys)
    assert (code, out, err) == (1, "", "roslurk: no node matches nosuch.\n")
    code, out, err = run_main(["graph", "/perception/detecto", "--from", SMALL_FILE], capsys)
    assert (code, out) == (1, "")
    assert err == ("roslurk: no node matches /perception/detecto. "
                   "Close names: /perception/detector, /perception/tracker\n")
    code, out, err = run_main(["graph", "nosuch", "--json", "--from", SMALL_FILE], capsys)
    message = json.loads(out)
    assert code == 1 and "no node matches nosuch" in err
    assert (message["type"], message["seeds"], message["nodes"], message["links"]) == ("graph", [], [], [])
    with pytest.raises(SystemExit) as info:
        main(["graph", "--up", "x", "--from", SMALL_FILE])
    assert info.value.code == 2 and "--up" in capsys.readouterr().err
    code, out, err = run_main(["graph", "--from", empty_file], capsys)
    assert (code, out, err) == (1, "", "roslurk: the snapshot is empty.\n")
    code, out, err = run_main(["graph", "--json", "--from", empty_file], capsys)
    assert code == 1 and json.loads(out)["nodes"] == [] and "the snapshot is empty" in err


def test_f704_a_graph_of_hidden_nodes_says_what_shows_them(capsys, no_network, tmp_path):
    path = tmp_path / "hidden.json"
    participant = Participant("p" * 32, "Fast DDS", "robot", 1, "tool")
    path.write_text(to_wire(Snapshot(1, Source("fake", None), (participant,),
                                     (Node("/_tool", "/", "_tool", (participant.id,)),), (), (), ())))
    code, out, err = run_main(["graph", "--from", str(path)], capsys)
    assert (code, out, err) == (1, "", "roslurk: no node to show (--all shows hidden ones).\n")
    code, out, _ = run_main(["graph", "--all", "--from", str(path)], capsys)
    assert (code, out) == (0, "fake  1 node  0 links  (every node)\n")
    path.write_text(to_wire(Snapshot(1, Source("fake", None), (participant,), (), (), (), ())))
    code, out, err = run_main(["graph", "--from", str(path)], capsys)
    assert (code, out, err) == (1, "", "roslurk: no node to show.\n")


GRAPH_EXAMPLES = {
    ("/perception/detector",): """\
fake  3 nodes  2 links  (/perception/detector, up 1, down 1)
UP 1  1 link
  /camera/driver  ->  /perception/detector  /camera/image_raw  sensor_msgs/msg/Image
DOWN 1  1 link
  /perception/detector  ->  /perception/tracker  /detections  vision_msgs/msg/Detection2DArray
""",
    ("/perception/tracker", "--up", "all", "--down", "0"): """\
fake  3 nodes  2 links  (/perception/tracker, up all, down 0)
UP 2  1 link
  /camera/driver  ->  /perception/detector  /camera/image_raw  sensor_msgs/msg/Image
UP 1  1 link
  /perception/detector  ->  /perception/tracker  /detections  vision_msgs/msg/Detection2DArray
""",
    ("/perception",): """\
fake  3 nodes  2 links  (/perception: 2 nodes, up 1, down 1)
UP 1  1 link
  /camera/driver  ->  /perception/detector  /camera/image_raw  sensor_msgs/msg/Image
INSIDE  1 link
  /perception/detector  ->  /perception/tracker  /detections  vision_msgs/msg/Detection2DArray
""",
    (): """\
fake  5 nodes  3 links  (every node)
INSIDE  3 links
  /camera/driver        ->  /perception/detector  /camera/image_raw  sensor_msgs/msg/Image
  /demo/talker          ->  /demo/listener        /chatter           std_msgs/msg/String
  /perception/detector  ->  /perception/tracker   /detections        vision_msgs/msg/Detection2DArray
""",
}


@pytest.mark.parametrize("argv", GRAPH_EXAMPLES)
def test_f705_graph_text_of_the_small_snapshot(argv, capsys, no_network):
    code, out, err = run_main(["graph", *argv, "--from", SMALL_FILE], capsys)
    assert (code, err) == (0, "")
    assert out.splitlines() == GRAPH_EXAMPLES[argv].splitlines()
    assert out.isascii() and all(line == line.rstrip() for line in out.splitlines())


def test_f705_a_section_prints_20_rows_then_a_count():
    long = tuple(topic_link("/a", f"/m{i:02}", "/t") for i in range(25))
    action = Link("action", "/act", ("A",), "/z", "/a")
    text = graph_text(walk((*long, action), ["/a"], 1, 1), "fake", "/a")
    lines = text.splitlines()
    assert lines[0] == "fake  27 nodes  26 links  (/a, up 1, down 1)"
    assert lines[1:3] == ["UP 1  1 link", "  /z  ->  /a  action /act  A"]
    assert lines[3] == "DOWN 1  25 links" and lines[4] == "  /a  ->  /m00  /t  T"
    assert len(lines) == 4 + 20 + 1 and lines[-1] == "  ... 5 more (--json lists all)"
    assert text.isascii() and all(line == line.rstrip() for line in lines)


def test_f706_graph_message(capsys, no_network):
    code, out, _ = run_main(["graph", "/perception", "--json", "--from", SMALL_FILE], capsys)
    message = json.loads(out)
    assert code == 0 and len(out.splitlines()) == 1
    assert list(message) == ["type", "schema", "source", "pattern", "up", "down", "seeds", "nodes", "links"]
    assert (message["type"], message["schema"], message["pattern"]) == ("graph", 1, "/perception")
    assert message["source"] == {"transport": "fake", "domain": None}
    assert (message["up"], message["down"]) == (1, 1)
    assert message["seeds"] == ["/perception/detector", "/perception/tracker"]
    assert len(message["nodes"]) == 3 and message["nodes"][0] == {"id": "/camera/driver", "up": 1, "down": None}
    assert message["links"] == [
        {"kind": "topic", "name": "/camera/image_raw", "types": [IMAGE], "source": "/camera/driver",
         "target": "/perception/detector", "up": 1, "down": None},
        {"kind": "topic", "name": "/detections", "types": [DETECTIONS], "source": "/perception/detector",
         "target": "/perception/tracker", "up": 0, "down": 0},
    ]
    assert list(message["links"][0]) == ["kind", "name", "types", "source", "target", "up", "down"]
    _, out, _ = run_main(["graph", "/perception", "--up", "all", "--json", "--from", SMALL_FILE], capsys)
    assert '"up":null,"down":1,"seeds"' in out


MERMAID = """\
flowchart LR
  n0["/camera/driver"]
  n1["/perception/detector"]
  n2["/perception/tracker"]
  n0 -->|"/camera/image_raw"| n1
  n1 -->|"/detections"| n2
"""


def test_f707_mermaid(capsys, no_network):
    code, out, err = run_main(["graph", "/perception", "--mermaid", "--from", SMALL_FILE], capsys)
    assert (code, err) == (0, "") and out.splitlines() == MERMAID.splitlines()
    code, out, err = run_main(["graph", "--mermaid", "--json", "--on", "71"], capsys)
    assert (code, out, err) == (2, "", "roslurk: give --json or --mermaid, not both\n")

    pair = tuple(topic_link("/a", "/b", f"/t{i}") for i in range(7))
    walked = walk((Link("action", "/act", ("A",), "/a", "/b"), *pair), ["/a"], 0, 1)
    assert mermaid_text(walked).splitlines()[3:] == [
        '  n0 -.->|"/act"| n1',
        '  n0 -->|"/t0<br/>/t1<br/>/t2<br/>/t3<br/>/t4<br/>+2 more"| n1',
    ]
    code, out, err = run_main(["graph", "--mermaid", "--from", BIG_FILE], capsys)
    assert code == 0 and out.startswith("flowchart LR\n")
    assert err == "roslurk: 1749 links; narrow the pattern or the hops for a readable diagram\n"


PATH_EXAMPLE = """\
fake  /camera/driver -> /perception/tracker  2 hops  1 path
PATH 1
  /camera/driver        /camera/image_raw  sensor_msgs/msg/Image
  /perception/detector  /detections        vision_msgs/msg/Detection2DArray
  /perception/tracker
"""
NO_PATH = ("roslurk: no path from /perception/tracker to /camera/driver. "
           "There is one from /camera/driver to /perception/tracker.\n")


def test_f709_path_command_exits_by_what_it_found(capsys, no_network):
    def path(*argv):
        return run_main(["path", *argv, "--from", SMALL_FILE], capsys)

    code, out, err = path("/camera/driver", "/perception/tracker")
    assert (code, err) == (0, "") and out.splitlines() == PATH_EXAMPLE.splitlines()
    assert path("camera/driver", "perception/tracker") == (0, out, "")
    assert path("/perception/tracker", "/camera/driver") == (1, "", NO_PATH)
    assert path("/demo/talker", "/camera/driver") == (1, "", "roslurk: no path from /demo/talker to /camera/driver.\n")
    assert path("/camera/driver", "/nosuch") == (1, "", "roslurk: no node is named /nosuch.\n")
    code, out, err = path("/camera/drive", "nosuch")  # one line per name that is no node
    assert (code, out) == (1, "") and err.splitlines() == [
        "roslurk: no node is named /camera/drive. Close names: /camera/driver",
        "roslurk: no node is named /nosuch.",
    ]
    for argv in (("/perception/tracker", "/camera/driver"), ("/nosuch", "/nosuch")):
        code, out, err = path(*argv, "--json")
        assert code == 1 and len(out.splitlines()) == 1 and '"hops":null,"count":0,"paths":[],"links":[]' in out
        assert err.startswith("roslurk: no ")
    code, out, _ = path("/demo/talker", "/demo/talker")
    assert (code, out) == (0, "fake  /demo/talker -> /demo/talker  0 hops  1 path\nPATH 1\n  /demo/talker\n")


def test_f710_path_text_and_message(small):
    found = shortest_paths(links(index(small)), "/camera/driver", "/perception/tracker")
    assert paths_text(found, "fake") == PATH_EXAMPLE.rstrip("\n")

    fan = tuple(topic_link("/a", f"/m{i:02}", "/x") for i in range(25)) + tuple(
        topic_link(f"/m{i:02}", "/z", "/y") for i in range(25))
    lines = paths_text(shortest_paths(fan, "/a", "/z"), "fake").splitlines()
    assert lines[0] == "fake  /a -> /z  2 hops  25 paths"
    assert [line for line in lines if line.startswith("PATH")][-1] == "PATH 20"
    assert lines[-2:] == ["  /z", "... 5 more paths (--json lists up to 1000)"]

    hop = (Link("action", "/act", ("pkg/action/Z",), "/a", "/b"),
           *(Link("topic", f"/t{i}", (f"pkg/msg/{t}",), "/a", "/b") for i, t in enumerate("CBA")))
    lines = paths_text(shortest_paths(hop, "/a", "/b"), "fake").splitlines()
    assert lines[2] == "  /a  action /act, /t0, /t1 (+1)  pkg/action/Z, pkg/msg/A, pkg/msg/B (+1)"
    assert lines[3] == "  /b" and all(line == line.rstrip() for line in lines)

    message = json.loads(paths_json(found, small.source))
    assert list(message) == ["type", "schema", "source", "from", "to", "hops", "count", "paths", "links"]
    assert (message["type"], message["schema"], message["from"], message["to"]) == (
        "paths", 1, "/camera/driver", "/perception/tracker")
    assert (message["hops"], message["count"]) == (2, 1)
    assert message["paths"] == [["/camera/driver", "/perception/detector", "/perception/tracker"]]
    assert message["links"][0] == {"kind": "topic", "name": "/camera/image_raw", "types": [IMAGE],
                                   "source": "/camera/driver", "target": "/perception/detector"}


def test_f727_spec_names_every_trace_field():
    text = (FIXTURES.parent.parent / "spec" / "SPEC-cli.md").read_text()
    kinds = (GraphIndex, Link, Reach, Step, Walk, Paths)
    missing = [f"{cls.__name__}.{f.name}" for cls in kinds for f in fields(cls) if f"`{f.name}`" not in text]
    assert not missing, f"spec/SPEC-cli.md does not name these fields in backticks: {missing}"


DOCTOR = ("doctor", "--check", "dead-end", "--all")
# SHA-256 of the standard output of each command on each snapshot, as text and with --json.
OUTPUTS = {
    ("small", ("ls",)): (
        "6ec8f42bf51d0ee9bb66989ff0d159c27dd5376ce2051dd10651934e7c01db81",
        "d722b08ffbb83786f9d7c436c54001c9a96ce577dfc9541f3abb5848dd1ebd6e",
    ),
    ("small", ("show", "/chatter")): (
        "185ad48a54a6949939d95fdaf9910580d988221119356bff81d14b12e9dd9f4e",
        "f740256cfeeaa1b5e9331df5bb0c5d6dbd2dc9391eb4586e3363692755419381",
    ),
    ("small", ("show", "/demo/talker")): (
        "55c4495d387a43e633d1fba328f7b2b657120a4c8b702239439f6f3148e460e5",
        "51ba7daccb49b6ca0d417c40502ba1a394afeb5ac9ffedffac5f5850dcc46a92",
    ),
    ("small", DOCTOR): (
        "b85ad1faa0a7781875097ba123a4156289fdcc19dcb55471fffc69a5d7df2abc",
        "fafafd03d952c0029d52ba3b77a641d960a19e91c7bce49cbbe26321549b6ad3",
    ),
    ("300", ("ls",)): (
        "1902605eb8eb4a09fffffc790616072558a08d7db2a6fb5195fd74ea56f7e4d0",
        "75a339744adefcbaa99575ccdb630293eb30fd47d2e5ccfdd9086c1571bdf0c9",
    ),
    ("300", ("show", "/topic_0")): (
        "c04860f15fbad5750f5bf65c29c629aeff01f97e64a9448c58166714472c6e40",
        "c19e6be614dcb2a9e448d18d3bab0a77b84650728500e8993a0f98357d12b521",
    ),
    ("300", ("show", "/base/unit0/node_103")): (
        "4d01af3c17a037b89b9cf6ca9f5400f284d13fd062910b543514e805a7abec36",
        "78328193266a70c9f328f92ce4777b9e0dff65f328a158af008a1a2490dfcbfe",
    ),
    ("300", DOCTOR): (
        "8741f08d07594ac9f4e38646470281083b9ea63d3d6cafe388afda6f19a62ed6",
        "b209b348808eaf3bed3b027fbaef9cc281b2d123fd91979929b2bc55db8b498a",
    ),
    ("doctor", ("ls",)): (
        "2ab9d42697385525a95b162bbc64d28fe6891c2d9c016850b92135128d963101",
        "9d5fad7c0778b887b6db264c8814b3a1ac7e853aa2df10880954c96560de48d5",
    ),
    ("doctor", ("show", "/scan")): (
        "0bbe62cc823fd8f0cb5a8fb5de547d8ab23bfbf6a977df1601cda7547d5ab02a",
        "ea54388a39d3898d8583e1c228146b5ec9966d3cc15dc433e99dc8d0bdabce45",
    ),
    ("doctor", ("show", "/robot/slam")): (
        "9ed8b483de20d17bc2b6cac76c99283e613635febd327d855418e4176ae61a06",
        "82c870522a480e7eadf2901874997e25888d275a75d006d7a35bce099f20c30a",
    ),
    ("doctor", DOCTOR): (
        "082c204a1c0b74a24aa4ee1a0acbbb257a0d504d3094ee165c8f4fa68e4c0c2f",
        "74559bb27b7ad2eee1c2609004f72fece80207215a6a3e4e97996a834e6e8e72",
    ),
}


@pytest.mark.parametrize("name, argv", OUTPUTS)
def test_f726_the_readers_print_the_same_bytes(name, argv, capsys, no_network, tmp_path):
    path = {"small": SMALL_FILE, "300": BIG_FILE}.get(name)
    if path is None:
        path = tmp_path / "doctor.json"
        ((_, raw),) = load_scenario(FIXTURES / "scenario_doctor.json")
        path.write_text(to_wire(assemble(raw, FAKE_SOURCE, 1)))
    sums = []
    for extra in ((), ("--json",)):
        _, out, _ = run_main([*argv, *extra, "--from", str(path)], capsys)
        assert out or extra, argv  # The text answer of a name the snapshot lacks is empty, so the name must be there.
        sums.append(hashlib.sha256(out.encode()).hexdigest())
    assert tuple(sums) == OUTPUTS[name, argv]


@pytest.mark.parametrize("module", ["text", "doctor"])
def test_f726_no_reader_builds_a_table_of_its_own(module):
    """Find no dict built from `participants`, or from the two sides of every topic."""
    source = (FIXTURES.parent.parent / "src" / "roslurk" / f"{module}.py").read_text()
    built = []
    for found in ast.walk(ast.parse(source)):
        if isinstance(found, ast.DictComp):
            read = {n.attr for g in found.generators for n in ast.walk(g.iter) if isinstance(n, ast.Attribute)}
            read |= {n.id for g in found.generators for n in ast.walk(g.iter) if isinstance(n, ast.Name)}
            if read & {"participants", "publishers", "subscribers"}:
                built.append(ast.unparse(found))
    assert not built, built


def served_snapshot() -> Snapshot:
    """A graph where `/b` and `/c` call services of `/a`, and no topic or action joins `/c` to `/a`."""
    return Snapshot(
        1, Source("fake", None), (Participant("p", "Fast DDS", "fake-host", 1, "p"),),
        tuple(Node(n, "/", n[1:], ("p",)) for n in ("/a", "/b", "/c")),
        (Topic("/t", ("T",), (Endpoint("0", "p", "/a", "T", "reliable", "volatile"),),
               (Endpoint("1", "p", "/b", "T", "reliable", "volatile"),)),),
        (Service("/a/get_parameters", ("P",), ("/a",), ("/b",)), Service("/s", ("S",), ("/a",), ("/b", "/c", "/a"))),
        (Action("/act", ("A",), ("/a",), ("/b",)),),
    )


def test_f1150_a_service_gives_a_link_from_each_client_to_each_server_only_when_asked():
    graph = index(served_snapshot())
    topic, action = topic_link("/a", "/b", "/t"), Link("action", "/act", ("A",), "/b", "/a")
    service = Link("service", "/s", ("S",), "/b", "/a")
    assert links(graph) == (topic, action)
    # A node that calls its own service gives no link, and a parameter service is infrastructure.
    assert links(graph, services=True) == (topic, action, service, Link("service", "/s", ("S",), "/c", "/a"))
    hidden = Link("service", "/a/get_parameters", ("P",), "/b", "/a")
    assert links(graph, show_hidden=True, services=True)[2:4] == (hidden, service)


def test_f1150_graph_and_path_follow_service_links_with_the_option(capsys, no_network, tmp_path):
    path = tmp_path / "served.json"
    path.write_text(to_wire(served_snapshot()))
    code, out, err = run_main(["graph", "/c", "--from", str(path)], capsys)
    assert (code, out, err) == (0, "fake  1 node  0 links  (/c, up 1, down 1)\n", "")
    code, out, err = run_main(["graph", "/c", "--services", "--from", str(path)], capsys)
    assert (code, err) == (0, "") and out.splitlines() == [
        "fake  2 nodes  1 link  (/c, up 1, down 1)", "DOWN 1  1 link", "  /c  ->  /a  service /s  S"]
    code, out, err = run_main(["graph", "/c", "--services", "--json", "--from", str(path)], capsys)
    assert code == 0 and [link["kind"] for link in json.loads(out)["links"]] == ["service"]
    code, out, err = run_main(["graph", "--services", "--mermaid", "--from", str(path)], capsys)
    assert (code, err) == (0, "") and out.splitlines()[4:] == [
        '  n0 -->|"/t"| n1', '  n1 -.->|"/act"| n0', '  n1 --o|"/s"| n0', '  n2 --o|"/s"| n0']

    code, out, err = run_main(["path", "/c", "/b", "--from", str(path)], capsys)
    assert (code, out, err) == (1, "", "roslurk: no path from /c to /b.\n")
    code, out, err = run_main(["path", "/c", "/b", "--services", "--from", str(path)], capsys)
    assert (code, err) == (0, "") and out.splitlines() == [
        "fake  /c -> /b  2 hops  1 path", "PATH 1", "  /c  service /s  S", "  /a  /t          T", "  /b"]
