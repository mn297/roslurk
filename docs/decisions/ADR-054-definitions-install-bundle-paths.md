# ADR-054: Message definitions come from a ROS install's `.msg` files or extra `share/` folders, else from a bundled common Jazzy set; a definition whose RIHS01 hash differs from the announced one is not used

## Status
Accepted. Amended by [ADR-065](ADR-065-built-in-message-database.md): the server searches a built-in database of
RoboStack Jazzy definitions after the folders, and `--msgs` takes a whole colcon `install/` folder.

## Date
2026-11-22

## Context
To decode a message the page needs its type's definition, with every nested type
([ADR-053](ADR-053-decode-in-the-page.md)). The inspect spike (2026-11-22, `spikes/inspect/RESULT.md` on the branch
`spike/inspect`) found:

- No ROS writer announces an XTypes type: `type_id` was absent on every writer, Fast DDS and Cyclone. So discovery
  does not hold the definition, and roslurk must bring it.
- Every Jazzy writer announces its type hash in USER_DATA as `typehash=RIHS01_<64 hex>`. RIHS01 is the type hash of
  REP 2011. For `/chatter` the announced hash equals the hash in the install's `share/std_msgs/msg/String.json`.
- A ROS install's `share/<pkg>/msg/*.msg` files and `@foxglove/rosmsg-msgs-common` 3.3.0 gave the same decode for
  all 9 samples. The package holds 151 Jazzy types in 17 packages, 67 445 bytes as JSON, and no hashes. A robot's own
  types, such as `unitree_go/msg/LowState`, are not in it.
- The package with every distro adds 465 469 bytes minified, 61 898 bytes gzipped, beside the decoder.
- The bench environment (ROS 2 Jazzy from RoboStack) holds 203 `.msg` files in 23 packages, each with a `.json`
  that lists its RIHS01 hash and the hashes of its nested types (counted 2026-11-22).

Decided by: the owner, on 2026-11-22 ("Install, bundle, paths", the builder's recommendation).

## Decision
- Definitions come, in this order, from:
  1. extra `share/` folders the user names, such as a robot's workspace (`install/<pkg>/share`);
  2. the `share/` folders of a ROS install the server finds;
  3. a bundled set of common Jazzy definitions: the Jazzy set of `@foxglove/rosmsg-msgs-common`.
- A definition whose RIHS01 hash differs from the hash the writers announce is not used. The page then tries the next
  source. When none matches, the panel says so and shows the raw bytes.
- roslurk computes the RIHS01 hash of a definition itself, by REP 2011, because the bundle holds no hashes.

## Alternatives Considered
### The bundle only
No file reads on the server. Rejected by the owner: a robot's own types would never decode.

### The install and the named folders only
No bundle. Rejected by the owner: with no ROS install on the viewer's machine nothing would decode, and roslurk's
point is to need no ROS install.

## Consequences
- The server reads `.msg` text files. It reads only the type that the snapshot gives for a topic the page names, so no
  page message names a file.
- The page carries a third new dependency, `@foxglove/rosmsg-msgs-common`, pinned at 3.3.0. The spec loads it only
  when a panel first needs it (Q12 of [../../spec/SPEC-web.md](../../spec/SPEC-web.md)).
- roslurk needs its own RIHS01 code. A test checks it against the 203 hashes of the bench install. A bug in it would
  refuse every checked decode, so the test guards the whole message view.
- A writer that announces no hash (before Iron, or not ROS) gets the first definition found, and the panel marks the
  decode `unchecked`.
- How the user names the extra folders is a builder's rule: a `serve` option, not a URL setting (Q12).
- Open for the owner: the bundle could instead come from the bench install, with the hashes of its `.json` files and
  no RIHS01 code (Q12).
- Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md) and [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md).
