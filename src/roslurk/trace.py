"""Who feeds what in one snapshot: the links between its nodes, the walk along them, and the paths between two nodes.

A `Link` joins two nodes by a topic, from a publisher to a subscriber, or by an action, from a client to a server.
`links` lists them, `walk` follows them breadth first, and `shortest_paths` joins two nodes by them. A service gives a
link, from a client to a server, only when a caller asks for service links. An endpoint that no node claims gives
none. Everything here is a pure function of a `GraphIndex` or of its
links.
"""

from collections import deque
from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass

from roslurk.query import GraphIndex, is_infrastructure


PATHS_MAX = 1000  # paths that `shortest_paths` lists; its `count` still holds them all


@dataclass(frozen=True)
class Link:
    """Two nodes joined by one topic, action or service, in the direction the data, the goal or the request flows."""

    kind: str  # "topic", "action" or "service"
    name: str  # the topic, action or service name
    types: tuple[str, ...]  # its types
    source: str  # node id: a publisher, or a client
    target: str  # node id: a subscriber, or a server


@dataclass(frozen=True)
class Reach:
    """One node of a walk and how far it lies from the nearest seed in each direction."""

    id: str  # node id
    up: int | None  # hops from the nearest seed, upstream; None when the walk did not reach it that way
    down: int | None  # the same, downstream


@dataclass(frozen=True)
class Step:
    """One link of a walk and the hop it is in, per direction."""

    link: Link
    up: int | None  # the hop, upstream; 0 when both ends are seeds; None when it is in none
    down: int | None  # the same, downstream


@dataclass(frozen=True)
class Walk:
    """What lies within the asked hops of the seeds: the nodes, and the links between them."""

    seeds: tuple[str, ...]  # node ids, sorted
    up: int | None  # the hops asked for; None for all
    down: int | None
    nodes: tuple[Reach, ...]  # the seeds and every node a step touches, sorted by id
    steps: tuple[Step, ...]  # in the order of `links`


@dataclass(frozen=True)
class Paths:
    """Every shortest path between two nodes, and the links its hops go over."""

    source: str
    target: str
    hops: int | None  # the links of a shortest path; None when there is no path
    count: int  # how many shortest paths there are
    paths: tuple[tuple[str, ...], ...]  # each a row of node ids from source to target; sorted; at most PATHS_MAX
    links: tuple[Link, ...]  # every link between two neighbours of a listed path, in `links` order


def _pairs(sources: Iterable[str | None], targets: Iterable[str | None]) -> set[tuple[str, str]]:
    readers = {t for t in targets if t is not None}
    return {(s, t) for s in set(sources) if s is not None for t in readers if s != t}


def links(index: GraphIndex, show_hidden: bool = False, services: bool = False) -> tuple[Link, ...]:
    """List the links of a snapshot, sorted by source, target, kind and name; with `services`, those of services too.

    Unless `show_hidden`, a link is left out when its topic, action or service, or one of its two nodes, is
    infrastructure.
    """
    snapshot = index.snapshot
    found = []
    for kind, entries in (
        ("topic", [(t.name, t.types, _pairs((e.node for e in t.publishers), (e.node for e in t.subscribers)))
                   for t in snapshot.topics]),
        ("action", [(a.name, a.types, _pairs(a.clients, a.servers)) for a in snapshot.actions]),
        ("service", [(s.name, s.types, _pairs(s.clients, s.servers)) for s in snapshot.services] if services else []),
    ):
        for name, types, pairs in entries:
            if show_hidden or not is_infrastructure(kind, name):
                found += [Link(kind, name, types, source, target) for source, target in pairs]
    if not show_hidden:
        hidden = {n for n in {end for link in found for end in (link.source, link.target)}
                  if is_infrastructure("node", n)}
        found = [link for link in found if link.source not in hidden and link.target not in hidden]
    return tuple(sorted(found, key=lambda link: (link.source, link.target, link.kind, link.name)))


def _distances(seeds: Iterable[str], step: Mapping[str, Collection[str]], limit: int | None) -> dict[str, int]:
    """Give each node reached along `step` within `limit` hops its distance from the nearest seed."""
    found = dict.fromkeys(seeds, 0)
    queue = deque(found)
    while queue:
        node = queue.popleft()
        if limit is not None and found[node] >= limit:
            continue
        for other in step.get(node, ()):
            if other not in found:
                found[other] = found[node] + 1
                queue.append(other)
    return found


def _neighbours(all_links: Iterable[Link]) -> tuple[dict[str, set[str]], dict[str, set[str]]]:
    down: dict[str, set[str]] = {}
    up: dict[str, set[str]] = {}
    for link in all_links:
        down.setdefault(link.source, set()).add(link.target)
        up.setdefault(link.target, set()).add(link.source)
    return up, down


def walk(all_links: tuple[Link, ...], seeds: Collection[str], up: int | None, down: int | None) -> Walk:
    """Follow the links breadth first from the seeds, `down` hops along them and `up` hops against them.

    None follows every link of that direction. A link that closes a cycle is a step of the walk, and the search
    does not go through it again.
    """
    seeds = tuple(sorted(set(seeds)))
    inside = frozenset(seeds)
    up_step, down_step = _neighbours(all_links)
    ups, downs = _distances(seeds, up_step, up), _distances(seeds, down_step, down)

    def hop(distances: dict[str, int], near_end: str, limit: int | None) -> int | None:
        distance = distances.get(near_end)
        return distance + 1 if distance is not None and (limit is None or distance < limit) else None

    steps = []
    for link in all_links:
        if link.source in inside and link.target in inside:
            steps.append(Step(link, 0, 0))
            continue
        step = Step(link, hop(ups, link.target, up), hop(downs, link.source, down))
        if step.up is not None or step.down is not None:
            steps.append(step)
    nodes = tuple(Reach(n, ups.get(n), downs.get(n)) for n in sorted(ups.keys() | downs.keys()))
    return Walk(seeds, up, down, nodes, tuple(steps))


def shortest_paths(all_links: tuple[Link, ...], source: str, target: str) -> Paths:
    """Find every path with the fewest hops, the first `PATHS_MAX` by name order listed and all of them counted.

    Two nodes joined by several links are one hop.
    """
    up, down = _neighbours(all_links)
    distances = _distances([source], down, None)
    if target not in distances:
        return Paths(source, target, None, 0, (), ())
    # A node is on a shortest path when its distances from the source and to the target add up to the hops.
    hops = distances[target]
    back = _distances([target], up, hops)
    on_path = {n for n, d in distances.items() if n in back and d + back[n] == hops}
    after = {n: sorted(m for m in down.get(n, ()) if m in on_path and distances[m] == distances[n] + 1)
             for n in on_path}
    # The ways to reach a node are the sum over the nodes one hop before it, so counting lists no path.
    ways = dict.fromkeys(on_path, 0)
    ways[source] = 1
    for node in sorted(on_path, key=distances.__getitem__):
        for other in after[node]:
            ways[other] += ways[node]
    paths: list[tuple[str, ...]] = []
    stack = [(source,)]
    while stack and len(paths) < PATHS_MAX:
        path = stack.pop()
        if path[-1] == target:
            paths.append(path)
        else:
            stack += [(*path, n) for n in reversed(after[path[-1]])]
    hop_pairs = {pair for path in paths for pair in zip(path, path[1:])}
    used = tuple(link for link in all_links if (link.source, link.target) in hop_pairs)
    return Paths(source, target, hops, ways[target], tuple(paths), used)
