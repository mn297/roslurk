"""Fold TF samples into one frame tree per hub, and find its faults: two writers, two parents, two roots, stale.

`decode` reads one `tf2_msgs/msg/TFMessage` in CDR by hand, since its layout is fixed. `FrameTree.fold` keys each
transform by its tree, parent and child, keeps its newest value, and counts each writer's rate and the gaps between
its samples. `tf_findings` reads the tree at one moment; `finding_text` spells out a finding's facts. Nothing here
reads the network, a file or a clock: the caller hands in each sample with roslurk's time of taking it, and `now`.
"""

import struct
from collections import deque
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from statistics import median
from typing import TYPE_CHECKING

from roslurk.doctor import Finding
from roslurk.rates import RateCounter

if TYPE_CHECKING:
    from roslurk.observer import TapSample

TF_TYPE = "tf2_msgs/msg/TFMessage"
TF_WINDOW = 5.0  # s; a writer that sent within it counts, and a dynamic transform that got a sample within it is live
TF_MAX = 4000  # transforms one tree keeps; a robot with 200 links holds about 200
GAP_COUNT = 20  # gaps between a transform's newest samples that judge whether it went stale
STALE_MIN = 1.0  # s; a transform is stale after max(STALE_MIN, STALE_GAPS x its median gap) with no sample
STALE_GAPS = 5
TF_CHECKS = ("tf-two-writers", "tf-two-parents", "tf-roots", "tf-stale")  # in the order findings sort by
SEVERITY = {"tf-two-writers": "error", "tf-two-parents": "error", "tf-roots": "warning", "tf-stale": "warning"}
_SEVERITIES = ("error", "warning")
_ORDERS = {b"\x00\x01": "<", b"\x00\x00": ">"}  # the encapsulation of plain CDR, little and big endian
_SMALLEST = 72  # bytes of the smallest transform: stamp, two one-byte names, padding and seven float64


@dataclass(frozen=True)
class Transform:
    """One `geometry_msgs/msg/TransformStamped` of a `TFMessage`: the pose of `child` in `parent` at `stamp`."""

    parent: str  # `header.frame_id`
    child: str  # `child_frame_id`
    stamp: float  # `header.stamp`, s on the writer's clock
    xyz: tuple[float, float, float]  # m
    q: tuple[float, float, float, float]  # x, y, z, w


def decode(data: bytes) -> tuple[Transform, ...] | None:
    """Read one `TFMessage` in plain CDR, little or big endian; give None for any other bytes, never raising.

    Alignment counts from the byte after the 4-byte encapsulation header. Trailing bytes are ignored.
    """
    order = _ORDERS.get(bytes(data[:2])) if len(data) >= 8 else None
    if order is None:
        return None
    body = memoryview(data)[4:]
    (count,) = struct.unpack_from(order + "I", body, 0)
    at = 4
    if count * _SMALLEST > len(body) - at:
        return None
    out = []
    for _ in range(count):
        at += -at % 4
        if at + 8 > len(body):
            return None
        sec, nanosec = struct.unpack_from(order + "iI", body, at)
        at += 8
        names = []
        for _ in range(2):
            at += -at % 4
            if at + 4 > len(body):
                return None
            (size,) = struct.unpack_from(order + "I", body, at)
            at += 4
            # The length counts the closing NUL, so an empty name is 1.
            if size == 0 or at + size > len(body) or body[at + size - 1] != 0:
                return None
            try:
                names.append(bytes(body[at:at + size - 1]).decode("utf-8"))
            except UnicodeDecodeError:
                return None
            at += size
        at += -at % 8
        if at + 56 > len(body):
            return None
        values = struct.unpack_from(order + "7d", body, at)
        at += 56
        out.append(Transform(names[0], names[1], sec + nanosec / 1e9, values[:3], values[3:]))
    return tuple(out)


def tree_of(topic: str) -> tuple[str, bool]:
    """Name the tree a TF topic belongs to, and whether its transforms are static.

    `/tf` and `/tf_static` belong to tree `/`, `/NS/tf` and `/NS/tf_static` to `/NS`, any other topic to a tree of its
    own name. A transform is static when its topic's last part is `tf_static`.
    """
    namespace, _, last = topic.rpartition("/")
    if last in ("tf", "tf_static"):
        return namespace or "/", last == "tf_static"
    return topic, False


