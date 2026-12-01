# ADR-028: Exit codes: 0 found, 1 found nothing, 2 could not run

## Status
Accepted. Amended by [ADR-072](ADR-072-doctor-exit-codes.md) for `roslurk doctor`: 0 clean, 1 a finding at or above
`--fail-on`, 2 could not run. Amended by [ADR-078](ADR-078-crash-exits-2-ctrl-c-130.md): an unexpected error exits 2, and
Ctrl-C ends a command by SIGINT (130) with no traceback. Amended by
[ADR-085](ADR-085-watch-settles-then-prints-changes.md) for `roslurk watch --json`: one JSON document per line. Amended by
[ADR-086](ADR-086-diff-and-wait-exit-codes.md) for `roslurk diff`: 0 no change, 1 a change, 2 could not run.

## Date
2026-11-20

## Context
Scripts, CI jobs and AI agents read roslurk's answer from its exit code. The CLI use-case study proposed: 0 for clean,
1 for findings, 2 for "could not observe".

Decided by: planner.

## Decision
| Exit code | Meaning |
|---|---|
| 0 | The command found what it was asked for and printed it |
| 1 | The command ran and found nothing: no match, no participant, no tranche |
| 2 | The command could not run: bad address, unknown interface, unreadable file, wrong schema, bad arguments |

- A `CliError` raised anywhere under `main` becomes one `roslurk: MESSAGE` line on standard error and exit code 2.
- With `--json`, standard output holds exactly one JSON document even when the command found nothing, and the exit
  code still follows the table.

## Alternatives Considered
### 0 for every run that worked
Rejected. Scripts test presence with `roslurk ls /node` as they do with `grep`.

## Consequences
- Cost if wrong: a script that ignores code 1 sees no difference.
- Build ruling: when standard output is a closed pipe (`roslurk ls ... | head -1`), `main` points it at `/dev/null` and
  returns 0, instead of printing a `BrokenPipeError` traceback. A script that reads part of the output sees exit 0, not
  a pipe error.
- `show NAME --json` with no match prints the empty selection message and the `nothing is named` line, and returns 1.
- Binds [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md).
