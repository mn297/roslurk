import dataclasses
import json

from roslurk import host
from roslurk.assemble import announced_hashes, assemble
from roslurk.model import RawEndpoint, RawGraph, RawNodeClaim, RawParticipant, Source, to_wire

SRC = Source("dds", 71)
STRING = "std_msgs::msg::dds_::String_"


def guid(prefix: str, n: int) -> bytes:
    return bytes.fromhex(prefix + f"{n:0{32 - len(prefix)}x}")


def part(g: bytes, **props) -> RawParticipant:
    return RawParticipant(g, tuple(sorted(props.items())))


def end(g, p, direction, topic, dds_type=STRING, rel="reliable", dur="volatile"):
    return RawEndpoint(g, p, direction, topic, dds_type, rel, dur)


def claim(p, ns, name, *ends):
    return RawNodeClaim(p, ns, name, frozenset(ends))


def test_f3_participants():
    cyc, fast, odd = guid("0110", 1), guid("010f", 2), guid("0abc", 3)
    raw = RawGraph(
        participants=(
            part(cyc, __Hostname="host-a", __Pid="41", __ProcessName="listener"),
            part(fast, **{"fastdds.physical_data.host": "pc9:123", "fastdds.physical_data.process": "77",
                          "fastdds.physical_data.user": "someone"}),
            part(odd),
        )
    )
    by_id = {p.id: p for p in assemble(raw, SRC, 1).participants}
    c, f, o = by_id[cyc.hex()], by_id[fast.hex()], by_id[odd.hex()]
    assert (c.vendor, c.host, c.pid, c.process_name) == ("Cyclone DDS", "host-a", 41, "listener")
    assert (f.vendor, f.host, f.pid, f.process_name) == ("Fast DDS", "pc9", 77, None)
    assert (o.vendor, o.host, o.pid, o.process_name) == ("unknown 0x0abc", None, None, None)


def test_f1001_a_fast_dds_3_process_of_this_host_reads_with_this_hosts_name(monkeypatch, tmp_path):
    own, other = "0123456789abcdef0123456789abcdef", "fedcba9876543210fedcba9876543210"
    file = tmp_path / "machine-id"
    file.write_text(own + "\n")
    monkeypatch.setattr(host, "MACHINE_ID_FILE", file)
    monkeypatch.setattr(host.socket, "gethostname", lambda: "this-host")
    host.machine_id.cache_clear()
    here, there = guid("010f", 1), guid("010f", 2)
    raw = RawGraph(participants=(
        part(here, **{"fastdds.physical_data.host": own, "fastdds.physical_data.process": "77"}),
        part(there, **{"fastdds.physical_data.host": other, "fastdds.physical_data.process": "78"}),
    ))
    try:
        by_id = {p.id: p for p in assemble(raw, SRC, 1).participants}
        assert (by_id[here.hex()].host, by_id[here.hex()].pid) == ("this-host", 77)
        assert (by_id[there.hex()].host, by_id[there.hex()].pid) == (other, 78)
        file.unlink()
        host.machine_id.cache_clear()
        assert host.machine_id() is None and host.host_name(own) == own
    finally:
        host.machine_id.cache_clear()


def test_pid_not_a_number_is_null():
    raw = RawGraph(participants=(part(guid("0110", 1), __Pid="abc"),))
    assert assemble(raw, SRC, 1).participants[0].pid is None


def talker_listener() -> RawGraph:
    pt, pl = guid("010f", 1), guid("0110", 2)
    w, r = guid("010f", 0x103), guid("0110", 0x204)
    return RawGraph(
        participants=(part(pt), part(pl)),
        endpoints=(end(w, pt, "pub", "rt/chatter"), end(r, pl, "sub", "rt/chatter")),
        node_claims=(claim(pt, "/", "talker", w), claim(pl, "/", "listener", r)),
    )