@dataclass
class WriterCount:
    """What one writer sent of one transform: its rate on roslurk's clock, its sample count and its newest sample."""

    counter: RateCounter
    first: float  # `seen` of its first sample, s since 1970
    last: float  # `seen` of its newest sample
    count: int = 0
    static: bool = False  # whether its newest sample came on a `tf_static` topic


@dataclass
class Kept:
    """One transform as a tree keeps it: the values of its newest sample, each writer's count and its newest gaps."""

    tree: str
    parent: str
    child: str
    topic: str
    static: bool
    stamp: float
    xyz: tuple[float, float, float]
    q: tuple[float, float, float, float]
    seen: float  # roslurk's clock when the newest sample came, s since 1970
    sent: float | None  # the writer's clock when it wrote the newest sample; None when the transport gives none
    writers: dict[str | None, WriterCount] = field(default_factory=dict)  # None stands for the samples with no writer
    seens: deque[float] = field(default_factory=lambda: deque(maxlen=GAP_COUNT + 1))

    def gaps(self) -> list[float]:
        times = list(self.seens)
        return [b - a for a, b in zip(times, times[1:])]

    def live(self, now: float) -> bool:
        """Tell whether it is static, or one of its samples came in the last `TF_WINDOW`."""
        return self.static or now - self.seen < TF_WINDOW

    def counting(self, now: float) -> list[str]:
        """List its named writers that sent it in the last `TF_WINDOW`, or ever when their newest sample was static."""
        return sorted(w for w, count in self.writers.items()
                      if w is not None and (count.static or now - count.last < TF_WINDOW))


class FrameTree:
    """Hold the transforms of one hub's TF topics, keyed by tree, parent and child, and what could not be taken."""

    def __init__(self):
        self.transforms: dict[tuple[str, str, str], Kept] = {}
        self.undecoded = 0  # samples that did not decode
        self.refused = 0  # transforms of a new key past `TF_MAX`
        self.dropped = 0  # samples the taps dropped before a fold; the caller adds `Every.dropped`
        self.counted = False  # whether a sample came since the tree was last cleared

    def fold(self, topic: str, sample: "TapSample", writers: Sequence[str]) -> None:
        """Take one sample of a TF topic; `writers` is the topic's publisher endpoint ids in the snapshot.

        A sample with no writer takes the topic's only publisher, when it has exactly one.
        """
        self.counted = True
        transforms = decode(sample.data)
        if transforms is None:
            self.undecoded += 1
            return
        tree, static = tree_of(topic)
        writer = sample.writer if sample.writer is not None else (writers[0] if len(writers) == 1 else None)
        for t in transforms:
            key = tree, t.parent, t.child
            kept = self.transforms.get(key)
            if kept is None:
                if len(self.transforms) >= TF_MAX:
                    self.refused += 1
                    continue
                kept = self.transforms[key] = Kept(tree, t.parent, t.child, topic, static, t.stamp, t.xyz, t.q,
                                                   sample.seen, sample.sent)
            else:
                kept.topic, kept.static, kept.stamp, kept.xyz, kept.q = topic, static, t.stamp, t.xyz, t.q
                kept.seen, kept.sent = sample.seen, sample.sent
            count = kept.writers.get(writer)
            if count is None:
                count = kept.writers[writer] = WriterCount(RateCounter(5.0), sample.seen, sample.seen)
            count.counter.add(sample.seen, 0)
            count.count += 1
            count.last = max(count.last, sample.seen)
            count.static = static
            kept.seens.append(sample.seen)

    def clear(self) -> None:
        """Forget every transform and count, as after the hub's TF taps closed."""
        self.__init__()

    def trees(self) -> list[str]:
        """Name the trees that hold a transform: `/` first, then by name."""
        return sorted({key[0] for key in self.transforms}, key=lambda name: (name != "/", name))

    def roots(self, tree: str) -> list[str]:
        """List the frames of a tree that are no transform's child: the largest subtree first, then by name."""
        children = _children(self.transforms.values(), tree)
        frames = set(children) | {c for kids in children.values() for c in kids}
        found = frames - {c for kids in children.values() for c in kids}
        return sorted(found, key=lambda frame: (-len(_below(frame, children)), frame))


