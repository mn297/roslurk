"""Rate budget: which of the topics the open pages ask for get a tap, and what each asked topic's row says.

`admit` is pure: the server calls it once per second and at each change, and passes its
`wanted` set to the observer's `set_taps`. Each page's selected topic gets a tap outside the two
rate caps; the topics in the pages' canvas windows share what the caps leave, in order.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace

from roslurk.messages import Budget, RateState, Use
from roslurk.model import Endpoint, Snapshot, Topic
from roslurk.observer import LARGE_TYPES, TapReport, TapSpec
from roslurk.tf import TF_TYPE

LARGE_MEAN_BYTES = 64 * 1024  # a window topic whose samples average more is counted only on a click
NEW_TAPS_PER_ROUND = 50  # a jump to a window of 1000 topics opens them over 20 rounds, so the caps catch up
LINGER_SECONDS = 5.0  # s a tap stays open after its last ask, so panning back and forth does not reopen it
QUIET_SECONDS = 5.0  # s a tap with no rate waits before it reads silent or unmatched
STATUS_TYPE = "action_msgs/msg/GoalStatusArray"  # what an action server writes on `A/_action/status`
_STATUS = "/_action/status"


def is_status_topic(name: str) -> bool:
    """Tell whether a name in the `tap_topics` list is an action's status topic, which no snapshot topic can be."""
    return name.endswith(_STATUS)


def tap_topics(snapshot: Snapshot) -> tuple[Topic, ...]:
    """List the topics a page may have tapped: the snapshot's, then the status topic of each action with a server.

    Assembly keeps an action's own topics out of `snapshot.topics`, so each status topic here is made up: one
    reliable, transient-local publisher per server node, with no endpoint id. Only `admit` and the definitions of a
    selected topic read the list.
    """
    status = tuple(
        Topic(action.name + _STATUS, (STATUS_TYPE,),
              tuple(Endpoint("", "", node, STATUS_TYPE, "reliable", "transient_local") for node in action.servers), ())
        for action in snapshot.actions if action.servers)
    return snapshot.topics + status


@dataclass(frozen=True)
class Request:
    """What one open page asks for: its selected topic, the topics in its canvas window, and its TF tab's topics."""

    selected: str | None = None
    window: tuple[str, ...] = ()
    tf: bool = False  # its TF tab is shown, so it asks for every TF topic


def is_tf_topic(topic: Topic) -> bool:
    """Tell whether a topic carries `tf2_msgs/msg/TFMessage`."""
    return TF_TYPE in topic.types


def tf_latched(topic: Topic) -> bool:
    """Tell whether a TF topic's tap is latched: every publisher is reliable and one is transient local."""
    return (all(p.reliability == "reliable" for p in topic.publishers)
            and any(p.durability == "transient_local" for p in topic.publishers))


@dataclass(frozen=True)
class Held:
    """What `admit` carries from one round to the next."""

    wanted: Mapping[str, TapSpec] = field(default_factory=dict)  # the taps it asked for last round
    marks: Mapping[str, RateState] = field(default_factory=dict)  # topic -> "large" or "over_budget", while asked
    asked_at: Mapping[str, float] = field(default_factory=dict)  # topic -> last time a page asked for its tap


@dataclass(frozen=True)
class Admission:
    """One round's answer: the taps to hold, a state for each asked topic, and what the window taps use."""

    wanted: Mapping[str, TapSpec]  # ROS topic -> its first ROS type and `selected`, in the order admitted
    states: Mapping[str, RateState]  # each asked topic's state
    used: Use
    held: Held


def admit(
    requests: Sequence[Request],
    topics: Sequence[Topic],
    report: TapReport,
    held: Held,
    budget: Budget,
    now: float,
    subscribe: bool = True,
) -> Admission:
    """Choose the taps for every page's requests, pages in connection order, inside the caps of `budget`.

    Each selected topic comes first, then, when a page shows its TF tab, every TF topic, then the window topics. A TF
    topic is tapped outside the caps, as a selected one is, with `every` on. A window topic that has no rate yet counts
    as 0 until its tap measures one. A topic left out
    as `large` or `over_budget` stays out while any page asks for it, so its tap does not open
    and close every second. Asked topics take reader slots first; a tap no page asks for keeps
    its slot for 5 s after its last ask, while slots are left.
    """
    selected = [r.selected for r in requests if r.selected is not None]
    candidates: dict[str, bool] = {}  # name -> selected, at its first place
    for name in selected:
        candidates.setdefault(name, True)
    tf = {t.name for t in topics if is_tf_topic(t)} if any(r.tf for r in requests) else set()
    for topic in topics:
        if topic.name in tf:
            candidates.setdefault(topic.name, False)
    for request in requests:
        for name in request.window:
            candidates.setdefault(name, False)
    if not subscribe:
        return Admission({}, {name: "off" for name in candidates}, Use(0.0, 0), Held())

    by_name = {t.name: t for t in topics}
    wanted: dict[str, TapSpec] = {}
    states: dict[str, RateState] = {}
    marks: dict[str, RateState] = {}
    asked_at = {name: at for name, at in held.asked_at.items() if now - at < LINGER_SECONDS}
    msgs, size, new = 0.0, 0.0, 0

    def take(name: str, spec: TapSpec) -> bool:
        nonlocal new
        if len(wanted) >= budget.readers:
            return False
        if name not in held.wanted:
            if new >= NEW_TAPS_PER_ROUND:
                states[name] = "waiting"
                return True
            new += 1
        wanted[name] = spec
        asked_at[name] = now
        states[name] = _tap_state(name, report, now)
        return True

    for name, is_selected in candidates.items():
        topic = by_name.get(name)
        if topic is None or not topic.publishers:
            states[name] = "no_writer"
            continue
        ros_type = topic.types[0]
        if name in tf:
            spec = TapSpec(TF_TYPE, selected=is_selected, latched=tf_latched(topic), every=True)
            if not take(name, spec):
                states[name] = marks[name] = "over_budget"
            continue
        if is_selected:
            if not take(name, TapSpec(ros_type, selected=True, latched=is_status_topic(name))):
                states[name] = marks[name] = "over_budget"
            continue
        measured = report.taps.get(name)
        mark = held.marks.get(name)
        if mark is None and (ros_type in LARGE_TYPES or (measured and measured.mean_size > LARGE_MEAN_BYTES)):
            mark = "large"
        if mark is None:
            hz = (measured.hz or 0.0) if measured else 0.0
            rate = measured.bytes_per_s if measured else 0.0
            fits = budget.msgs > 0 and budget.bytes > 0 and msgs + hz <= budget.msgs and size + rate <= budget.bytes
            if fits and take(name, TapSpec(ros_type)):
                if name in wanted:
                    msgs, size = msgs + hz, size + rate
                continue
            mark = "over_budget"
        states[name] = marks[name] = mark

    for name, spec in held.wanted.items():
        if name not in candidates and name in asked_at and len(wanted) < budget.readers:
            wanted[name] = replace(spec, selected=False)  # a lingering tap is no page's selected topic
    return Admission(wanted, states, Use(round(msgs, 1), round(size)), Held(dict(wanted), marks, asked_at))


def _tap_state(name: str, report: TapReport, now: float) -> RateState:
    state = report.taps.get(name)
    if state is None:
        return "waiting"
    if state.hz is not None:
        return "counting"
    if now - state.opened_at >= QUIET_SECONDS:
        return "unmatched" if state.matched == 0 else "silent"
    return "waiting"
