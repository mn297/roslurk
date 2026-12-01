# Done tasks: `distros`

Moved word for word from [../todo.md](../todo.md) on 2026-11-30; only the link paths changed. Tasks with an open
box stay there.

## `distros`: six ROS 2 distributions, each measured

### Task 220: The rulings, the spec, the phase and the tasks (step `decisions`)

**Description:** Docs only. ADR-110 to ADR-115 with their rows in the ADR index, the `distros` parts of the four
specs, Phase 13 of the plan, this section, and one item in START-HERE.

**Acceptance criteria:**
- [x] Each of R1001 to R1008 is in the spec of its module, with its tests.
- [x] Each ADR is `Proposed: a builder's ruling, open for the owner`.

**Verification:**
- [x] `pixi run test` passes.

**Files touched:** `docs/decisions/`, `spec/`, `tasks/plan.md`, `tasks/todo.md`, `START-HERE.md`

### Task 221: R1007 a bench of each distribution's own nodes (step `bench`)

**Description:** `pixi.toml` gets the environments `bench-humble`, `bench-kilted`, `bench-lyrical` and
`bench-rolling`, each from its own RoboStack channel with no default feature, and the tasks `test-distro` and
`bench-iron-image`. `tests/slow/bench.py` starts its nodes from the install that `ROSLURK_DISTRO` names: a pixi
environment, or the Docker image `roslurk-bench-iron` for Iron. `tests/slow/test_distros.py` holds the tests
marked `distro` and the table `FACTS`.

**Acceptance criteria:**
- [x] `pixi install -e bench-humble` and the three others install (2.1 GB together).
- [x] `pixi run bench-iron-image` builds the Iron image from `tests/slow/docker/iron/Dockerfile`.
- [x] With `ROSLURK_DISTRO` unset, the bench starts the nodes of the running interpreter's environment, as before.
- [x] The Iron containers run as the calling user, so `ss` names their sockets' processes to the scan.
- [x] S1008: a stopped bench leaves no process; the Iron containers are removed.

**Verification:**
- [x] `env -u CYCLONEDDS_URI pixi run test-distro DISTRO` for `humble`, `iron`, `jazzy`, `kilted`, `lyrical` and
  `rolling`: 11 passed each (2026-11-30); S1002 then got one run per vendor, and both passed on each
- [x] `docker ps -a --filter name=roslurk-bench` lists no container after the runs

**Files touched:** `pixi.toml`, `pixi.lock`, `pyproject.toml`, `tests/slow/bench.py`, `tests/slow/test_distros.py`,
`tests/slow/docker/iron/Dockerfile`

### Task 222: R1001 and R1002 readers that match by name, and no type fetched from a ROS writer (step `readers`)

**Description:** On the Kilted bench roslurk named no Fast DDS node and read no Fast DDS message of a type with a
sequence: Kilted's Fast DDS writers announce an XTypes type that Cyclone refuses, and a reader that announces a type
never matches such a writer. `dds_readers.name_matched_reader` creates a reader that announces none. On Lyrical each
fetch of a ROS writer's type took 2.0 s on the taps thread; `takes_announced_type` keeps the fetch for writers that
announce no ROS type hash.

**Acceptance criteria:**
- [x] Before the change S1001 to S1003 fail on Kilted (seen: `nodes seen: ['/listener']`, `matched` 0).
- [x] After it S1001, S1002, S1003 and S1009 pass on all six distributions.
- [x] F1007 passes; S310, the Unitree-style writer, still passes in the Jazzy slow suite.
- [x] F1009: with no struct to search, the reader is a plain one and the process logs one warning.

**Verification:**
- [x] `pixi run test`; the six `test-distro` runs; `env -u CYCLONEDDS_URI pixi run -e bench test-slow`

**Files touched:** `src/roslurk/dds_readers.py` (new), `src/roslurk/dds_observer.py`, `src/roslurk/dds_taps.py`,
`tests/test_taps.py`, `tests/test_dds_parts.py`

### Task 223: R1003 a Fast DDS 3 process of this host has this host's name (step `hosts`)

**Description:** Fast DDS 3 announces `/etc/machine-id` as `fastdds.physical_data.host`. `host.host_name` gives
this host's name for this host's machine ID.

