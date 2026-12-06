"""Find the DDS systems this machine can reach by hearing their discovery announcements, and report them as found.

The listener binds one UDP socket per domain on the SPDP multicast port and parses each
announcement it hears; it writes no DDS packet. Local systems that send no multicast are found
through the socket table, then probed by a read-only observer that pings `localhost` only. The
shell's own domain is also probed from the first moment, on `lo` and on each physical interface,
so its rows come in the first second. `scan` hands a caller the result so far each time it
changes. On an interface with several IPv4 addresses, a row names the address on the sender's
subnet, since Cyclone bound to the interface's name keeps its first address only. The packet
parser and the port formula are in `spdp.py`; this host's interfaces, addresses and socket table
are in `host.py`.
"""

import ipaddress
import itertools
import logging
import os
import queue
import selectors
import socket
import struct
import sys
import threading
import time
from collections import Counter
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING

from roslurk import host, spdp
from roslurk.address import MAX_DOMAIN, ZENOH_ROUTER, Address, format_address, parse_address, zenoh_router
from roslurk.assemble import participant
from roslurk.model import Participant, RawGraph, RawParticipant
from roslurk.sources import open_observer

if TYPE_CHECKING:
    from roslurk.observer import Observer

log = logging.getLogger(__name__)

NOT_CHECKED = ("Fast DDS Discovery Server", "shared-memory-only systems", "Zenoh")
# What a scan that asked one Zenoh router names in place of "Zenoh": it finds no router by itself.
OTHER_ROUTERS = "Zenoh routers on other hosts or ports"
NO_SS = "local sockets (ss not found)"
ROUTER_SECONDS = 1.0  # s the router look's query may take; the whole look took 65 to 80 ms on the bench
# Sightings the scan keeps per domain; every announcement past them is dropped and counted, so a sender that makes up
# a new participant in each packet cannot grow the scan without bound.
SIGHTINGS_MAX = 10_000
# s that `scan` waits after a change before it reports the result so far. One Fast DDS process is heard on six
# interfaces within a second, and each report builds every row again, so a burst gives one report.
PARTIAL_SECONDS = 0.25


@dataclass(frozen=True)
class Sighting:
    """One participant heard on one domain, by a multicast packet on an interface or by a probe bound to one."""

    domain: int
    participant: RawParticipant
    interface: str  # arrival entry of a multicast packet (`arrival_entry`), or the entry a probe is bound to
    found_by: str  # "multicast" or "probe"


@dataclass(frozen=True)
class Tranche:
    """One reach group of a domain that the scan found, with the address that reaches all of its processes."""

    address: Address
    participants: tuple[Participant, ...]  # sorted by id
    found_by: tuple[str, ...]  # sorted, distinct


@dataclass(frozen=True)
class Holder:
    """One local process that holds a DDS unicast port pair, as the socket table names it."""

    pid: int
    process_name: str  # as `ss` prints it: Linux cuts a process name to 15 characters


@dataclass(frozen=True)
class Unread:
    """One local domain whose port pairs are held, but where the `lo` probe read no participant."""

    domain: int
    processes: tuple[Holder, ...]  # sorted by pid


@dataclass(frozen=True)
class Server:
    """One Fast DDS Discovery Server, seen in the socket table or named by `ROS_DISCOVERY_SERVER`."""

    found_by: str  # "socket table" or "environment"
    address: str | None  # "HOST:PORT" from ROS_DISCOVERY_SERVER; None from the socket table
    pid: int | None  # None from the environment
    process_name: str | None  # None from the environment
    ports: tuple[int, ...]  # sorted; empty from the environment


@dataclass(frozen=True)
class ScanResult:
    """What one scan found, at its end or so far, with what it listened on and what it probed."""

    seconds: float
    interfaces: tuple[str, ...]  # interfaces the listener joined
    skipped: tuple[str, ...]  # interfaces the listener could not join
    probed: tuple[int, ...]  # domains probed on lo, sorted
    tranches: tuple[Tranche, ...]  # sorted by domain, then by address text
    not_checked: tuple[str, ...]
    unread: tuple[Unread, ...] = ()  # sorted by domain
    servers: tuple[Server, ...] = ()  # socket-table servers by pid, then environment servers in their order
    dropped: tuple[tuple[int, int], ...] = ()  # (domain, announcements past SIGHTINGS_MAX), sorted by domain
    quick: Address | None = None  # the shell's domain and the entries probed from the first moment; None when passive
    done: bool = True  # False for the result so far of a scan that still runs, which holds no `unread`


