import functools
import ipaddress
import itertools
import json
import logging
import queue
import socket
import sys
import threading
import time
import types
from collections import deque

import pytest
import zenoh

from roslurk import sources, zenoh_observer
from roslurk.address import parse_address
from roslurk.assemble import assemble
from roslurk.labels import process_label
from roslurk.model import Source
from roslurk.observer import TapSpec
from roslurk.zenoh_observer import (
    RETRY_SECONDS, Token, ZenohObserver, admin_links, parse_token, process_facts, session_config, session_entries,
    token_graph, token_qos,
)
from tests.helpers import FIXTURES
from tools.write_fixtures import zenoh_scale_keys

KEYS = (FIXTURES / "zenoh_tokens.txt").read_text().split()
TALKER = "5" * 32  # the fixture's zid of /talker; tools/write_fixtures numbers the processes by node name
CHATTER = ("@ros2_lv/71/d550b29a1a40f3cd973f8b175f7fb20c/0/11/MP/%/%/talker/%chatter/std_msgs::msg::dds_::String_/"
           "RIHS01_df668c740482bbd48fb39d76a70dfd4bd59db1288021743503259e948f6b1a18/::,7:,:,:,,")
FACTS_KEYS = [
    "@ros2_lv/71/7cd00a2d1f9074376305f69a7771d91/0/0/NN/%/%/listener",
    CHATTER,
    "@ros2_lv/71/9adb00000000000000000000000d5b9/0/11/MP/%/%ns1%deep/talker2/%ns1%deep%chat%ter/"
    "std_msgs::msg::dds_::String_/RIHS01_df66/::,7:,:,:,,",
    "@ros2_lv/71/f2e60000000000000000000000001658/0/11/SS/%/%/add_two_ints_server/%add_two_ints/"
    "example_interfaces::srv::dds_::AddTwoInts_/RIHS01_e118/::,10:,:,:,,",
    "@ros2_lv/71/be4b000000000000000000000000f017/0/11/SS/%/%/fibonacci_action_server/%fibonacci%_action%send_goal/"
    "action_tutorials_interfaces::action::dds_::Fibonacci_SendGoal_/RIHS01_a060/::,10:,:,:,,",
    "@ros2_lv/71/be4b000000000000000000000000f017/0/14/MP/%/%/fibonacci_action_server/%fibonacci%_action%feedback/"
    "action_tutorials_interfaces::action::dds_::Fibonacci_FeedbackMessage_/RIHS01_50fc/::,10:,:,:,,",
]


def test_f1104_each_key_of_the_facts_reads_as_its_token():
    node, talker, deep, service, goal, feedback = map(parse_token, FACTS_KEYS)
    assert node == Token(71, "7cd00a2d1f9074376305f69a7771d91", "0", "0", "NN", "/", "listener")
    assert talker == Token(71, "d550b29a1a40f3cd973f8b175f7fb20c", "0", "11", "MP", "/", "talker", "/chatter",
                           "std_msgs::msg::dds_::String_",
                           "RIHS01_df668c740482bbd48fb39d76a70dfd4bd59db1288021743503259e948f6b1a18", "::,7:,:,:,,")
    assert (deep.namespace, deep.node_name, deep.name) == ("/ns1/deep", "talker2", "/ns1/deep/chat/ter")
    assert (service.kind, service.name, service.dds_type) == (
        "SS", "/add_two_ints", "example_interfaces::srv::dds_::AddTwoInts_")
    assert (goal.kind, goal.name) == ("SS", "/fibonacci/_action/send_goal")
    assert (feedback.kind, feedback.name) == ("MP", "/fibonacci/_action/feedback")


def _with_part(key: str, index: int, value: str) -> str:
    parts = key.split("/")
    parts[index] = value
    return "/".join(parts)


@pytest.mark.parametrize("key", [
    FACTS_KEYS[0].rsplit("/", 1)[0],  # a node key of 8 parts
    CHATTER + "/x",  # an endpoint key of 14 parts
    _with_part(CHATTER, 5, "XX"),
    _with_part(CHATTER, 1, "233"),
    _with_part(CHATTER, 1, "abc"),
    _with_part(CHATTER, 2, "1" * 33),
    _with_part(CHATTER, 2, "d550b29a1a40f3cd973f8b175f7fb20g"),
    "@ros2_lv2/" + CHATTER.split("/", 1)[1],
    _with_part(CHATTER, 9, "%%x"),  # names that hold an empty segment: `//x`, `/x/`, `/`; and one with no `/` first
    _with_part(CHATTER, 9, "%x%"),
    _with_part(CHATTER, 9, "%"),
    _with_part(CHATTER, 9, "chatter"),
])
def test_f1104_every_malformed_key_gives_none(key):
    assert parse_token(key) is None


@pytest.mark.parametrize("field, expected", [
    ("::,7:,:,:,,", ("reliable", "volatile")),
    (":1:,1000:,:10,0:,,", ("reliable", "transient_local")),
    ("2::,10:,:,:,,", ("best_effort", "volatile")),
    ("2:1:,5:,:,:,,", ("best_effort", "transient_local")),
    ("4:4:,10:,:,:,,", ("reliable", "volatile")),
    ("0:0:,10:,:,:,,", ("reliable", "volatile")),
    ("2:1", ("reliable", "volatile")),
    ("", ("reliable", "volatile")),
    (None, ("reliable", "volatile")),
])
def test_f1105_token_qos_reads_reliability_and_durability(field, expected):
    assert token_qos(field) == expected


def test_f1106_the_bench_tokens_assemble_into_its_nodes_topics_services_and_actions():
    assert len(KEYS) == 64
    facts = {TALKER: {"__Pid": "4242", "__ProcessName": "talker", "__Hostname": "fake-host"}}
    raw = token_graph([parse_token(k) for k in KEYS], facts)
    assert raw == token_graph([parse_token(k) for k in reversed(KEYS)], facts)
    assert all(("roslurk.vendor", "Zenoh") in p.properties for p in raw.participants)
    snapshot = assemble(raw, Source("zenoh", 71), 1)

    assert [n.id for n in snapshot.nodes] == [
        "/add_two_ints_server", "/fibonacci_action_server", "/listener", "/ns1/deep/talker2", "/talker"]
    topics = {t.name: t for t in snapshot.topics}
    chatter = topics["/chatter"]
    assert [(e.node, e.reliability, e.durability) for e in chatter.publishers] == [("/talker", "reliable", "volatile")]
    assert [(e.node, e.reliability, e.durability) for e in chatter.subscribers] == [
        ("/listener", "reliable", "volatile")]
    assert chatter.types == ("std_msgs/msg/String",)
    assert [e.node for e in topics["/ns1/deep/chat/ter"].publishers] == ["/ns1/deep/talker2"]
    assert {e.durability for e in topics["/rosout"].publishers} == {"transient_local"}
    services = {s.name: s for s in snapshot.services}
    assert (services["/add_two_ints"].types, services["/add_two_ints"].servers) == (
        ("example_interfaces/srv/AddTwoInts",), ("/add_two_ints_server",))
    assert [(a.name, a.types, a.servers) for a in snapshot.actions] == [
        ("/fibonacci", ("action_tutorials_interfaces/action/Fibonacci",), ("/fibonacci_action_server",))]
    by_id = {p.id: p for p in snapshot.participants}
    assert len(by_id) == 5
    assert {p.vendor for p in snapshot.participants} == {"Zenoh"}
    assert process_label(by_id[TALKER]) == "talker[4242] on fake-host"
    assert "0" + "2" * 31 in by_id  # a zid of 31 hex digits reads with a zero in front


