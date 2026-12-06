"""Wiring checks over one snapshot: QoS pairs that never match, two types on a topic, duplicates, calls with no server.

Each check is one `Check` record in `ALL`: a pure function of a `Snapshot` that returns `Finding`s, one per
subject, and a function that spells out a finding's facts in words. `CHECKS`, `SEVERITY` and `DEFAULT_CHECKS`
derive from `ALL`, so adding a check means one record and its two functions. `diagnose` runs the checks a caller
names and filters and sorts what they found into a `Report`; `finding_detail` gives the words, which the terminal
table and the doctor message both carry. Nothing here reads the network, a file or the environment, so
`roslurk doctor` and `roslurk serve` share the same checks.
"""

from __future__ import annotations

from collections.abc import Callable, Collection
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from roslurk.labels import node_list, plural
from roslurk.model import Endpoint, Snapshot, Source
from roslurk.query import GraphIndex, is_infrastructure, name_matches

if TYPE_CHECKING:  # messages.py imports this module to write the doctor message.
    from roslurk.messages import CheckName

SEVERITIES = ("error", "warning", "info")  # Most severe first.
# A writer matches a reader only when its durability ranks at least the reader's (DDS 1.4, 2.2.3, Durability).
RANK = {"volatile": 0, "transient_local": 1, "transient": 2, "persistent": 3}


@dataclass(frozen=True)
class Finding:
    """One fault one check found about one topic, node, service or action, with the endpoints and processes involved."""

    check: CheckName
    severity: str  # SEVERITY[check]
    subject: str  # a topic name; a node id for duplicate; a service or action name for no-server
    related: tuple[str, ...]  # near-name: the write-only topic names; no-server: the client node ids; sorted; else empty
    writers: tuple[str, ...]  # endpoint ids of the writers involved, sorted
    readers: tuple[str, ...]  # endpoint ids of the readers involved, sorted
    participants: tuple[str, ...]  # duplicate and unclaimed: participant ids, sorted; else empty


@dataclass(frozen=True)
class Report:
    """The findings `diagnose` kept for one snapshot, sorted most severe first, and how many it hid."""

    source: Source
    checks: tuple[CheckName, ...]  # the checks that ran, in CHECKS order
    findings: tuple[Finding, ...]  # sorted: severity (SEVERITIES order), check (CHECKS order), subject
    hidden: int  # info findings on infrastructure names that `diagnose` left out


@dataclass(frozen=True)
class Check:
    """One wiring check: its name, severity and default, what its findings are about, and its two functions."""

    name: CheckName
    severity: str  # one of SEVERITIES
    default: bool  # true when it runs without `--check`
    subject_kind: Literal["topic", "node", "service"]  # what a finding's `subject` names, for the infrastructure rule
    run: Callable[[Snapshot], tuple[Finding, ...]]  # one finding per subject
    detail: Callable[[Finding, GraphIndex], str]  # the facts of one finding, after its subject


def _finding(check: CheckName, subject: str, writers=(), readers=(), related=(), participants=()) -> Finding:
    return Finding(check, SEVERITY[check], subject, tuple(sorted(related)),
                   tuple(sorted(e.id for e in writers)), tuple(sorted(e.id for e in readers)),
                   tuple(sorted(set(participants))))


def check_reliability(snapshot: Snapshot) -> tuple[Finding, ...]:
    """Flag each topic where a best_effort writer meets a reliable reader, which then receives nothing.

    A Zenoh snapshot gets no finding: rmw_zenoh matches every publisher with every subscription of a topic, whatever
    their QoS (rmw_zenoh `docs/design.md`, "Quality of Service").
    """
    if snapshot.source.transport == "zenoh":
        return ()
    found = []
    for t in snapshot.topics:
        writers = [w for w in t.publishers if w.reliability == "best_effort"]
        readers = [r for r in t.subscribers if r.reliability == "reliable"]
        if writers and readers:
            found.append(_finding("reliability", t.name, writers, readers))
    return tuple(found)


def check_durability(snapshot: Snapshot) -> tuple[Finding, ...]:
    """Flag each topic where a writer's durability ranks below a reader's, naming both sides of each such pair.

    A Zenoh snapshot gets no finding, as in `check_reliability`.
    """
    if snapshot.source.transport == "zenoh":
        return ()
    found = []
    for t in snapshot.topics:
        writers = [w for w in t.publishers if any(RANK[w.durability] < RANK[r.durability] for r in t.subscribers)]
        readers = [r for r in t.subscribers if any(RANK[w.durability] < RANK[r.durability] for w in t.publishers)]
        if writers:
            found.append(_finding("durability", t.name, writers, readers))
    return tuple(found)


def check_types(snapshot: Snapshot) -> tuple[Finding, ...]:
    """Flag each topic that carries two or more type names, naming every writer and reader on it."""
    return tuple(_finding("types", t.name, t.publishers, t.subscribers) for t in snapshot.topics if len(t.types) > 1)


