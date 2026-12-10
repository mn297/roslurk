import base64
import json
import struct

from roslurk.messages import (
    CALL_MAX,
    Budget,
    Call,
    Define,
    Definitions,
    Inspect,
    RateEntry,
    Rates,
    ReplyHeader,
    SampleHeader,
    Texts,
    Use,
    Watch,
    definitions_json,
    rates_json,
    read_page_message,
    reply_frame,
    sample_frame,
)

RATES_EXAMPLE = (
    '{"type":"rates","schema":1,"subscribing":true,"subscribed":2,"budget":{"msgs":5000,"bytes":4000000,"readers":200},'
    '"used":{"msgs":51.0,"bytes":6024},"topics":[{"topic":"/chatter","state":"counting","hz":1.0,"bytes_per_s":24,'
    '"matched":1},{"topic":"/joint_states","state":"counting","hz":50.0,"bytes_per_s":6000,"matched":1}]}'
)


def test_f304_read_page_message():
    assert read_page_message('{"type":"watch","schema":1,"topics":["/joint_states","/chatter"]}') == Watch(
        ("/joint_states", "/chatter"))
    assert read_page_message('{"type":"inspect","schema":1,"topic":"/chatter"}') == Inspect("/chatter")
    assert read_page_message('{"type":"inspect","schema":1,"topic":null}') == Inspect(None)
    assert read_page_message('{"type":"watch","schema":1,"topics":[],"later":true}') == Watch(())
    bad = [
        "x",
        "[]",
        '{"type":"hello"}',
        '{"type":"inspect","schema":2,"topic":"/a"}',
        '{"type":"inspect","schema":true,"topic":"/a"}',
        '{"type":"inspect","schema":1.0,"topic":"/a"}',
        '{"type":"inspect","schema":1}',
        '{"type":"inspect","schema":1,"topic":"chatter"}',
        '{"type":"inspect","schema":1,"topic":3}',
        json.dumps({"type": "inspect", "schema": 1, "topic": "/" + "a" * 1024}),
        '{"type":"watch","schema":1,"topics":["/a","/a"]}',
        '{"type":"watch","schema":1,"topics":"/a"}',
        '{"type":"watch","schema":1,"topics":["/a",null]}',
        json.dumps({"type": "watch", "schema": 1, "topics": [f"/t{i}" for i in range(1001)]}),
        json.dumps({"type": "watch", "schema": 1, "topics": [], "pad": "p" * 300 * 1024}),
        "[" * 100000,
    ]
    for text in bad:
        assert read_page_message(text) is None, text[:80]
    assert read_page_message(json.dumps({"type": "watch", "schema": 1, "topics": [f"/t{i}" for i in range(1000)]}))


def test_f1043_read_a_define():
    assert read_page_message('{"type":"define","schema":1,"ros_type":"a/srv/B"}') == Define("a/srv/B")
    for bad in ('{"type":"define","schema":1}', '{"type":"define","schema":2,"ros_type":"a/srv/B"}',
                '{"type":"define","schema":1,"ros_type":""}', '{"type":"define","schema":1,"ros_type":["a/srv/B"]}',
                json.dumps({"type": "define", "schema": 1, "ros_type": "a" * 1025})):
        assert read_page_message(bad) is None, bad[:60]


