"""Watch one ROS domain of an rmw_zenoh system through its router, reporting the raw graph every 200 ms when it changes.

rmw_zenoh announces each node and each endpoint as one liveliness token, a key such as
`@ros2_lv/71/ZID/0/11/MP/%/%/talker/%chatter/std_msgs::msg::dds_::String_/RIHS01_.../::,7:,:,:,,`. `token_graph`
turns the tokens of one domain into participants, endpoints and node claims in DDS terms, so `assemble` builds the
topics, services and actions with no Zenoh rule.

`ZenohObserver` reads the tokens with one client session that declares one liveliness subscriber and nothing else: no
token, publisher or queryable, so no `ros2` tool lists roslurk. Its taps add one plain subscriber per topic a caller
names, which declares no token either. Each sample's attachment ends in its writer's gid, the XXH3-128 hash of the
writer's token key, so a tap names the writer of each sample. Only the calls that open a session import `zenoh`.
"""

import hashlib
import ipaddress
import itertools
import json
import logging
import os
import re
import socket
import struct
import threading
import time
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING

from roslurk import host
from roslurk.address import MAX_DOMAIN, ZENOH_ROUTER
from roslurk.calls import CallFailed, Reply
from roslurk.model import RawEndpoint, RawGraph, RawNodeClaim, RawParticipant, Source, raw_graph
from roslurk.names import dds_type
from roslurk.observer import (
    LARGE_DEPTH, LARGE_TYPES, TAP_DEPTH, TAP_SECONDS, Every, EveryBuffer, TapReport, TapSample, TapSpec, TapState,
)
from roslurk.rates import RateCounter
from roslurk.xxh3 import xxh3_128

if TYPE_CHECKING:
    import zenoh

log = logging.getLogger(__name__)

PREFIX = "@ros2_lv"  # the first part of every rmw_zenoh token key
VENDOR = "Zenoh"
# Token keys one observer keeps. The scale target of 300 nodes and 1000 topics spelled as tokens is 6049 keys
# (`zenoh_scale_keys` of `tools/write_fixtures.py`): an rclcpp node declares 11 before its own topics.
TOKENS_MAX = 20_000
NODE = "NN"
TICK_SECONDS = 0.2  # the DDS observer's tick: tokens come and go at the rate nodes start and stop
# s between two tries to open a session while no router answers. With `connect/timeout_ms` 0 a try with nothing
# listening raised in under 10 ms (eclipse-zenoh 1.10.2), so `stop` ends the thread within one wait.
RETRY_SECONDS = 1.0
# The kind of an endpoint token -> the direction and topic prefix of the DDS endpoint it stands for. A DDS service
# server reads `rq<name>Request` and a client writes it, which is all `assemble` needs to name both.
_ENDPOINTS = {"MP": ("pub", "rt"), "MS": ("sub", "rt"), "SS": ("sub", "rq"), "SC": ("pub", "rq")}
_HEX = frozenset("0123456789abcdef")


@dataclass(frozen=True)
class Token:
    """One rmw_zenoh liveliness token as its key reads: a node, or one endpoint of a node."""

    domain: int
    zid: str  # the Zenoh session id as in the key: lower-case hex with leading zeros cut; one per process
    node_id: str
    entity_id: str
    kind: str  # "NN" node; "MP" publisher, "MS" subscription, "SS" service server, "SC" service client
    namespace: str  # "/" or "/ns1/deep"
    node_name: str
    name: str | None = None  # "/chatter" or "/fibonacci/_action/send_goal"; None for a node
    dds_type: str | None = None  # "std_msgs::msg::dds_::String_"; a service's type has no `_Request_`
    type_hash: str | None = None  # "RIHS01_..."; None when the key holds none
    qos: str | None = None  # the QoS part of the key as written, which `token_qos` reads


def _unmangle(field: str) -> str:
    # rmw_zenoh writes each '/' inside a key field as '%'.
    return field.replace("%", "/")