def check_duplicate(snapshot: Snapshot) -> tuple[Finding, ...]:
    """Flag each node name that two or more processes announce."""
    return tuple(_finding("duplicate", n.id, participants=n.participants)
                 for n in snapshot.nodes if len(n.participants) > 1)


def check_no_server(snapshot: Snapshot) -> tuple[Finding, ...]:
    """Flag each service and each action that has a client and no server, naming the client nodes.

    A service or action with an infrastructure name gets no finding: every node holds clients of other nodes'
    parameter services, and those nodes may be down by design.
    """
    return tuple(_finding("no-server", entry.name, related=entry.clients)
                 for kind, entries in (("service", snapshot.services), ("action", snapshot.actions))
                 for entry in entries
                 if entry.clients and not entry.servers and not is_infrastructure(kind, entry.name))


def check_unclaimed(snapshot: Snapshot) -> tuple[Finding, ...]:
    """Flag each topic with an endpoint that no node claims, as a plain DDS program's endpoints are."""
    found = []
    for t in snapshot.topics:
        writers = [w for w in t.publishers if w.node is None]
        readers = [r for r in t.subscribers if r.node is None]
        if writers or readers:
            found.append(_finding("unclaimed", t.name, writers, readers,
                                  participants=[e.participant for e in (*writers, *readers)]))
    return tuple(found)


def _delete_keys(name: str) -> set[str]:
    return {name, *(name[:i] + name[i + 1:] for i in range(len(name)))}


def _last_part(name: str) -> str:
    return name.rpartition("/")[2]


def near_rule(read: str, written: str) -> str | None:
    """Name the rule that pairs a read-only topic with a write-only one: one edit apart wins over the same last part."""
    if read == written:
        return None
    if _delete_keys(read) & _delete_keys(written):
        return "one edit apart"
    if _last_part(read) == _last_part(written):
        return "same last part"
    return None


def check_near_name(snapshot: Snapshot) -> tuple[Finding, ...]:
    """Flag each read-only topic next to a write-only topic of a shared type whose name looks like a typo of it.

    Two names are one edit apart when their delete keys meet: the name, and the name with one character left out.
    An index of the write-only names by key and by last part keeps the cost in step with the total name length,
    not with the number of pairs.
    """
    written = [t for t in snapshot.topics if t.publishers and not t.subscribers]
    by_key: dict[str, set[int]] = {}
    by_last: dict[str, set[int]] = {}
    for i, t in enumerate(written):
        for key in _delete_keys(t.name):
            by_key.setdefault(key, set()).add(i)
        by_last.setdefault(_last_part(t.name), set()).add(i)
    found = []
    for t in snapshot.topics:
        if t.publishers or not t.subscribers:
            continue
        candidates = by_last.get(_last_part(t.name), set()).union(*(by_key.get(k, ()) for k in _delete_keys(t.name)))
        related = [written[i] for i in sorted(candidates)
                   if set(written[i].types) & set(t.types) and near_rule(t.name, written[i].name)]
        if related:
            found.append(_finding("near-name", t.name, [w for r in related for w in r.publishers], t.subscribers,
                                  related=[r.name for r in related]))
    return tuple(found)


def check_dead_end(snapshot: Snapshot) -> tuple[Finding, ...]:
    """Flag each topic that has writers and no reader, or readers and no writer."""
    return tuple(_finding("dead-end", t.name, t.publishers, t.subscribers)
                 for t in snapshot.topics if not t.publishers or not t.subscribers)


def _ends(finding: Finding, graph: GraphIndex) -> tuple[list[Endpoint], list[Endpoint]]:
    ends = graph.endpoints
    return [ends[i] for i in finding.writers if i in ends], [ends[i] for i in finding.readers if i in ends]


def _nodes(side: list[Endpoint]) -> str:
    return node_list(e.node for e in side)


def _labels(ids: tuple[str, ...], graph: GraphIndex) -> str:
    return ", ".join(map(graph.label, ids))


def _durabilities(side: list[Endpoint]) -> str:
    return "/".join(sorted({e.durability for e in side}, key=RANK.__getitem__))


def detail_reliability(finding: Finding, graph: GraphIndex) -> str:
    """Name the nodes on both sides, as `best_effort /lidar -> reliable /slam`."""
    writers, readers = _ends(finding, graph)
    return f"best_effort {_nodes(writers)} -> reliable {_nodes(readers)}"


def detail_durability(finding: Finding, graph: GraphIndex) -> str:
    """Name each side's durabilities by rank and its nodes, as `volatile /map_server -> transient_local /rviz`."""
    writers, readers = _ends(finding, graph)
    return f"{_durabilities(writers)} {_nodes(writers)} -> {_durabilities(readers)} {_nodes(readers)}"


def detail_types(finding: Finding, graph: GraphIndex) -> str:
    """Name the writer and reader nodes of each type, as `pkg/msg/A /lidar -> /slam; pkg/msg/B - -> /old_slam`."""
    writers, readers = _ends(finding, graph)
    types = sorted({e.type for e in (*writers, *readers)})
    return "; ".join(f"{ty} {_nodes([e for e in writers if e.type == ty])} -> "
                     f"{_nodes([e for e in readers if e.type == ty])}" for ty in types)


