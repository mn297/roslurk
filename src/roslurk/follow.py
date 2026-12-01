"""Read a running observer's snapshots over time: settle on a base, yield each batch of changes, or wait for names.

`roslurk watch` prints what `batches` yields, and `roslurk wait` what `wait_for` returns. Nothing here prints, and
nothing here opens or stops an observer: the caller owns the `Follower`.
"""

import time
from collections.abc import Iterator, Sequence
from dataclasses import dataclass

from roslurk.changes import Change, diff, listed
from roslurk.feed import Follower
from roslurk.model import Snapshot
from roslurk.query import index, there


@dataclass(frozen=True)
class Batch:
    """The changes to list between one snapshot of a run and the next, and when the next one was seen."""

    before: Snapshot
    new: Snapshot
    at: float  # seconds since 1970, when `new` came out of the `Follower`
    shown: tuple[Change, ...]  # never empty
    hidden: int  # changes that pass the pattern and that the infrastructure rule left out


def settle(follower: Follower, seconds: float) -> float:
    """Take snapshots for `seconds`, and return when the newest came out, or the time now when none did."""
    at = None
    end = time.monotonic() + seconds
    while (left := end - time.monotonic()) > 0:
        if follower.next(left) is not None:
            at = time.time()
    return time.time() if at is None else at


def batches(follower: Follower, show_hidden: bool = False, pattern: str | None = None) -> Iterator[Batch]:
    """Yield one `Batch` per snapshot that has a change to list against the one before it, with no end."""
    before = follower.snapshot
    while True:
        new = follower.next(None)
        at = time.time()
        if new is None:  # only a `next` with a timeout gives None
            continue
        every = listed(diff(before, new), True, pattern)
        if shown := listed(every, show_hidden):
            yield Batch(before, new, at, shown, len(every) - len(shown))
        before = new


def wait_for(follower: Follower, names: Sequence[str], timeout: float | None = None, gone: bool = False,
             seconds: float = 0.0) -> tuple[str, ...]:
    """Block until the newest snapshot holds every name, or none of them with `gone`; return the names still awaited.

    With `gone` it first takes snapshots for `seconds`, since a graph just opened is empty. `timeout` counts from the
    start. The result is empty unless the timeout passed first.
    """
    end = None if timeout is None else time.monotonic() + timeout
    if gone:
        settle(follower, seconds)
    while True:
        graph = index(follower.snapshot)
        left = tuple(name for name in names if there(graph, name) == gone)
        remaining = None if end is None else end - time.monotonic()
        if not left or (remaining is not None and remaining <= 0):
            return left
        follower.next(remaining)
