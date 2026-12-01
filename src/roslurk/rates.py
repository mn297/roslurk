"""Count one topic's message rate and bytes over a sliding 5 s window, from the time each sample was taken."""

from collections import deque
from dataclasses import dataclass

WINDOW_SECONDS = 5.0
STALE_SECONDS = 30.0  # s; past this the gap between the last two samples no longer stands for a rate


@dataclass(frozen=True)
class Rate:
    """What one counter reads at one moment: messages per second, bytes per second and bytes per message."""

    hz: float | None  # None until two samples with different times have been seen
    bytes_per_s: float
    mean_size: float  # 0 with no sample in the window


class RateCounter:
    """Keep the `(time, size)` of each sample in the window and turn them into a `Rate` on demand.

    Samples of one take share one time, so a topic at 1000 Hz polled every 20 ms adds about 20
    samples per time; the rate comes from the first and last time in the window. A topic slower
    than one sample per window still reads, from the gap between its last two distinct times.
    """

    def __init__(self, window: float = WINDOW_SECONDS):
        self.window = window
        self._samples: deque[tuple[float, int]] = deque()
        self._newest: float | None = None
        self._before: float | None = None  # the latest time seen before `_newest`

    def add(self, at: float, size: int) -> None:
        self._samples.append((at, size))
        if self._newest is None or at > self._newest:
            self._before, self._newest = self._newest, at

    def state(self, now: float, opened_at: float) -> Rate:
        """Drop the samples that left the window before `now`, then read the rest."""
        while self._samples and self._samples[0][0] <= now - self.window:
            self._samples.popleft()
        n = len(self._samples)
        total = sum(size for _, size in self._samples)
        hz = None
        if n >= 2 and self._samples[-1][0] > self._samples[0][0]:
            hz = (n - 1) / (self._samples[-1][0] - self._samples[0][0])
        elif self._before is not None and self._newest is not None and now - self._newest < STALE_SECONDS:
            hz = 1 / (self._newest - self._before)
        span = min(self.window, now - opened_at)
        return Rate(hz, total / span if span > 0 else 0.0, total / n if n else 0.0)