def parse_token(key: str) -> Token | None:
    """Read a node key of 9 parts or an endpoint key of 13 parts into a `Token`; give None for any other key.

    An endpoint's name must read `/a/b`: a name with an empty segment, such as `//x`, `/x/` or `/`, makes no valid tap
    key, and rmw_zenoh writes none.
    """
    parts = key.split("/")
    if parts[0] != PREFIX or len(parts) not in (9, 13):
        return None
    domain, zid, node_id, entity_id, kind = parts[1:6]
    if not (domain.isascii() and domain.isdecimal() and len(domain) <= 3 and int(domain) <= MAX_DOMAIN):
        return None
    if not (1 <= len(zid) <= 32 and set(zid) <= _HEX):
        return None
    if (len(parts) == 9) != (kind == NODE) or (kind != NODE and kind not in _ENDPOINTS):
        return None
    # parts[6] is the security enclave, which roslurk does not show.
    namespace, node_name = _unmangle(parts[7]), _unmangle(parts[8])
    if len(parts) == 9:
        return Token(int(domain), zid, node_id, entity_id, kind, namespace, node_name)
    name, dds_type, type_hash, qos = parts[9:]
    if not name.startswith("%") or "" in _unmangle(name).split("/")[1:]:
        return None
    return Token(int(domain), zid, node_id, entity_id, kind, namespace, node_name, _unmangle(name), dds_type,
                 type_hash or None, qos)


def token_qos(field: str | None) -> tuple[str, str]:
    """Give an endpoint's reliability and durability from the QoS part of its key, the rmw default when unset.

    The part reads `RELIABILITY:DURABILITY:HISTORY,DEPTH:DEADLINE:LIFESPAN:LIVELINESS`, each value an rmw enum number
    and empty for the default profile's (rmw_zenoh `liveliness_utils.cpp`, `keyexpr_to_qos`).
    """
    parts = (field or "").split(":")
    if len(parts) < 6:
        return "reliable", "volatile"
    # Reliability 2 is best effort and durability 1 transient local; 0, 3 and 4 read as the default.
    return "best_effort" if parts[0] == "2" else "reliable", "transient_local" if parts[1] == "1" else "volatile"


def _zid_guid(zid: str) -> bytes:
    return bytes.fromhex(zid.rjust(32, "0"))


def endpoint_guid(token: Token) -> bytes:
    """Give the 16 bytes that stand for an endpoint token's GUID: stable while its process lives, distinct per endpoint.

    Nothing reads a vendor from it.
    """
    return hashlib.blake2b(f"{token.zid}/{token.entity_id}".encode(), digest_size=16).digest()


def writer_gids(keys: Iterable[str], tokens: Mapping[str, Token]) -> dict[bytes, str]:
    """Map the gid of each publisher token among `keys` to its endpoint id, as the snapshot spells it.

    rmw_zenoh makes an endpoint's gid by hashing its whole token key with XXH3-128, and attaches the gid to each sample
    it writes.
    """
    return {xxh3_128(key.encode()): endpoint_guid(tokens[key]).hex() for key in keys if tokens[key].kind == "MP"}


def token_graph(tokens: Iterable[Token], facts: Mapping[str, Mapping[str, str]]) -> RawGraph:
    """Spell the tokens of one domain as a raw graph: a participant per zid, an endpoint per token, a claim per node.

    `facts` maps a zid to the process properties its participant carries, such as `__Pid`. Equal token sets give equal
    graphs in any order.
    """
    participants: dict[str, RawParticipant] = {}
    endpoints: list[RawEndpoint] = []
    nodes: dict[tuple[str, str], Token] = {}
    owned: dict[tuple[str, str], set[bytes]] = defaultdict(set)
    for token in tokens:
        guid = _zid_guid(token.zid)
        if token.zid not in participants:
            properties = {**facts.get(token.zid, {}), "roslurk.vendor": VENDOR}
            participants[token.zid] = RawParticipant(guid, tuple(sorted(properties.items())))
        if token.kind == NODE:
            nodes[token.zid, token.node_id] = token
            continue
        assert token.name is not None and token.dds_type is not None  # parse_token sets both for an endpoint
        endpoint = endpoint_guid(token)
        direction, prefix = _ENDPOINTS[token.kind]
        if prefix == "rt":
            topic, dds_type = "rt" + token.name, token.dds_type
        else:
            topic, dds_type = f"rq{token.name}Request", token.dds_type.removesuffix("_") + "_Request_"
        endpoints.append(RawEndpoint(endpoint, guid, direction, topic, dds_type, *token_qos(token.qos),
                                     token.type_hash))
        owned[token.zid, token.node_id].add(endpoint)
    claims = [RawNodeClaim(_zid_guid(zid), node.namespace, node.node_name, frozenset(owned[zid, node_id]))
              for (zid, node_id), node in nodes.items()]
    return raw_graph(participants.values(), endpoints, claims)