def test_f1107_the_token_set_keeps_tokens_max_keys_and_warns_once(monkeypatch, caplog):
    monkeypatch.setattr(zenoh_observer, "TOKENS_MAX", 3)
    observer = ZenohObserver(71)
    with caplog.at_level(logging.WARNING, logger="roslurk.zenoh_observer"):
        assert observer._apply([(key, True) for key in KEYS[:5]])
        assert sorted(observer._tokens) == KEYS[:3]
        assert observer._apply([(KEYS[0], False), (KEYS[5], True)])
    assert sorted(observer._tokens) == [KEYS[1], KEYS[2], KEYS[5]]
    assert [r.getMessage() for r in caplog.records] == [
        "roslurk: more than 3 Zenoh tokens; the graph leaves out the rest"]


def test_c1107_token_graph_of_the_300_node_scenario(budget_scale):
    tokens = [parse_token(key) for key in zenoh_scale_keys()]
    assert None not in tokens
    token_graph(tokens, {})
    start = time.perf_counter()
    for _ in range(10):
        token_graph(tokens, {})
    mean_ms = (time.perf_counter() - start) * 100
    print(f"\nC1107: token_graph of {len(tokens)} tokens (300 nodes, 1000 topics): {mean_ms:.2f} ms, mean of 10")
    # A changed token set rebuilds the graph inside one 200 ms tick; a quarter of the tick is the budget.
    assert mean_ms < 50 * budget_scale


ENTRIES = (
    ("mode", '"client"'),
    ("connect/endpoints", '["tcp/127.0.0.1:17447"]'),
    ("connect/timeout_ms", "0"),
    ("scouting/multicast/enabled", "false"),
    ("transport/shared_memory/enabled", "false"),
    ("transport/unicast/open_timeout", "1000"),
)


def test_f1108_the_session_is_a_client_with_shared_memory_off_whatever_the_environment(monkeypatch):
    monkeypatch.setenv("ZENOH_CONFIG_OVERRIDE", 'mode="peer"')
    assert session_entries("127.0.0.1", 17447) == ENTRIES
    config = session_config("127.0.0.1", 17447)
    assert [(key, json.loads(config.get_json(key))) for key, _ in ENTRIES] == [
        ("mode", "client"), ("connect/endpoints", ["tcp/127.0.0.1:17447"]), ("connect/timeout_ms", 0),
        ("scouting/multicast/enabled", False), ("transport/shared_memory/enabled", False),
        ("transport/unicast/open_timeout", 1000)]


def _not_zenoh(answer: bytes | None):
    """Listen on a free loopback port that takes TCP connections and speaks no Zenoh; give its port and its socket.

    With `answer` None the port never writes; otherwise it writes `answer` to each connection, as a web server would.
    """
    listener = socket.create_server(("127.0.0.1", 0))

    def serve():
        while True:
            try:
                connection, _ = listener.accept()
            except OSError:
                return
            connection.sendall(answer)

    if answer is not None:
        threading.Thread(target=serve, daemon=True).start()
    return listener.getsockname()[1], listener


@pytest.mark.parametrize("answer", [None, b"HTTP/1.1 400 Bad Request\r\n\r\n"])
def test_f1112_a_port_that_speaks_no_zenoh_ends_the_look_within_the_open_timeout(answer, budget_scale, capsys):
    port, listener = _not_zenoh(answer)
    try:
        began = time.monotonic()
        graphs = zenoh_observer.router_graphs(("127.0.0.1", port), 1.0)
        seconds = time.monotonic() - began
    finally:
        listener.close()
    with capsys.disabled():
        kind = "answers HTTP" if answer else "stays silent"
        print(f"\nC1102: the router look on a port that {kind}: {seconds:.2f} s")
    assert graphs == {}
    # Zenoh's own open timeout is 10 s; `transport/unicast/open_timeout` cuts the handshake's wait to 1 s.
    assert seconds < 2 * budget_scale


ROUTER_ZID = "9b16"  # the zid of the router a stub session is attached to


class StubSubscriber:
    """A subscriber of the stub session: it hands out the samples a test puts into `samples`, oldest first."""

    def __init__(self, key, handler, history):
        self.key, self.handler, self.history = key, handler, history
        self.samples: deque = deque()
        self.undeclared = False
        self.fail_undeclare = False  # whether `undeclare` raises `ZError`

    def try_recv(self):
        return self.samples.popleft() if self.samples else None

    def undeclare(self):
        if self.fail_undeclare:
            raise zenoh.ZError("undeclare failed")
        self.undeclared = True