def cover(reach: Mapping[str, set], physical: frozenset[str]) -> tuple[str, ...]:
    """Pick the fewest interfaces that reach every participant, preferring physical ones, then smaller names."""
    uncovered = set().union(*reach.values())
    picked = []
    while uncovered:
        best = min(reach, key=lambda name: (-len(reach[name] & uncovered), name not in physical, name))
        picked.append(best)
        uncovered -= reach[best]
    return tuple(sorted(picked))


def _reach_groups(reach: Mapping[bytes, set[str]]) -> list[list[bytes]]:
    """Split participants into groups whose reaches share an interface, directly or through other members."""
    parent = {guid: guid for guid in reach}

    def root(guid: bytes) -> bytes:
        while parent[guid] != guid:
            guid = parent[guid] = parent[parent[guid]]
        return guid

    first_on: dict[str, bytes] = {}
    for guid, names in reach.items():
        for name in names:
            if name in first_on:
                parent[root(guid)] = root(first_on[name])
            else:
                first_on[name] = guid
    groups: dict[bytes, list[bytes]] = {}
    for guid in reach:
        groups.setdefault(root(guid), []).append(guid)
    return list(groups.values())


def tranches(sightings: Iterable[Sighting], physical: frozenset[str]) -> tuple[Tranche, ...]:
    """Group sightings into one tranche per reach group of each domain, sorted by domain and then address text.

    A participant reaches the interfaces of its multicast sightings and of its probe sightings off `lo`, or
    only `lo` when the `lo` probe alone found it: every local process answers the `lo` probe, so that sighting
    says nothing about where a participant is bound. Each group's address is the cover of its members'
    interfaces, plus `lo` when a member was found by the `lo` probe alone.
    """
    by_domain: dict[int, list[Sighting]] = {}
    for s in sightings:
        by_domain.setdefault(s.domain, []).append(s)
    result = []
    for domain, seen in by_domain.items():
        firsts: dict[bytes, RawParticipant] = {}
        bound: dict[bytes, set[str]] = {}  # by participant, the interfaces a sighting shows it is bound to
        for s in seen:
            firsts.setdefault(s.participant.guid, s.participant)
            if s.found_by == "multicast" or s.interface != "lo":
                bound.setdefault(s.participant.guid, set()).add(s.interface)
        for group in _reach_groups({guid: bound.get(guid) or {"lo"} for guid in firsts}):
            members = set(group)
            reach: dict[str, set[bytes]] = {}
            for guid in members:
                for name in bound.get(guid, ()):
                    reach.setdefault(name, set()).add(guid)
            interfaces = cover(reach, physical)
            if any(guid not in bound for guid in members):
                interfaces = tuple(sorted({*interfaces, "lo"}))
            result.append(Tranche(
                Address("dds", domain, interfaces),
                tuple(sorted((participant(firsts[guid]) for guid in group), key=lambda p: p.id)),
                tuple(sorted({s.found_by for s in seen if s.participant.guid in members})),
            ))
    return tuple(sorted(result, key=lambda t: (t.address.domain, format_address(t.address))))


def arrival_entry(interface: str, sender: str, addresses: host.Addresses) -> str:
    """Name a packet's arrival by its interface, or by its address on the sender's subnet when it holds several.

    Cyclone bound to an interface's name keeps its first address and announces only that one, so a
    peer on the interface's other subnet cannot answer it. Bound to the address on the peer's
    subnet, Cyclone reaches it. A sender on none of the subnets keeps the interface's name.
    """
    own = addresses.get(interface, ())
    if len(own) < 2:
        return interface
    try:
        peer = ipaddress.IPv4Address(sender)
    except ValueError:
        return interface
    return next((str(a.ip) for a in own if peer in a.network), interface)