def publisher_hashes(tokens: Iterable[Token], kind: str = "MP") -> dict[tuple[str, str], tuple[str | None, ...]]:
    """Index the tokens of one kind by name and DDS type, one type hash per token.

    The publishers give the taps their `matched` count. With `kind` `SS` the index holds the service servers, whose
    hash is the last part of the key a call queries.
    """
    found: dict[tuple[str, str], list[str | None]] = defaultdict(list)
    for token in tokens:
        if token.kind == kind:
            assert token.name is not None and token.dds_type is not None  # parse_token sets both for an endpoint
            found[token.name, token.dds_type].append(token.type_hash)
    return {key: tuple(hashes) for key, hashes in found.items()}


ADMIN_SECONDS = 1.0  # s a look at the router's admin record may take; the bench router answered in under 1 ms
# One end of a link as the router writes it: `tcp/127.0.0.1:52714`, or IPv4-mapped when the router listens on
# `tcp/[::]:7447`, `tcp/[::ffff:127.0.0.1]:41432`.
_TCP_END = re.compile(r"tcp/(?:(\d{1,3}(?:\.\d{1,3}){3})|\[::ffff:(\d{1,3}(?:\.\d{1,3}){3})\]):(\d{1,5})")

Link = tuple[tuple[str, int], tuple[str, int]]  # the session's own socket, then the router's end, each IPv4 and port


def admin_links(record: str) -> dict[str, Link]:
    """Map each zid of a router's admin record to both ends of its session's first IPv4 `tcp` link.

    The far end, `dst`, is the session's own socket; the near end, `src`, the router's. A session with no such link,
    and a record that is not the router's JSON, give no entry.
    """
    links: dict[str, Link] = {}
    try:
        for session in json.loads(record)["sessions"]:
            for link in session.get("links", ()):
                ends = [_TCP_END.fullmatch(str(link.get(key))) for key in ("dst", "src")]
                if all(ends):
                    links[session["peer"]] = tuple((end[1] or end[2], int(end[3])) for end in ends)
                    break
    except (ValueError, TypeError, KeyError, AttributeError, RecursionError):
        return {}
    return links


def process_facts(links: Mapping[str, Link], sockets: Mapping[Link, tuple[str, int] | None], router_host: str,
                  host_name: str) -> dict[str, dict[str, str]]:
    """Give each zid's process properties: the host of its link's far end, and on this host the socket's owner.

    `sockets` is this host's TCP socket table by local and peer end. A far end runs on this host only when the table
    holds a socket from it to the router's end of the link: an address alone may also be another host's, such as
    127.0.0.1 behind a tunnel or 172.17.0.1 on two hosts' Docker bridges. Any other far end on loopback runs on the
    router's host, named when the router is not on loopback; any other far end names its IP as the host.
    """
    router_here = router_host == "localhost" or _loopback(router_host)
    facts = {}
    for zid, (far, near) in links.items():
        if (far, near) in sockets:
            facts[zid] = {"__Hostname": host_name}
            if owner := sockets[far, near]:
                facts[zid] |= {"__ProcessName": owner[0], "__Pid": str(owner[1])}
        elif not _loopback(far[0]):
            facts[zid] = {"__Hostname": far[0]}
        elif not router_here:
            facts[zid] = {"__Hostname": router_host}
    return facts


def _loopback(text: str) -> bool:
    try:
        return ipaddress.IPv4Address(text).is_loopback
    except ValueError:
        return False