class StubSession:
    """A Zenoh session that reaches no router: it records the config it opened with and each declaration."""

    def __init__(self, config, tokens=()):
        self.config = config
        self.tokens = list(tokens)  # the token keys a liveliness query answers
        self.declared: list[tuple[str, StubSubscriber | None]] = []
        self.closed = False
        # The admin records `get` answers, each with the zid of the router that answers it, and the router the
        # session is attached to.
        self.records: list[tuple[str, str | bytes]] = []
        self.router = ROUTER_ZID
        self.info = types.SimpleNamespace(routers_zid=lambda: [self.router])
        self.refuse = False  # whether `get` raises `ZError`
        self.gets: list[str] = []  # the key of each `get`
        self.queries: list[dict] = []  # each `get` that carries a payload: its key, timeout and options
        self.answer = lambda query: []  # the replies such a `get` gives
        self.tried: list[str] = []  # the key of each `declare_subscriber`, also of one that raised
        self.refuse_liveliness = False  # whether the liveliness `declare_subscriber` raises `ZError`

    def get(self, key, timeout=None, **options):
        if options:  # only a service call sends a payload
            self.queries.append(query := {"key": key, "timeout": timeout, **options})
            return self.answer(query)
        self.gets.append(key)
        if self.refuse:
            raise zenoh.ZError("query failed")
        return [types.SimpleNamespace(ok=types.SimpleNamespace(
            key_expr=f"@/{zid}/router", payload=zenoh.ZBytes(r.encode() if isinstance(r, str) else r)))
            for zid, r in self.records]

    def liveliness(self):
        session = self

        class Liveliness:
            def declare_subscriber(self, key, handler=None, history=None):
                if session.refuse_liveliness:
                    raise zenoh.ZError("session closed")
                subscriber = StubSubscriber(key, handler, history)
                session.declared.append(("liveliness subscriber", subscriber))
                return subscriber

            def declare_token(self, *args, **kwargs):
                session.declared.append(("token", None))

            def get(self, key, timeout=None):
                session.gets.append(key)
                return [types.SimpleNamespace(ok=types.SimpleNamespace(key_expr=k)) for k in session.tokens]

        return Liveliness()

    def declare_subscriber(self, key, handler=None):
        self.tried.append(key)
        zenoh.KeyExpr(key)  # raises ZError for a key Zenoh refuses, such as one with an empty chunk
        subscriber = StubSubscriber(key, handler, None)
        self.declared.append(("subscriber", subscriber))
        return subscriber

    def declare_publisher(self, *args, **kwargs):
        self.declared.append(("publisher", None))

    def declare_queryable(self, *args, **kwargs):
        self.declared.append(("queryable", None))

    def put(self, *args, **kwargs):
        self.declared.append(("put", None))

    def close(self):
        self.closed = True


@pytest.fixture
def stub_zenoh(monkeypatch):
    """Put a stub `zenoh` module in place of the real one: its `open` fails `failures` times, then gives a stub session.

    The first `liveliness_failures` sessions refuse their liveliness subscriber.

    `zenoh_observer` imports `zenoh` inside the calls that open a session, so they find the stub. Each handler it
    builds is a `(kind, capacity)` pair, so a test reads which handler a declaration got.
    """
    handlers = types.SimpleNamespace(**{kind: functools.partial(lambda kind, size: (kind, size), kind)
                                        for kind in ("RingChannel", "FifoChannel")})
    stub = types.SimpleNamespace(Config=zenoh.Config, ZError=zenoh.ZError, SampleKind=zenoh.SampleKind,
                                 handlers=handlers, failures=0, liveliness_failures=0, opened=0, sessions=[],
                                 tokens=[])

    def open_session(config):
        stub.opened += 1
        if stub.failures:
            stub.failures -= 1
            raise zenoh.ZError("Unable to connect to any of [tcp/127.0.0.1:17447]")
        stub.sessions.append(session := StubSession(config, stub.tokens))
        session.refuse_liveliness = len(stub.sessions) <= stub.liveliness_failures
        return session

    stub.open = open_session
    monkeypatch.setitem(sys.modules, "zenoh", stub)
    return stub


def _wait(predicate, timeout=2.0):
    deadline = time.monotonic() + timeout
    while not predicate():
        assert time.monotonic() < deadline, "timed out"
        time.sleep(0.005)


def _sample(key, kind=zenoh.SampleKind.PUT):
    return types.SimpleNamespace(key_expr=key, kind=kind, payload=b"")


def test_f1109_open_observer_reads_the_tokens_of_its_domain_and_declares_nothing(stub_zenoh, monkeypatch):
    monkeypatch.setattr(zenoh_observer, "TICK_SECONDS", 0.01)
    observer = sources.open_observer(parse_address("zenoh:71:127.0.0.1:17447"), {})
    assert isinstance(observer, ZenohObserver)
    assert (observer.source, observer.router) == (Source("zenoh", 71), ("127.0.0.1", 17447))
    delivered: queue.SimpleQueue = queue.SimpleQueue()
    observer.start(delivered.put)
    _wait(lambda: stub_zenoh.sessions and stub_zenoh.sessions[0].declared)
    session = stub_zenoh.sessions[0]
    (kind, subscriber), = session.declared
    assert (kind, subscriber.key, subscriber.history) == ("liveliness subscriber", "@ros2_lv/71/**", True)
    assert [(key, session.config.get_json(key)) for key, _ in ENTRIES] == list(ENTRIES)

    subscriber.samples.extend(_sample(key) for key in KEYS)
    first = assemble(delivered.get(timeout=2), observer.source, 1)
    assert len(first.nodes) == 5
    listener = next(key for key in KEYS if key.endswith("/NN/%/%/listener"))
    subscriber.samples.append(_sample(listener, zenoh.SampleKind.DELETE))
    second = assemble(delivered.get(timeout=2), observer.source, 2)
    assert "/listener" not in {n.id for n in second.nodes} and len(second.nodes) == 4
    observer.stop()
    assert [kind for kind, _ in session.declared] == ["liveliness subscriber"]
    assert subscriber.undeclared and session.closed
    assert delivered.empty()

    keys = [sources.exclusive_key(parse_address(text)) for text in ("zenoh:80", "zenoh:80:robot-pc", "dds:80")]
    assert keys == ["zenoh:80", "zenoh:80:robot-pc", 80]


def _liveliness(stub, index: int) -> StubSubscriber:
    """Wait for session `index` of the stub to declare its liveliness subscriber, and give that subscriber."""
    _wait(lambda: len(stub.sessions) > index and stub.sessions[index].declared)
    return stub.sessions[index].declared[0][1]


def test_f1109_a_restarted_observer_forgets_the_tokens_of_its_last_session(stub_zenoh, monkeypatch):
    monkeypatch.setattr(zenoh_observer, "TICK_SECONDS", 0.01)
    observer = ZenohObserver(71, ("127.0.0.1", 17447))
    delivered: queue.SimpleQueue = queue.SimpleQueue()
    observer.start(delivered.put)
    _liveliness(stub_zenoh, 0).samples.extend(_sample(key) for key in KEYS)
    assert len(assemble(delivered.get(timeout=2), observer.source, 1).nodes) == 5
    observer.stop()

    observer.start(delivered.put)
    listener = next(key for key in KEYS if key.endswith("/NN/%/%/listener"))
    _liveliness(stub_zenoh, 1).samples.append(_sample(listener))
    snapshot = assemble(delivered.get(timeout=2), observer.source, 2)
    observer.stop()
    assert [n.id for n in snapshot.nodes] == ["/listener"] and len(snapshot.participants) == 1


