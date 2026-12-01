# ADR-107: Names from the watched system print escaped; every JSON document of the command line is ASCII

## Status
Proposed: a builder's ruling, open for the owner. Supersedes one sentence of
[ADR-029](ADR-029-ascii-output.md): "Names that come from the watched system are printed as they are."

## Date
2026-11-30

## Context
Every process on the network chooses its own node, topic, type, host and process names. Until now roslurk printed
them as they came. A name that holds ESC and a control sequence reaches the terminal whole, and the terminal obeys
it: it can change colours, set the window title, move the cursor over earlier lines or hide them. `--json` wrote its
documents with `ensure_ascii=False`, which escapes only the C0 control characters and passes the C1 ones, such as
U+009B, which some terminals read as the start of a control sequence. The security review before the first public
release listed both (its findings 4 and 15).

[ADR-029](ADR-029-ascii-output.md) wants all program text in ASCII, so that output survives a pipe in the C locale.
Its sentence on names left a hole in that rule.

Decided by: the builder. The review proposed the rule and left the non-ASCII case open.

## Decision
- Every text that roslurk prints passes one filter, `text.printable`. Each character outside printable ASCII
  (0x20 to 0x7E) prints as an escape, newline excepted:
  - an ASCII control character, 0x00 to 0x1F or 0x7F, as `\xNN`: ESC prints as `\x1b`, a tab as `\x09`;
  - any other character as `\uXXXX`, or as `\UXXXXXXXX` above U+FFFF: `é` prints as `é`.
- A legitimate non-ASCII name is escaped too. One rule covers every case, and the output stays ASCII.
- A table cell is escaped before its column width is taken, so a table stays aligned, and a newline inside a cell
  prints as `\x0a`. Outside tables a newline stays a newline: the program's own text is made of lines. A newline in
  such a name breaks its line; it cannot change the terminal's state.
- A backslash prints as itself. So a name that holds the four characters `\x1b` prints the same as a name that holds
  ESC; `--json` tells them apart.
- Every JSON document that the command line prints is ASCII, as `json.dumps(ensure_ascii=True)` writes it: `--json`,
  `dump`, `watch --json` and `scan --json`. The messages from the server to the page keep `ensure_ascii=False`: the
  browser parses them and draws text, never control sequences.

## Alternatives Considered
### Escape only control characters and print other non-ASCII characters as they are
Rejected. It breaks ADR-029's ASCII rule and its check F114, and a C1 character is a control character and
non-ASCII at once, so the rule would need a second list.

### Escape each name where the text layer formats it
Rejected as the only defence. Every format function would need the call, and one missed call leaks. The filter at each
print reaches every line, the error lines included. The table cells are escaped as well only to keep columns aligned.

### Drop the characters
Rejected. Two different names could print the same, and the user could not see what the system sent.

## Consequences
- Cost if wrong: a team whose names hold non-ASCII letters reads `\u` escapes in the text output. Their `--json`
  output parses back to the real names.
- F114, the ASCII check of `ls`, now also holds for a snapshot whose names are not ASCII.
- Binds [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md) (R965, R966).
