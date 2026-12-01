"""What differs between two snapshots, one `Change` per fact, keyed by names so that two launches compare.

A fact is a node, a topic, a service or an action, or one node's link to one of them as publisher, subscriber, server
or client. `diff` gives the facts that were added, removed or have another value. `listed` keeps the ones a command
shows, and `folded` names those that another line of a text implies. A DDS id is new at every start, so no key holds
one; a node's value names its participants, so a restart is a `changed` node.
"""

from dataclasses import dataclass

from roslurk.model import Endpoint, Participant, Snapshot
from roslurk.query import is_infrastructure, name_matches

OPS = ("added", "removed", "changed")
KINDS = ("node", "topic", "service", "action")
ROLES = ("publisher", "subscriber", "server", "client")


@dataclass(frozen=True)
class Change:
    """One fact that one of two snapshots lacks, or that has another value in each."""

    op: str  # one of OPS
    kind: str  # one of KINDS: what `name` names
    name: str  # a node id, or a topic, service or action name
    role: str | None  # None for an entry; one of ROLES for a link
    node: str | None  # a link's node id; None for an entry, and for the endpoints that no node claims
    before: tuple[str, ...]  # the fact's value in the old snapshot; empty when added
    after: tuple[str, ...]  # the fact's value in the new snapshot; empty when removed

    @property
    def key(self) -> str:
        """Name the fact by names alone, as `topic:/chatter:subscriber:/demo/late_node`."""
        entry = f"{self.kind}:{self.name}"
        return entry if self.role is None else f"{entry}:{self.role}:{self.node or ''}"


_Fact = tuple[str, str, str | None, str | None]  # kind, name, role, node


def _links(ends: tuple[Endpoint, ...]) -> dict[str | None, tuple[str, ...]]:
    values: dict[str | None, list[str]] = {}
    for e in ends:
        values.setdefault(e.node, []).append(f"{e.type} {e.reliability} {e.durability}")
    return {node: tuple(sorted(found)) for node, found in values.items()}


def _facts(snapshot: Snapshot, processes: bool) -> dict[_Fact, tuple[str, ...]]:
    facts: dict[_Fact, tuple[str, ...]] = {}
    for n in snapshot.nodes:
        facts["node", n.id, None, None] = tuple(sorted(n.participants)) if processes else ()
    for t in snapshot.topics:
        facts["topic", t.name, None, None] = tuple(sorted(t.types))
        for role, ends in (("publisher", t.publishers), ("subscriber", t.subscribers)):
            for node, value in _links(ends).items():
                facts["topic", t.name, role, node] = value
    for kind, entries in (("service", snapshot.services), ("action", snapshot.actions)):
        for entry in entries:
            facts[kind, entry.name, None, None] = tuple(sorted(entry.types))
            for role, nodes in (("server", entry.servers), ("client", entry.clients)):
                for node in nodes:
                    facts[kind, entry.name, role, node] = ()
    return facts


def _order(fact: _Fact) -> tuple[int, str, int, bool, str]:
    kind, name, role, node = fact
    place = 0 if role is None else 1 + ROLES.index(role)
    return KINDS.index(kind), name, place, node is not None, node or ""


def diff(old: Snapshot, new: Snapshot, processes: bool = True) -> tuple[Change, ...]:
    """List the facts that differ, sorted by kind, name, role and node.

    Without `processes` a node has no value, so no node is ever `changed`: two launches differ in every participant.
    """
    before, after = _facts(old, processes), _facts(new, processes)
    changes = []
    for fact in {**before, **after}:
        if fact not in before:
            changes.append((fact, "added"))
        elif fact not in after:
            changes.append((fact, "removed"))
        elif before[fact] != after[fact]:
            changes.append((fact, "changed"))
    changes.sort(key=lambda found: _order(found[0]))
    return tuple(Change(op, *fact, before.get(fact, ()), after.get(fact, ())) for fact, op in changes)


def named_participants(changes: tuple[Change, ...], old: Snapshot, new: Snapshot) -> tuple[Participant, ...]:
    """Give the participants that the node changes name, taken from the old or the new snapshot, sorted by id."""
    named = {i for c in changes if c.kind == "node" for i in (*c.before, *c.after)}
    found = {p.id: p for p in (*old.participants, *new.participants) if p.id in named}
    return tuple(found[i] for i in sorted(found))


def listed(changes: tuple[Change, ...], show_hidden: bool = False, pattern: str | None = None) -> tuple[Change, ...]:
    """Keep the changes a command shows: on no infrastructure name, and on a name or a node the pattern matches."""

    def keep(c: Change) -> bool:
        nodes = () if c.node is None else (c.node,)
        if not show_hidden and (is_infrastructure(c.kind, c.name) or any(is_infrastructure("node", n) for n in nodes)):
            return False
        return pattern is None or any(name_matches(n, pattern) for n in (c.name, *nodes))

    return tuple(c for c in changes if keep(c))


def _count_alone(c: Change) -> bool:
    """Tell whether a link changed in its number of endpoints and in no type, reliability or durability."""
    return c.op == "changed" and len(c.before) != len(c.after) and set(c.before) == set(c.after)


def folded(changes: tuple[Change, ...]) -> frozenset[Change]:
    """Name the changes that another line of a text implies.

    The line of a node that came or went implies its links; the links of a topic, service or action that came or
    went imply it. The line of a node whose processes changed implies the links that only have more or fewer
    endpoints: for up to 20 s after a hard kill and a respawn, both processes' endpoints are in the graph.
    """
    moved = {c.name for c in changes if c.kind == "node" and c.op != "changed"}
    with_new_processes = {c.name for c in changes if c.kind == "node" and c.op == "changed"}

    def implied(c: Change) -> bool:
        if c.role is None:
            return c.kind != "node" and c.op != "changed"
        return c.node in moved or (c.node in with_new_processes and _count_alone(c))

    return frozenset(c for c in changes if implied(c))
