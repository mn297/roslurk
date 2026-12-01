# ADR-078: An unexpected error exits 2; Ctrl-C ends a command with 130 and no traceback

## Status
Accepted. Amends [ADR-028](ADR-028-exit-codes.md) for every command. [ADR-072](ADR-072-doctor-exit-codes.md) holds:
for `doctor`, 2 already means "could not run".

## Date
2026-11-25

## Context
[ADR-028](ADR-028-exit-codes.md) gives 1 the meaning "found nothing". `cli.main` catches two exceptions only:
`CliError` (exit 2) and `BrokenPipeError` (exit 0). Any other exception leaves as a traceback, and Python exits 1
(item P11 of [../research/groundwork/audit-python.md](../research/groundwork/audit-python.md)). So a script that
runs `roslurk wait` or `roslurk diff` cannot tell "no change" from "Cyclone failed to start".

The owner was told on 2026-11-25 that a crash and Ctrl-C both exit 1. A check on the same day showed that this is
true for a crash only:

```
$ timeout --preserve-status -s INT 2 roslurk dump --on 71 --seconds 10; echo $?
...
    time.sleep(seconds)
KeyboardInterrupt
130
$ timeout --preserve-status -s INT 4 roslurk serve --source fake:tests/fixtures/scenario_doctor.json --port 8799; echo $?
0
```

Since Python 3.8, an uncaught `KeyboardInterrupt` ends the process by SIGINT. The shell reads that as 130, and a
calling shell script stops too. `serve` exits 0: aiohttp's `run_app` takes Ctrl-C as its normal stop, and
SPEC-web says so.

Decided by: the owner, on 2026-11-25 ("Crash 2, Ctrl-C 130", the builder's recommendation). Asked again the same
day about `serve`, the owner chose "Keep 0", the builder's recommendation.

## Decision

| Case | Exit status | Standard error |
|---|---|---|
| An exception that is not a `CliError` | 2 | the traceback, then one `roslurk: ` line |
| Ctrl-C during any command but `serve` | 130 | no traceback. The process ends by SIGINT, as Python does by default, so a calling script stops too |
| Ctrl-C on `serve` | 0 | unchanged: Ctrl-C is how `serve` stops |

- The ADR-028 table keeps 0, 1 and 2. A crash is a case of 2, "could not run".
- `BrokenPipeError` keeps exit 0.
- `cli.main(argv)` returns the code, so tests can call it. The console entry point sends SIGINT for 130. A plain
  `return 130` would let a calling shell loop run on.

## Alternatives Considered
### Crash 2, Ctrl-C keeps its traceback
Rejected by the owner. The traceback on Ctrl-C reads like a crash.

### Keep both as they are
Rejected by the owner. `trace` adds `wait` and `diff` for scripts, and their 1 must mean "found nothing".

### `serve` exits 130 on Ctrl-C too
Rejected by the owner. Ctrl-C is the only way to stop `serve`, so a normal stop would read as an error.

## Consequences
- A script tests `[ $? -eq 1 ]` for "found nothing" and gets no false hit from a crash.
- The traceback stays, so a bug report carries it.
- Cost if wrong: a script that treated every non-zero code as "nothing found" now also stops on a crash. That is the
  wanted change.
- Binds [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md) (Errors) and the README's exit-code table.