def test_f1109_a_tick_drains_at_most_tokens_max_samples(stub_zenoh, monkeypatch):
    monkeypatch.setattr(zenoh_observer, "TICK_SECONDS", 0.01)
    observer = ZenohObserver(71, ("127.0.0.1", 17447))
    served = [0]  # samples handed out
    delivered: queue.SimpleQueue = queue.SimpleQueue()
    observer.start(lambda graph: delivered.put(served[0]))
    samples = itertools.cycle([_sample(key) for key in KEYS])

    def endless():  # a sender that outpaces every drain: the FIFO is never empty
        served[0] += 1
        return next(samples)

    _liveliness(stub_zenoh, 0).try_recv = endless
    try:
        assert delivered.get(timeout=2) == zenoh_observer.TOKENS_MAX
    finally:
        observer.stop()


class Clock(threading.Event):
    """A stop event whose waits pass at once: it records each timeout, so a test reads the waits it would have made."""

    def __init__(self):
        super().__init__()
        self.waits: list[float | None] = []

    def wait(self, timeout=None):
        self.waits.append(timeout)
        return super().wait(0.001)


def test_f1110_start_never_waits_for_a_router_and_open_is_retried(stub_zenoh):
    stub_zenoh.failures = 2
    observer = ZenohObserver(71, ("127.0.0.1", 17447))
    observer._stop = clock = Clock()
    began = time.monotonic()
    observer.start(lambda graph: None)
    assert time.monotonic() - began < 0.1
    _wait(lambda: observer.answered)
    assert stub_zenoh.opened == 3
    assert clock.waits[:2] == [RETRY_SECONDS, RETRY_SECONDS]
    observer.stop()
    assert stub_zenoh.sessions[0].closed


def test_f1110_a_stop_during_a_retry_wait_ends_the_thread_at_once(stub_zenoh):
    stub_zenoh.failures = 1000
    observer = ZenohObserver(71, ("127.0.0.1", 17447))
    observer.start(lambda graph: None)
    _wait(lambda: stub_zenoh.opened == 1)
    time.sleep(0.05)  # the thread waits RETRY_SECONDS before its second try
    began = time.monotonic()
    observer.stop()
    assert time.monotonic() - began < 0.2
    assert not observer.answered and stub_zenoh.sessions == []


def test_f1110_a_session_that_fails_after_it_opened_is_closed_and_another_opened(stub_zenoh, monkeypatch):
    monkeypatch.setattr(zenoh_observer, "TICK_SECONDS", 0.01)
    stub_zenoh.liveliness_failures = 1
    observer = ZenohObserver(71, ("127.0.0.1", 17447))
    observer._stop = clock = Clock()
    delivered: queue.SimpleQueue = queue.SimpleQueue()
    observer.start(delivered.put)
    try:
        _liveliness(stub_zenoh, 1).samples.extend(_sample(key) for key in KEYS)
        assert len(assemble(delivered.get(timeout=2), observer.source, 1).nodes) == 5
    finally:
        observer.stop()
    assert stub_zenoh.opened == 2 and stub_zenoh.sessions[0].closed and stub_zenoh.sessions[1].closed
    assert RETRY_SECONDS in clock.waits


def test_f1110_a_start_after_a_stop_that_gave_up_waiting_ends_the_earlier_thread(stub_zenoh, monkeypatch):
    monkeypatch.setattr(zenoh_observer, "TICK_SECONDS", 0.01)
    monkeypatch.setattr(zenoh_observer, "TAP_SECONDS", 0.01)
    observer = ZenohObserver(71, ("127.0.0.1", 17447))
    observer.set_taps({"/chatter": TapSpec("std_msgs/msg/String")})
    release, held = threading.Event(), []

    def stuck(graph):  # holds the first thread past the 2 s that `stop` waits
        held.append(graph)
        release.wait()

    observer.start(stuck)
    _liveliness(stub_zenoh, 0).samples.extend(_sample(key) for key in KEYS)
    _wait(lambda: held and _taps(stub_zenoh.sessions[0]))
    observer.stop()
    delivered: queue.SimpleQueue = queue.SimpleQueue()
    observer.start(delivered.put)
    try:
        _liveliness(stub_zenoh, 1).samples.extend(_sample(key) for key in KEYS)
        delivered.get(timeout=2)
        release.set()
        _wait(lambda: stub_zenoh.sessions[0].closed)  # the first thread ends at its next wait
        _wait(lambda: _taps(stub_zenoh.sessions[1]))
        time.sleep(0.05)
        (tap,) = _taps(stub_zenoh.sessions[1])
        assert len(held) == 1 and _taps(stub_zenoh.sessions[0])[0].undeclared and not tap.undeclared
        assert list(observer.tap_report().taps) == ["/chatter"]
    finally:
        observer.stop()
    assert tap.undeclared and stub_zenoh.sessions[1].closed


STRING_HASH = "RIHS01_df668c740482bbd48fb39d76a70dfd4bd59db1288021743503259e948f6b1a18"


def _tapped(stub_zenoh, monkeypatch) -> tuple[ZenohObserver, StubSession]:
    """Start an observer on the stub with the F1106 tokens delivered, its tick and tap poll every 10 ms."""
    monkeypatch.setattr(zenoh_observer, "TICK_SECONDS", 0.01)
    monkeypatch.setattr(zenoh_observer, "TAP_SECONDS", 0.01)
    observer = ZenohObserver(71, ("127.0.0.1", 17447))
    delivered: queue.SimpleQueue = queue.SimpleQueue()
    observer.start(delivered.put)
    _liveliness(stub_zenoh, 0).samples.extend(_sample(key) for key in KEYS)
    delivered.get(timeout=2)
    return observer, stub_zenoh.sessions[0]


def _taps(session: StubSession) -> list[StubSubscriber]:
    return [subscriber for kind, subscriber in session.declared if kind == "subscriber"]