def router_facts(session, router_host: str) -> dict[str, dict[str, str]]:
    """Ask the session's own router which socket each session uses, and give each zid's `process_facts`.

    Only the record of the router the session is attached to counts: another router behind it answers `@/*/router`
    too, with sockets of its own host. No answer, or any failure, gives no facts and raises nothing, so the graph
    still comes.
    """
    try:
        keys = {f"@/{zid}/router" for zid in session.info.routers_zid()}
        records = [reply.ok.payload.to_string() for reply in session.get("@/*/router", timeout=ADMIN_SECONDS)
                   if reply.ok is not None and str(reply.ok.key_expr) in keys]
        links = {zid: link for record in records for zid, link in admin_links(record).items()}
        if not links:
            return {}
        table = host.read_tcp_table()
        return process_facts(links, host.tcp_owners(table) if table is not None else {}, router_host,
                             socket.gethostname())
    except Exception:  # a record that is not UTF-8, a closed session: the facts are optional, the graph is not
        log.debug("no process facts from the router's admin space", exc_info=True)
        return {}


def router_graphs(router: tuple[str, int], seconds: float) -> dict[int, RawGraph]:
    """Read every ROS domain behind one router with one liveliness query: a raw graph per domain that holds a token.

    Each graph carries the `router_facts` of its processes. No router, or one that does not answer within `seconds`,
    gives `{}`. The session closes before the call returns.
    """
    import zenoh

    try:
        session = zenoh.open(session_config(*router))
    except zenoh.ZError:
        log.debug("no Zenoh router at %s:%d", *router, exc_info=True)
        return {}
    try:
        keys = [str(reply.ok.key_expr) for reply in session.liveliness().get(f"{PREFIX}/**", timeout=seconds)
                if reply.ok is not None]
        facts = router_facts(session, router[0])
    except zenoh.ZError:
        log.debug("no tokens from the Zenoh router at %s:%d", *router, exc_info=True)
        return {}
    finally:
        session.close()
    domains: dict[int, list[Token]] = defaultdict(list)
    for token in map(parse_token, keys):
        if token is not None:
            domains[token.domain].append(token)
    return {domain: token_graph(tokens, facts) for domain, tokens in domains.items()}


def session_entries(host: str, port: int) -> tuple[tuple[str, str], ...]:
    """List the config keys and json5 values of every Zenoh session roslurk opens: a client of one router."""
    return (
        ("mode", '"client"'),  # a client talks to its router only and routes nothing for others
        ("connect/endpoints", f'["tcp/{host}:{port}"]'),
        ("connect/timeout_ms", "0"),  # `open` raises at once with no router; the observer's thread tries again
        ("scouting/multicast/enabled", "false"),  # no scouting packet on the watched network
        # A router whose processes run as root refused a client with shared memory on: their segments are 0600.
        ("transport/shared_memory/enabled", "false"),
        # ms the handshake may take once TCP connects. Zenoh's default of 10 000 held the scan 10.04 s on a port that
        # takes connections and speaks no Zenoh; a client opened on the bench router in 44 ms.
        ("transport/unicast/open_timeout", "1000"),
    )


def session_config(host: str, port: int) -> "zenoh.Config":
    """Build the config of `session_entries` from an empty one, so no `ZENOH_CONFIG_OVERRIDE` or file changes it."""
    import zenoh

    config = zenoh.Config()
    for key, value in session_entries(host, port):
        config.insert_json5(key, value)
    return config


def attachment_time(attachment) -> float | None:
    """Read the time an rmw_zenoh writer stamped on a sample, in s since 1970, from bytes 8 to 16 of its attachment.

    rmw_zenoh's attachment holds a sequence number and the write's time in ns, both little-endian int64, then the
    writer's gid. A missing attachment, or one too short to hold the time, gives None.
    """
    data = b"" if attachment is None else attachment.to_bytes()
    return struct.unpack_from("<q", data, 8)[0] / 1e9 if len(data) >= 16 else None