def test_f305_server_messages(fixtures_dir):
    rates = Rates(
        subscribing=True,
        subscribed=2,
        budget=Budget(msgs=5000, bytes=4000000, readers=200),
        used=Use(msgs=51.0, bytes=6024),
        topics=(
            RateEntry("/chatter", "counting", 1.0, 24, 1),
            RateEntry("/joint_states", "counting", 50.0, 6000, 1),
        ),
    )
    assert rates_json(rates) == RATES_EXAMPLE
    unrounded = Rates(True, 1, Budget(5000, 4000000, 200), Use(10.04, 240.4),
                      (RateEntry("/a", "counting", 9.94, 239.6, 1), RateEntry("/b", "waiting", None, None, None)))
    assert json.loads(rates_json(unrounded))["topics"] == [
        {"topic": "/a", "state": "counting", "hz": 9.9, "bytes_per_s": 240, "matched": 1},
        {"topic": "/b", "state": "waiting", "hz": None, "bytes_per_s": None, "matched": None},
    ]
    assert json.loads(rates_json(unrounded))["used"] == {"msgs": 10.0, "bytes": 240}

    string = "string data\n"
    text = definitions_json(Definitions("std_msgs/msg/String", "/opt/share", (("std_msgs/msg/String", string),)))
    assert text == ('{"type":"definitions","schema":2,"ros_type":"std_msgs/msg/String","source":"/opt/share",'
                    '"texts":{"std_msgs/msg/String":"string data\\n"},"announced":false,"others":[]}')
    missing = json.loads(definitions_json(Definitions("pkg/msg/Missing", None, ())))
    assert list(missing) == ["type", "schema", "ros_type", "source", "texts", "announced", "others"]
    more = Definitions("std_msgs/msg/String", "/a", (("std_msgs/msg/String", string),),
                       others=(Texts("/b", (("std_msgs/msg/String", "int32 data\n"),)),))
    assert json.loads(definitions_json(more))["others"] == [
        {"source": "/b", "texts": {"std_msgs/msg/String": "int32 data\n"}}]
    assert (missing["source"], missing["texts"]) == (None, {})

    data = (fixtures_dir / "samples" / "chatter-0.cdr").read_bytes()
    header = SampleHeader("/chatter", "std_msgs/msg/String",
                          "RIHS01_df668c740482bbd48fb39d76a70dfd4bd59db1288021743503259e948f6b1a18", 7, len(data))
    frame = sample_frame(header, data)
    (length,) = struct.unpack(">I", frame[:4])
    parsed = json.loads(frame[4:4 + length].decode("utf-8"))
    assert list(parsed) == ["type", "schema", "topic", "ros_type", "type_hash", "received", "size", "sent", "seen"]
    assert (parsed["type"], parsed["schema"]) == ("sample", 2)
    assert SampleHeader(**{k: v for k, v in parsed.items() if k not in ("type", "schema")}) == header
    assert frame[4 + length:] == data
    assert b" " not in frame[4:4 + length]


START_EXAMPLE = (
    '{"type":"start","schema":1,"address":null,"shell":"dds:0","interfaces":[{"name":"eno1","physical":true},'
    '{"name":"lo","physical":false},{"name":"docker0","physical":false}],"scan":true,"scan_seconds":10,'
    '"version":"0.4.0"}'
)
REFUSED_EXAMPLE = (
    '{"type":"refused","schema":1,"address":"0:lo","reason":"busy","held_by":"dds:0:eno1",'
    '"text":"domain 0 is open as dds:0:eno1 in another page"}'
)


def test_f409_start_and_refused_messages():
    from roslurk.messages import Interface, Refused, Start, refused_json, start_json

    interfaces = (Interface("eno1", True), Interface("lo", False), Interface("docker0", False))
    assert start_json(Start(None, "dds:0", interfaces, True, 10, "0.4.0")) == START_EXAMPLE
    busy = Refused("0:lo", "busy", "dds:0:eno1", "domain 0 is open as dds:0:eno1 in another page")
    assert refused_json(busy) == REFUSED_EXAMPLE
    long = json.loads(refused_json(Refused("x" * 300, "bad_address", None, "bad address")))
    assert long["address"] == "x" * 200 and long["held_by"] is None


# Every message type roslurk writes: the snapshot, the server's messages to the page, the commands' documents, and
# the lines of a recording.
WRITTEN = {
    "snapshot", "rates", "definitions", "sample", "reply", "start", "refused", "summary", "selection", "scan", "graph",
    "paths", "changes", "doctor", "history", "stale", "recording", "frame", "scan_failed", "tf",
}


def test_f801_one_version_per_message_type(small):
    import pytest

    from roslurk.messages import READS, SCHEMAS, message
    from roslurk.model import from_wire, to_wire

    assert set(SCHEMAS) == WRITTEN and {kind: n for kind, n in SCHEMAS.items() if n != 1} == {
        "snapshot": 2, "definitions": 2, "scan": 2, "sample": 2}
    assert set(READS) == {"snapshot", "inspect", "watch", "define", "call", "frame", "recording", "tf_view"}
    assert {kind: versions for kind, versions in READS.items() if versions != frozenset({1})} == {
        "snapshot": frozenset({1, 2})}
    assert json.loads(message("doctor"))["schema"] == SCHEMAS["doctor"]
    with pytest.raises(KeyError):
        message("nosuch")
    with pytest.raises(ValueError, match=r"^schema is 3; roslurk reads schema 1, 2$"):
        from_wire(to_wire(small).replace('"schema":2', '"schema":3', 1))
    assert read_page_message('{"type":"inspect","schema":2,"topic":null}') is None