def first_sighting(seen: dict[int, set], domain: int, key: object, limit: int = SIGHTINGS_MAX) -> bool:
    """Tell whether a sighting is not yet in `seen`, keeping at most `limit` keys per domain.

    Past the limit nothing more is kept, so every later key of that domain reads as new and the caller can count it.
    """
    keys = seen.setdefault(domain, set())
    if key in keys:
        return False
    if len(keys) < limit:
        keys.add(key)
    return True


def listen(seconds: float, joined: Callable[[tuple[str, ...], tuple[str, ...]], None],
           addresses: host.Addresses | None = None) -> Iterator[Sighting]:
    """Hear SPDP multicast on every domain for `seconds`, yielding each new domain, participant and arrival entry.

    It remembers at most `SIGHTINGS_MAX` sightings per domain; past that it yields every announcement it does not
    remember, for `scan` to count. `joined(interfaces, skipped)` runs once, after the sockets join the group and
    before the first packet.
    `addresses` are this host's IPv4 addresses by interface (`read_addresses` when None).
    """
    if addresses is None:
        addresses = host.read_addresses()
    names = host.interface_names()
    order = host.interface_order(names, host.physical_interfaces())
    group = socket.inet_aton(spdp.GROUP)
    selector = selectors.DefaultSelector()
    failed: set[str] = set()
    try:
        for domain in range(MAX_DOMAIN + 1):
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            # Local DDS processes bind the same port; SO_REUSEADDR lets each socket get a copy of each packet.
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            if sys.platform == "darwin":
                # macOS shares a UDP port only among sockets that all set SO_REUSEPORT, as Cyclone's do there.
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
            sock.setsockopt(socket.IPPROTO_IP, socket.IP_PKTINFO, 1)
            try:
                sock.bind(("", spdp.spdp_port(domain)))
            except OSError:
                # shortcut: a port held without SO_REUSEADDR skips its domain unreported; name it if it ever happens.
                sock.close()
                continue
            selector.register(sock, selectors.EVENT_READ, domain)
            for index, name in order:
                try:
                    member = struct.pack("4s4si", group, socket.inet_aton("0.0.0.0"), index)
                    sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, member)
                except OSError:
                    failed.add(name)
        joined(tuple(name for _, name in order if name not in failed),
               tuple(name for _, name in order if name in failed))
        seen: dict[int, set] = {}  # by domain, the (participant GUID, arrival entry) pairs already yielded
        deadline = time.monotonic() + seconds
        while (remaining := deadline - time.monotonic()) > 0:
            for key, _ in selector.select(remaining):
                datagram, ancillary, _, sender = key.fileobj.recvmsg(65535, socket.CMSG_SPACE(12))
                raw = spdp.parse_spdp(datagram)
                if raw is None:
                    continue
                index = next((struct.unpack_from("i", data)[0] for level, kind, data in ancillary
                              if level == socket.IPPROTO_IP and kind == socket.IP_PKTINFO), 0)
                entry = arrival_entry(names.get(index, f"if{index}"), sender[0], addresses)
                if first_sighting(seen, key.data, (raw.guid, entry)):
                    yield Sighting(key.data, raw, entry, "multicast")
    finally:
        for key in list(selector.get_map().values()):
            key.fileobj.close()
        selector.close()


def _is_from(raw: RawParticipant, pids: Iterable[int]) -> bool:
    props = dict(raw.properties)
    return props.get("__Pid") in {str(pid) for pid in pids} and props.get("__Hostname") == socket.gethostname()


