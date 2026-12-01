# ADR-065: roslurk ships a built-in database of the RoboStack Jazzy message definitions, searched after the folders; `--msgs` takes a whole colcon `install/` folder

## Status
Accepted. Amends [ADR-054](ADR-054-definitions-install-bundle-paths.md): the server gains a last source, after the
`--msgs` folders and the ROS install, and `--msgs` expands an install folder. The rest of ADR-054 holds.

## Date
2026-11-23

## Context
The page decodes a message only with its type's definition ([ADR-053](ADR-053-decode-in-the-page.md)). Today the
server finds `.msg` texts only in `--msgs DIR` folders and in `$AMENT_PREFIX_PATH/*/share`
([ADR-054](ADR-054-definitions-install-bundle-paths.md)). roslurk's own pixi environment holds no ROS, so on the
owner's machine the server finds nothing. The page then falls back to its bundle, `@foxglove/rosmsg-msgs-common`:
151 core Jazzy types. Types such as `moveit_msgs`, `control_msgs`, `controller_manager_msgs` and
`pal_statistics_msgs` then have no definition, and the panel shows hex.

The owner's robot environment (`b2_ws`, RoboStack Jazzy) holds 431 `.msg` files in 42 packages, 268 KB of text.
Each RoboStack package installs `share/<pkg>/msg/<Name>.msg` and a `<Name>.json` that lists the type's RIHS01 hash
(REP 2011).

To reach a robot's own types, the owner passes one `--msgs` per package today, for example
`--msgs ~/b2_ws/install/unitree_go/share`, because colcon installs each package in its own prefix.

Decided by: the owner, on 2026-11-23, both items as the builder proposed them.

## Decision
- roslurk ships one generated data file, `src/roslurk/jazzy_msgs.json.gz`. It holds the whole `.msg` text
  (comments included) and the RIHS01 hash from the `.json` of every message type in a pinned list of RoboStack
  Jazzy message packages: the common interfaces and the ROS core interfaces, plus `control_msgs`,
  `controller_manager_msgs`, `moveit_msgs`, `nav2_msgs`, `pal_statistics_msgs` and others. Built 2026-11-23: 418
  types in 40 packages (the 39 pinned ones and `rmw_dds_common`, which they pull in), 300 091 bytes of JSON, 87 989
  bytes gzipped.
- A pixi environment, `msgdb`, exists only to write that file: `pixi run -e msgdb msgdb`. It pins each package's
  version. roslurk does not need it to run.
- The server searches the database last: after the `--msgs` folders and the `AMENT_PREFIX_PATH` folders. A type found
  in a folder wins over the database. When the database gives the topic's own type, the `definitions` message's
  `source` reads `roslurk's built-in Jazzy set`.
- The server reads the file once per process, at the first type that no folder holds.
- A `--msgs DIR` that holds no `<pkg>/msg/` folder but holds a `share/` folder (a merged colcon install) or
  `<pkg>/share/` folders (an isolated colcon install) stands for each of those `share/` folders.
- The page's own bundle stays as the page's last source; the page and the wire schema do not change.

## Alternatives Considered
### Download definitions at run time
For example from the ROS index or a GitHub tag. Rejected: robots often run offline, and roslurk would send requests
outside the machine.

### Ask each node for its type description
Jazzy nodes serve `~/get_type_description` (REP 2011). Rejected: it is a service call on the watched system, against
[ADR-001](ADR-001-observe-only.md).

### Keep only the page bundle
No new file. Rejected by the owner: the bundle lacks `control_msgs`, `moveit_msgs` and the other types that a real
robot such as the PAL sim publishes.

### Strip comments from the texts
About 13 KB gzipped for the robot's 431 files, against about 88 KB with comments. Rejected: a `#` can sit inside a
string constant, so a comment cutter can change a definition and its hash.

## Consequences
- The installed package carries about 88 KB more. The wheel includes the file, since hatch packs every file under
  `src/roslurk`.
- A Jazzy type from the pinned list decodes with no ROS install and no `--msgs`. A type from another distro whose
  definition changed gets a hash mismatch, and the page tries its bundle next (R324).
- Vendor types that RoboStack does not hold, such as `unitree_go`, stay out until a license check; `--msgs` still
  reaches them.
- A new package or version means editing the `msgdb` feature in `pixi.toml` and running the task again. The task
  writes the same bytes for the same packages.
- Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md) (R315, R335 to R337) and
  [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md) (`--msgs`).
