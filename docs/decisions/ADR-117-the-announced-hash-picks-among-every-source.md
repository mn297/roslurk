# ADR-117: With an announced hash, the server sends every candidate definition in order and the page takes the first that matches

## Status
Proposed: a builder's ruling, open for the owner. Amends the order of
[ADR-054](ADR-054-definitions-install-bundle-paths.md) and [ADR-113](ADR-113-one-message-database-for-four-distributions.md)
for a writer that announces a type hash.

## Date
2026-11-30

## Context
`find_definitions` takes each type from the first source that holds its file: the `--msgs` folders, then the
`share/` folders of `AMENT_PREFIX_PATH`, then the built-in set. The page then checks the text's RIHS01 hash against
the hash the writer announces and refuses a text that differs.

The release audit of 2026-11-30 found the gap. A user whose shell sourced ROS 2 Humble watches a Jazzy system.
`AMENT_PREFIX_PATH` names Humble's install, so the server sends Humble's text of a type such as
`control_msgs/msg/SingleDOFState`. Its hash differs from the Jazzy writer's, the page refuses it, and the message shows
as hex, although the built-in set holds Jazzy's text with exactly the announced hash. A `--msgs` folder with an old
text of a type blocks every later source the same way.

The server cannot hash a folder's text: the RIHS01 rule lives in the page (`decode.ts`, `typeHash`). The built-in set
holds each distribution's hash beside its text.

Decided by: the builder, on the rule the audit named.

## Decision
- With no announced hash, nothing changes: one candidate, each type from the first source that holds it.
- With an announced hash, the server builds one candidate per source that holds the topic's type, in this order:
  each `--msgs` folder; the built-in text whose distribution gives the type an announced hash; each `share/` folder of
  `AMENT_PREFIX_PATH`. A folder's candidate takes the type from that folder and each nested type by the usual order.
  The built-in candidate takes each nested type from a `--msgs` folder that holds it, else from the same
  distribution, and never reads `AMENT_PREFIX_PATH`. When no source holds the type, the built-in set's choice of
  `builtin_choice` is the one candidate, as before.
- The server sends at most 4 candidates with distinct texts in one `definitions` message: the first as `source` and
  `texts`, the rest under a new key `others`. The message moves to schema 2; the page reads 1 and 2.
- The page tries the server's candidates in order, then its own bundle, and takes the first whose hash equals the
  announced one. So a `--msgs` text wins only when its hash matches, and a matching built-in text wins over a
  sourced install's text whose hash differs.

## Alternatives Considered
### Hash each folder's text in Python
The server could then send one candidate. It needs a second RIHS01 implementation beside the page's, kept equal
by hand; a slip sends a wrong text with no check left to catch it.

### Skip `AMENT_PREFIX_PATH` whenever the built-in set holds the type
Simple, and wrong for a type whose sourced text is newer than the built-in set's.

## Consequences
- Cost if wrong: a `definitions` frame can carry up to four texts of one type. The largest built-in type tree,
  `moveit_msgs/msg/PipelineState`, is 28 031 bytes of JSON, so a frame of four stays near 112 kB.
- A text from `--msgs` that matches still wins, so a user's own build of a message keeps its priority.
- Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md) (R983) and the `definitions` message of
  [../../spec/SPEC-snapshot.md](../../spec/SPEC-snapshot.md).