def port_holders(ss_text: str) -> dict[int, tuple[Holder, ...]]:
    """Read `ss -H -ulnp` text and map each domain to the processes that hold one of its DDS unicast port pairs.

    A participant with index i on domain d holds ports 7400 + 250 d + 10 + 2 i and the next one.
    Requiring both ports in one PID keeps out the random ports that land in that range. A PID takes
    the first name the table gives it.
    """
    ports: dict[int, set[int]] = {}
    names: dict[int, str] = {}
    for row in host.socket_rows(ss_text):
        for name, pid in row.users:
            names.setdefault(pid, name)
        for pid in row.pids:
            ports.setdefault(pid, set()).add(row.port)
    holders: dict[int, set[int]] = {}
    for pid, held in ports.items():
        for port in held:
            domain = spdp.unicast_domain(port)
            if domain is not None and port + 1 in held:
                holders.setdefault(domain, set()).add(pid)
    return {domain: tuple(Holder(pid, names.get(pid, "")) for pid in sorted(pids))
            for domain, pids in sorted(holders.items())}


SERVER_PREFIX = "fast-discovery-"  # `ss` cuts the program fast-discovery-server-<version> to 15 characters
SERVER_PORT = 11811  # the port Fast DDS gives a ROS_DISCOVERY_SERVER entry that names none
EPHEMERAL = 32768  # Linux's first ephemeral port; a server listens below it


def discovery_servers(ss_text: str | None, environ: Mapping[str, str]) -> tuple[Server, ...]:
    """Name the Discovery Servers that run on this host and those that `ROS_DISCOVERY_SERVER` points at.

    roslurk reads neither: a Discovery Server's clients send no multicast and do not answer the `lo` probe.
    """
    names: dict[int, str] = {}
    ports: dict[int, set[int]] = {}
    for row in host.socket_rows(ss_text or ""):
        for name, pid in row.users:
            if name.startswith(SERVER_PREFIX):
                names.setdefault(pid, name)
                held = ports.setdefault(pid, set())
                if row.port < EPHEMERAL:
                    held.add(row.port)
    found = [Server("socket table", None, pid, names[pid], tuple(sorted(held))) for pid, held in sorted(ports.items())]
    for entry in environ.get("ROS_DISCOVERY_SERVER", "").split(";"):
        # An empty entry keeps a server id free, so it names no server.
        if entry := entry.strip():
            address = entry if entry.rpartition(":")[2].isdecimal() else f"{entry}:{SERVER_PORT}"
            found.append(Server("environment", address, None, None, ()))
    return tuple(found)


def quick_look(environ: Mapping[str, str], physical: frozenset[str], addresses: host.Addresses) -> Address | None:
    """Name the shell's domain with `lo` and each physical interface that holds one IPv4 address, for `scan` to probe.

    The domain is `ROS_DOMAIN_ID`, or 0 when it is unset. An interface with no address has nothing to bind. One
    with several is left out: a probe bound to one of its addresses also hears the processes of its other
    subnets, and a probe cannot tell which address reaches a process, so the row would name the wrong one.
    Return None when `ROS_DOMAIN_ID` is not a domain id.
    """
    value = environ.get("ROS_DOMAIN_ID") or "0"
    # Python refuses to read an integer of more than 4300 digits, so the leading zeros go first and a long number
    # stops at its length.
    digits = value.lstrip("0") or "0"
    if not (value.isascii() and value.isdecimal() and len(digits) <= 3 and int(digits) <= MAX_DOMAIN):
        return None
    entries = {"lo", *(name for name in physical if len(addresses.get(name, ())) == 1)}
    return Address("dds", int(digits), tuple(sorted(entries)))


def probe_targets(quick: Address | None, domains: Iterable[int]) -> tuple[Address, ...]:
    """List one address per probe: each entry of the quick look, `lo` first, then `lo` on each other local domain."""
    targets = []
    if quick is not None:
        # `probe` gives a domain's own Cyclone id to its first target, so the `lo` observer keeps the plain `lo` config.
        lo_first = sorted(quick.interfaces, key=lambda entry: entry != "lo")
        targets += [Address("dds", quick.domain, (entry,)) for entry in lo_first]
    targets += [Address("dds", domain, ("lo",)) for domain in domains if quick is None or domain != quick.domain]
    return tuple(targets)


