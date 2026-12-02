# Contributing

Read two things first:

- [CONSTRAINTS.md](CONSTRAINTS.md): the quality bar that every change must pass.
- The spec of the module you change, in [spec/](spec/capability-map.md). The capability map names the modules and
  how data flows through them; each `SPEC-<module>.md` holds the rules and the tests of one module.

The [README](README.md) says what roslurk does and how to use it.

## Set up

roslurk uses [pixi](https://pixi.sh) for every environment: no conda, no system Python, no global npm install.

```sh
pixi install
pixi run web-install
```

## Check a change

```sh
pixi run test                  # fast Python tests, no network
pixi run web-test              # web unit tests
pixi run web-build             # type check, then the page into web/dist
pixi run e2e                   # browser tests; needs Chrome
pixi run -e release build      # the sdist and the wheel into dist/, with a check of what they hold
```

The slow tests start real ROS nodes on domains 71 to 73: `env -u CYCLONEDDS_URI pixi run -e bench test-slow`.

## Try a change on mock systems

`pixi run -e demo demo` starts six mock ROS 2 systems and prints the address of each; Ctrl-C stops them. Each is
found in its own way, so one `roslurk scan` shows every way the scan finds a system, and one it cannot read.

| System | Address | What it mimics | How the scan finds it |
|---|---|---|---|
| `amr` | `dds:41` | one mobile robot with Nav2: lidar, IMU, wheel base, state estimation | multicast |
| `cell` | `dds:42` | a pick cell: a 6-axis arm on ros2_control, a gripper, MoveIt, a depth camera, a detector, a PLC bridge | multicast |
| `fleet` | `dds:43` | four mobile robots in namespaces, a fleet adapter, a warehouse bridge | multicast |
| `pendant` | `dds:42:lo` | a teach pendant bound to `lo`, which the cell on the same domain cannot hear | the probe on `lo`; a second row for domain 42 |
| `hil` | `dds:44:lo` | a hardware-in-the-loop test rig started with `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` | the probe on `lo` |
| `sorter` | `dds:45` | a sorting line whose nodes are clients of a Fast DDS Discovery Server on UDP port 11845 | named in an `unread:` and a `discovery server:` line; not read |

The nodes are real `rclpy` nodes with the names, types, QoS and rates of those stacks; none computes anything.
`pixi run -e demo demo amr cell` starts some of them, `--faults` adds the faults that `roslurk doctor` reports, and
`--base-domain N` moves them off domains 41 to 45. A process that you end with `kill -9` leaves the others running,
so you can watch its card read `process ended, still announced`. The scan lists the pendant in a row of its own, with
one process. `roslurk --on dds:42:lo` still reads the pendant and the cell, 13 nodes: every local process answers on
`lo`. `roslurk --on dds:42` reads the cell alone, 11 nodes.

## Record the README's GIFs

`pixi run -e demo promo` records every GIF of the README again, on those mock systems, and writes
`docs/media/NAME.gif`. `pixi run -e demo promo graph cli` records some of them, and `--list` names them. It needs
Chrome and the built page (`pixi run web-install`, `pixi run web-build`), and takes about a minute per GIF. These
are light. `pixi run -e demo promo --theme dark` records the same scenes in the dark theme into `docs/media/dark/`,
which the README does not show ([ADR-141](docs/decisions/ADR-141-light-readme-gifs-and-a-dark-set.md)).

Each GIF is one scene of `web/promo/scenes.spec.ts`: Playwright drives the real page, with a caption per step. The
recorder replaces this machine's host name, user name, paths, network interfaces and addresses in everything the
page receives, and drops the systems of other domains from the scan
([ADR-126](docs/decisions/ADR-126-readme-gifs-recorded-by-a-script-from-mock-systems.md)). Look at the contact sheet
of each GIF in `build/promo/sheets/` before you commit it.

The README names each GIF by its path, `docs/media/NAME.gif`, so GitHub draws it in a private repository too. The
build replaces each path by a full URL in the package's description, since PyPI loads no path
([ADR-127](docs/decisions/ADR-127-readme-images-by-path-full-urls-in-the-package.md)).

## How a change is made

1. Update the spec in [spec/](spec/capability-map.md) before you change behaviour.
2. Write the test first. A test's name cites its spec id, for example `test_f150_readme_names_every_command`.
3. Record a new decision as an ADR in [docs/decisions/](docs/decisions/README.md).
4. After `npm install` changes `web/package-lock.json`, run `pixi run notices` and commit
   `THIRD_PARTY_NOTICES.md`.

Commit with a GitHub noreply address, not a personal one.

## Licence

roslurk is under the Apache License 2.0 ([LICENSE](LICENSE)). A contribution is under the same licence, as its
section 5 says.

## Security

Report a vulnerability in private, as [SECURITY.md](SECURITY.md) says.