def test_f4_nodes_and_topic():
    snap = assemble(talker_listener(), SRC, 1)
    assert [n.id for n in snap.nodes] == ["/listener", "/talker"]
    assert snap.nodes[1].namespace == "/" and snap.nodes[1].name == "talker"
    (topic,) = snap.topics
    assert topic.name == "/chatter" and topic.types == ("std_msgs/msg/String",)
    assert [e.node for e in topic.publishers] == ["/talker"]
    assert [e.node for e in topic.subscribers] == ["/listener"]


def test_f5_duplicate_node_merges():
    a, b = guid("010f", 1), guid("010f", 2)
    raw = RawGraph(participants=(part(a), part(b)), node_claims=(claim(a, "/a/", "cam"), claim(b, "/a", "cam")))
    (node,) = assemble(raw, SRC, 1).nodes
    assert node.id == "/a/cam" and node.namespace == "/a"
    assert node.participants == tuple(sorted([a.hex(), b.hex()]))


def test_f6_unclaimed_writer():
    p, w = guid("0110", 1), guid("0110", 0x103)
    raw = RawGraph(participants=(part(p),), endpoints=(end(w, p, "pub", "rt/lowstate"),))
    (topic,) = assemble(raw, SRC, 1).topics
    assert topic.name == "/lowstate"
    assert topic.publishers[0].node is None and topic.publishers[0].participant == p.hex()


def test_f7_service():
    ps, pc = guid("010f", 1), guid("010f", 2)
    req = "example::srv::dds_::Set_Request_"
    rep = "example::srv::dds_::Set_Response_"
    eps = [
        end(guid("010f", 0x11), ps, "sub", "rq/x/setRequest", req),
        end(guid("010f", 0x12), ps, "pub", "rr/x/setReply", rep),
        end(guid("010f", 0x21), pc, "pub", "rq/x/setRequest", req),
        end(guid("010f", 0x22), pc, "sub", "rr/x/setReply", rep),
    ]
    raw = RawGraph(
        participants=(part(ps), part(pc)),
        endpoints=tuple(eps),
        node_claims=(claim(ps, "/", "server", eps[0].guid, eps[1].guid),
                     claim(pc, "/", "client", eps[2].guid, eps[3].guid)),
    )
    snap = assemble(raw, SRC, 1)
    (service,) = snap.services
    assert service.name == "/x/set" and service.types == ("example/srv/Set",)
    assert service.servers == ("/server",) and service.clients == ("/client",)
    assert snap.topics == ()


def test_f8_action():
    ps, pc = guid("010f", 1), guid("010f", 2)
    act = "pkg::action::dds_::Fib_"
    server_eps = [
        end(guid("010f", 0x11), ps, "pub", "rt/fib/_action/feedback", act + "FeedbackMessage_"),
        end(guid("010f", 0x12), ps, "pub", "rt/fib/_action/status", "action_msgs::msg::dds_::GoalStatusArray_"),
        end(guid("010f", 0x13), ps, "sub", "rq/fib/_action/send_goalRequest", act + "SendGoal_Request_"),
        end(guid("010f", 0x14), ps, "pub", "rr/fib/_action/send_goalReply", act + "SendGoal_Response_"),
        end(guid("010f", 0x15), ps, "sub", "rq/fib/_action/cancel_goalRequest", "x::srv::dds_::C_Request_"),
        end(guid("010f", 0x16), ps, "sub", "rq/fib/_action/get_resultRequest", act + "GetResult_Request_"),
    ]
    client_eps = [
        end(guid("010f", 0x21), pc, "sub", "rt/fib/_action/feedback", act + "FeedbackMessage_"),
        end(guid("010f", 0x22), pc, "pub", "rq/fib/_action/send_goalRequest", act + "SendGoal_Request_"),
    ]
    raw = RawGraph(
        participants=(part(ps), part(pc)),
        endpoints=tuple(server_eps + client_eps),
        node_claims=(claim(ps, "/", "fib_server", *(e.guid for e in server_eps)),
                     claim(pc, "/", "fib_client", *(e.guid for e in client_eps))),
    )
    snap = assemble(raw, SRC, 1)
    (action,) = snap.actions
    assert action.name == "/fib" and action.types == ("pkg/action/Fib",)
    assert action.servers == ("/fib_server",) and action.clients == ("/fib_client",)
    names = [t.name for t in snap.topics] + [s.name for s in snap.services]
    assert not any("_action" in n for n in names)


