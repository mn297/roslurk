# ADR-030: A pattern with a leading `/` matches at part boundaries; any other pattern matches anywhere

## Status
Accepted

## Date
2026-11-20

## Context
`roslurk ls [PATTERN]` filters by name. Two uses must both work: `roslurk ls /perception` (a namespace) and
`roslurk ls lidar` (a word).

Decided by: planner.

## Decision
For a pattern `P` and a name `N`, with `fnmatch.fnmatchcase`:

| Pattern | Matches when | Example |
|---|---|---|
| starts with `/` | `fnmatchcase(N, P)` or `fnmatchcase(N, P.rstrip("/") + "/*")` | `/perception` matches `/perception/detector`, not `/perception2/x`; `/chat` does not match `/chatter` |
| any other | `fnmatchcase(N, "*" + P + "*")` | `talk` matches `/demo/talker` |

A type always matches anywhere: `--type GLOB` keeps a topic, service or action if one of its types matches
`"*" + GLOB + "*"` (requirements R109 and R110, tests F111 and F112).

## Alternatives Considered
### Globs only
Rejected. `roslurk ls /perception` and `roslurk ls lidar` should both do what a user expects.

### Regular expressions
Rejected for the same reason.

## Consequences
- Cost if wrong: two rules to learn.
- Binds [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md).
