r"""Name the program each participant on roslurk's own host runs, from what the process table says about its PID.

A participant announces its host name, its PID and, on Cyclone, a process name. On roslurk's own host the PID leads
to `/proc/PID`: the program file, the command line and the kernel's short name, which `host.read_proc` reads. This
module decides what a snapshot keeps of them. It keeps a program only for a participant that `Processes.local` names,
only when the announced process name agrees with `argv[0]` or `comm`, since a PID may have passed to another process,
and only the words that name the program unless the caller asks for the whole command line. No text it keeps holds
more than 512 characters, and each one is ASCII: a terminal escape in a command line prints as `\x1b`.
"""

import shlex
from collections.abc import Iterable, Sequence
from dataclasses import replace

from roslurk.model import Local, Participant, Program, Snapshot
from roslurk.stale import ProcFacts, Processes

ARGV_MAX = 512  # characters of a program's words joined by one space, and of its program file's path
ELLIPSIS = "..."  # the end of a word that the cut shortened
COMM_MAX = 15  # characters the kernel keeps of a process's short name: TASK_COMM_LEN is 16 with its NUL


def ascii_text(raw: bytes) -> str:
    r"""Turn bytes of the process table into ASCII text, writing every byte or character outside it as an escape.

    A printable ASCII character stays, and `\` becomes `\\`. A control character, or a byte that is not UTF-8, becomes
    `\xNN`; any other character becomes `\uNNNN` or `\UNNNNNNNN`. So `\xNN` above `\x7f` always names a raw byte.
    """
    out = []
    for char in raw.decode("utf-8", "surrogateescape"):
        code = ord(char)
        if char == "\\":
            out.append("\\\\")
        elif 0x20 <= code < 0x7F:
            out.append(char)
        elif 0xDC80 <= code <= 0xDCFF:  # `surrogateescape` keeps a byte that is not UTF-8 as U+DC00 plus the byte.
            out.append(f"\\x{code - 0xDC00:02x}")
        elif code < 0x80:
            out.append(f"\\x{code:02x}")
        elif code <= 0xFFFF:
            out.append(f"\\u{code:04x}")
        else:
            out.append(f"\\U{code:08x}")
    return "".join(out)


def _last_part(path: str) -> str:
    return path.rpartition("/")[2]


def program_words(argv: Sequence[str], cmdline: bool = False) -> tuple[str, ...]:
    """Keep the words that name the program: `argv[0]`, and a Python program's script; with `cmdline`, every word."""
    if cmdline:
        return tuple(argv)
    words = tuple(argv[:1])
    # A Python node's program file is the interpreter, and the script that ROS runs is its first word after it.
    if len(argv) > 1 and _last_part(argv[0]).startswith("python") and not argv[1].startswith("-"):
        words += (argv[1],)
    return words


def bounded(words: Iterable[str], limit: int = ARGV_MAX) -> tuple[str, ...]:
    """Keep the words that fit in `limit` characters joined by one space; cut the next one to end in `...`."""
    kept: list[str] = []
    used = 0
    for word in words:
        gap = 1 if kept else 0
        if used + gap + len(word) <= limit:
            kept.append(word)
            used += gap + len(word)
            continue
        room = limit - used - gap - len(ELLIPSIS)
        if room > 0:
            kept.append(word[:room] + ELLIPSIS)
        break
    return tuple(kept)


def _same_program(name: str | None, facts: ProcFacts) -> bool:
    if name is None:
        return True  # Fast DDS announces no process name, so there is nothing to check against.
    # Cyclone takes the name from argv[0], and the kernel names a script run by its `#!` line by the script.
    name = _last_part(name)
    return (bool(facts.argv) and name == _last_part(facts.argv[0])) or name[:COMM_MAX] == facts.comm


def program_of(participant: Participant, facts: ProcFacts | None, cmdline: bool = False) -> Program | None:
    """Keep what the process table says a participant's PID runs, or None when it says nothing or another program."""
    if facts is None or not _same_program(participant.process_name, facts):
        return None
    exe = None if facts.exe is None else bounded((facts.exe,))[0]
    argv = bounded(program_words(facts.argv, cmdline))
    if exe is None and not argv:
        return None
    return Program(participant.id, exe, argv)


class LocalPrograms:
    """Keep the programs of one feed's local participants, reading each participant's PID once while it stays."""

    def __init__(self, processes: Processes, cmdline: bool = False):
        self._processes = processes
        self._cmdline = cmdline
        self._kept: dict[str, Program | None] = {}  # participant id -> its program, None when none was kept

    def local(self, snapshot: Snapshot) -> Local:
        """Give the `local` section of `snapshot`: the kept program of each participant on this host, sorted by id."""
        present = {p.id for p in snapshot.participants}
        self._kept = {key: program for key, program in self._kept.items() if key in present}
        for p in snapshot.participants:
            if p.id not in self._kept and self._processes.local(p) and p.pid is not None:
                self._kept[p.id] = program_of(p, self._processes.read(p.pid), self._cmdline)
        programs = (self._kept.get(key) for key in sorted(present))
        return Local(self._processes.host, tuple(program for program in programs if program is not None))

    def stamp(self, snapshot: Snapshot) -> Snapshot:
        """Give a copy of the snapshot whose `local` section holds the programs `local` keeps for it."""
        return replace(snapshot, local=self.local(snapshot))


def with_local(snapshot: Snapshot, processes: Processes, cmdline: bool = False) -> Snapshot:
    """Give one snapshot with the programs of its local participants, each PID read once, now."""
    return LocalPrograms(processes, cmdline).stamp(snapshot)


def program_rows(participant: Participant | None, local: Local | None) -> list[tuple[str, str]]:
    """Give the rows `show` prints under a process: its program, or why the snapshot holds none; none without `local`."""
    if participant is None or local is None:
        return []
    program = next((p for p in local.programs if p.participant == participant.id), None)
    if program is not None:
        rows = [] if program.exe is None else [("executable", program.exe)]
        if program.argv and program.argv != (program.exe,):
            rows.append(("command", shlex.join(program.argv)))
        return rows
    if participant.host is None:
        why = "no host name"
    elif participant.host != local.host:
        why = f"not on {local.host}"
    elif participant.pid is None:
        why = "no PID"
    else:
        why = f"/proc/{participant.pid} is gone, closed, or runs another program"
    return [("executable", f"not read: {why}")]