def test_f958_an_address_error_echoes_200_characters_and_a_refusal_text_holds_400():
    import pytest

    from roslurk.address import parse_address
    from roslurk.messages import Refused, refused_json

    for text in ("x" * 5000, "dds:" + "9" * 5000, "abc" * 2000 + ":1"):
        with pytest.raises(ValueError) as error:
            parse_address(text)
        message = str(error.value)
        assert text[:200] in message and text[:201] not in message and len(message) < 500, message[:80]
    body = json.loads(refused_json(Refused("x" * 5000, "bad_address", None, "y" * 5000)))
    assert (len(body["address"]), body["text"]) == (200, "y" * 400)


def test_f1144_read_a_call():
    request = b"\x00\x01\x00\x00" + bytes(16)
    text = {"type": "call", "schema": 1, "id": 7, "service": "/add", "ros_type": "a/srv/B",
            "request": base64.b64encode(request).decode()}
    assert read_page_message(json.dumps(text)) == Call(7, "/add", "a/srv/B", request)
    assert read_page_message(json.dumps({**text, "id": 0, "later": 1})) == Call(0, "/add", "a/srv/B", request)
    assert read_page_message(json.dumps({**text, "id": 2**31 - 1})).id == 2**31 - 1
    full = base64.b64encode(bytes(CALL_MAX)).decode()
    assert len(read_page_message(json.dumps({**text, "request": full})).request) == CALL_MAX
    bad = [{**text, "schema": 2}, {**text, "id": True}, {**text, "id": -1}, {**text, "id": 2**31}, {**text, "id": 1.0},
           {**text, "id": "7"}, {**text, "service": "add"}, {**text, "service": None}, {**text, "ros_type": ""},
           {**text, "ros_type": "a" * 1025}, {**text, "request": "not base64!"}, {**text, "request": 5},
           {**text, "request": text["request"] + "\n"}, {**text, "request": base64.b64encode(bytes(CALL_MAX + 1)).decode()},
           {k: v for k, v in text.items() if k != "request"}, {k: v for k, v in text.items() if k != "id"}]
    for message in bad:
        assert read_page_message(json.dumps(message)) is None, str(message)[:80]


def test_f1144_a_reply_frame_is_laid_out_as_a_sample_frame():
    data = b"\x00\x01\x00\x00" + struct.pack("<q", 42)
    header = ReplyHeader(7, "/add_two_ints", "example_interfaces/srv/AddTwoInts_Response", None, None, True, 0.0214, 12)
    frame = reply_frame(header, data)
    (length,) = struct.unpack(">I", frame[:4])
    assert frame[4:4 + length].decode() == (
        '{"type":"reply","schema":1,"id":7,"service":"/add_two_ints",'
        '"ros_type":"example_interfaces/srv/AddTwoInts_Response","type_hash":null,"error":null,"matched":true,'
        '"seconds":0.021,"size":12}')
    assert frame[4 + length:] == data
    failed = reply_frame(ReplyHeader(8, "/add", "a/srv/B_Response", None, "/add has no server", False, 0.0, 0), b"")
    assert json.loads(failed[4:])["error"] == "/add has no server"


def test_f1204_a_sample_header_carries_the_send_time_and_the_take_time_to_the_microsecond():
    from roslurk.messages import SampleHeader, sample_frame

    header = SampleHeader("/s", "action_msgs/msg/GoalStatusArray", None, 1, 8, 1796502842.2582041234, 1796502850.5)
    frame = sample_frame(header, bytes(8))
    (length,) = struct.unpack(">I", frame[:4])
    parsed = json.loads(frame[4:4 + length])
    assert (parsed["schema"], parsed["sent"], parsed["seen"]) == (2, 1796502842.258204, 1796502850.5)
    unknown = json.loads(sample_frame(SampleHeader("/s", "t/msg/T", None, 1, 0, None, 3.0), b"")[4:])
    assert (unknown["sent"], unknown["seen"]) == (None, 3.0)