def test_f1113_a_tap_reads_its_topic_through_one_plain_subscriber_while_named(stub_zenoh, monkeypatch):
    observer, session = _tapped(stub_zenoh, monkeypatch)
    try:
        observer.set_taps({"/chatter": TapSpec("std_msgs/msg/String")})
        _wait(lambda: _taps(session))
        (tap,) = _taps(session)
        assert tap.key == "71/chatter/std_msgs::msg::dds_::String_/*"
        payloads = [b"\x00\x01\x00\x00" + bytes([n]) * 14 for n in (1, 2, 3)]  # 18 bytes each, CDR header first
        tap.samples.extend(types.SimpleNamespace(payload=zenoh.ZBytes(p), attachment=None) for p in payloads)
        _wait(lambda: observer.tap_report().taps["/chatter"].received == 3)
        report = observer.tap_report()
        state = report.taps["/chatter"]
        assert (state.matched, state.type_hashes, state.mean_size) == (1, (STRING_HASH,), 18)
        assert report.newest["/chatter"][:3] == (3, payloads[2], None)

        observer.set_taps({"/add_two_ints": TapSpec("example_interfaces/srv/AddTwoInts_Request")})
        _wait(lambda: tap.undeclared)
        observer.set_taps({})
        time.sleep(0.05)
        assert _taps(session) == [tap] and observer.tap_report().taps == {}
    finally:
        observer.stop()
    assert [kind for kind, _ in session.declared] == ["liveliness subscriber", "subscriber"]
    assert session.closed


def test_f1114_each_tap_hands_its_samples_to_a_ring_and_none_to_a_callback(stub_zenoh, monkeypatch):
    observer, session = _tapped(stub_zenoh, monkeypatch)
    try:
        observer.set_taps({"/chatter": TapSpec("std_msgs/msg/String"), "/camera": TapSpec("sensor_msgs/msg/Image")})
        _wait(lambda: len(_taps(session)) == 2)
    finally:
        observer.stop()
    assert {s.key: s.handler for s in _taps(session)} == {
        "71/chatter/std_msgs::msg::dds_::String_/*": ("RingChannel", 1000),
        "71/camera/sensor_msgs::msg::dds_::Image_/*": ("RingChannel", 4)}
    # A Python function as the handler would make Zenoh call it on its own receive thread.
    assert all(isinstance(s.handler, tuple) for _, s in session.declared)
    assert all(s.undeclared for s in _taps(session))


def test_f1113_a_topic_whose_tap_cannot_be_declared_stops_no_other_tap(stub_zenoh, monkeypatch, caplog):
    observer, session = _tapped(stub_zenoh, monkeypatch)
    try:
        with caplog.at_level(logging.WARNING, logger="roslurk.zenoh_observer"):
            observer.set_taps({"//x": TapSpec("std_msgs/msg/String"), "/zzz": TapSpec("std_msgs/msg/String")})
            _wait(lambda: _taps(session))
            time.sleep(0.1)  # ten more polls
        (tap,) = _taps(session)
        assert tap.key == "71/zzz/std_msgs::msg::dds_::String_/*"
        tap.samples.append(types.SimpleNamespace(payload=zenoh.ZBytes(b"\x00\x01\x00\x00"), attachment=None))
        _wait(lambda: observer.tap_report().taps["/zzz"].received == 1)
    finally:
        observer.stop()
    assert session.tried.count("71//x/std_msgs::msg::dds_::String_/*") == 1  # not tried again on each poll
    assert [r.getMessage() for r in caplog.records] == [
        "roslurk: no tap on //x: Invalid Key Expr `71//x/std_msgs::msg::dds_::String_/*`: empty chunks are forbidden, "
        "as well as leading and trailing slashes at " + caplog.records[0].getMessage().rpartition(" at ")[2]]


def test_f1113_an_undeclare_that_fails_leaves_no_other_tap_declared(stub_zenoh, monkeypatch):
    observer, session = _tapped(stub_zenoh, monkeypatch)
    string = TapSpec("std_msgs/msg/String")
    try:
        observer.set_taps({"/a": string, "/b": string, "/c": string, "/d": string})
        _wait(lambda: len(_taps(session)) == 4)
        a, b, c, d = _taps(session)
        a.fail_undeclare = c.fail_undeclare = True
        observer.set_taps({"/c": string, "/d": string})
        _wait(lambda: b.undeclared)
    finally:
        observer.stop()
    assert (a.undeclared, b.undeclared, c.undeclared, d.undeclared) == (False, True, False, True)
    assert session.closed


def _session(peer: str, *links: dict) -> dict:
    return {"peer": peer, "whatami": "peer", "links": list(links)}


def _record(*sessions: dict) -> str:
    return json.dumps({"zid": "9b16", "version": "v1.9.0", "sessions": list(sessions)})


def test_f1115_admin_links_reads_each_sessions_first_ipv4_tcp_link():
    bench = [_session(zid, {"src": "tcp/127.0.0.1:17447", "dst": f"tcp/127.0.0.1:{port}"})
             for zid, port in (("edd8d6f0bb92d75ec16791825012f61f", 53310), ("61bf4bf3d0acd73729b08b44d05a57ff", 53284),
                               ("bc3eedf4e040c460e8b6523fed6100a9", 53298))]
    record = _record(
        *bench,
        _session("aa", {"src": "tcp/[::ffff:127.0.0.1]:7447", "dst": "tcp/[::ffff:127.0.0.1]:41432"}),
        _session("bb", {"src": "tcp/[fe80::1]:7447", "dst": "tcp/[fe80::1]:7447"}),
        _session("cc", {"src": "udp/127.0.0.1:7447", "dst": "udp/127.0.0.1:5000"}),
        _session("dd"),
        _session("ee", {"dst": "udp/127.0.0.1:5000"}, {"src": "tcp/10.0.0.1:7447", "dst": "tcp/10.0.0.9:5001"}),
        _session("ff", {"dst": "tcp/127.0.0.1:5002"}),  # no router end
    )
    assert admin_links(record) == {
        "edd8d6f0bb92d75ec16791825012f61f": (("127.0.0.1", 53310), ("127.0.0.1", 17447)),
        "61bf4bf3d0acd73729b08b44d05a57ff": (("127.0.0.1", 53284), ("127.0.0.1", 17447)),
        "bc3eedf4e040c460e8b6523fed6100a9": (("127.0.0.1", 53298), ("127.0.0.1", 17447)),
        "aa": (("127.0.0.1", 41432), ("127.0.0.1", 7447)),
        "ee": (("10.0.0.9", 5001), ("10.0.0.1", 7447)),
    }
    assert admin_links("not json") == {} and admin_links("[1]") == {}
    assert admin_links("[" * 100_000 + "]" * 100_000) == {}  # deeper than Python's parser goes


