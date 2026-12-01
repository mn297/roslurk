# ADR-086: `roslurk diff` exits as Unix `diff` does; `roslurk wait` exits 1 on a timeout

## Status
Accepted. Amends [ADR-028](ADR-028-exit-codes.md) for `roslurk diff` only.

## Date
2026-11-29

## Context
[ADR-028](ADR-028-exit-codes.md) gives every command grep's codes: 0 found, 1 found nothing, 2 could not run. Read
word for word, `roslurk diff` would exit 0 when two snapshots differ and 1 when they are equal. Unix `diff`, `cmp`
and `git diff --exit-code` do the opposite. The CLI study's CI line is
`roslurk dump > now.json && roslurk diff golden.json now.json`, which passes when the graphs are equal.

[ADR-072](ADR-072-doctor-exit-codes.md) already turned 1 around for `roslurk doctor`.
[ADR-078](ADR-078-crash-exits-2-ctrl-c-130.md) keeps a crash at 2, so that the 1 of `wait` and `diff` has one
meaning.

The owner was asked on 2026-11-29, with three choices: `diff` as Unix `diff`; ADR-028 word for word; `diff` exits 0
unless `--exit-code` is given.

Decided by: the owner, on 2026-11-29 (the builder's recommendation).

## Decision

| Command | 0 | 1 | 2 |
|---|---|---|---|
| `roslurk diff` | no listed change | at least one listed change | it could not run |
| `roslurk wait` | every name is there (with `--gone`: none is there) | the timeout passed first | it could not run |
| `roslurk graph` | a node matched | no node matched, or the graph is empty | it could not run |
| `roslurk path` | a path exists | no path, or no node of that name | it could not run |
| `roslurk watch` | only when its reader closes the pipe; else it ends by Ctrl-C (130, ADR-078) | never | it could not run |

- A listed change is one that `diff` prints or writes: a change that the infrastructure rule hides does not count.
- `graph`, `path` and `wait` keep ADR-028 as it is. Only `diff` is amended.

## Alternatives Considered
### ADR-028 word for word
Rejected by the owner. Every CI line would need `! roslurk diff`, and it reads backwards to anyone who knows `diff`.

### `diff` exits 0 unless `--exit-code` is given
As `git diff` does. Rejected by the owner: a CI job that forgets the flag always passes.

### `wait` exits 124 on a timeout
As `timeout` does. Not chosen: 1 already means "found nothing", and a timeout is exactly that.

## Consequences
- Cost if wrong: `diff`'s 1 means the opposite of `ls`'s 1. The README's exit-code table names it, as it does for
  `doctor`.
- `roslurk wait /controller_server --timeout 60 || exit 1` stops a script when the node does not come up.
- Binds [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md) (R704, R709, R719, R722, R724).