TF_EXAMPLE = (
    '{"type":"tf","schema":1,"at":1765263372.1,"state":"counting","topics":[{"name":"/tf","tree":"/","state":"counting",'
    '"latched":false}],"trees":[{"name":"/","roots":["odom"],"transforms":[{"parent":"odom","child":"base_footprint",'
    '"topic":"/tf","static":false,"stamp":1765263372.08,"seen":1765263372.09,"sent":1765263372.081,"age":0.01,'
    '"delay":0.001,"xyz":[1.2,0.4,0.0],"q":[0.0,0.0,0.382683,0.92388],"writers":[{"endpoint":'
    '"010f0000000000040000000000000103","hz":50.0,"last":1765263372.09}]}]}],"findings":[],"undecoded":0,"refused":0,'
    '"dropped":0}'
)


def test_f1247_tf_json_writes_the_example_and_the_delay_and_rate_rules():
    from roslurk.messages import TfTopic, tf_json
    from roslurk.observer import TapSample
    from roslurk.tf import FrameTree, tf_findings
    from tests.test_tf import cdr

    ekf = "010f0000000000040000000000000103"
    odom = ("odom", "base_footprint", 1765263372.08, (1.2, 0.4, 0.0), (0.0, 0.0, 0.382683, 0.92388))
    tree = FrameTree()
    tree.fold("/tf", TapSample(cdr([odom]), 1765263372.061, 1765263372.07, ekf), [ekf])
    tree.fold("/tf", TapSample(cdr([odom]), 1765263372.081, 1765263372.09, ekf), [ekf])
    topics = (TfTopic("/tf", "/", "counting", False),)
    now = 1765263372.1
    assert tf_json(tree, now, topics, [], "waiting") == TF_EXAMPLE
    assert tf_findings(tree, now) == ()

    # A static transform and one with no send time have no delay; a writer under two samples has no rate.
    laser = ("base_link", "laser", 1765263370.0, (0.1, 0.0, 0.2), (0.0, 0.0, 0.0, 1.0))
    tree.fold("/tf_static", TapSample(cdr([laser]), 1765263370.5, 1765263371.0, ekf), [ekf])
    tree.fold("/tf", TapSample(cdr([("odom", "x", 1.0, (0, 0, 0), (0, 0, 0, 1))]), None, 1765263372.0, None), [])
    message = json.loads(tf_json(tree, now, topics, [], "waiting"))
    by_child = {t["child"]: t for t in message["trees"][0]["transforms"]}
    assert [t["child"] for t in message["trees"][0]["transforms"]] == ["laser", "base_footprint", "x"]
    assert by_child["laser"]["delay"] is None and by_child["laser"]["static"] is True
    assert by_child["x"]["delay"] is None and by_child["x"]["sent"] is None
    assert by_child["laser"]["writers"] == [{"endpoint": ekf, "hz": None, "last": 1765263371.0}]
    assert by_child["x"]["writers"] == [{"endpoint": None, "hz": None, "last": 1765263372.0}]
    assert message["trees"][0]["roots"] == ["odom", "base_link"]

    # Before a sample: the state the server gives, `no_topic` with no TF topic; a finding as the doctor writes one.
    empty = FrameTree()
    assert json.loads(tf_json(empty, now, topics, [], "waiting"))["state"] == "waiting"
    assert json.loads(tf_json(empty, now, (), [], "waiting"))["state"] == "no_topic"
    assert json.loads(tf_json(empty, now, topics, [], "off"))["state"] == "off"
    assert json.loads(tf_json(empty, now, (), [], "replay"))["state"] == "replay"
    stale = [(f, "no sample for 9.0 s") for f in tf_findings(tree, now + 9) if f.check == "tf-stale"]
    (finding,) = json.loads(tf_json(tree, now + 9, topics, stale, "waiting"))["findings"]
    assert finding == {"check": "tf-stale", "severity": "warning", "subject": "odom → base_footprint", "related": [],
                       "writers": [ekf], "readers": [], "participants": [], "detail": "no sample for 9.0 s"}


def test_f1248_read_a_tf_view():
    from roslurk.messages import TfView

    assert read_page_message('{"type":"tf_view","schema":1,"open":true}') == TfView(True)
    assert read_page_message('{"type":"tf_view","schema":1,"open":false}') == TfView(False)
    for value in ("1", '"true"', "null"):
        assert read_page_message(f'{{"type":"tf_view","schema":1,"open":{value}}}') is None
    assert read_page_message('{"type":"tf_view","schema":1}') is None
    assert read_page_message('{"type":"tf_view","schema":2,"open":true}') is None