def detail_duplicate(finding: Finding, graph: GraphIndex) -> str:
    """Name the processes that announce the node, as `2 processes: talker[11] on robot, talker[12] on robot`."""
    return f"{plural(len(finding.participants), 'process', 'processes')}: {_labels(finding.participants, graph)}"


def detail_no_server(finding: Finding, graph: GraphIndex) -> str:
    """Say whether a service or an action lacks its server, and name the clients, as `clients: /rviz2`."""
    kind = "action" if any(a.name == finding.subject and not a.servers for a in graph.snapshot.actions) else "service"
    return f"{kind} with no server; clients: {node_list(finding.related)}"


def detail_unclaimed(finding: Finding, graph: GraphIndex) -> str:
    """Count the endpoints with no node and name their processes, as `1 writer, 0 readers with no node, in p[7]`."""
    writers, readers = _ends(finding, graph)
    return (f"{plural(len(writers), 'writer')}, {plural(len(readers), 'reader')} with no node, "
            f"in {_labels(finding.participants, graph)}")


def detail_near_name(finding: Finding, graph: GraphIndex) -> str:
    """Name each written topic and the rule that pairs it, as `no writer; written: /joint_states (one edit apart)`."""
    return "no writer; written: " + ", ".join(f"{name} ({near_rule(finding.subject, name)})"
                                              for name in finding.related)


def detail_dead_end(finding: Finding, graph: GraphIndex) -> str:
    """Name the nodes on both sides as a topic row of `ls` does, as `/robot/state_publisher -> -`."""
    writers, readers = _ends(finding, graph)
    return f"{_nodes(writers)} -> {_nodes(readers)}"


ALL = (
    Check("reliability", "error", True, "topic", check_reliability, detail_reliability),
    Check("durability", "error", True, "topic", check_durability, detail_durability),
    Check("types", "error", True, "topic", check_types, detail_types),
    Check("duplicate", "warning", True, "node", check_duplicate, detail_duplicate),
    Check("no-server", "warning", True, "service", check_no_server, detail_no_server),
    Check("unclaimed", "info", True, "topic", check_unclaimed, detail_unclaimed),
    Check("near-name", "info", True, "topic", check_near_name, detail_near_name),
    # A dead end is often normal, so this check runs only when asked for.
    Check("dead-end", "info", False, "topic", check_dead_end, detail_dead_end),
)
CHECKS: tuple[CheckName, ...] = tuple(c.name for c in ALL)
SEVERITY: dict[CheckName, str] = {c.name: c.severity for c in ALL}
DEFAULT_CHECKS: tuple[CheckName, ...] = tuple(c.name for c in ALL if c.default)
_BY_NAME: dict[CheckName, Check] = {c.name: c for c in ALL}


def _names(finding: Finding) -> tuple[str, ...]:
    return (finding.subject, *finding.related)


def diagnose(snapshot: Snapshot, checks: Collection[str] = DEFAULT_CHECKS, show_hidden: bool = False,
             pattern: str | None = None, ignore: tuple[str, ...] = ()) -> Report:
    """Run the named checks once each, keep the pattern's findings, drop the ignored ones and sort the rest.

    An info finding on an infrastructure name, such as `/rosout`, is left out and counted unless `show_hidden`;
    an error or a warning always stays, since a QoS fault on `/tf_static` is a real fault. A name outside
    `CHECKS` raises `ValueError`.
    """
    for name in checks:
        if name not in CHECKS:
            raise ValueError(f"unknown check '{name}'")
    ran: tuple[CheckName, ...] = tuple(c for c in CHECKS if c in checks)
    found = [f for c in ran for f in _BY_NAME[c].run(snapshot)]
    if pattern is not None:
        found = [f for f in found if any(name_matches(n, pattern) for n in _names(f))]
    found = [f for f in found if not any(name_matches(n, p) for n in _names(f) for p in ignore)]
    kept, hidden = [], 0
    for f in found:
        if not show_hidden and f.severity == "info" and is_infrastructure(_BY_NAME[f.check].subject_kind, f.subject):
            hidden += 1
        else:
            kept.append(f)
    kept.sort(key=lambda f: (SEVERITIES.index(f.severity), CHECKS.index(f.check), f.subject))
    return Report(snapshot.source, ran, tuple(kept), hidden)


def finding_detail(finding: Finding, graph: GraphIndex) -> str:
    """Spell out the facts of a finding after its subject, as `best_effort /lidar -> reliable /slam`."""
    return _BY_NAME[finding.check].detail(finding, graph)


def severity_counts(report: Report) -> dict[str, int]:
    """Count the report's findings of each severity, keyed in `SEVERITIES` order."""
    return {s: sum(f.severity == s for f in report.findings) for s in SEVERITIES}
