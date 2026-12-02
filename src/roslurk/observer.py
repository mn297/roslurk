"""Observer seam: what every graph source promises the server, whatever transport it reads."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Protocol

from roslurk.model import RawGraph, Source

__all__ = ["LARGE_DEPTH", "LARGE_TYPES", "Observer", "Source", "TAP_DEPTH", "TAP_SECONDS", "TapReport", "TapSpec",
           "TapState", "TopicTaps"]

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
    """What a caller asks one tap to read: the topic's ROS type, and whether a page selected the topic.

    The DDS observer reopens a tap when `ros_type` changes, and keeps it when only `selected` does.
    """

    ros_type: str
    selected: bool = False  # True for a page's selected topic, False for a topic only in a canvas window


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
    newest: Mapping[str, tuple[int, bytes]] = field(default_factory=dict)  # topic -> (received count, bytes)
    # ROS type -> the `.msg` texts of the type its writer announces, the type and each nested type, sorted by name
    definitions: Mapping[str, tuple[tuple[str, str], ...]] = field(default_factory=dict)


class TopicTaps(Protocol):
    """An observer that also reads the messages of the topics a caller names, best effort."""

    def set_taps(self, wanted: Mapping[str, TapSpec]) -> None: ...  # ROS topic -> its spec, the whole set each time

    def tap_report(self) -> TapReport: ...