def test_f9_deterministic_wire():
    raw = talker_listener()
    flipped = RawGraph(raw.participants[::-1], raw.endpoints[::-1], raw.node_claims[::-1])
    a, b = to_wire(assemble(raw, SRC, 1)), to_wire(assemble(flipped, SRC, 1))
    assert a == b
    obj = json.loads(a)
    assert list(obj) == ["type", "schema", "seq", "source", "participants", "nodes", "topics", "services", "actions",
                         "local"]
    assert [p["id"] for p in obj["participants"]] == sorted(p["id"] for p in obj["participants"])
    assert [n["id"] for n in obj["nodes"]] == sorted(n["id"] for n in obj["nodes"])
    assert not a.endswith("\n")


def test_empty_graph_snapshot():
    obj = json.loads(to_wire(assemble(RawGraph(), Source("fake", None), 0)))
    assert obj["seq"] == 0 and obj["source"] == {"transport": "fake", "domain": None}
    assert all(obj[k] == [] for k in ("participants", "nodes", "topics", "services", "actions"))


def test_f1042_announced_hashes_by_ros_type_and_a_snapshot_without_them():
    p = guid("010f", 1)
    feedback, request = "arm::action::dds_::Move_FeedbackMessage_", "arm::srv::dds_::Get_Request_"
    plain = [end(guid("010f", 2), p, "pub", "rt/move/_action/feedback", feedback),
             end(guid("010f", 3), p, "sub", "rt/move/_action/feedback", feedback),
             end(guid("010f", 4), p, "sub", "rq/getRequest", request),
             end(guid("010f", 5), p, "pub", "rt/chatter")]
    hashed = [dataclasses.replace(e, type_hash=h) for e, h in zip(plain, ("RIHS01_b", "RIHS01_a", "RIHS01_c", None))]
    assert announced_hashes(RawGraph(endpoints=tuple(hashed))) == {
        "arm/action/Move_FeedbackMessage": ("RIHS01_a", "RIHS01_b"), "arm/srv/Get_Request": ("RIHS01_c",)}
    assert announced_hashes(RawGraph(endpoints=tuple(plain))) == {}
    assert assemble(RawGraph(endpoints=tuple(hashed)), SRC, 1) == assemble(RawGraph(endpoints=tuple(plain)), SRC, 1)


def test_f1118_a_participant_that_names_its_vendor_reads_that_vendor():
    zenoh = RawParticipant(bytes.fromhex("07cd00a2d1f9074376305f69a7771d91"),
                           (("__Hostname", "fake-host"), ("roslurk.vendor", "Zenoh")))
    named = part(guid("0110", 1), **{"roslurk.vendor": "Zenoh"})
    cyclone = part(guid("0110", 2))
    by_id = {p.id: p for p in assemble(RawGraph(participants=(zenoh, named, cyclone)), SRC, 1).participants}
    z = by_id["07cd00a2d1f9074376305f69a7771d91"]
    assert (z.vendor, z.host, z.pid) == ("Zenoh", "fake-host", None)
    assert by_id[guid("0110", 1).hex()].vendor == "Zenoh"
    assert by_id[guid("0110", 2).hex()].vendor == "Cyclone DDS"


def test_f1119_a_zenoh_snapshot_carries_its_source_through_the_wire():
    from roslurk.model import from_wire
    from roslurk.zenoh_observer import parse_token, token_graph
    from tests.helpers import FIXTURES

    keys = (FIXTURES / "zenoh_tokens.txt").read_text().split()
    snapshot = assemble(token_graph(map(parse_token, keys), {}), Source("zenoh", 71), 1)
    text = to_wire(snapshot)
    assert '"source":{"transport":"zenoh","domain":71}' in text
    assert from_wire(text) == snapshot
