# ADR-116: A newline inside a value from the watched system prints escaped; only the program's own lines break

## Status
Proposed: a builder's ruling, open for the owner. Narrows one bullet of
[ADR-107](ADR-107-names-print-escaped.md): "Outside tables a newline stays a newline".

## Date
2026-11-30

## Context
[ADR-107](ADR-107-names-print-escaped.md) escapes every character outside printable ASCII, newline excepted, at each
print. A table cell escapes its newline too; a name outside a table keeps it. The release audit of 2026-11-30 showed
what that costs. A node named `/a` plus a newline plus `node /forged` makes `roslurk show` print a line that starts
`node /forged`, and the summary, `graph`, `path`, `scan -v` and the `roslurk: ` lines on standard error print such a
line too. A reader or a script cannot tell it from roslurk's own lines. A node name that holds a double quote also
ends the label of `graph --mermaid` early, so the flowchart does not parse.

Decided by: the builder. The audit asked for the rule; this ADR records where the line falls.

## Decision
- The program's own layout is the only source of a line break. Each text function of `text.py` builds its lines,
  then writes each line through `printable(line, keep_newline=False)` before it joins them. A newline or a carriage
  return inside a value prints as `\x0a` or `\x0d`.
- `cli.py` writes each one-line message of standard error, the `roslurk: ` lines and a `CliError`, with
  `keep_newline=False`. Only the traceback of an unexpected error keeps its newlines.
- `printable` keeps its `keep_newline` mode for whole texts whose lines are already escaped: the final filter at
  each print stays, as ADR-107 says.
- `graph --mermaid` writes `#` as `#35;` and `"` as `#quot;` inside every label, so a quote cannot close a label and
  a `#` cannot start an entity of its own.

## Alternatives Considered
### Escape the newline at each print, with no line list
Rejected. At the print the program's own newlines and a name's newline are one character; the print cannot tell
them apart.

### Drop the line that holds a newline
Rejected. The user could not see what the system sent, as for the other characters of ADR-107.

## Consequences
- Cost if wrong: a value that holds a newline reads `\x0a` in the text output; `--json` still gives the real value.
- A future text function that joins its lines without the helper prints a name's newline whole; F979 runs every
  text command on such names.
- Binds [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md) (R979, R980).