def attachment_gid(attachment) -> bytes | None:
    """Read the gid of the writer of a sample from its rmw_zenoh attachment: the 16 bytes after its length byte 16.

    A missing attachment, or one that holds no 16-byte gid at byte 17, gives None.
    """
    data = b"" if attachment is None else attachment.to_bytes()
    return data[17:33] if len(data) >= 33 and data[16] == 16 else None


def _undeclare(taps: Iterable["_Tap"]) -> None:
    """Undeclare each tap's subscriber; one that fails stays declared until the session closes, and the rest go."""
    for tap in taps:
        try:
            tap.subscriber.undeclare()
        except Exception:
            log.exception("tap undeclare failed")


class _Tap:
    """One plain subscriber on one ROS topic, with what it has read so far."""

    def __init__(self, subscriber, opened_at: float, spec: TapSpec, replies=None):
        self.subscriber = subscriber
        self.replies = replies  # a latched tap's query, until its channel reads closed
        self.opened_at = opened_at
        self.spec = spec  # what the subscriber was declared for
        self.counter = RateCounter()
        self.received = 0
        self.newest: tuple[int, bytes, float | None, float] | None = None  # as `TapReport.newest` holds it
        self.matched = 0
        self.hashes: tuple[str, ...] = ()
        self.every: EveryBuffer | None = None  # each sample since the last take, while the spec asks for every one