BENCH_END, STACK_END = ("127.0.0.1", 17447), ("127.0.0.1", 7447)  # the router's end of a link
LINKS = {
    "a": (("127.0.0.1", 52714), BENCH_END),  # a bench process of this user
    "b": (("127.0.0.1", 41432), STACK_END),  # a root process of the owner's stack
    "c": (("10.0.0.9", 5000), ("10.0.0.1", 7447)),
    "d": (("172.17.0.1", 40001), ("172.17.0.1", 7447)),  # an address this host also has, on docker0
    "e": (("127.0.0.1", 40000), STACK_END),  # a socket this host's table does not hold
}
SOCKETS = {
    (("127.0.0.1", 52714), BENCH_END): ("talker", 4242),
    (("127.0.0.1", 41432), STACK_END): None,  # `ss` names no process of another user
    (("127.0.0.1", 40000), ("127.0.0.1", 9999)): ("firefox", 777),  # the same local port to another peer
}


def test_f1117_process_facts_claim_this_host_only_for_a_socket_of_this_hosts_table():
    assert process_facts(LINKS, SOCKETS, "127.0.0.1", "this-host") == {
        "a": {"__Hostname": "this-host", "__Pid": "4242", "__ProcessName": "talker"},
        "b": {"__Hostname": "this-host"},
        "c": {"__Hostname": "10.0.0.9"},
        "d": {"__Hostname": "172.17.0.1"},
    }
    remote = process_facts(LINKS, {}, "robot-pc", "this-host")
    assert (remote["a"], remote["b"], remote["e"], remote["d"]) == (
        {"__Hostname": "robot-pc"}, {"__Hostname": "robot-pc"}, {"__Hostname": "robot-pc"},
        {"__Hostname": "172.17.0.1"})
    assert process_facts(LINKS, SOCKETS, "localhost", "this-host")["a"]["__Pid"] == "4242"


TCP_LINE = 'ESTAB 0 0 127.0.0.1:52714 127.0.0.1:17447 users:(("talker",pid=4242,fd=48))\n'
TALKER_LINK = {"src": "tcp/127.0.0.1:17447", "dst": "tcp/127.0.0.1:52714"}  # the talker's socket in TCP_LINE


def _look(stub_zenoh, refuse: bool = False) -> tuple[dict[str, tuple], StubSession]:
    """Run an observer on a new stub session whose record names the talker's link; give each process and the session.

    Each process reads `(host, pid, process name)`, from the first delivery; a `DELETE` of one key follows it.
    """
    observer = ZenohObserver(71, ("127.0.0.1", 17447))
    delivered: queue.SimpleQueue = queue.SimpleQueue()
    index = len(stub_zenoh.sessions)
    observer.start(delivered.put)
    subscriber = _liveliness(stub_zenoh, index)
    session = stub_zenoh.sessions[-1]
    session.records, session.refuse = [(ROUTER_ZID, _record(_session(TALKER, TALKER_LINK)))], refuse
    subscriber.samples.extend(_sample(key) for key in KEYS)
    first = assemble(delivered.get(timeout=2), Source("zenoh", 71), 1)
    subscriber.samples.append(_sample(KEYS[0], zenoh.SampleKind.DELETE))
    delivered.get(timeout=2)
    observer.stop()
    return {p.id: (p.host, p.pid, p.process_name) for p in first.participants}, session


def test_f1117_the_observer_asks_the_router_once_per_new_zid_and_a_failed_look_gives_no_facts(
        stub_zenoh, monkeypatch, caplog):
    monkeypatch.setattr(zenoh_observer, "TICK_SECONDS", 0.01)
    monkeypatch.setattr(zenoh_observer.host, "read_tcp_table", lambda: TCP_LINE)
    monkeypatch.setattr(zenoh_observer.host, "read_addresses", lambda: {})
    here = socket.gethostname()
    with caplog.at_level(logging.DEBUG, logger="roslurk.zenoh_observer"):
        processes, session = _look(stub_zenoh)
        refused, _ = _look(stub_zenoh, refuse=True)
        monkeypatch.setattr(zenoh_observer.host, "read_tcp_table", lambda: None)
        no_ss, _ = _look(stub_zenoh)
    assert processes.pop(TALKER) == (here, 4242, "talker")
    assert len(processes) == 4 and set(processes.values()) == {(None, None, None)}  # the record names no other zid
    assert session.gets == ["@/*/router"]  # one look for the five new zids, none after the DELETE
    assert set(refused.values()) == {(None, None, None)}
    assert set(no_ss.values()) == {(None, None, None)}  # with no socket table nothing says the process is here
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]


def _first_processes(stub_zenoh, records) -> dict[str, tuple]:
    """Run an observer whose stub session answers `records` and give each process of its first delivery."""
    observer = ZenohObserver(71, ("127.0.0.1", 17447))
    delivered: queue.SimpleQueue = queue.SimpleQueue()
    index = len(stub_zenoh.sessions)
    observer.start(delivered.put)
    subscriber = _liveliness(stub_zenoh, index)
    stub_zenoh.sessions[-1].records = records
    subscriber.samples.extend(_sample(key) for key in KEYS)
    try:
        first = assemble(delivered.get(timeout=2), Source("zenoh", 71), 1)
    finally:
        observer.stop()
    return {p.id: (p.host, p.pid, p.process_name) for p in first.participants}


def test_f1117_only_the_attached_routers_record_and_this_hosts_sockets_name_a_process(stub_zenoh, monkeypatch):
    monkeypatch.setattr(zenoh_observer, "TICK_SECONDS", 0.01)
    fibonacci, server = "2" * 31, "1" * 32  # the fixture's zids of /fibonacci_action_server and /add_two_ints_server
    table = (TCP_LINE + 'ESTAB 0 0 127.0.0.1:40000 127.0.0.1:9999 users:(("firefox",pid=777,fd=3))\n')
    monkeypatch.setattr(zenoh_observer.host, "read_tcp_table", lambda: table)
    monkeypatch.setattr(zenoh_observer.host, "read_addresses", lambda: {
        "docker0": (ipaddress.IPv4Interface("172.17.0.1/16"),)})
    attached = _record(
        _session(TALKER, TALKER_LINK),
        _session(fibonacci, {"src": "tcp/172.17.0.1:17447", "dst": "tcp/172.17.0.1:40001"}))
    # Another router, behind the attached one, names a process of its own host by a loopback socket.
    other = _record(_session(server, {"src": "tcp/127.0.0.1:7447", "dst": "tcp/127.0.0.1:40000"}))
    processes = _first_processes(stub_zenoh, [(ROUTER_ZID, attached), ("e0e0", other)])
    assert processes[TALKER] == (socket.gethostname(), 4242, "talker")
    assert processes["0" + fibonacci] == ("172.17.0.1", None, None)
    assert processes[server] == (None, None, None)


