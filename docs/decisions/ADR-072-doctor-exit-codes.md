# ADR-072: `roslurk doctor` exits 0 when clean, 1 on a finding at or above `--fail-on`, 2 when it could not run

## Status
Accepted. Amends [ADR-028](ADR-028-exit-codes.md) for `roslurk doctor` only.

## Date
2026-11-23

## Context
[ADR-028](ADR-028-exit-codes.md) gives every command grep's codes: 0 found, 1 found nothing, 2 could not run. Read
word for word, `doctor` would exit 0 when it prints a finding and 1 when it finds none. A CI job then has to write
`! roslurk doctor`, and a run with only a warning exits like a run with an error. The CLI use-case study proposed the
linter form for `doctor`: 0 for clean, 1 for findings, 2 for "could not observe" (U28).

The owner was asked on 2026-11-23, with two choices: the linter form with `--fail-on`; grep's form as ADR-028 says.

Decided by: the owner, on 2026-11-23 ("0 clean, 1 findings, 2 error", the builder's recommendation).

## Decision

| Exit code | `roslurk doctor` means |
|---|---|
| 0 | No listed finding has a severity at or above `--fail-on` |
| 1 | At least one listed finding has a severity at or above `--fail-on` |
| 2 | It could not run: a bad address, an unreadable file, a bad option, or a graph with no participant and no node |

- `--fail-on` takes `error` (the default), `warning` or `info`.
- A listed finding is one that `doctor` prints: a finding the infrastructure rule hides, or an `--ignore` pattern
  drops, does not count.
- Every other command keeps ADR-028.

## Alternatives Considered
### Grep's form, as ADR-028 says
Rejected by the owner. CI must negate the code, and `--fail-on` has no role.

## Consequences
- Cost if wrong: `doctor`'s 1 means the opposite of `ls`'s 1. The README's exit-code table names the difference.
- `roslurk doctor --fail-on error || exit 1` fails a CI job on a pair that never delivers.
- An empty graph exits 2, not 0: a CI job whose system did not come up fails instead of passing as clean.
- Binds [../../spec/SPEC-doctor.md](../../spec/SPEC-doctor.md) and [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md).
