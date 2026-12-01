"""Questions asked of one snapshot: which entries match a filter, and which names are ROS infrastructure."""

from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import astuple, dataclass
from fnmatch import fnmatchcase

from roslurk.labels import process_label
from roslurk.model import Action, Endpoint, Node, Participant, Service, Snapshot, Source, Topic

# Topics and services that every ROS system has; the browser view hides the same topics.
INFRA_TOPICS = frozenset({"/rosout", "/parameter_events", "/clock", "/tf", "/tf_static"})
PARAMETER_SERVICES = frozenset({
    "describe_parameters", "get_parameter_types", "get_parameters", "list_parameters",
    "set_parameters", "set_parameters_atomically", "get_type_description",
})


@dataclass(frozen=True)
class Selection:
    """The nodes, topics, services and actions of one snapshot that passed a filter, in snapshot order."""

    nodes: tuple[Node, ...]
    topics: tuple[Topic, ...]
    services: tuple[Service, ...]
    actions: tuple[Action, ...]

    @property
    def empty(self) -> bool:
        """Tell whether the filter kept no node, no topic, no service and no action."""
        return not (self.nodes or self.topics or self.services or self.actions)


@dataclass(frozen=True)
class Counts:
    nodes: int
    topics: int
    services: int
    actions: int


def is_infrastructure(kind: str, name: str) -> bool:
    """Tell whether a node, topic, service or action name belongs to ROS itself and not to the user."""
    if any(part.startswith("_") for part in name.split("/")):
        return True
    if kind == "topic":
        return name in INFRA_TOPICS
    if kind == "service":
        return name.rpartition("/")[2] in PARAMETER_SERVICES
    return False


def name_matches(name: str, pattern: str) -> bool:
    """Match `/perception` at name-part boundaries, and `talk` anywhere in the name."""
    if pattern.startswith("/"):
        return fnmatchcase(name, pattern) or fnmatchcase(name, pattern.rstrip("/") + "/*")
    return fnmatchcase(name, f"*{pattern}*")


def select(snapshot: Snapshot, pattern: str | None = None, type_glob: str | None = None,
           show_hidden: bool = False) -> Selection:
    """Keep the entries that pass every given filter; a type filter keeps no node, since nodes have no type."""

    def keep(kind: str, name: str, types: tuple[str, ...] | None = None) -> bool:
        if not show_hidden and is_infrastructure(kind, name):
            return False
        if pattern is not None and not name_matches(name, pattern):
            return False
        if type_glob is not None:
            return types is not None and any(fnmatchcase(t, f"*{type_glob}*") for t in types)
        return True

    return Selection(
        tuple(n for n in snapshot.nodes if keep("node", n.id)),
        tuple(t for t in snapshot.topics if keep("topic", t.name, t.types)),
        tuple(s for s in snapshot.services if keep("service", s.name, s.types)),
        tuple(a for a in snapshot.actions if keep("action", a.name, a.types)),
    )


def counts(selection: Selection) -> Counts:
    return Counts(len(selection.nodes), len(selection.topics), len(selection.services), len(selection.actions))


def hidden_counts(snapshot: Snapshot, pattern: str | None = None, type_glob: str | None = None) -> Counts:
    """Count, kind by kind, the entries that pass the filters but that the infrastructure rule hides."""
    every = astuple(counts(select(snapshot, pattern, type_glob, show_hidden=True)))
    shown = astuple(counts(select(snapshot, pattern, type_glob)))
    return Counts(*(a - b for a, b in zip(every, shown)))


@dataclass(frozen=True)
class GraphIndex:
    """One snapshot with a table per kind of entry, for every reader that looks an id or a name up."""

    snapshot: Snapshot
    participants: Mapping[str, Participant]  # by id
    nodes: Mapping[str, Node]  # by id
    topics: Mapping[str, Topic]  # by name
    endpoints: Mapping[str, Endpoint]  # by id: every writer and reader of every topic
    published: Mapping[str, tuple[str, ...]]  # node id -> the names of the topics it writes, sorted
    subscribed: Mapping[str, tuple[str, ...]]  # node id -> the names of the topics it reads, sorted

    def label(self, participant_id: str) -> str:
        """Name the process of a participant, or give the first 8 characters of an id the snapshot lacks."""
        participant = self.participants.get(participant_id)
        return process_label(participant) if participant is not None else participant_id[:8]


