# ADR-053: Messages are decoded in the page with Foxglove's `@foxglove/rosmsg2-serialization`; the server forwards raw bytes, the type name and the announced type hash

## Status
Accepted

## Date
2026-11-22

## Context
`inspect` shows a topic's live messages. roslurk has no message decoder, and the backend imports no rclpy
([ADR-006](ADR-006-native-observers.md)). The observer's topic reader keeps each message's raw CDR bytes
([ADR-052](ADR-052-subscribe-to-named-topics.md)). CDR is the byte format DDS uses on the wire.

The inspect spike (2026-11-22, `spikes/inspect/RESULT.md` on the branch `spike/inspect`):

- `@foxglove/rosmsg` 5.0.5 parsed the definitions and `@foxglove/rosmsg2-serialization` 3.1.2 decoded all 9 saved
  samples (`String`, `PoseStamped`, `JointState`) to the published values. Both are MIT.
- Decoding took 0.60 µs per `JointState`, 0.51 µs per `PoseStamped` and 0.83 µs per 640 × 480 `rgb8` `Image`
  (921 652 bytes), in Node 22. The image's pixel data stays a view on the received bytes. Not timed in a browser.
- The parser and the reader add 74 061 bytes minified, 19 848 bytes gzipped, to a page (esbuild).

SPEC-web lists a new page dependency under "Ask first".

Decided by: the owner, on 2026-11-22 ("Page, Foxglove lib", the builder's recommendation).

## Decision
- The page decodes. It adds `@foxglove/rosmsg` and `@foxglove/rosmsg2-serialization`, pinned exact at the versions
  the spike ran (5.0.5 and 3.1.2).
- The server decodes nothing. For the selected topic it forwards each sent sample's received bytes untouched, with
  the topic, the ROS type name and the type hash the writers announce.

## Alternatives Considered
### Our own CDR reader in TypeScript
No new dependency. Rejected by the owner: untested, and it costs build time for a solved problem.

### Decode in the server, in Python
The page would get JSON. Rejected by the owner: no Python CDR decoder was tested, and the decode cost would land on
the server's CPU next to the observer.

## Consequences
- The server stays a byte pipe, so its CPU cost per message is a copy and a send. The decode cost moves to the browser:
  under 1 µs per message in Node.
- The page grows by about 20 KB gzipped for the decoder.
- The page needs each type's definition text. Where it comes from is
  [ADR-054](ADR-054-definitions-install-bundle-paths.md).
- The bytes travel in a binary WebSocket frame, not in base64 text (the builder's rules of
  [../../spec/SPEC-snapshot.md](../../spec/SPEC-snapshot.md)).
- Cost if wrong: a decoder swap behind the same `sample` frame. The wire carries bytes, not decoded values.
- Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md) and [../../spec/SPEC-snapshot.md](../../spec/SPEC-snapshot.md).
