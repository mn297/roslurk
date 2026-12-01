# ADR-105: A participant's program shows when `/proc` agrees with its process name; with no process name it shows unchecked

## Status
Proposed: a builder's ruling, open for the owner. Applies the own-host rule of
[ADR-091](ADR-091-stale-by-pid-on-own-host.md).

## Date
2026-11-30

## Context
The PID that discovery gives can name another process by the time roslurk reads `/proc/PID`:

- A hard-killed node stays in discovery until its lease ends, up to 20.1 s (C1). The kernel may give its PID to a new
  process in that time.
- A node in a container that announces this host's name, but counts PIDs in its own PID namespace, names a PID that
  belongs to an unrelated process of the host, such as PID 1.

What roslurk can check against:

- Cyclone announces `__ProcessName`, taken from `argv[0]` (`ddsrt_getprocessname` in the Cyclone 0.10 source). The
  bench's Cyclone 0.10.5 gives its last path part: S401 reads `talker` for a talker started by its full path. Fast
  DDS 2.14 announces no process name (SPEC-snapshot, Participant rule). Fast DDS is the default RMW of ROS 2 Jazzy.
- The kernel's `comm` of a process is the last path part of the file it ran, cut to 15 bytes. Measured on
  2026-11-30: a script run through its `#!` line had `comm` `my_listener_nod`, its own name, while `exe` and
  `argv[0]` named the interpreter.

Decided by: the builder.

## Decision
- roslurk looks up a participant only when `Processes.local` holds: its host is the observer's host name and its PID
  is known. The stale look of ADR-091 uses the same function.
- With a process name: roslurk keeps the program only when the name's last path part equals the last path part of
  `argv[0]`, or the name's first 15 characters equal `comm`.
- With no process name: roslurk keeps the program unchecked, and the spec says so.
- A read that gives nothing keeps nothing: no `/proc/PID`, a zombie with an empty `cmdline`, or a process whose
  files are all closed to this user. `show` then says `not read`. A process of another user keeps its program words
  and no `exe`: Linux closes `exe` to other users and leaves `cmdline` open.
- A running feed reads each participant once while it stays in the graph. A CLI command reads once.

## Alternatives Considered
### Show nothing for a participant with no process name
Rejected: every Fast DDS node, the Jazzy default, would show nothing.

### Compare the process's start time with the time roslurk first saw the participant
Not chosen: it catches a PID reused after roslurk started watching only. It misses the container case and a reuse
before a one-shot command, and needs the boot time.

### Check the user Fast DDS announces against the owner of `/proc/PID`
Not chosen: the participant rule does not keep `fastdds.physical_data.user`. It would be a new participant field and
a change of four message types ([ADR-103](ADR-103-local-programs-travel-in-the-snapshot.md)).

## Consequences
- Not guaranteed, and not tested: a Fast DDS node killed inside its lease whose PID went to a new process, and a Fast
  DDS node in a container that announces this host's name. roslurk may show the program of the other process.
- A process that rewrites its `argv` and its `comm` fails the check on Cyclone, and shows no program.
- The three files of one PID are not read at one instant; a process that ends between two reads gives a partial
  read.
- Cost if wrong: a wrong path in a panel, never a crash: every read failure keeps nothing.
- Binds [../../spec/SPEC-observer.md](../../spec/SPEC-observer.md) (R925).