class ZenohObserver:
    """Watch one ROS domain behind one Zenoh router and deliver each changed `RawGraph` from a daemon thread.

    `start` returns at once: the thread opens the session, and tries again every `RETRY_SECONDS` while no router
    answers. Once open, the session follows the router by itself: when it stops, every token's `DELETE` empties the
    graph, and when it comes back the tokens return.

    `set_taps` names the topics to read. A second thread, `zenoh-taps`, keeps one plain subscriber per named topic on
    the open session and drains it every `TAP_SECONDS`; its samples wait in a ring that drops the oldest, so a slow
    roslurk never holds up Zenoh's receive path or the publisher behind it.
    """

    def __init__(self, domain: int, router: tuple[str, int] = ZENOH_ROUTER):
        self.source = Source("zenoh", domain)
        self.router = router
        self.answered = False  # whether a session opened: a router answered
        self._tokens: dict[str, Token] = {}  # by key, at most TOKENS_MAX; the observer thread's alone
        self._warned = False  # whether a key was left out for TOKENS_MAX
        self._facts: dict[str, dict[str, str]] = {}  # zid -> its process properties, from `router_facts`
        self._asked: set[str] = set()  # the zids of the token set at the last `router_facts`
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        # The observer thread swaps in a new index each time the token set changes; the taps thread only reads it.
        self._publishers: Mapping[tuple[str, str], tuple[str | None, ...]] = {}
        self._servers: Mapping[tuple[str, str], tuple[str | None, ...]] = {}  # the same, of the service servers
        self._writers: Mapping[bytes, str] = {}  # the same: a publisher's gid -> its endpoint id
        self._gids: dict[bytes, str] = {}  # a publisher's gid -> its endpoint id; the observer thread's alone
        # Guards the wanted set, the open taps, the taps' session and thread. The taps poll holds it to drain.
        self._taps_lock = threading.Lock()
        self._wanted: dict[str, TapSpec] = {}
        self._taps: dict[str, _Tap] = {}
        self._session = None  # the open session the taps declare on; None while none is open
        self._taps_thread: threading.Thread | None = None

    def start(self, on_change: Callable[[RawGraph], None]) -> None:
        # Each run waits on its own stop event, so a run whose `stop` gave up waiting still ends at its next wait.
        if self._stop.is_set():
            self._stop = threading.Event()
        with self._taps_lock:
            self._session = None  # such a run's session takes no new tap
        self._thread = threading.Thread(target=self._run, args=(on_change, self._stop), name="zenoh-observer",
                                        daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """End the thread, which stops the taps, undeclares its subscriber and closes its session on the way out."""
        self._stop.set()
        if self._thread is not None:
            self._thread.join(2.0)
        self._thread = None

    def set_taps(self, wanted: Mapping[str, TapSpec]) -> None:
        """Ask for exactly these taps, ROS topic to spec; the taps thread declares and undeclares within 20 ms."""
        with self._taps_lock:
            self._wanted = {topic: spec for topic, spec in wanted.items() if "/msg/" in spec.ros_type}
        self._start_taps()

    def tap_report(self) -> TapReport:
        """Copy what every open tap has read, with each rate taken over the last 5 s."""
        now = time.monotonic()
        with self._taps_lock:
            taps, newest = {}, {}
            for topic, tap in self._taps.items():
                rate = tap.counter.state(now, tap.opened_at)
                taps[topic] = TapState(rate.hz, rate.bytes_per_s, rate.mean_size, tap.received, tap.matched,
                                       tap.hashes, tap.opened_at)
                if tap.newest is not None:
                    newest[topic] = tap.newest
            return TapReport(now, taps, newest)

    def take_every(self) -> dict[str, Every]:
        """Return and clear the samples of each open `every` tap, in take order, each named by its attachment's gid."""
        with self._taps_lock:
            return {topic: tap.every.take() for topic, tap in self._taps.items() if tap.every is not None}

    def call(self, service: str, ros_type: str, request: bytes, form: str, seconds: float) -> Reply:
        """Send one request to a service as one query on the open session and wait for the reply that names it.

        The query declares nothing. Its attachment is the one rmw_zenoh reads off a client's query: a sequence number
        and a time in ns as little-endian int64, then a 16-byte gid behind its length byte. A server answers no query
        without it, and repeats it on its reply.
        """
        import zenoh

        with self._taps_lock:
            session = self._session
        if session is None:
            raise CallFailed("no Zenoh router answers")
        type_name = dds_type(ros_type)
        hashes = [found for found in self._servers.get((service, type_name), ()) if found]
        if not hashes:
            raise CallFailed(f"{service} has no server token")
        gid = os.urandom(16)
        sequence = struct.pack("<q", 1)
        attachment = sequence + struct.pack("<q", time.time_ns()) + bytes([len(gid)]) + gid
        # A complete queryable answers a query only on its own whole key, so the key ends in the server's hash.
        replies = session.get(f"{self.source.domain}/{service[1:]}/{type_name}/{hashes[0]}", payload=request,
                              attachment=attachment, timeout=seconds, target=zenoh.QueryTarget.ALL_COMPLETE,
                              consolidation=zenoh.ConsolidationMode.NONE)
        for reply in replies:
            answer = reply.ok
            if answer is None or answer.attachment is None:
                continue
            repeated = answer.attachment.to_bytes()
            if repeated[:8] == sequence and repeated[-16:] == gid:
                return Reply(answer.payload.to_bytes(), True)
        raise CallFailed(f"no reply from {service} in {seconds:g} s")

    def _start_taps(self) -> None:
        with self._taps_lock:
            session, stop, thread = self._session, self._stop, self._taps_thread
            start = (self._wanted and session is not None and not stop.is_set()
                     and (thread is None or not thread.is_alive()))
            if start:
                self._taps_thread = threading.Thread(target=self._run_taps, args=(session, stop), name="zenoh-taps",
                                                     daemon=True)
        if start:
            self._taps_thread.start()

    def _stop_taps(self, session) -> None:
        """End the taps thread of `session`, which undeclares every tap, so the session can close after it."""
        with self._taps_lock:
            if self._session is not session:
                return  # a later run's session: its taps are that run's
            self._session = None
            thread, self._taps_thread = self._taps_thread, None
        if thread is not None:
            thread.join()

    def _run_taps(self, session, stop: threading.Event) -> None:
        import zenoh

        failed: dict[str, str] = {}  # topic -> the ROS type its declaration failed for, on this session
        try:
            # The thread ends when its session is no longer the open one, as at `stop`.
            while self._session is session and not stop.wait(TAP_SECONDS):
                try:
                    self._poll_taps(session, zenoh.handlers.RingChannel, failed)
                except Exception:
                    log.exception("tap poll failed")
        finally:
            with self._taps_lock:
                taps, self._taps = self._taps, {}
            _undeclare(taps.values())

    def _poll_taps(self, session, ring, failed: dict[str, str]) -> None:
        with self._taps_lock:
            wanted = dict(self._wanted)
            # A changed ROS type is another key: its subscriber goes and a new one comes. So does a changed `latched`.
            dropped = [self._taps.pop(topic) for topic, tap in list(self._taps.items())
                       if topic not in wanted or (wanted[topic].ros_type, wanted[topic].latched)
                       != (tap.spec.ros_type, tap.spec.latched)]
            # A declaration that failed fails again with the same key: it is tried again only for another ROS type or
            # once the topic has left the wanted set.
            for topic in [t for t, ros_type in failed.items() if t not in wanted or wanted[t].ros_type != ros_type]:
                del failed[topic]
            opening = {topic: spec for topic, spec in wanted.items() if topic not in self._taps and topic not in failed}
        _undeclare(dropped)
        for topic, spec in opening.items():
            # A ring drops its oldest sample when full, so Zenoh never waits for this thread; no Python runs on
            # Zenoh's receive thread, as a `Callback` handler would.
            depth = LARGE_DEPTH if spec.ros_type in LARGE_TYPES else TAP_DEPTH
            key = f"{self.source.domain}/{topic[1:]}/{dds_type(spec.ros_type)}/*"
            try:
                subscriber = session.declare_subscriber(key, ring(depth))
            except Exception as error:  # one topic's key, such as one Zenoh refuses, stops no other tap
                log.warning("roslurk: no tap on %s: %s", topic, error)
                failed[topic] = spec.ros_type
                continue
            replies = self._stored(session, key, topic) if spec.latched else None
            with self._taps_lock:
                self._taps[topic] = _Tap(subscriber, time.monotonic(), spec, replies)
        publishers, writers = self._publishers, self._writers
        with self._taps_lock:
            taps = list(self._taps.items())
        for topic, tap in taps:
            # The stored samples go first, so a live sample of the same poll stays the newest.
            samples = self._drain_replies(tap) + list(itertools.islice(iter(tap.subscriber.try_recv, None), TAP_DEPTH))
            hashes = publishers.get((topic, dds_type(tap.spec.ros_type)), ())
            at, seen = time.monotonic(), time.time()
            every = wanted.get(topic, tap.spec).every
            kept = [TapSample(s.payload.to_bytes(), attachment_time(s.attachment), seen,
                              writers.get(attachment_gid(s.attachment))) for s in samples] if every else []
            with self._taps_lock:
                for sample in samples:
                    tap.received += 1
                    tap.counter.add(at, len(sample.payload))  # no copy unless `every`: else only the newest is kept
                if samples:
                    last = samples[-1]
                    tap.newest = (tap.received, last.payload.to_bytes(), attachment_time(last.attachment), seen)
                if every and tap.every is None:
                    tap.every = EveryBuffer()
                elif not every:
                    tap.every = None
                for sample in kept:
                    tap.every.add(sample)
                tap.matched, tap.hashes = len(hashes), tuple(sorted({h for h in hashes if h}))

    @staticmethod
    def _stored(session, key: str, topic: str):
        """Ask the topic's transient-local publishers for the samples they keep, and return the query's replies.

        rmw_zenoh keeps them in a zenoh-ext cache, a queryable under `<key>/@adv/...`, which replies under the topic's
        own key, so the query accepts any reply key. The replies wait in a FIFO, since a ring is deleted with its
        query, replies unread. A query that raises leaves the tap to its live samples.
        """
        import zenoh

        try:
            return session.get(f"{key}/@adv/**", handler=zenoh.handlers.FifoChannel(TAP_DEPTH),
                               accept_replies=zenoh.ReplyKeyExpr.ANY, consolidation=zenoh.ConsolidationMode.NONE)
        except Exception as error:
            log.warning("roslurk: no stored sample of %s: %s", topic, error)
            return None

    @staticmethod
    def _drain_replies(tap: "_Tap") -> list:
        """Take the samples a latched tap's query has received; drop the query once its channel reads closed."""
        import zenoh

        samples = []
        while tap.replies is not None:
            try:
                reply = tap.replies.try_recv()
            except zenoh.ZError:  # every reply is in and read
                tap.replies = None
                break
            if reply is None:
                break
            if reply.ok is not None:
                samples.append(reply.ok)
        return samples

    def _run(self, on_change: Callable[[RawGraph], None], stop: threading.Event) -> None:
        import zenoh

        config = session_config(*self.router)
        # A session that does not open, or fails once open, is closed and another opened every RETRY_SECONDS.
        while True:
            try:
                session = zenoh.open(config)
            except zenoh.ZError:
                if stop.wait(RETRY_SECONDS):
                    return
                continue
            self.answered = True
            # A new session hands over every token that exists now, so none of an earlier session's may stay.
            self._tokens, self._publishers, self._servers, self._facts, self._asked = {}, {}, {}, {}, set()
            self._writers, self._gids = {}, {}
            try:
                # History hands over the tokens that exist now; a FIFO that holds TOKENS_MAX samples takes such a burst
                # in one tick. A FIFO of 4 handed over 5 of 36 tokens per drain and held a Zenoh thread in between.
                subscriber = session.liveliness().declare_subscriber(
                    f"{PREFIX}/{self.source.domain}/**", zenoh.handlers.FifoChannel(TOKENS_MAX), history=True)
                with self._taps_lock:
                    self._session = session
                self._start_taps()
                try:
                    self._watch(session, subscriber, zenoh.SampleKind.PUT, on_change, stop)
                finally:
                    subscriber.undeclare()
            except Exception:
                log.exception("Zenoh session failed")
            finally:
                self._stop_taps(session)
                session.close()
            if stop.wait(RETRY_SECONDS):
                return

    def _watch(self, session, subscriber, put, on_change: Callable[[RawGraph], None], stop: threading.Event) -> None:
        last = RawGraph()
        dirty = False  # whether the token set changed since a tick last ended; a tick that fails leaves it set
        while True:
            try:
                changes = []
                # One FIFO's worth per tick: a sender that outpaces the drain leaves the rest for the next tick.
                for _ in range(TOKENS_MAX):
                    if (sample := subscriber.try_recv()) is None:
                        break
                    changes.append((str(sample.key_expr), sample.kind == put))
                dirty |= self._apply(changes)
                if dirty:
                    self._learn(session)
                    self._publishers = publisher_hashes(self._tokens.values())
                    self._servers = publisher_hashes(self._tokens.values(), "SS")
                    self._writers = dict(self._gids)
                    graph = token_graph(self._tokens.values(), self._facts)
                    if graph != last:
                        last = graph
                        on_change(graph)
                    dirty = False
            except Exception:
                log.exception("observer tick failed")
            if stop.wait(TICK_SECONDS):
                return

    def _learn(self, session) -> None:
        """Ask the router about the processes once the token set shows a new zid; forget the zids that left."""
        zids = {token.zid for token in self._tokens.values()}
        if zids - self._asked:
            self._facts.update(router_facts(session, self.router[0]))
        self._asked = zids
        self._facts = {zid: facts for zid, facts in self._facts.items() if zid in zids}

    def _apply(self, changes: Iterable[tuple[str, bool]]) -> bool:
        """Add each `(key, True)` and remove each `(key, False)` from the token set; tell whether it changed.

        A key that does not parse stays out. A new key past `TOKENS_MAX` stays out too, and the first one logs a
        warning.
        """
        changed = False
        for key, alive in changes:
            if not alive:
                gone = self._tokens.pop(key, None)
                if gone is not None and gone.kind == "MP":
                    self._gids.pop(xxh3_128(key.encode()), None)
                changed |= gone is not None
                continue
            if key in self._tokens or (token := parse_token(key)) is None:
                continue
            if len(self._tokens) >= TOKENS_MAX:
                if not self._warned:
                    log.warning("roslurk: more than %d Zenoh tokens; the graph leaves out the rest", TOKENS_MAX)
                    self._warned = True
                continue
            self._tokens[key] = token
            self._gids.update(writer_gids([key], self._tokens))
            changed = True
        return changed