def _children(kept: Iterable[Kept], tree: str) -> dict[str, set[str]]:
    children: dict[str, set[str]] = {}
    for k in kept:
        if k.tree == tree:
            children.setdefault(k.parent, set()).add(k.child)
    return children


def _below(frame: str, children: Mapping[str, set[str]]) -> set[str]:
    """Give a frame and every frame under it."""
    seen, stack = {frame}, [frame]
    while stack:
        for child in children.get(stack.pop(), ()):
            if child not in seen:
                seen.add(child)
                stack.append(child)
    return seen


def _place(tree: str, text: str) -> str:
    return text if tree == "/" else f"{tree}: {text}"


def subject_of(kept: Kept) -> str:
    """Give a transform's subject in a finding: `PARENT → CHILD`, after `TREE: ` when the tree is not `/`."""
    return _place(kept.tree, f"{kept.parent} → {kept.child}")


def _finding(check: str, subject: str, writers: Iterable[str] = (), related: Iterable[str] = ()) -> Finding:
    return Finding(check, SEVERITY[check], subject, tuple(sorted(related)), tuple(sorted(set(writers))), (), ())


def _stale_limit(kept: Kept) -> float | None:
    """Give the silence after which a dynamic transform is stale, or None for a static one or one with no gap."""
    gaps = kept.gaps()
    return None if kept.static or not gaps else max(STALE_MIN, STALE_GAPS * median(gaps))


def tf_findings(tree: FrameTree, now: float) -> tuple[Finding, ...]:
    """Find the tree's faults at `now`, sorted by severity, check and subject."""
    found = []
    live = [k for k in tree.transforms.values() if k.live(now)]
    for kept in live:
        if len(writers := kept.counting(now)) >= 2:
            found.append(_finding("tf-two-writers", subject_of(kept), writers))
    parents: dict[tuple[str, str], list[Kept]] = {}
    for kept in live:
        parents.setdefault((kept.tree, kept.child), []).append(kept)
    for (name, child), kepts in parents.items():
        if len({k.parent for k in kepts}) >= 2:
            writers = [w for k in kepts for w in k.writers if w is not None]
            found.append(_finding("tf-two-parents", _place(name, child), writers, {k.parent for k in kepts}))
    for name in tree.trees():
        roots = tree.roots(name)
        found += [_finding("tf-roots", _place(name, root), related=[roots[0]]) for root in roots[1:]]
    for kept in tree.transforms.values():
        limit = _stale_limit(kept)
        if limit is not None and now - kept.seen > limit:
            found.append(_finding("tf-stale", subject_of(kept), [w for w in kept.writers if w is not None]))
    found.sort(key=lambda f: (_SEVERITIES.index(f.severity), TF_CHECKS.index(f.check), f.subject))
    return tuple(found)


def _and(names: Sequence[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def hz_text(hz: float) -> str:
    """Spell a rate as the page does: one decimal under 10 Hz, a whole number above."""
    return f"{hz:.1f}" if hz < 10 else f"{hz:.0f}"


def finding_text(finding: Finding, tree: FrameTree, now: float, nodes: Mapping[str, str]) -> str:
    """Spell out a TF finding's facts at `now`, as `written by /a and /b`; `nodes` names each writer's node."""
    if finding.check == "tf-two-writers":
        return "written by " + _and(sorted(nodes.get(w, w) for w in finding.writers))
    if finding.check == "tf-two-parents":
        return "child of " + _and(list(finding.related))
    if finding.check == "tf-roots":
        for name in tree.trees():
            for root in tree.roots(name):
                if _place(name, root) == finding.subject:
                    frames = len(_below(root, _children(tree.transforms.values(), name)))
                    return f"no transform joins its {frames} frames to {finding.related[0]}"
        return ""
    kept = next(k for k in tree.transforms.values() if subject_of(k) == finding.subject)
    gaps = kept.gaps()
    after = f", after {hz_text(len(gaps) / sum(gaps))} Hz" if sum(gaps) > 0 else ""
    return f"no sample for {now - kept.seen:.1f} s{after}"