def test_f1117_a_record_that_is_not_utf8_gives_no_facts_and_the_graph_still_comes(stub_zenoh, monkeypatch):
    monkeypatch.setattr(zenoh_observer, "TICK_SECONDS", 0.01)
    monkeypatch.setattr(zenoh_observer.host, "read_tcp_table", lambda: TCP_LINE)
    processes = _first_processes(stub_zenoh, [(ROUTER_ZID, b"\xff\xfe")])
    assert len(processes) == 5 and set(processes.values()) == {(None, None, None)}
    stub_zenoh.tokens = KEYS
    graphs = zenoh_observer.router_graphs(("127.0.0.1", 17447), 1.0)
    assert list(graphs) == [71]  # the scan's look gives its graph, not a traceback


def test_f1109_a_tick_that_fails_after_the_tokens_changed_is_tried_again(stub_zenoh, monkeypatch):
    monkeypatch.setattr(zenoh_observer, "TICK_SECONDS", 0.01)
    calls = []

    def facts(session, router_host):
        calls.append(router_host)
        if len(calls) == 1:
            raise RuntimeError("the first look fails")
        return {}

    monkeypatch.setattr(zenoh_observer, "router_facts", facts)
    processes = _first_processes(stub_zenoh, [])
    assert len(processes) == 5 and len(calls) == 2


def test_f1112_router_graphs_reads_every_domain_behind_the_router_in_one_query(stub_zenoh):
    domain_80 = [_with_part(key, 1, "80") for key in KEYS if f"/{TALKER}/" in key][:3]
    stub_zenoh.tokens = [*KEYS, *domain_80]
    graphs = zenoh_observer.router_graphs(("127.0.0.1", 17447), 1.0)
    (session,) = stub_zenoh.sessions
    assert graphs == {71: token_graph(map(parse_token, KEYS), {}), 80: token_graph(map(parse_token, domain_80), {})}
    assert session.gets == ["@ros2_lv/**", "@/*/router"] and session.closed
    assert [kind for kind, _ in session.declared] == []

    stub_zenoh.failures = 1
    assert zenoh_observer.router_graphs(("127.0.0.1", 17447), 1.0) == {}
    assert len(stub_zenoh.sessions) == 1


ADD, ADD_HASH = "example_interfaces/srv/AddTwoInts", (
    "RIHS01_e118de6bf5eeb66a2491b5bda11202e7b68f198d6f67922cf30364858239c81a")
ADD_KEY = f"71/add_two_ints/example_interfaces::srv::dds_::AddTwoInts_/{ADD_HASH}"


def _answer(payload: bytes, attachment: bytes | None):
    return types.SimpleNamespace(ok=types.SimpleNamespace(
        key_expr=ADD_KEY, payload=zenoh.ZBytes(payload),
        attachment=None if attachment is None else zenoh.ZBytes(attachment)))


def test_f1141_a_call_is_one_query_on_the_servers_key_and_its_reply_names_it(stub_zenoh, monkeypatch):
    from roslurk.calls import CallFailed, Reply

    stub_zenoh.QueryTarget, stub_zenoh.ConsolidationMode = zenoh.QueryTarget, zenoh.ConsolidationMode
    observer, session = _tapped(stub_zenoh, monkeypatch)
    request, response = b"\x00\x01\x00\x00" + bytes(16), b"\x00\x01\x00\x00" + bytes([42]) + bytes(7)
    try:
        # A reply to another caller's query, then the one that repeats this query's attachment.
        session.answer = lambda query: [_answer(b"\x00\x01\x00\x00", bytes(33)),
                                        _answer(response, query["attachment"])]
        assert observer.call("/add_two_ints", ADD, request, "query", 3.0) == Reply(response, True)
        (query,) = session.queries
        assert (query["key"], query["payload"], query["timeout"]) == (ADD_KEY, request, 3.0)
        assert (query["target"], query["consolidation"]) == (
            zenoh.QueryTarget.ALL_COMPLETE, zenoh.ConsolidationMode.NONE)
        attachment = query["attachment"]
        # rmw_zenoh reads a sequence number, a time in ns, then a 16-byte gid behind its length.
        assert len(attachment) == 33 and attachment[:8] == (1).to_bytes(8, "little") and attachment[16] == 16
        assert abs(int.from_bytes(attachment[8:16], "little") - time.time_ns()) < 5e9

        session.answer = lambda query: [_answer(response, None), types.SimpleNamespace(ok=None)]
        with pytest.raises(CallFailed, match=r"^no reply from /add_two_ints in 3 s$"):
            observer.call("/add_two_ints", ADD, request, "query", 3.0)
        with pytest.raises(CallFailed, match=r"^/nosuch has no server token$"):
            observer.call("/nosuch", ADD, request, "query", 3.0)
        assert len(session.queries) == 2  # a service with no token gets no query
    finally:
        observer.stop()
    assert [kind for kind, _ in session.declared] == ["liveliness subscriber"]
    with pytest.raises(CallFailed, match=r"^no Zenoh router answers$"):
        observer.call("/add_two_ints", ADD, request, "query", 3.0)


class StubReplies:
    """The replies of one stub `get`, handed out oldest first; once empty the channel reads closed, as a FIFO's does."""

    def __init__(self, *replies):
        self.replies = deque(replies)

    def try_recv(self):
        if not self.replies:
            raise zenoh.ZError("channel is empty and closed")
        return self.replies.popleft()


def test_f1203_a_latched_tap_declares_its_subscriber_then_queries_the_stored_sample_once(stub_zenoh, monkeypatch):
    from roslurk.zenoh_observer import attachment_time

    stub_zenoh.ReplyKeyExpr, stub_zenoh.ConsolidationMode = zenoh.ReplyKeyExpr, zenoh.ConsolidationMode
    status, kind = "/fibonacci/_action/status", "action_msgs/msg/GoalStatusArray"
    key = "71/fibonacci/_action/status/action_msgs::msg::dds_::GoalStatusArray_/*"
    stored, live = b"\x00\x01\x00\x00" + bytes(4), b"\x00\x01\x00\x00" + bytes([1]) * 4
    # rmw_zenoh's attachment: a sequence number and the write's time in ns, as little-endian int64, then the gid.
    attachment = (7).to_bytes(8, "little") + (1796502842_258204060).to_bytes(8, "little") + bytes([16]) + bytes(16)
    declared_first = []
    observer, session = _tapped(stub_zenoh, monkeypatch)
    session.answer = lambda query: declared_first.append(key in [s.key for s in _taps(session)]) or StubReplies(
        _answer(stored, attachment))
    try:
        observer.set_taps({status: TapSpec(kind, selected=True, latched=True), "/chatter": TapSpec("std_msgs/msg/String")})
        _wait(lambda: status in observer.tap_report().newest)
        before = time.time()
        report = observer.tap_report()
        assert report.newest[status][:3] == (1, stored, 1796502842_258204060 / 1e9)
        assert report.newest[status][3] <= before
        (subscriber,) = [s for s in _taps(session) if s.key == key]
        subscriber.samples.append(types.SimpleNamespace(payload=zenoh.ZBytes(live), attachment=None))
        _wait(lambda: observer.tap_report().taps[status].received == 2)
        assert observer.tap_report().newest[status][:3] == (2, live, None)
    finally:
        observer.stop()
    assert declared_first == [True]
    assert session.queries == [{"key": key + "/@adv/**", "timeout": None, "handler": ("FifoChannel", 1000),
                                "accept_replies": zenoh.ReplyKeyExpr.ANY,
                                "consolidation": zenoh.ConsolidationMode.NONE}]
    assert attachment_time(zenoh.ZBytes(attachment)) == 1796502842_258204060 / 1e9
    assert attachment_time(zenoh.ZBytes(bytes(15))) is None and attachment_time(None) is None


