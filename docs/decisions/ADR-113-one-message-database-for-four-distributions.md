# ADR-113: One built-in message database for Humble, Jazzy, Kilted and Lyrical; no announced hash picks Humble's text

## Status
Proposed: a builder's ruling, open for the owner. Amends [ADR-065](ADR-065-built-in-message-database.md).

## Date
2026-11-30

## Context
The built-in database held the `.msg` texts and RIHS01 hashes of 40 RoboStack Jazzy packages: 418 types, 87 989
bytes. The page uses a definition only when its hash equals the hash the writers announce. With no announced hash it
takes the first definition unchecked.

Measured on 2026-11-30, from the same package list in each distribution's RoboStack channel:

| | Humble | Jazzy | Kilted | Lyrical | Rolling |
|---|---|---|---|---|---|
| Message types of the packages | 390 | 418 | 433 | 431 | 423 |
| Packages with a message type, of 40 | 38 | 40 | 40 | 39 | 37 |
| Types with a hash | 0 | all | all | all | all |

- 440 types in all. 396 have one text in every distribution that holds them, 40 have two, 4 have three.
- From Jazzy to Lyrical, 429 types have one hash and 11 have two. 3 of 417 hashes differ from Jazzy to Kilted, 8 of
  425 from Kilted to Lyrical, 0 of 423 from Lyrical to Rolling.
- All 390 Humble types exist in Jazzy. 19 have another layout there, `sensor_msgs/msg/Range` and
  `control_msgs/msg/JointTrajectoryControllerState` among them; 26 more differ in comments only.
- Humble's writers announce no hash (S1003, S1009 on the Humble bench). With the Jazzy database the page decoded a
  Humble `Range` with Jazzy's layout, unchecked, with no sign that the layout was another.
- The Iron image holds 189 message types. All are in the database by name; 187 have a hash the database holds. The
  two others are `rosbag2_interfaces/msg/ReadSplitEvent` and `WriteSplitEvent`.

Sizes of the gzipped file, one entry per type and distinct text:

| Distributions | Types | Texts | Bytes |
|---|---|---|---|
| Jazzy (before) | 418 | 418 | 87 989 |
| Humble, Jazzy | 418 | 456 | about 89 600 |
| Humble, Jazzy, Kilted | 434 | 475 | about 97 400 |
| Humble, Jazzy, Kilted, Lyrical (chosen) | 440 | 485 | 103 253, with each package's version, licence names and URLs |
| with Rolling too | 440 | 488 | about 105 200 |

## Decision
- One file, `roslurk/ros_msgs.json.gz`, holds the texts of Humble, Jazzy, Kilted and Lyrical. A type has one entry
  per distinct text. An entry names each distribution that has that text, with the hash that distribution gives the
  type; Humble has none.
- The server picks a type's text by the hashes its topic's writers announce (`builtin_choice`):
  - a hash that a distribution gives the type picks that distribution's text;
  - no hash at all picks the text of the oldest distribution that holds the type, which is Humble's for every type
    Humble has: from Iron on every ROS 2 writer announces a hash, so a writer without one is Humble's or older;
  - a hash that no distribution gives picks the newest text. The page refuses it by its hash and shows hex.
- Every nested type comes from the distribution of the topic's own type.
- The `source` text names the set and the distributions the text was picked for: `roslurk's built-in set (Humble)`,
  `roslurk's built-in set (Jazzy, Kilted, Lyrical)`. The page shows it after `from`, as it showed the old name.
- On Humble the page decodes with Humble's text and says `unchecked: the writers announce no hash`. The page's code
  does not change.
- The server sends the definitions again when the writers' hash arrives after the first send and picks another
  text or another source.
- Rolling is not stored: all its 423 types have Lyrical's hash. S1011 fails when that stops being true. Iron is not
  stored: RoboStack has no Iron channel.
- A `--msgs` folder and `AMENT_PREFIX_PATH` still win over the built-in set.
- `pixi run msgdb` builds the file from four environments, one per distribution, each with pinned versions. Each
  environment writes its part; a merge joins them. `pixi run notices` reads the packages' versions and licence
  names from the database, so it needs no ROS environment.

## Alternatives Considered
### One file per distribution, and a `--distro` option
The user would have to know the distribution of each system, and one domain may hold two. The hash already says
which text fits.

### Store Humble's texts with a hash computed by roslurk
A Python copy of the RIHS01 rule could hash Humble's texts, and equal layouts would then share one entry. It would
save the 26 comment-only texts, about 1 kB, for one more implementation of the rule to keep right.

### Keep the Jazzy file and add only the texts that differ
The same file with a second code path. The merged layout holds each distinct text once already.

## Consequences
- Cost if wrong: a writer that announces no hash and is not Humble's, such as a plain DDS program that uses a ROS
  type name and announces no XTypes type, is decoded with Humble's text where Jazzy's was used before. For 371 of
  the 390 types the layout is the same.
- The wheel grows from 888 178 to 907 536 bytes, both built on 2026-11-30 with the same page: the database adds
  15 264 bytes, and the notices table, which gives each package's version per distribution, and the code of the
  `distros` slice add the other 4 094.
- On Iron and later the first `definitions` message may name Humble: it is sent before the tap has read the
  writers' hash, at most one second. The second message names the fitting set.
- The eleven types with two hashes decode on each distribution that the database holds. Before, 3 Kilted and 11
  Lyrical types of these packages showed as hex.
- Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md) (R1006) and
  [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md) (Release, the message packages).
