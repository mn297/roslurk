# ADR-104: A snapshot holds the words that name a program; the whole command line only for `show --cmdline`

## Status
Proposed: a builder's ruling, open for the owner.

## Date
2026-11-30

## Context
A command line can hold a secret: `-p api_key:=...`, `--token ...`. Two readers see a command line differently:

- On roslurk's host, any user can read `/proc/PID/cmdline` of any process, as `ps` does. Measured on 2026-11-30:
  PID 1's `cmdline` was readable to a normal user, its `exe` was not. Printing a command line in that user's
  terminal shows nothing new.
- A snapshot travels: `dump` files, recordings, bug reports, and the page of `serve --host`.

A Python node's program file is the interpreter. Measured on 2026-11-30, a script run through its `#!` line:
`exe` was `/usr/bin/python3.14`, `argv` was `/usr/bin/python3`, the script's path, then its arguments.

The bytes of `/proc` can be anything, control characters included. A terminal escape in a command line could move
the cursor of the user who runs `roslurk show`.

Decided by: the builder.

## Decision
- `exe` is the target of `/proc/PID/exe`.
- `argv` holds the program words: `argv[0]`, and `argv[1]` too when the last path part of `argv[0]` starts with
  `python` and `argv[1]` does not start with `-`. ROS 2 nodes are C++ or Python; a Python node's program is its
  script.
- `roslurk show NAME --cmdline` keeps every word in the snapshot it prints from. That snapshot is never written
  out: `show --json` prints a selection, which holds no program. No other command has the option, `serve` neither.
- A cut bounds each text: the words joined by one space hold at most 512 characters; the word that crosses the bound
  ends with `...`, and later words are dropped. `exe` is cut by the same rule.
- Each text from `/proc` is ASCII from the moment roslurk reads it: printable ASCII stays, and `\` becomes `\\`. A
  control character or a byte that is not UTF-8 becomes `\xNN` (`\x1b`, `\xff`); any other character becomes
  `\uNNNN` or `\UNNNNNNNN` (`\u00e9`, `\u4e2d`). So `\xNN` above `\x7f` always names a raw byte.

## Alternatives Considered
### The whole command line, always, cut to 512 characters
Rejected: a secret would reach `dump` files, recordings and a page on the network.

### `argv[0]` alone
Rejected: every Python node would show `/usr/bin/python3` and no script.

### `--cmdline` on every command and on `serve`
Rejected for now: `serve --host` would send arguments over the network, and `dump --cmdline` would write them to a
file. Each can come later as its own decision.

### Hide the words that look like secrets
Rejected: a guess. It misses spellings it does not know and hides harmless words.

## Consequences
- Launch arguments, such as remaps and parameter files, need `show --cmdline`, or `ps -o args -p PID` with the PID
  roslurk prints.
- A program run by another interpreter (`node`, `ruby`, `bash`) shows the interpreter only.
- A path with a non-ASCII character prints escaped, as `\xe9`.
- Cost if wrong: one option more or fewer; the snapshot form does not change.
- Binds [../../spec/SPEC-observer.md](../../spec/SPEC-observer.md) (R924, R926) and
  [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md) (R930).