TF_KEYS = (  # two writers of /tf on the bench, each with the gid its samples carried there
    ("@ros2_lv/73/3304ed32aebfa834a604c62c1e134cb6/0/4/MP/%/%/_ros2cli_3015656/%tf/tf2_msgs::msg::dds_::TFMessage_/"
     "RIHS01_e369d0f05a23ae52508854b66f6aa0437f3449d652e8cbf22d5abe85d020f087/::,10:,:,:,,",
     "d46975e51bde531471b5f59dba5edff2"),
    ("@ros2_lv/73/cd6e786d21cd3587a393595f2297c03e/0/4/MP/%/%/_ros2cli_3015657/%tf/tf2_msgs::msg::dds_::TFMessage_/"
     "RIHS01_e369d0f05a23ae52508854b66f6aa0437f3449d652e8cbf22d5abe85d020f087/2:1:,10:,:,:,,",
     "7fd5779339cd63cb9aeacc98dee6d3fe"),
)


def test_f1242_xxh3_128_gives_the_reference_digests_and_the_gids_of_bench_writers():
    from roslurk.xxh3 import xxh3_128

    # The reference `xxhash` package's `xxh3_128(data).digest()[::-1]`, one length on each side of every path.
    expected = {
        0: "7f498d4624c30160d8984701d306aa99", 1: "edef6d15bc08e613ba391a216bb7bb22",
        3: "1c485b48da8d08a9a54582bf3c7631ce", 4: "20feb05491608a78b146075970791947",
        8: "88153ad6e324d03c551517465f8abce3", 9: "9f1023f1c7b1faead7569a7a24882cc7",
        16: "240ad4475e5cd76084f824ab47960bce", 17: "d7262a315476edee12bd2fcced27d3bf",
        128: "53ac926c8b0080c58bc7ba96a062191b", 129: "5b384dce7ace91bd239061c468493e29",
        240: "0be8be34f0b5e004c76b071b02c146ad", 241: "17fe74883addea8b5db4d6c392346cac",
        1024: "b1721c641c66819b3636a3a9ac0ebc18",
    }
    for n, digest in expected.items():
        assert xxh3_128(bytes((i * 7 + 3) % 256 for i in range(n))).hex() == digest, n
    for key, gid in TF_KEYS:
        assert xxh3_128(key.encode()).hex() == gid
    assert zenoh_observer.attachment_gid(zenoh.ZBytes(bytes(16) + b"\x10" + bytes.fromhex(gid))) == bytes.fromhex(gid)
    assert zenoh_observer.attachment_gid(zenoh.ZBytes(bytes(16) + b"\x08" + bytes(16))) is None
    assert zenoh_observer.attachment_gid(zenoh.ZBytes(bytes(32))) is None and zenoh_observer.attachment_gid(None) is None


def test_f1242_a_zenoh_every_tap_hands_each_sample_named_by_the_token_whose_key_hashes_to_its_gid(
        stub_zenoh, monkeypatch):
    tf = "tf2_msgs/msg/TFMessage"
    observer, session = _tapped(stub_zenoh, monkeypatch)
    # The same writers on domain 71: the gid is the hash of the whole key, so it differs from the bench's.
    keys = [key.replace("@ros2_lv/73/", "@ros2_lv/71/") for key, _ in TF_KEYS]
    from roslurk.xxh3 import xxh3_128

    def attached(key):
        gid = xxh3_128(key.encode()) if key else bytes(range(16))
        return zenoh.ZBytes((7).to_bytes(8, "little") + (1796502842_258204060).to_bytes(8, "little") + b"\x10" + gid)

    ids = [zenoh_observer.endpoint_guid(zenoh_observer.parse_token(key)).hex() for key in keys]
    payloads = [b"\x00\x01\x00\x00" + bytes([n]) * 4 for n in range(5)]
    try:
        _liveliness(stub_zenoh, 0).samples.extend(_sample(key) for key in keys)
        _wait(lambda: set(observer._writers.values()) >= set(ids))
        observer.set_taps({"/tf": TapSpec(tf, every=True)})
        _wait(lambda: _taps(session))
        (subscriber,) = _taps(session)
        subscriber.samples.extend(types.SimpleNamespace(payload=zenoh.ZBytes(p), attachment=a) for p, a in zip(
            payloads, [attached(keys[0]), attached(keys[1]), None, attached(None), attached(keys[0])]))
        _wait(lambda: observer.tap_report().taps["/tf"].received == 5)
        every = observer.take_every()["/tf"]
        assert [(s.data, s.sent, s.writer) for s in every.samples] == [
            (payloads[0], 1796502842_258204060 / 1e9, ids[0]), (payloads[1], 1796502842_258204060 / 1e9, ids[1]),
            (payloads[2], None, None), (payloads[3], 1796502842_258204060 / 1e9, None),
            (payloads[4], 1796502842_258204060 / 1e9, ids[0])]
        assert set(ids) <= {end.guid.hex() for end in observer_graph(observer).endpoints}
        assert every.dropped == 0 and observer.take_every()["/tf"].samples == ()
        # A change of `every` alone keeps the subscriber; with `every` off the tap keeps no sample.
        observer.set_taps({"/tf": TapSpec(tf)})
        _wait(lambda: observer.take_every() == {})
        assert _taps(session) == [subscriber] and not subscriber.undeclared
    finally:
        observer.stop()


def observer_graph(observer) -> "zenoh_observer.RawGraph":
    return zenoh_observer.token_graph(observer._tokens.values(), {})