def scan_router(environ: Mapping[str, str]) -> tuple[str, int] | None:
    """Name the Zenoh router the scan asks: `ROSLURK_ZENOH_ROUTER`, else rmw_zenoh's `127.0.0.1:7447`.

    The variable lets the slow tests point the scan at their own router, away from a live one on port 7447. It reads
    as the router part of a `zenoh:` address, `HOST` or `HOST:PORT`. A value that names no router gives None and a
    warning, so a mistyped one never falls back to port 7447.
    """
    value = environ.get("ROSLURK_ZENOH_ROUTER")
    if not value:
        return ZENOH_ROUTER
    try:
        return zenoh_router(parse_address(f"zenoh:0:{value}"))
    except ValueError as error:
        log.warning("roslurk: ROSLURK_ZENOH_ROUTER names no router: %s; the scan asks no Zenoh router", error)
        return None


def router_look(router: tuple[str, int]) -> dict[int, RawGraph]:
    """Read every ROS domain behind one Zenoh router, a raw graph per domain; `{}` when no router answers."""
    from roslurk import zenoh_observer

    return zenoh_observer.router_graphs(router, ROUTER_SECONDS)


def zenoh_tranches(graphs: Mapping[int, RawGraph], router: tuple[str, int]) -> tuple[Tranche, ...]:
    """Make one tranche per domain whose graph has a process, sorted by domain, with the address that opens it."""
    entries = parse_address(f"zenoh:0:{router[0]}:{router[1]}").interfaces  # the address of `serve`'s hub
    return tuple(
        Tranche(Address("zenoh", domain, entries),
                tuple(sorted(map(participant, graph.participants), key=lambda p: p.id)), ("router",))
        for domain, graph in sorted(graphs.items()) if graph.participants)


PROBE_POLL = 0.2  # s between two looks at `stopped` while a probe waits for its observers


def probe(targets: Iterable[Address], seconds: float, stopped: threading.Event | None = None) -> Iterator[Sighting]:
    """Watch each target address with a read-only observer for `seconds`, yielding each participant when first seen.

    A target names one domain and one interface entry. The first target of a domain keeps the domain's own Cyclone
    id; each later one gets a spare id above `MAX_DOMAIN`, since a process holds one config per id. Every observer
    stops when the time is up, within `PROBE_POLL` s of `stopped` being set, or when the caller closes the
    generator. An observer on `lo` that fails to start ends the probe with its error. One on another entry is
    skipped with a warning: an interface can lose its address between the host's answer and the start.
    """
    delivered: queue.SimpleQueue[tuple[Address, RawGraph]] = queue.SimpleQueue()
    started: list["Observer"] = []
    own: set[int] = set()  # the domains whose own id a target of this probe took
    spare = itertools.count(MAX_DOMAIN + 1)
    try:
        for target in targets:
            instance = next(spare) if target.domain in own else None
            own.add(target.domain)
            observer = None
            try:
                # An address that names its interfaces takes no config from the environment, so the probe passes none.
                observer = open_observer(target, {}, instance)
                observer.start(lambda raw, target=target: delivered.put((target, raw)))
            except Exception as error:
                if observer is not None:
                    observer.stop()  # A start that failed half way leaves its DDS entities to this call.
                if target.interfaces == ("lo",):
                    raise
                log.warning("roslurk: no probe of %s: %s", format_address(target), error)
                continue
            started.append(observer)
        seen: set[tuple[Address, bytes]] = set()
        deadline = time.monotonic() + seconds
        while (remaining := deadline - time.monotonic()) > 0 and not (stopped and stopped.is_set()):
            try:
                target, raw = delivered.get(timeout=min(remaining, PROBE_POLL) if stopped else remaining)
            except queue.Empty:
                continue
            for found in raw.participants:
                if (target, found.guid) not in seen:
                    seen.add((target, found.guid))
                    yield Sighting(target.domain, found, target.interfaces[0], "probe")
    finally:
        for observer in started:
            observer.stop()


