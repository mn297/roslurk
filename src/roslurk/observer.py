"""Observer seam: what every graph source promises the server, whatever transport it reads."""

from collections import deque
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Protocol

from roslurk.calls import Reply
from roslurk.model import RawGraph, Source

__all__ = ["EVERY_MAX", "Every", "EveryBuffer", "LARGE_DEPTH", "LARGE_TYPES", "Observer", "ServiceCalls", "Source",
           "TAP_DEPTH", "TAP_SECONDS", "TapReport", "TapSample", "TapSpec", "TapState", "TopicTaps"]

# Types whose samples run to megabytes: a camera frame of 640 x 480 rgb8 is 921 652 bytes.
LARGE_TYPES = frozenset({
    "sensor_msgs/msg/Image",
    "sensor_msgs/msg/CompressedImage",
    "sensor_msgs/msg/PointCloud2",
    "sensor_msgs/msg/PointCloud",
    "nav_msgs/msg/OccupancyGrid",
})
# s; polling every 20 ms read 50 topics at 100 Hz and 20 topics at 1000 Hz exactly, for 2.0% and 6.0% of one core.
TAP_SECONDS = 0.02
TAP_DEPTH = 1000  # samples a tap holds between polls: 20 ms at 1000 Hz is 20, so a stall of 1 s still loses none
LARGE_DEPTH = 4  # at 921 652 bytes a camera frame, 1000 held samples would be about 0.9 GB
# Samples an `every` tap keeps between two takes: 0.4 s of a `/tf` at 50 000 samples/s, the most the taps poll.
EVERY_MAX = 20_000


class Observer(Protocol):
    """A watcher of one transport that reports each changed raw graph from its own thread.

    Before the first delivery the last delivered graph counts as empty, so an observer of an
    empty domain delivers nothing. An observer never reports itself.
    """

    source: Source

    def start(self, on_change: Callable[[RawGraph], None]) -> None: ...

    def stop(self) -> None: ...


@dataclass(frozen=True)
class TapSpec:
    """What a caller asks one tap to read: the topic's ROS type, whether a page selected it, whether it is latched,
    and whether it keeps every sample.

    An observer reopens a tap when `ros_type` or `latched` changes, and keeps it when only `selected` or `every` does.
    """

    ros_type: str
    selected: bool = False  # True for a page's selected topic, False for a topic only in a canvas window
    # True for an action's status topic and a TF topic whose writers keep their samples: the tap is reliable and gets
    # each writer's stored sample
    latched: bool = False
    every: bool = False  # True for a TF topic: `take_every` hands each sample the tap takes


@dataclass(frozen=True)
class TapSample:
    """One sample an `every` tap took: its bytes, its writer's send time, roslurk's take time and its writer."""

    data: bytes  # CDR with its 4-byte encapsulation header
    sent: float | None  # the writer's clock at the write, s since 1970; None when the transport gives none
    seen: float  # roslurk's clock when the tap took it, s since 1970
    writer: str | None  # the endpoint id of its writer, as the snapshot spells it; None when unknown


@dataclass(frozen=True)
class Every:
    """The samples one `every` tap took since the last take, in take order, and how many it dropped meanwhile."""

    samples: tuple[TapSample, ...] = ()
    dropped: int = 0  # samples that left the buffer, oldest first, because it held `EVERY_MAX`


class EveryBuffer:
    """Keep an `every` tap's samples until the next take; past `limit` samples the oldest goes and counts as dropped."""

    def __init__(self, limit: int = EVERY_MAX):
        self._samples: deque[TapSample] = deque(maxlen=limit)
        self._dropped = 0

    def add(self, sample: TapSample) -> None:
        if len(self._samples) == self._samples.maxlen:
            self._dropped += 1
        self._samples.append(sample)

    def take(self) -> Every:
        """Return the kept samples and the dropped count, and start again from empty."""
        every = Every(tuple(self._samples), self._dropped)
        self._samples.clear()
        self._dropped = 0
        return every


@dataclass(frozen=True)
class TapState:
    """What one tap has read since it opened: its rate, its bytes and the writers it matched."""

    hz: float | None  # None until two samples with different times lie in the window
    bytes_per_s: float
    mean_size: float  # bytes per sample in the window; 0 with no sample
    received: int  # samples since the tap opened
    matched: int  # writers the reader matched
    type_hashes: tuple[str, ...]  # RIHS01 hashes the matched writers announce; sorted, distinct
    opened_at: float  # monotonic seconds


@dataclass(frozen=True)
class TapReport:
    """Every open tap's state at one moment, with the bytes of each topic's newest sample."""

    at: float  # monotonic seconds
    taps: Mapping[str, TapState] = field(default_factory=dict)  # by ROS topic name
    # topic -> (received count, bytes, sent, seen): `sent` is the writer's clock when it wrote the sample, s since
    # 1970, or None when the transport gives none; `seen` is roslurk's clock when the tap took it
    newest: Mapping[str, tuple[int, bytes, float | None, float]] = field(default_factory=dict)
    # ROS type -> the `.msg` texts of the type its writer announces, the type and each nested type, sorted by name
    definitions: Mapping[str, tuple[tuple[str, str], ...]] = field(default_factory=dict)


class TopicTaps(Protocol):
    """An observer that also reads the messages of the topics a caller names, best effort.

    `take_every` returns and clears the samples of each open `every` tap, by ROS topic.
    """

    def set_taps(self, wanted: Mapping[str, TapSpec]) -> None: ...  # ROS topic -> its spec, the whole set each time

    def tap_report(self) -> TapReport: ...

    def take_every(self) -> dict[str, Every]: ...


class ServiceCalls(Protocol):
    """An observer that also sends one request to a service when a user asks, and waits for its reply.

    `request` is CDR with its 4-byte encapsulation header and `form` what `calls.call_form` picked. `call` blocks its
    caller for up to `seconds` and raises `calls.CallFailed` with a text for the user when no reply comes.
    """

    def call(self, service: str, ros_type: str, request: bytes, form: str, seconds: float) -> Reply: ...