**Acceptance criteria:**
- [x] F1001 passes. Before the change S1001 failed on Kilted: 32 hex digits were the host.
- [x] S1001 passes on Kilted, Lyrical and Rolling: the Fast DDS talker has this host's name and its PID.

**Verification:**
- [x] `pixi run test`; the `test-distro` runs of `kilted`, `lyrical` and `rolling`

**Files touched:** `src/roslurk/host.py`, `src/roslurk/assemble.py`, `tests/test_assemble.py`

### Task 224: R1004 and R1005 the shell config and the range config (step `localhost`)

**Description:** The `CYCLONEDDS_URI` line of `roslurk env` held `InitialLocatorPruneDelay`, which Cyclone DDS 0.10
refuses; `ros2 node list` then created no node. The line now holds the config without it, and `pick_config` puts it
back for roslurk. A system started with `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` is read with `RANGE_XML`, on the
default interface with multicast off.

**Acceptance criteria:**
- [x] F1002, F1006, F12 and F142 pass. F12 and F142 changed with the two requirements.
- [x] S1006 passes on all six: the observer started first, the nodes 3 s later, with the distribution's variable.
- [x] S1007 passes on all six: the distribution's own `ros2 node list` under the env lines, on a Cyclone system
  bound to `lo`.
- [x] S1012 passes on all six, and asserts the open gap on Lyrical and Rolling (Task 229).

**Verification:**
- [x] `pixi run test`; the six `test-distro` runs; S5, S9, S102 and S103 in the Jazzy slow suite

**Files touched:** `src/roslurk/dds_config.py`, `src/roslurk/sources.py`, `src/roslurk/cli.py`, `tests/test_cli.py`

### Task 225: R1006 the message database of four distributions (step `definitions`)

**Description:** `src/roslurk/ros_msgs.json.gz` replaces `jazzy_msgs.json.gz`: 440 types and 485 texts of Humble,
Jazzy, Kilted and Lyrical, 103 253 bytes (87 989 before). The server picks a text by the hashes the topic's writers
announce; no hash picks Humble's. `pixi run msgdb` builds it from four environments; `pixi run notices` reads the
packages' versions and licences from it.

**Acceptance criteria:**
- [x] `pixi run msgdb` writes the same bytes twice; S308 rebuilds the committed file.
- [x] F1003, F1004, F1005, F320 and F321 pass.
- [x] S1010 passes on all six: Humble's `/chatter` is decoded from `roslurk's built-in set (Humble)`, the others
  from `roslurk's built-in set (Jazzy, Kilted, Lyrical)`.
- [x] S1011: all 423 Rolling types have a hash the database holds.
- [x] `THIRD_PARTY_NOTICES.md` names each of the 40 packages with its version per distribution; F906 passes.
- [x] `pixi run -e release build` reports 0 problems; the wheel is 907 536 bytes (888 178 before, same page).

**Verification:**
- [x] `pixi run test`; `env -u CYCLONEDDS_URI pixi run -e bench pytest -m slow tests/slow/test_msgdb.py`; the six
  `test-distro` runs

**Files touched:** `tools/build_msgdb.py`, `tools/build_notices.py`, `tools/check_dist.py`, `pixi.toml`,
`src/roslurk/definitions.py`, `src/roslurk/server.py`, `src/roslurk/ros_msgs.json.gz`, `THIRD_PARTY_NOTICES.md`,
`NOTICE`, `CONTRIBUTING.md`, `tests/test_definitions.py`, `tests/test_server.py`, `tests/test_release.py`,
`tests/slow/test_msgdb.py`, `tests/slow/helpers.py`

### Task 226: R1008 the README's table, the changelog and the texts (step `words`)

**Description:** The README gets "Supported ROS 2 distributions": one row per distribution and vendor, the date,
what is not supported, and how to run the checks. Each text that named `ROS_AUTOMATIC_DISCOVERY_RANGE` alone now
names Humble's `ROS_LOCALHOST_ONLY` too. The changelog's 0.1.0 names the distributions and the new limits.

**Acceptance criteria:**
- [x] F1008 passes; F150, F725 and F907 still pass.
- [x] No text that roslurk prints named a distribution's variable; only the README and `dds_config.py` did.

**Verification:**
- [x] `pixi run test`

**Files touched:** `README.md`, `CHANGELOG.md`, `tests/test_readme.py`
