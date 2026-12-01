# ADR-073: A known `doctor` finding is silenced by flags and URL parameters only; roslurk reads no ignore file

## Status
Accepted. Keeps [ADR-027](ADR-027-no-saved-context.md) as it is.

## Date
2026-11-23

## Context
The CLI use-case study warns that `doctor` needs a way to silence known findings, or nobody reads it on a large
stack. Linters often read an ignore file. [ADR-027](ADR-027-no-saved-context.md) says roslurk MUST NOT write a state
file or start a daemon: the shell environment is the only saved context. A file that roslurk finds by itself would
change answers by the folder the user stands in.

On z1 on 2026-11-23 the default checks found nothing to silence; only the dead-end check, which is off by default,
finds many (spike 6).

The owner was asked on 2026-11-23, with four choices: flags and URL parameters, no file; a file the user names on
the command line; a file roslurk finds by itself; no silencing in this slice.

Decided by: the owner, on 2026-11-23 ("Flags and URL only, no file", the builder's recommendation).

## Decision
- `roslurk doctor` takes `--skip CHECK` and `--ignore PATTERN`, both repeatable. A finding is dropped when its subject
  or a related name matches a pattern by the `ls` name rule ([ADR-030](ADR-030-name-patterns.md)).
- The page takes the same as the URL parameters `skip=` and `ignore=`, each a comma list. A finding's `ignore`
  button adds its subject to `ignore=`, so a bookmark keeps it.
- roslurk reads no ignore file and writes none.

## Alternatives Considered
### A file the user names, `--ignore-file PATH`
Rejected by the owner for now: one more file format to specify and test, for findings that z1 does not have.

### A file roslurk finds by itself, such as `.roslurk-ignore`
Rejected by the owner: it supersedes ADR-027 and brings back the stale state that ADR-027 avoided.

### No silencing in this slice
Rejected by the owner: a known warning would print on every run and fail `--fail-on warning`.

## Consequences
- Cost if wrong: a stack with many known findings carries a long flag list in its script or its bookmark.
- A named file can come later without breaking a script: the flags stay.
- Binds [../../spec/SPEC-doctor.md](../../spec/SPEC-doctor.md) and [../../spec/SPEC-web.md](../../spec/SPEC-web.md).