class _Found:
    """Hold the sightings one scan keeps, from its listener loop and its probe thread, under one lock."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._sightings: list[Sighting] = []
        self._kept: Counter[int] = Counter()
        self._dropped: Counter[int] = Counter()

    def add(self, sighting: Sighting) -> bool:
        """Keep a sighting, or count it as dropped when its domain already holds `SIGHTINGS_MAX`; say which."""
        with self._lock:
            if self._kept[sighting.domain] >= SIGHTINGS_MAX:
                self._dropped[sighting.domain] += 1
                return False
            self._kept[sighting.domain] += 1
            self._sightings.append(sighting)
            return True

    def copy(self) -> tuple[list[Sighting], tuple[tuple[int, int], ...]]:
        """Return the kept sightings and the `(domain, dropped)` counts, sorted by domain, as they are now."""
        with self._lock:
            return list(self._sightings), tuple(sorted(self._dropped.items()))


class _Reporter:
    """Call `report` from one thread, `every` s after the first change it has not reported, until stopped."""

    def __init__(self, report: Callable[[], None], every: float):
        self._report = report
        self._every = every
        self._changed = threading.Event()
        self._stopped = threading.Event()
        self._error: Exception | None = None
        self._thread = threading.Thread(target=self._run, name="roslurk-scan-report", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def check(self) -> None:
        """Raise again the error `report` raised in the thread, which ended its reports."""
        if self._error is not None:
            raise self._error

    def changed(self) -> None:
        """Mark the result as changed since the last report."""
        self._changed.set()

    def stop(self) -> None:
        """End the thread and wait for it; a change not yet reported stays unreported."""
        self._stopped.set()
        self._changed.set()
        if self._thread.is_alive():
            self._thread.join()

    def _run(self) -> None:
        while True:
            self._changed.wait()
            # The wait gathers a burst of sightings into one report.
            if self._stopped.wait(self._every):
                return
            self._changed.clear()
            try:
                self._report()
            except Exception as error:  # raised again in the calling thread when the scan ends
                self._error = error
                return


class _ScanRun:
    """Carry what one `scan` call learns off its own loop: the interfaces its listener joined, and its probe thread."""

    def __init__(self, targets: tuple[Address, ...], seconds: float, add: Callable[[Sighting], object],
                 started: Callable[[], None]):
        self.interfaces: tuple[str, ...] = ()
        self.skipped: tuple[str, ...] = ()
        self.start = time.monotonic()  # monotonic s; set again when the sockets join, so `on_first` counts from there
        self._targets = targets
        self._seconds = seconds
        self._add = add
        self._started = started
        self._error: Exception | None = None
        self._stop = threading.Event()
        self._prober = threading.Thread(target=self._probe, name="roslurk-probe", daemon=True)

    def joined(self, interfaces: tuple[str, ...], skipped: tuple[str, ...]) -> None:
        """Keep the joined interfaces and the time, tell the caller, and start the probes."""
        self.interfaces, self.skipped, self.start = interfaces, skipped, time.monotonic()
        self._started()
        if self._targets:
            self._prober.start()

    def stop(self) -> None:
        """Tell the probes to end now, before their time is up."""
        self._stop.set()

    def join(self) -> None:
        """Wait for the probe thread, when it started."""
        if self._prober.is_alive():
            self._prober.join()

    def check(self) -> None:
        """Raise again the error the probe raised in its thread."""
        if self._error is not None:
            raise self._error

    def _probe(self) -> None:
        try:
            for sighting in probe(self._targets, self._seconds, self._stop):
                self._add(sighting)
        except Exception as error:  # raised again in the calling thread after the join
            self._error = error


def scan(seconds: float, on_start: Callable | None = None, on_first: Callable | None = None,
         passive: bool = False, drop_pids: Iterable[int] = (), environ: Mapping[str, str] = os.environ,
         on_partial: Callable[[ScanResult], None] | None = None,
         partial_every: float = PARTIAL_SECONDS) -> ScanResult:
    """Listen for `seconds`, probe unless passive, and group what was found into tranches, reporting them as found.

    Unless passive, the scan first asks the Zenoh router of `scan_router` once, when it names one, and every result
    holds one tranche per domain behind it, after the DDS tranches of that domain. Unless passive, the probes watch the shell's domain on
    `lo` and on each physical interface (`quick_look`), and each local domain on `lo`.
    `on_start(interfaces, skipped, probed, quick)` runs once before listening;
    `on_first(domain, interface, seconds_since_start)` runs at the first multicast sighting of each domain.
    `on_partial(result)` gets the result so far, with `done` false and no `unread`: once after `on_start`, then
    `partial_every` s after each change not yet reported, one call at a time, and never after `scan` returns. An
    error it raises ends the reports and rises from `scan` when the listening time is over. The returned result
    has `done` true. A probed local domain with no tranche goes into `unread`, with the
    processes that hold its port pairs; `servers` names the Discovery Servers of the socket table and of the
    `ROS_DISCOVERY_SERVER` that `environ` gives. Every sighting of a process of this host whose PID is in
    `drop_pids` is left out, as is every sighting of this process. A domain keeps at most `SIGHTINGS_MAX`
    sightings, in the order they come; `dropped` counts the rest.
    """
    not_ours = (os.getpid(), *drop_pids)
    not_checked = NOT_CHECKED
    holders: dict[int, tuple[Holder, ...]] = {}
    table = None
    quick = None
    zenoh_rows: tuple[Tranche, ...] = ()
    addresses = host.read_addresses()
    physical = host.physical_interfaces()
    if not passive:
        # The router look ends before the listener joins, so the first result so far holds its rows.
        if (router := scan_router(environ)) is not None:
            zenoh_rows = zenoh_tranches(router_look(router), router)
            not_checked = (*NOT_CHECKED[:-1], OTHER_ROUTERS)
        table = host.read_socket_table()
        if table is None:
            not_checked += (NO_SS,)
        else:
            holders = port_holders(table)
        quick = quick_look(environ, physical, addresses)
    probed = tuple(sorted(holders))
    servers = discovery_servers(table, environ)
    # An address of a physical interface counts as physical, so the cover still prefers it.
    preferred = physical | {str(a.ip) for name in physical for a in addresses.get(name, ())}
    found = _Found()

    def result(done: bool) -> ScanResult:
        sightings, dropped = found.copy()
        rows = tranches(sightings, preferred)
        # A Zenoh row says nothing of the DDS processes that hold a domain's port pairs.
        read = {t.address.domain for t in rows}
        # Only the end of the listening time says that a probe read nothing.
        unread = tuple(Unread(domain, holders[domain]) for domain in probed if domain not in read) if done else ()
        # A stable sort keeps the DDS rows of a domain in their order, before its Zenoh row.
        rows = tuple(sorted(rows + zenoh_rows, key=lambda t: (t.address.domain, t.address.transport == "zenoh")))
        return ScanResult(seconds, run.interfaces, run.skipped, probed, rows, not_checked, unread, servers, dropped,
                          quick, done)

    reported: list[ScanResult] = []  # the last result `on_partial` got

    def report() -> None:
        partial = result(False)
        # A sighting can leave every row as it was: a participant heard on one more interface of its row.
        if on_partial and reported != [partial]:
            reported[:] = [partial]
            on_partial(partial)

    reporter = _Reporter(report, partial_every) if on_partial else None

    def add(sighting: Sighting) -> bool:
        # Cyclone announces each probe by multicast on lo, and the probes of one domain find each other, so both the
        # listener and the probes meet this process.
        if _is_from(sighting.participant, not_ours):
            return False
        kept = found.add(sighting)
        if kept and reporter:
            reporter.changed()
        return kept

    def started() -> None:
        if on_start:
            on_start(run.interfaces, run.skipped, probed, quick)
        if reporter:
            report()
            reporter.start()

    run = _ScanRun(probe_targets(quick, probed), seconds, add, started)
    heard: set[int] = set()
    try:
        for sighting in listen(seconds, run.joined, addresses):
            if add(sighting) and sighting.domain not in heard:
                heard.add(sighting.domain)
                if on_first:
                    on_first(sighting.domain, sighting.interface, time.monotonic() - run.start)
    except BaseException:
        run.stop()  # The listener ended early, as on Ctrl-C, so the probes do not wait out the listening time.
        raise
    finally:
        try:
            run.join()
        finally:
            if reporter:
                reporter.stop()
    run.check()
    if reporter:
        reporter.check()
    return result(True)