def index(snapshot: Snapshot) -> GraphIndex:
    """Build the tables of a snapshot in one read of it; a node that writes or reads nothing has an empty tuple."""
    endpoints: dict[str, Endpoint] = {}
    published: dict[str, set[str]] = {n.id: set() for n in snapshot.nodes}
    subscribed: dict[str, set[str]] = {n.id: set() for n in snapshot.nodes}
    for topic in snapshot.topics:
        for side, names in ((topic.publishers, published), (topic.subscribers, subscribed)):
            for e in side:
                endpoints[e.id] = e
                if e.node is not None:
                    names.setdefault(e.node, set()).add(topic.name)
    return GraphIndex(
        snapshot,
        {p.id: p for p in snapshot.participants},
        {n.id: n for n in snapshot.nodes},
        {t.name: t for t in snapshot.topics},
        endpoints,
        {node: tuple(sorted(names)) for node, names in published.items()},
        {node: tuple(sorted(names)) for node, names in subscribed.items()},
    )


def there(index: GraphIndex, name: str) -> bool:
    """Tell whether a name is up: a node, a topic with a publisher, or a service or an action with a server."""
    topic = index.topics.get(name)
    served = (*index.snapshot.services, *index.snapshot.actions)
    return (name in index.nodes or (topic is not None and bool(topic.publishers))
            or any(e.name == name and e.servers for e in served))


@dataclass(frozen=True)
class Summary:
    """The one-screen overview of a snapshot: counts, processes, hosts, vendors and namespace groups."""

    source: Source
    visible: Counts
    hidden: Counts
    processes: int  # number of participants
    hosts: tuple[str, ...]  # distinct known host names, sorted
    vendors: tuple[tuple[str, int], ...]  # (vendor, participant count), sorted by vendor
    groups: tuple[tuple[str, Counts], ...]  # (first-level namespace, visible counts), sorted by name


def vendor_counts(participants: Iterable[Participant]) -> tuple[tuple[str, int], ...]:
    """Count the participants of each DDS vendor, as `(vendor, count)` pairs sorted by vendor."""
    return tuple(sorted(Counter(p.vendor for p in participants).items()))


def group_of(name: str) -> str:
    """Return the first-level namespace of a name: `/perception` for `/perception/detector`, `/` for `/chatter`."""
    return "/" + name.split("/")[1] if name.count("/") >= 2 else "/"


def summarize(snapshot: Snapshot, show_hidden: bool = False) -> Summary:
    """Count what the snapshot holds, with infrastructure hidden unless `show_hidden` is true."""
    visible = select(snapshot, show_hidden=show_hidden)
    per_group: dict[str, Counter] = {}
    for kind, names in (
        ("nodes", [n.id for n in visible.nodes]),
        ("topics", [t.name for t in visible.topics]),
        ("services", [s.name for s in visible.services]),
        ("actions", [a.name for a in visible.actions]),
    ):
        for name in names:
            per_group.setdefault(group_of(name), Counter())[kind] += 1
    fields = ("nodes", "topics", "services", "actions")
    return Summary(
        source=snapshot.source,
        visible=counts(visible),
        hidden=Counts(0, 0, 0, 0) if show_hidden else hidden_counts(snapshot),
        processes=len(snapshot.participants),
        hosts=tuple(sorted({p.host for p in snapshot.participants if p.host is not None})),
        vendors=vendor_counts(snapshot.participants),
        groups=tuple((group, Counts(*(c[f] for f in fields))) for group, c in sorted(per_group.items())),
    )


def describe(index: GraphIndex, name: str, show_hidden: bool = False) -> Selection:
    """Find every entry named exactly `name`; for a node, also the topics, services and actions it touches."""
    snapshot = index.snapshot
    nodes = (index.nodes[name],) if name in index.nodes else ()
    touched = {*index.published.get(name, ()), *index.subscribed.get(name, ())}

    def keep(kind: str, entry: str, touches_node: bool) -> bool:
        if entry == name:
            return True
        return bool(nodes) and touches_node and (show_hidden or not is_infrastructure(kind, entry))

    return Selection(
        nodes,
        tuple(t for t in snapshot.topics if keep("topic", t.name, t.name in touched)),
        tuple(s for s in snapshot.services if keep("service", s.name, name in (*s.servers, *s.clients))),
        tuple(a for a in snapshot.actions if keep("action", a.name, name in (*a.servers, *a.clients))),
    )
