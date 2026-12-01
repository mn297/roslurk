"""Tell which participants on this host are stale: discovery still lists them, but their process has ended.

A hard-killed node stays in discovery until its lease ends, up to 20 s. On roslurk's own host its process table says
so at once: a participant whose PID `StaleLook` once saw alive is stale when that PID is gone. A participant on another
host, or whose PID it never saw alive, is never stale.
"""

from collections.abc import Callable
from dataclasses import dataclass

from roslurk.labels import process_label
from roslurk.model import Participant, Snapshot


@dataclass(frozen=True)
class ProcFacts:
    """What this host's process table says about one PID, each text already escaped to ASCII."""

    exe: str | None  # the target of /proc/PID/exe; None when it cannot be read
    argv: tuple[str, ...]  # the words of /proc/PID/cmdline; empty when it cannot be read
    comm: str | None  # /proc/PID/comm, which the kernel cuts to 15 bytes; None when it cannot be read


def read_nothing(pid: int) -> ProcFacts | None:
    """Answer that the process table says nothing about any PID, as a host with no readable `/proc` does."""
    return None


@dataclass(frozen=True)
class Processes:
    """Where an observer's processes run, by host name, and how to look at one: whether it runs, and what it runs."""

    host: str
    alive: Callable[[int], bool]  # PID -> whether the process runs now
    read: Callable[[int], ProcFacts | None] = read_nothing  # PID -> what the process table says, or None

    def local(self, participant: Participant) -> bool:
        """Tell whether a participant runs on this host with a known PID, so its process table entry may be read."""
        return participant.host == self.host and participant.pid is not None


@dataclass(frozen=True)
class Note:
    """When a participant was first seen stale, with the nodes it claims and its process label."""

    time: float  # s since 1970-01-01 UTC
    participant: str
    nodes: tuple[str, ...]  # sorted node ids
    label: str  # as `talker[1003] on robot`


class StaleLook:
    """Keep which participants of one hub are stale and the note of each, from one look at a time."""

    def __init__(self, processes: Processes):
        self._processes = processes
        self._trusted: set[str] = set()  # participant ids whose PID was alive at one look
        self._stale: set[str] = set()
        self.notes: tuple[Note, ...] = ()  # oldest first

    @property
    def stale(self) -> frozenset[str]:
        """Return the ids of the participants that are stale now."""
        return frozenset(self._stale)

    def look(self, snapshot: Snapshot, now: float, oldest: float | None) -> bool:
        """Check the PID of each participant of `snapshot` on this host; return whether the stale set or notes changed.

        A participant that left the snapshot leaves both sets. A note stays while its participant is stale, or while
        the history holds an entry older than it: `oldest` is the oldest entry's time, None with no entry.
        """
        before = (self.stale, self.notes)
        present = {p.id for p in snapshot.participants}
        self._trusted &= present
        self._stale &= present
        fresh: list[Note] = []
        for p in snapshot.participants:
            # `local` checks the PID too; the second test tells a type checker that `pid` is an int below.
            if not self._processes.local(p) or p.pid is None:
                continue
            if self._processes.alive(p.pid):
                self._trusted.add(p.id)
                self._stale.discard(p.id)  # A new process that took the PID makes the participant read as alive.
            elif p.id in self._trusted and p.id not in self._stale:
                self._stale.add(p.id)
                nodes = tuple(sorted(n.id for n in snapshot.nodes if p.id in n.participants))
                fresh.append(Note(now, p.id, nodes, process_label(p)))
        kept = tuple(n for n in self.notes if n.participant in self._stale or (oldest is not None and oldest < n.time))
        self.notes = kept + tuple(fresh)
        return (self.stale, self.notes) != before
