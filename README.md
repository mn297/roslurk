# roslurk

<p>
  <a href="https://pypi.org/project/roslurk/"><img src="https://img.shields.io/pypi/v/roslurk.svg" alt="PyPI version"></a>
  <a href="https://pypi.org/project/roslurk/"><img src="https://img.shields.io/pypi/pyversions/roslurk.svg" alt="Python versions"></a>
  <a href="https://github.com/mn297/roslurk/blob/main/LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-blue.svg" alt="License: Apache-2.0"></a>
  <a href="https://github.com/mn297/roslurk/blob/main/.github/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/mn297/roslurk/ci.yml?branch=main&amp;label=CI" alt="CI status"></a>
</p>

**One command, and you see your whole ROS 2 network as a live graph in your browser.**

```sh
uvx roslurk serve
```

Then open <http://127.0.0.1:8767> and click your system. Every node, topic, service and action is on the page, with
who talks to whom and the live rate of each topic. You need no ROS install and no build. roslurk only listens: it
adds no node and no topic to your system.

![The whole page of roslurk serve on a live Nav2 robot: the graph, the topic table and the Inspect panel; the view moves in on the graph, where a row lights its topic, on the table, filtered by type:sensor_msgs, and on the live message and its definition, then out to the whole page again](docs/media/graph.gif)

- **Click anything.** A topic shows its live message, an action its running goals with their status and duration, and
  a service a form to call it by hand.
- **Find every system.** `roslurk scan` lists the DDS systems this machine can reach, on all 233 domains and every
  network interface, and the Zenoh systems of its local router, each with an address to copy.
- **Read a graph in the terminal.** `ls`, `show`, `graph`, `path`, `diff`, `watch` and `wait` answer one question
  each, as text or JSON, on a live system or a saved snapshot.
- **Catch wiring mistakes.** `roslurk doctor` flags the QoS pairs that never deliver, a topic with two types,
  duplicate node names and likely typos.
- **Scrub back in time.** The page keeps the last 1000 graphs. A click on its timeline shows the graph just before
  a node left or restarted.
- **One tool for every distribution.** Humble to Rolling, Fast DDS and Cyclone DDS, each measured on its own real
  nodes, and rmw_zenoh on Jazzy ([the table](#supported-ros-2-distributions)).

roslurk joins a DDS domain as a read-only DDS participant. A DDS participant is one process's entry in DDS discovery. A
ROS 2 tool such as `ros2 node list` makes a node; roslurk does not. On a Zenoh system (`rmw_zenoh`), roslurk opens a
client session to the router and declares no liveliness token, so it adds nothing to the graph. Only `roslurk serve`
subscribes: to the topics an open page shows or selects, best effort, while the page shows them. `serve --no-subscribe`
turns that off. Only `roslurk serve` calls a service, and only when you press `Call` in its page
([Call a service by hand](#call-a-service-by-hand)). Nothing else in roslurk sends a command to the system.

**On this page:** [Install](#install) · [Open it in a browser](#open-it-in-a-browser) ·
[What it shows](#what-it-shows) · [Find a system](#find-a-system-then-look-at-it) · [Addresses](#addresses) ·
[Commands](#commands) · [The browser page](#look-at-the-graph-in-a-browser) · [Exit codes](#exit-codes) ·
[Distributions](#supported-ros-2-distributions) ·
[What the scan sends](#what-the-scan-sends-and-what-it-cannot-hear) · [Contributing](#contributing)

## Install

roslurk needs Linux and Python 3.12 or 3.13. Install it from PyPI:

```sh
pip install roslurk
```

On Ubuntu and Debian, pip may refuse with `externally-managed-environment`. Use `uv tool install roslurk` or
`pipx install roslurk` there.

### Open it in a browser

```sh
roslurk serve
```

Then open <http://127.0.0.1:8767> in your browser. The page lists the ROS 2 systems it finds; click one to see its
live graph. Ctrl-C in the terminal stops it. You need no ROS environment, no Node and no build step: the install
carries the page.

| To | Run |
|---|---|
| Try it with nothing installed | `uvx roslurk serve` |
| See it with no robot | Click `demo` under the scanned rows: turtlesim, played inside roslurk and marked `not a live system` |
| Open one system at once, by its domain | `roslurk serve --on 42` |
| Use another port | `roslurk serve --port 9000` |
| Watch a robot from your laptop | `roslurk serve` on the robot, `ssh -L 8767:127.0.0.1:8767 ROBOT` on the laptop, then open the same URL |

More: [Look at the graph in a browser](#look-at-the-graph-in-a-browser).

### Other ways to run it

Run it once, with nothing left installed:

```sh
pipx run roslurk serve
uvx roslurk scan     # in the terminal: the ROS 2 systems this machine can reach, each with an address
```

`roslurk --version` prints the installed version.

Is your system's Python 3.14, as on Ubuntu 26.04? pip cannot install `cyclonedds` there, since PyPI has no
ready-built file of it for 3.14. Run roslurk on a Python 3.13 instead: `uvx` fetches one by itself, and `pipx` takes
one that is installed.

```sh
uvx --python 3.13 roslurk serve
pipx install --python python3.13 roslurk   # needs python3.13 on the machine
```

What to know before you install:

- **Linux, and macOS with less.** roslurk is tested on Linux x86_64 with Python 3.12, and its wheel was installed and
  run on Python 3.13. On a Mac, `serve` and the other commands run and `scan` finds the systems on that Mac, but the
  scan hears multicast on one interface only and knows no physical interface, address or port holder: it reads them
  with `/sys`, `ip` and `ss`. Name a robot's address yourself there: `roslurk serve --on 0:en0`.
- **Three packages from PyPI.** pip installs three packages with roslurk: `cyclonedds` (EPL-2.0 or BSD-3-Clause),
  `eclipse-zenoh` (EPL-2.0 or Apache-2.0) and `aiohttp` (Apache-2.0). roslurk does not hold them;
  [NOTICE](https://github.com/mn297/roslurk/blob/main/NOTICE) names them.
- **Linux aarch64** (a Jetson, a Raspberry Pi). PyPI has a ready-built `eclipse-zenoh` 1.10.2 file for Linux
  aarch64. It has ready-built `cyclonedds` 11.1.0 files for Linux x86_64, macOS and Windows, and none for Linux aarch64.
  There pip builds `cyclonedds` from source, which needs the Cyclone DDS C library on the machine first; the
  [cyclonedds-python](https://github.com/eclipse-cyclonedds/cyclonedds-python) README has the steps. This path is
  untested with roslurk.
- **No ROS needed.** roslurk does not use `rclpy`, and it runs outside a ROS environment.

### From source

A checkout runs with [pixi](https://pixi.sh), which installs Python and Node for it:

```sh
git clone https://github.com/mn297/roslurk
cd roslurk
pixi install
pixi run roslurk scan
```

The examples below are written for a checkout, so each command starts with `pixi run`. With an installed roslurk,
leave `pixi run` out.

## What it shows

Every GIF on this page is the real page, or the real command line, on mock ROS 2 systems: a mobile robot with Nav2,
a pick cell with an arm, a fleet of four robots and three more. A script records them, and it replaces the names of
the recording machine, its network interfaces and its paths
([CONTRIBUTING.md](https://github.com/mn297/roslurk/blob/main/CONTRIBUTING.md) says how).

### The systems in reach

![The systems list fills while the scan runs: the first rows after about a second, then one row per system, heard by multicast or found by a probe on lo; a line names the clients of a Discovery Server that roslurk cannot read; a click on a row opens its graph](docs/media/scan.gif)

`roslurk serve` opens on the systems list. The first rows come after about a second, and one more for each system
the scan hears. A row says how the scan found it: by multicast, or by a probe on `lo`. A system the scan can name
but not read, such as the clients of a Discovery Server, gets a line of its own. A click on a row draws its graph.
More: [Look at the graph in a browser](#look-at-the-graph-in-a-browser).

### The same in a terminal

![A terminal runs roslurk scan on six mock systems, then the summary of one address, then roslurk doctor on a system with a QoS mismatch](docs/media/cli.gif)

`roslurk scan` prints the same list. Copy an address into `--on` for a one-screen summary of that graph, or into
any other command. More: [Find a system, then look at it](#find-a-system-then-look-at-it) and [Commands](#commands).

### One topic, end to end

![A click on the /scan row lights every reader of the topic; the Inspect panel lists its writers, readers and QoS, the live rate, the live message and the message type](docs/media/inspect.gif)

The rows in view show the live rates of their topics. A click on a row lights every writer and reader of the topic, and
the `Inspect` panel lists them with their QoS, the live message, and the message type down to primitives.
More: [What the page does](#what-the-page-does).

### Search, fold and a topic table

![Typing in search topics lights each topic that matches; the settings panel switches to one box per OS process and adds a topic table, and a click on a table row selects its topic](docs/media/search.gif)

`search topics` lights each topic that matches. The settings change the look at once: one box per OS process, or a
topic table under the graph that sorts and selects. Each choice goes into the URL, so a bookmark opens the same
look. More: [What the page does](#what-the-page-does).

### Wiring mistakes

![The page lists the doctor's finding of three faulty systems in turn: two processes with one node name, a reliable reader of a best-effort topic, one topic with two types; a click selects each](docs/media/doctor.gif)

The page lists the findings of `roslurk doctor` and marks each one on its row or card: two processes with one node
name, a reliable reader of a best-effort topic, one topic with two types. More: [Check the wiring](#check-the-wiring).

### A process that died

![After kill -9 on one process its card reads process ended, still announced, and the timeline gets a mark; the node leaves when its lease ends; a click on a mark shows the graph at that mark](docs/media/timeline.gif)

After `kill -9`, the card of a local process reads `process ended, still announced` within about a second, and the
timeline gets a mark. A click on a mark shows the graph at that mark, and `live` returns.
More: [Scrub back in time](#scrub-back-in-time).

## Find a system, then look at it

`roslurk scan` lists the DDS systems that this machine can reach, and the Zenoh systems of its local router. Each
row is one tranche: one domain, reached through a set of network interfaces or through one Zenoh router. The first
column is the tranche's address.

```text
$ pixi run roslurk scan -v
roslurk: listening 10 s on 233 domains and 17 interfaces; probing dds:0 on eno1, lo; probing local domains 71, 72 on lo
roslurk: heard dds:71 on lo after 2.0 s
TRANCHE      PROCESSES  HOSTS  VENDORS                    FOUND BY
dds:71:eno1          2      1  Cyclone DDS 1, Fast DDS 1  multicast, probe
  pid 4103412 on robot  Fast DDS
  listener[4103413] on robot  Cyclone DDS
dds:72:lo            2      1  Cyclone DDS 1, Fast DDS 1  probe
  pid 4103414 on robot  Fast DDS
  listener[4103415] on robot  Cyclone DDS
not checked: Fast DDS Discovery Server, shared-memory-only systems, Zenoh routers on other hosts or ports
```

This run had the test bench on domain 71 and a localhost-only bench on domain 72. Domain 71 sends multicast, so
its address names `eno1`. Domain 72 sends none, so only the probe on `lo` found it. A Fast DDS process sends no
process name, so roslurk shows its PID.

Two systems can share a domain ID, for example one bound to `lo` and one on `eno1`. When no interface reaches
both, the scan prints one row for each: `dds:72:eno1` and `dds:72:lo`.

The scan finds the systems of the shell's own domain (`ROS_DOMAIN_ID`, or 0) in its first second, and the others
when it hears them. The table comes when the listening time ends. To get the rows as the scan finds them, read
`roslurk scan --json --stream`: it prints the result so far as one JSON line each time it changes, each with
`"done":false`, then the final result with `"done":true`.

The scan also names what it finds but cannot read:

```text
$ ROS_DISCOVERY_SERVER=127.0.0.1:11871 pixi run roslurk scan --seconds 8
roslurk: listening 8 s on 233 domains and 17 interfaces; probing dds:0 on eno1, lo; probing local domains 73 on lo
unread: dds:73 is held by talker[4107408], listener[4107409]; the lo probe read nothing
discovery server: fast-discovery-[4107407] on udp 7411, 11871; roslurk cannot read its clients
discovery server: 127.0.0.1:11871 in ROS_DISCOVERY_SERVER; roslurk cannot read its clients
not checked: Fast DDS Discovery Server, shared-memory-only systems, Zenoh routers on other hosts or ports
roslurk: found no DDS or Zenoh system in 8 s. Try a longer --seconds, or name the domain and interface: roslurk --on DOMAIN:INTERFACE. The README section "What the scan cannot hear" lists what a scan misses
```

An `unread:` line names a local domain where processes hold DDS ports, but the probe on `lo` read nothing. The
clients of a Fast DDS Discovery Server are one cause; a system of another user is another. A `discovery server:`
line names a server that runs on this machine, or one that `ROS_DISCOVERY_SERVER` names. roslurk reads neither.
The last line comes because the scan found no system it can read.

### A Zenoh system

rmw_zenoh nodes find each other through a Zenoh router, not by multicast. Before it listens, `roslurk scan` asks the
router at `127.0.0.1:7447`, where rmw_zenoh's router listens by default, once. It lists one row for each domain
behind that router, with the address `zenoh:D` and `router` under FOUND BY. For a router on another host or port,
name it in the address:

```text
$ pixi run roslurk --on zenoh:71:127.0.0.1:17447
zenoh:71  5 nodes  2 topics  1 service  1 action
5 processes on 1 host (robot)  Zenoh 5
hidden: 2 topics, 35 services (--all shows them)

NAMESPACE  NODES  TOPICS  SERVICES  ACTIONS
/              4       1         1        1
/ns1           1       1         0        0

NODES 5
  /add_two_ints_server      add_two_ints_se[4100096] on robot  Zenoh
  /fibonacci_action_server  fibonacci_actio[4100097] on robot  Zenoh
  /listener                 listener[4100095] on robot         Zenoh
  /ns1/deep/talker2         talker[4100098] on robot           Zenoh
  /talker                   talker[4100094] on robot           Zenoh
TOPICS 2
  /chatter            std_msgs/msg/String  /talker -> /listener
  /ns1/deep/chat/ter  std_msgs/msg/String  /ns1/deep/talker2 -> -
SERVICES 1
  /add_two_ints  example_interfaces/srv/AddTwoInts  - -> /add_two_ints_server
ACTIONS 1
  /fibonacci  action_tutorials_interfaces/action/Fibonacci  - -> /fibonacci_action_server
```

This run read the Zenoh test bench: a router on port 17447 and five rmw_zenoh processes on domain 71. roslurk reads
the liveliness tokens that rmw_zenoh declares for each node, topic, service and action. It declares none itself, so
`ros2 node list` shows nothing new. The router tells it the host of each process; `ss` gives the PID and the name of
a process of the same user. When no router answers, the line on standard error says so:
`roslurk: nothing seen on zenoh:71 in 4 s; no Zenoh router answered at 127.0.0.1:17447.`

The limits:

- **The scan asks one router.** A router on another port or host needs an address, `zenoh:D:HOST` or
  `zenoh:D:HOST:PORT`. A router that only multicast scouting would find is not found.
- **No PID for a process of another user**, such as a container that runs as root. roslurk shows its host and
  names the process by the first 8 hex digits of its Zenoh session id.
- **A fast topic reads low.** A topic that sends more than about 49 000 messages a second undercounts its rate: on
  the bench, 59 994 msg/s read as 49 072/s.
- **Measured on one host, on Jazzy only:** `rmw_zenoh_cpp` 0.2.11 (the test bench) and 0.2.13, with `eclipse-zenoh`
  1.10.2. A router on another host, the other distributions and TLS are untested.

Copy an address into `--on`. With no command, roslurk prints a summary of that graph:

```sh
pixi run roslurk --on dds:72:lo
```

## Addresses

An address names a domain and, if needed, the network interfaces that reach it, or the Zenoh router that holds it.

| Form | Meaning |
|---|---|
| `77` | Domain 77. Cyclone and the environment pick the interfaces |
| `77:lo` | Domain 77 on the interface `lo` only |
| `dds:77:lo` | The full form, as `scan` prints it. `dds:77:lo,eno1` names two interfaces |
| `zenoh:80` | Domain 80 of an rmw_zenoh system, through the router at `127.0.0.1:7447` |
| `zenoh:80:robot-pc`, `zenoh:80:10.0.0.5:7448` | Domain 80 through a router on another host or port; with no port, 7447 |
| `demo`, `demo-amr` | Two mock robots built into roslurk: turtlesim and an AMR. They join no network, so `roslurk --on demo` works with no robot |

`--on 77` works on every command that reads a graph. With no `--on`, roslurk uses `ROS_DOMAIN_ID` (or 0) and
`CYCLONEDDS_URI`, as `ros2` does. With `RMW_IMPLEMENTATION=rmw_zenoh_cpp` it uses `zenoh:` and that domain. A system
bound to `lo` sends no multicast, so you must name `lo`, for example `--on 77:lo`.

An interface can also be one IPv4 address of this machine: `dds:0:192.168.123.222`. Use it when one network port has
two subnets. Cyclone bound to the port's name keeps only its first address. A robot on the second subnet then shows
its processes but none of its topics. `scan` names the address on the robot's subnet in that case.

## Commands

| Command | What it prints |
|---|---|
| `roslurk` | A one-screen summary: counts, processes, hosts, vendors, and one row per namespace. A graph with 12 nodes or fewer also gets the full list |
| `roslurk ls [PATTERN] [--type GLOB]` | The nodes, topics, services and actions that match |
| `roslurk show NAME [--cmdline]` | Everything about one node, topic, service or action. A node whose process runs on this machine also shows the program it runs, read from `/proc`; `--cmdline` adds every argument of its command line |
| `roslurk graph [PATTERN] [--up N] [--down N] [--mermaid]` | Who feeds what: the links into and out of the nodes that match, one hop each way by default |
| `roslurk path FROM TO` | Every shortest path from one node to another |
| `roslurk diff OLD [NEW]` | What differs between two saved snapshots, or a saved one and the live graph of `--on ADDR` |
| `roslurk watch [PATTERN]` | One line per change of a live graph, until Ctrl-C |
| `roslurk wait NAME... [--gone] [--timeout S]` | Nothing until every name is up, then one line; exit 1 when the timeout passes first |
| `roslurk doctor [PATTERN]` | Wiring mistakes: QoS pairs that never match, two types on a topic, duplicate node names, likely typos |
| `roslurk scan` | The DDS systems this machine can reach and the Zenoh systems of its local router, each with an address |
| `roslurk env ADDR` | The shell lines that put a `ros2` shell on that address |
| `roslurk dump` | One snapshot of the graph as JSON |
| `roslurk serve` | The systems list and the live graph in a browser, at `http://127.0.0.1:8767`, with a timeline to scrub back; `--from FILE` replays a recording |

Options that every graph command takes, before or after the command name:

- `--on ADDR` picks the system. `--seconds S` sets how long to watch it (default 4).
- `--from FILE` reads a saved snapshot instead of the network. `-` reads standard input.
- `--json` prints one JSON document. `--all` also shows ROS infrastructure.

Three commands differ. `diff`, `watch` and `wait` take no `--from`. `watch --json` prints one JSON document per line.
`wait` takes no `--json` and no `--all`.

ROS infrastructure is the set of names that every ROS system has: `/rosout`, `/parameter_events`, `/clock`,
`/tf`, `/tf_static`, the parameter services of each node, and any name part that starts with `_`. roslurk hides
them by default and says how many it hid.

### Examples

These run on a snapshot file in this repository, so they need no network.

```text
$ pixi run roslurk ls /demo --from tests/fixtures/snapshot_small.json
NODES 2
  /demo/listener  listener[1002] on fake-host  Fast DDS
  /demo/talker    talker[1003] on fake-host    Fast DDS
$ pixi run roslurk show /chatter --from tests/fixtures/snapshot_small.json
topic /chatter
  type  std_msgs/msg/String
  publishers
    /demo/talker  reliable  volatile  talker[1003] on fake-host
  subscribers
    /demo/listener  reliable  volatile  listener[1002] on fake-host
```

A pattern that starts with `/` matches whole name parts: `/perception` matches `/perception/detector` but not
`/perception2/x`. Any other pattern matches anywhere in the name: `talk` matches `/demo/talker`. `--type` matches
anywhere in a type: `--type PointCloud2` finds every `sensor_msgs/msg/PointCloud2` topic.

Save a snapshot and read it later:

```sh
pixi run roslurk dump --on 77:lo > robot.json
pixi run roslurk ls --from robot.json
```

A saved snapshot, and a recording of `serve --record`, holds the host name of every process in the graph, the host
name of the machine that runs roslurk, and the executable path of each of that machine's processes, which may hold a
user name. Read the file before you share it.

### See who feeds what

`roslurk graph` prints the links around some nodes. A link is two nodes joined by one topic, from publisher to
subscriber, or by one action, from client to server. With `--services`, a service joins each client to each server
too, and its row reads `service NAME`.

```text
$ pixi run roslurk graph /perception/detector --from tests/fixtures/snapshot_small.json
fake  3 nodes  2 links  (/perception/detector, up 1, down 1)
UP 1  1 link
  /camera/driver  ->  /perception/detector  /camera/image_raw  sensor_msgs/msg/Image
DOWN 1  1 link
  /perception/detector  ->  /perception/tracker  /detections  vision_msgs/msg/Detection2DArray
```

- The pattern picks the nodes to start from, as for `ls`. With no pattern, every node is one.
- `--up N` follows the links to the publishers, and `--down N` the links to the subscribers. Both default to 1. `all`
  follows every link: `roslurk graph /camera/driver --up 0 --down all` lists what stops when the driver dies.
- `--services` also follows services: who calls whom. `roslurk path` takes it too. The parameter services of every
  node stay out unless you add `--all`.
- `--mermaid` prints a flowchart that GitHub and many editors draw. An action's arrow is dotted, and a service's line
  ends in a circle:

```text
$ pixi run roslurk graph /perception --mermaid --from tests/fixtures/snapshot_small.json
flowchart LR
  n0["/camera/driver"]
  n1["/perception/detector"]
  n2["/perception/tracker"]
  n0 -->|"/camera/image_raw"| n1
  n1 -->|"/detections"| n2
```

### Find the path between two nodes

`roslurk path FROM TO` prints every path with the fewest links. Longer side routes are not listed.

```text
$ pixi run roslurk path /camera/driver /perception/tracker --from tests/fixtures/snapshot_small.json
fake  /camera/driver -> /perception/tracker  2 hops  1 path
PATH 1
  /camera/driver        /camera/image_raw  sensor_msgs/msg/Image
  /perception/detector  /detections        vision_msgs/msg/Detection2DArray
  /perception/tracker
```

With no path it exits 1, and says so when a path runs the other way.

### Compare two snapshots

`roslurk diff OLD NEW` lists what differs between two saved snapshots. With one file it compares that file with the
live graph of `--on ADDR`. It exits as Unix `diff` does: 0 when nothing differs, 1 when something does, 2 when it
could not run. So one line in CI fails when the graph changed: `roslurk diff golden.json`.

```text
$ pixi run roslurk diff tests/fixtures/snapshot_small.json tests/fixtures/snapshot_small.json; echo $?
fake -> fake  0 added  0 removed  0 changed
0
```

A line starts with `+` (added), `-` (removed) or `~` (changed). The links of a node that came or went are counted on
the node's line; `-v` prints each one. A change is keyed by names, so two launches of one system compare equal.
`--processes` also compares the processes behind each node.

### Watch a graph change

`roslurk watch` prints nothing for `--seconds` (default 4), then one base line, then one line per change, until
Ctrl-C:

```text
fake  5 nodes  3 topics  watching since 14:02:01
14:02:03  + node  /demo/late_node  late_node[1001] on fake-host  (1 sub)
```

```sh
pixi run roslurk watch --on 71                      # every change
pixi run roslurk watch /perception --on 71          # the changes on these names only
pixi run roslurk watch --json --on 71 > log.ndjson  # a base snapshot, then one changes message per line
```

The time of a line is when roslurk saw the change. A node that is killed hard (`kill -9`) leaves the graph up to
20 s late: DDS waits for its lease to end. A node that restarts inside that time prints as a second process first,
and as a process gone later.

### Wait for a node

`roslurk wait NAME...` blocks until every name is up, and exits 0. A name is up when it is a node, a topic with a
publisher, or a service or an action with a server. Without `--timeout` it waits until Ctrl-C.

```sh
pixi run roslurk wait /talker --on 71 --timeout 30         # exit 1 when 30 s pass first
pixi run roslurk wait /talker --gone --on 71 --timeout 40  # until the node is gone
```

`--gone` first watches for `--seconds` (default 4), since a graph that was just opened is empty.

### Put a ros2 shell on an address

```sh
eval "$(pixi run roslurk env 72:lo)"
ros2 node list
```

`roslurk env 72:lo` prints `export ROS_DOMAIN_ID=72` and an `export CYCLONEDDS_URI=...` line that binds Cyclone to
`lo`. The second line applies only to shells that use `rmw_cyclonedds_cpp`. A Fast DDS shell gets the domain but
not the interfaces.

The lines fit a system whose nodes are bound to `lo` by a Cyclone config: each distribution's own `ros2 node list`
then listed its nodes. For a system started with `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` (Iron and later; Humble
has `ROS_LOCALHOST_ONLY=1`), set that same variable in the shell and no `CYCLONEDDS_URI`: with the `lo` binding,
`ros2 node list` listed no node of it on Iron, Jazzy and Kilted.

`roslurk env` never unsets `CYCLONEDDS_URI`. After `eval "$(roslurk env 72:lo)"`, a later `eval "$(roslurk env 77)"`
changes the domain but keeps the `lo` binding. Run `unset CYCLONEDDS_URI` to drop it.

For a Zenoh address, `env` prints the rmw_zenoh lines. `zenoh:80` gives the first two; a router on another host or
port adds the third, and a hint on standard error:

```text
$ pixi run roslurk env zenoh:80:robot-pc
export RMW_IMPLEMENTATION=rmw_zenoh_cpp
export ROS_DOMAIN_ID=80
export ZENOH_CONFIG_OVERRIDE='connect/endpoints=["tcp/robot-pc:7447"]'
roslurk: ZENOH_CONFIG_OVERRIDE was checked on rmw_zenoh_cpp 0.2.11; older releases may ignore it
```

### Check the wiring

`roslurk doctor` reads one snapshot and flags the mistakes it can prove from it. It adds nothing to the system.

| Check | Severity | A finding when |
|---|---|---|
| `reliability` | error | a best_effort writer and a reliable reader share a topic: the reader gets nothing |
| `durability` | error | a writer's durability is below a reader's, as volatile to transient_local: the reader gets nothing |
| `types` | error | one topic carries two types: a reader of the other type gets nothing, and no log says why |
| `duplicate` | warning | two processes announce one node name |
| `no-server` | warning | a service or an action has a client and no server; the parameter services are left out |
| `unclaimed` | info | no node claims an endpoint, as with a plain DDS program |
| `near-name` | info | a topic nobody writes sits next to a topic nobody reads, of the same type, one edit apart or with the same last part: a likely typo or remap mistake |
| `dead-end` | info, off by default | a topic has writers and no reader, or readers and no writer |

An error means the pair never delivers: each was measured on the four mixes of Fast DDS and Cyclone DDS writers and
readers. An info finding may be normal. Info findings on ROS infrastructure names stay hidden unless `--all`.

```text
$ pixi run roslurk doctor --check dead-end --all --from tests/fixtures/snapshot_small.json
fake  0 errors  0 warnings  1 info  (5 nodes, 4 topics, 7 checks)
INFO 1
  dead-end  /rosout  /demo/listener, /demo/talker -> -
```

- `--check dead-end` runs a check that is off by default. `--skip NAME` leaves a check out.
- `--ignore PATTERN` drops the findings whose topic or node matches, with the pattern rule of `ls`. Each option
  repeats. roslurk reads no ignore file.
- `roslurk doctor --fail-on error` exits 1 on an error, so a CI job fails on a QoS mismatch. `--fail-on warning` or
  `--fail-on info` also fails on those.

The page of `roslurk serve` shows the same findings, plus one check that needs live traffic: `silent`, a topic in
view with a volatile writer and no message for 5 s. The page shows a `duplicate` finding only after it has stood for
25 s: a node that restarts stays announced by its old process for up to 20 s, and the wait keeps that restart off
the list.

## Look at the graph in a browser

`roslurk serve` opens a page with the systems list: every system that `roslurk scan` finds. Its head names the
roslurk that serves the page, such as `v0.4.0`. Beside it the page shows
the live graph of the shell's own address (`dds:0` when `ROS_DOMAIN_ID` is unset). When that view stays empty for 2 s,
the page moves to the system of the list with the most processes; a click or a key press stops that. A click on a row
draws the live graph of that address. The list shows on every launch, also with `--on ADDR` or a link that names an
address; `Systems` in the status bar hides it, and the URL keeps that choice as `systems=0`. The page updates by itself when a node starts or stops. In a checkout, build the page once,
then serve. An installed roslurk carries the page: there `roslurk serve --port 8767` is the only line you need.

```sh
pixi install
pixi run web-install                        # Node packages for the page, into web/node_modules
pixi run web-build                          # builds the page into web/dist
pixi run roslurk serve --port 8767
```

When the page is ready, `serve` prints its address:

```text
roslurk: systems list, http://127.0.0.1:8767
```

Open the URL that `serve` prints. The list scans when it opens, which takes 10 s (`--scan-seconds` changes it).
The rows come while the scan runs: the systems of the shell's domain after about a second, each other system when
the scan hears it. `serve` keeps its last finished scan in memory. A page that opens later shows those rows at once,
under the line `Rows from a scan 42 s ago. A new scan is running.`, until the new scan has its first row.

- The first row is the address of the shell that runs `serve`, tagged `this shell`. Each other row is one system
  the scan found. A click on the process count lists the processes.
- The `unread:` and `discovery server:` lines of the scan follow the table.
- The list is the page's left panel. A click on an address draws its graph beside the list, with no reload, and
  Back returns to the last address. The list stays open; `Systems` in the header shows or hides it.
- The address in the header is a picker. Click it to pick another system from the scan's rows, or type any address
  and press Enter. It works while a scan runs, and it starts the first scan when the list is hidden.
- The page's URL names the address it shows, for example `?on=dds:77:lo`. Bookmark it, or open two tabs on two
  addresses.
- Drag the inner edge of the list, or of the right column, to change its width; a double click resets it.
- The address form builds an address from a domain and the interfaces you check. It shows the `roslurk env` lines
  of that address, with a `Copy` button, and `Open` draws its graph.
- One domain opens as one address at a time. A second address on the same domain waits until the first page
  closes. `serve` stops reading an address 10 s after its last page closes.

`serve --on 77:lo --port 8767` opens the graph of that address at once, with the ready line
`roslurk: dds:77:lo, http://127.0.0.1:8767`. When the address names interfaces, `serve` first prints the
`export CYCLONEDDS_URI='...'` line that reaches the same system.

The default port is 8767. `foxglove_bridge` uses 8765, so the two run side by side. `--port` changes the port.
`serve` binds `127.0.0.1` only; `--host` changes that. `serve` has no login: anyone who reaches the port reads the
graph and can make `serve` subscribe, so with a `--host` that is not loopback it prints a warning. To watch a robot from
another machine, keep `serve` on loopback there and forward the same port, `ssh -L 8767:127.0.0.1:8767 ROBOT`, then
open `http://127.0.0.1:8767`. `serve` answers only requests for its own address and port, and only its own pages.
With `--host 0.0.0.0`, open the page by the machine's IP address, such as `http://192.168.1.5:8767`: a name such as
`http://robot.local:8767` gets 403. To open it by a name, start `serve` with `--host` set to that name.

Like every graph command, `serve` joins a domain as one DDS participant, with no node, while a page shows that domain.
On a `zenoh:` address it opens one Zenoh client session instead. The list's scan runs `roslurk scan` in a child process,
which leaves out `serve`'s own participants. Each scan of the list also probes the shell's domain on `lo` and on each
physical interface for its listening time ([What the scan sends](#what-the-scan-sends-and-what-it-cannot-hear)).

### What `serve` subscribes to

The page tells the server which topics it shows: the topics with a row in the canvas window, and the topic you click.
`serve` then reads those topics with one best-effort DDS reader each, on its own participant, and counts their rates.
On a `zenoh:` address each reader is one plain Zenoh subscriber, which declares no liveliness token. It reads no
other topic, and it closes a reader 5 s after no page shows its topic. `ros2 topic info -v` lists each
reader as one more best-effort subscription of node `_CREATED_BY_BARE_DDS_APP_`. The status bar says
`subscribed to N topics` while `serve` holds readers.

| Option | Default | What it does |
|---|---|---|
| `--rate-msgs N` | 5000 | the messages per second that the topics in the window may take in sum; a topic that does not fit reads `budget` |
| `--rate-bytes N` | 4000000 | the bytes per second that the topics in the window may take in sum |
| `--msgs DIR` | none | a `share/` folder with message definitions, or a whole colcon `install/` folder such as `~/ws/install`; repeat for more |
| `--no-subscribe` | off | read no topic: no rates and no messages, as every other command |

The topic you click is counted outside the two caps, and its panel shows its live message. The page decodes the
message. It takes the definition from the `--msgs` folders, then from the ROS install that `AMENT_PREFIX_PATH` names,
then from roslurk's built-in set of 440 ROS 2 message types, 128 services and 38 actions (`control_msgs`,
`moveit_msgs`, `nav2_msgs` and the common ones, as Humble, Jazzy, Kilted and Lyrical define them), then from a smaller
set inside the page. It uses a definition only when its type hash equals the hash the writers announce; else it shows the bytes in hex. The hash
also picks the distribution's definition from the built-in set. A Humble writer announces no hash, so the page
decodes it with Humble's definition, unchecked. Images, point clouds and maps are counted only on a click.

Some writers announce their whole message type, as the Unitree SDK's do. These are plain DDS programs, not ROS
nodes. roslurk then reads the topic with that type and decodes it with that type, before any `--msgs` folder. The
panel says `exact: the type the writer announces`.

### Call a service by hand

Click a node. In the `Inspect` panel, open one of the services it `serves`. Under the request and response
definitions the page shows the request as JSON, with every field at its default, and a `Call` button:

```text
{
  "a": 20,
  "b": 22
}
```

Edit the values and press `Call`. `Reset` puts the default request back. The page writes the request in CDR (the byte encoding DDS uses), `serve` sends it
to the server once, and the page decodes the response under the button, as it decodes a topic's message. `/add_two_ints`
of `demo_nodes_cpp` answers `sum: 42`.

- **A call acts on the robot.** `set_parameters`, a motor service or an emergency stop runs on one press, with no
  second question. The page sends nothing until you press, and it never repeats a call.
- A key the request does not have, a missing field or a number outside its type's range is an error under the
  button, and nothing is sent. Write a 64-bit integer too large for JSON as text: `"9007199254740993"`.
- `serve` waits 10 s for the reply, and runs one call per system at a time.
- For a call, `serve` makes one request writer and one reply reader on its own participant, and deletes both when the
  reply has come. On a `zenoh:` address the call is one query, and declares nothing. Between calls no `ros2` tool
  lists roslurk as a client.
- It calls servers on Fast DDS, Cyclone DDS and rmw_zenoh, from Humble to Rolling. A Fast DDS reply does not say
  which client it answers in a place roslurk can read, so on a Fast DDS server roslurk takes the first reply after
  its request. If another node calls the same service at that moment, the response may be that node's. The page then
  says `first reply after the request` and names the other clients.
- `serve` must find the definition of the request: in `--msgs`, the ROS install of its shell or its built-in set, as
  for a topic. A `wstring` field cannot be written.
- Not built: sending an action goal, and a call from the command line. `--no-subscribe` does not turn calls off.
- With a `--host` that is not loopback, anyone who can reach the port can call the services. `serve` has no login.

### What the page does

The page draws the graph as cards. A *card* is one ROS node, such as `robot/lidar`, or one process with endpoints
that no node claims. It holds one *row* per topic or action the node reads or writes, the reads first. A row shows
the topic name, the short message type, the rate and the tags `BE` (best effort), `TL` (transient local) and `ACT`
(an action). Cards stand left to right in the order data flows: a writer before its readers. By default the page
opens with every card, at any size; a graph too large to read whole opens at its top left corner.

- The *quick filters* float over the top left corner of the graph, in three groups. `show`: `services`, `srv count`,
  `actions`, `infra`, `doctor marks`, each with the count of what it shows on this graph. `layout`: `full` or
  `condensed`, the frame (`process`, `ns`, `none`), `flow` or `tiles`. `panels`: `table`, `timeline`, `mini-map`,
  `legend`. Each writes the same choice as `settings`.
- A *line* joins a writer's row to each reader's row and carries the topic name. An action's line is dashed. Press
  `services` in the quick filters to draw the services too, each with the tag `SRV`; a click on a service's line or
  row opens its call block. The parameter services stay off with the infrastructure. `srv count` adds `2 srv` to a
  card's header, and the sum to a folded box. A
  *loose* topic has only writers or only readers, and a *bus* topic has more than 12 writer-reader pairs: their rows
  have no line. `/rosout`, `/parameter_events`, `/clock`, `/tf`, `/tf_static` and hidden names (a part that starts
  with `_`) stay off the page until you press `infra`.
- A *frame* is a box around the cards of one OS process with two or more ROS nodes. Its header names the process and
  its PID; a card outside a process frame names them under its title. `Frame the nodes by` in `settings` frames by
  namespace instead, or not at all. The `v` in a frame's header folds it into one *box* that lists its nodes; the `>`
  in the box opens it again.
- Click a card, a row, a line or a box to select it. A row or a line lights every row and line of its topic; a card
  lights its lines and the cards at their far ends. The status bar names the selection, and for a topic its message
  types. Resting the pointer on a row or a line lights its topic too, and `search topics` lights each topic whose
  name holds the text; `/` puts the cursor in it. Click the background to clear. With `?focus=fade`, everything else fades.
- A click also opens the `Inspect` panel on the right. For a node it lists the namespace, the process (name, PID,
  host, DDS vendor and participant id), the topics it publishes and subscribes, and the services and actions it
  serves and calls. For a topic it lists the types, the writers and readers with their QoS, the rate, the live
  message (`pause` holds it) and the type's definition down to primitives. For an action it lists the servers, the
  clients, the live goals with their status, start and duration, and the goal, result and feedback definitions; a service of a node opens to its request and response. A
  click on any other entry selects that element, and `close` clears the selection.
- A node whose process runs on the machine of `serve` also shows its executable in the panel, and for a Python node
  the script. The page never shows a process's other arguments: they may hold a secret.
- The findings of [Check the wiring](#check-the-wiring) show in three places: a bar in the finding's colour on each
  row or card title it names, the `doctor` list in the right column, and a badge in the status bar in the colour of
  the worst finding, such as `doctor: 1 error, 1 info`, or `✓ doctor`. A click on the badge shows or hides the list. A click on a finding selects its topic or node, and `ignore` adds its subject to `ignore=` in the
  URL. `?check=`, `?skip=` and `?ignore=` work as `--check`, `--skip` and `--ignore` of `roslurk doctor`.
- The legend at the foot of the right column explains each mark the view draws now: each colour (by default one OS
  process), the row marks, the tags, the rate words such as `0 Hz` and `large`, the line styles and the doctor's
  bars. `legend` in the quick filters shows or hides it. The mini-map in the bottom right corner shows the whole graph, and a
  click on it moves the canvas there. `fit` fits the graph to the window.
- `settings` opens the settings panel: every look choice, in groups from `View` to `Timeline`. A change redraws the
  page at once and goes into the URL, for example `?view=condensed` (one box per OS process) or `?table=false` (no
  topic table under the graph). The URL holds only the choices that differ from the default, so a bookmark opens the
  same look. The old `?expand=all` and `?expand=none` still mean `view=full` and `view=condensed`.
- The topic table under the graph lists every topic. A click on a row selects its topic. Once the table has the
  focus (click it, or `Tab` to it), the up and down arrows, `Home` and `End` select a row too. The `state`, `topic`,
  `type`, `writers` and `readers` titles sort it; a second click reverses the order. A row is tinted when its topic
  is silent (`0 Hz`) or has a doctor error. Drag the table's top edge to change its height.
- The table's field keeps the rows that match all its terms. The URL keeps the text (`?tableFilter=`), so a link
  opens the same rows. The field turns green when every term reads and red when one does not, and names that term.
  `Esc` empties it. A right click on a cell, or `Shift+F10` on the selected row, offers `filter by this value` and
  `hide this value`.

```text
scan                   the name or the type holds "scan"
type:Image             the type holds "Image"; topic:, writers: and readers: read their columns
node:amcl              a writer or a reader holds "amcl"
writers:0  readers>2   no writer; more than two readers
rate<1                 under 1 Hz, for a topic that shows a rate
state:loose  qos:BE  doctor:error
-type:Log              not
```

The page follows the browser's light or dark scheme. The `◐` button in the bar opens the list of themes to pick one instead: `light`,
`dark`, `sepia` (warm light) or `sequoia` (warm dark). The setting `font` picks the text's font: `mono` (the
default: your mono font, with the table's rows in Inter), `inter`, `plex` (IBM Plex Sans) or `system`; the cards keep
the mono font. The strip under the graph is the timeline, described in
[Scrub back in time](#scrub-back-in-time). The page shows the request and the response of a call you make yourself. It
does not show the calls of other nodes, and it shows no parameters.

### Scrub back in time

`serve` keeps the last 1000 graphs of each address it shows, in memory, each with the time it saw it. The strip under
the graph is the timeline: one mark per change, such as a node that left or restarted. Rest the pointer on a mark to
read its changes, for example `- node /talker`.

- Click a mark: the page shows the graph of that mark, right after its change. The status bar reads `not live:` and
  the time.
  The rates and the live message stop, the inspect panel and the doctor's findings show that graph, and `serve` closes
  the page's topic readers.
- The left and right arrow keys, or `<` and `>` on the strip, step one graph back or forward.
- `Esc`, or `live` on the strip, returns to the live graph.
- The URL holds the time as `at=`, so a reload or a shared link shows the same graph while `serve` still holds it.

A node killed with `kill -9` stays in discovery until its lease ends, up to 20 s. When its process ran on the host
of `serve`, its card reads `process ended, still announced` within about a second, and the strip marks the time.
A node on another host gets no such mark.

The settings group `Timeline` turns each part on or off: the strip, its side, the tint of a past graph, the lights on
the cards the next change touches, and the stale look.

`serve` options for the timeline:

| Option | What it does |
|---|---|
| `--history N` | Keep the last N graphs per address (default 1000; at most 128 MB packed). `--history 0` keeps none, and the page shows no timeline |
| `--record FILE` | With `--on ADDR`: also write each graph of that address to FILE, one JSON line each. FILE must not exist |
| `--from FILE` | Show a file of `--record` in the page, with no live system: the page opens on the last graph, and the strip scrubs through the rest |

```sh
pixi run roslurk serve --on 71 --port 8767 --record run1.ndjson   # record while you watch
pixi run roslurk serve --from run1.ndjson --port 8767             # later: scrub through it again
```

A recording holds a full graph per change: about 734 kB per change for 300 nodes. `gzip` shrinks it to about a tenth,
and `serve --from` reads the `.gz` file as it is.

### Try the page without a robot

Under the scanned rows, the systems list of a plain `roslurk serve` has two rows that no scan finds. Click one. roslurk
plays a mock robot on the host `demo-host`, and the status bar reads `not a live system` the whole time.

| Row | What it plays |
|---|---|
| `demo        mock turtlesim, not a live system` | The turtlesim tutorial: `/turtlesim` and `/teleop_turtle`, with the turtle driven in a circle. Click `/turtle1/pose` and its numbers move |
| `demo-amr    mock AMR, not a live system` | A mobile robot with a lidar, an IMU, a wheel base, state estimation and the Nav2 servers. The doctor finds two wiring mistakes. At 40 s the lidar driver's process ends, and at 60 s it starts again, so the timeline gets marks to click; the story repeats every 90 s |

The same robots answer every command: `roslurk --on demo`, `roslurk doctor --on demo-amr`.

A fake source replays a scenario file of your own, so it needs no ROS and no network:

```sh
pixi run roslurk serve --source fake:tests/fixtures/scenario_small.json --port 8767
```

It prints:

```text
roslurk: fake source, http://127.0.0.1:8767
```

The small scenario has five nodes in three groups. A sixth node, `/demo/late_node`, comes and goes every 3 s.
`tests/fixtures/scenario_300.json` has 300 nodes and 1000 topics.

To see real ROS nodes, start the test bench: a Fast DDS talker and a Cyclone listener from the ROS 2 demos, in the
`bench` pixi environment.

```sh
pixi run -e bench python -m tests.slow.bench up --domain 71   # shell 1; Ctrl-C stops both nodes
pixi run roslurk serve --on 71 --port 8767                     # shell 2
```

The page shows `/talker` and `/listener`, linked by `/chatter`.

For systems the size of a real robot, start the mock systems that the GIFs above were recorded on. They are six
systems on domains 41 to 45: a mobile robot with Nav2, a pick cell with an arm on ros2_control and MoveIt, a fleet of
four robots, and three that a scan finds in other ways. Their nodes are real `rclpy` nodes with the names, types,
QoS and rates of those stacks; none computes anything.

```sh
pixi run -e demo demo                 # shell 1; Ctrl-C stops every node
pixi run roslurk serve --port 8767    # shell 2; the systems list names each system
```

`pixi run -e demo demo amr cell` starts some of them, and `--faults` adds the mistakes that `roslurk doctor` reports.
[CONTRIBUTING.md](https://github.com/mn297/roslurk/blob/main/CONTRIBUTING.md) has the table of the six.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | roslurk found what you asked for and printed it |
| 1 | roslurk ran and found nothing: no match, no path, no participant, no tranche, or a `wait` whose timeout passed first |
| 1, `diff` | `roslurk diff` found at least one difference. 0 means the snapshots are equal |
| 1, `doctor` | `roslurk doctor` found something at or above `--fail-on` (default `error`). 0 means clean; an empty graph gives 2 |
| 2 | roslurk could not run: a bad address, an unknown interface, an unreadable file, a wrong schema, bad arguments, or an unexpected error (its traceback comes first) |
| 130 | you pressed Ctrl-C. roslurk stops with no traceback, by the signal, so a calling script stops too. `serve` stops on Ctrl-C with 0 |

So a script can test for a node as it does with `grep`: `roslurk ls /driver --on 77 > /dev/null && echo up`.

Results go to standard output. Errors, hints and progress lines go to standard error and start with `roslurk: `.
Scripts should read `--json`: the text layout may change, and every JSON document carries a `schema` number.

## Supported ROS 2 distributions

roslurk reads a ROS 2 system through DDS, or through a Zenoh router for rmw_zenoh, so it needs no ROS install, and one
roslurk reads every distribution below. Each row was measured on 2026-11-30 on one Linux x86_64 host, with roslurk
beside real demo nodes of that distribution.

| Distribution | RMW vendor | Topics, types, QoS | Node names, services, actions | Host and PID | Type hash | Live messages |
|---|---|---|---|---|---|---|
| Humble | Fast DDS 2.6.12 | yes | yes | not announced | none announced | yes, unchecked |
| Humble | Cyclone DDS 0.10.5 | yes | yes | yes | none announced | yes, unchecked |
| Iron | Fast DDS 2.10.6 | yes | yes | yes | yes | yes, checked |
| Iron | Cyclone DDS 0.10.5 | yes | yes | yes | yes | yes, checked |
| Jazzy | Fast DDS 2.14.7 | yes | yes | yes | yes | yes, checked |
| Jazzy | Cyclone DDS 0.10.5 | yes | yes | yes | yes | yes, checked |
| Kilted | Fast DDS 3.2.5 | yes | yes | yes | yes | yes, checked |
| Kilted | Cyclone DDS 0.10.5 | yes | yes | yes | yes | yes, checked |
| Lyrical | Fast DDS 3.6.2 | yes | yes | yes | yes | yes, checked |
| Lyrical | Cyclone DDS 11.0.1 | yes | yes | yes | yes | yes, checked |
| Rolling | Fast DDS 3.6.2 | yes | yes | yes | yes | yes, checked |
| Rolling | Cyclone DDS 11.0.1 | yes | yes | yes | yes | yes, checked |

What the columns mean:

- **Type hash.** From Iron on, a writer announces the hash of its message type. The page decodes a message only
  with a definition that has this hash, and says `RIHS01 checked`. Humble's writers announce none: the page decodes
  with Humble's definition and says `unchecked: the writers announce no hash`.
- **Live messages.** A tap reads the topic, and the page decodes it with no `--msgs` folder, for the 440 message
  types of roslurk's built-in set. The set holds the definitions of Humble, Jazzy, Kilted and Lyrical. Iron and
  Rolling have none of their own; of the message types measured, 187 of Iron's 189 and all 423 of Rolling's have a
  hash the set holds. A type with another hash shows as hex until you add its folder with `--msgs`.
- **Host and PID.** Cyclone DDS also announces the process name; Fast DDS never does. Humble's Fast DDS announces
  no host and no PID. From Kilted on, Fast DDS announces a machine ID in place of the host name: roslurk shows this
  machine's name for its own ID, and the 32 hex digits for another machine.

Also measured on each distribution: `roslurk doctor` flags the QoS and type pairs that never deliver, and
`roslurk scan` hears both vendors.

Systems kept on one host:

- A system started with `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` (Iron and later) or `ROS_LOCALHOST_ONLY=1`
  (Humble) sends no multicast. Start roslurk with the same variable, and it reads both vendors on every
  distribution above: `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST roslurk --on 72`.
- `roslurk scan` and an address that names `lo`, such as `72:lo`, read such a system on Humble, Iron, Jazzy and
  Kilted. On Lyrical and Rolling they show its Fast DDS nodes and not its Cyclone DDS nodes.

Zenoh: on Jazzy, roslurk reads an `rmw_zenoh_cpp` system's nodes, topics, services, actions, hosts, live rates and
live messages. It was measured on one host, with `rmw_zenoh_cpp` 0.2.11 (the test bench, from RoboStack) and 0.2.13,
and `eclipse-zenoh` 1.10.2 ([A Zenoh system](#a-zenoh-system) names the limits).

Not supported, or not measured:

- `rmw_zenoh_cpp` on Humble, Kilted, Lyrical and Rolling, a router on another host, and Zenoh over TLS: untested.
- RTI Connext (`rmw_connextdds`): untested.
- A system behind a Fast DDS Discovery Server: `roslurk scan` names the server and cannot read its clients.
- Each distribution as Ubuntu packages it. The nodes of the table came from RoboStack, and Iron's from the
  `ros:iron-ros-base` Docker image. A second host, Linux aarch64 and DDS security are untested too.
- On Kilted with Fast DDS, roslurk's standard error may show lines of Cyclone DDS that end in
  `with invalid type object`. Kilted's Fast DDS processes announce a type that Cyclone DDS refuses; roslurk reads
  them all the same.

From a checkout, `pixi run test-distro humble` runs these checks again; `iron`, `jazzy`, `kilted`, `lyrical` and
`rolling` are the other names. Iron needs Docker and one `pixi run bench-iron-image` first.

## What the scan sends, and what it cannot hear

`roslurk scan` listens for the discovery announcements that DDS processes send by multicast. It binds one UDP
socket per domain (0 to 232) and joins the multicast group on each interface. The kernel sends its usual IGMP
membership report for each join; roslurk itself sends no DDS packet while it listens.

Some local systems send no multicast, for example a system started with `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`
(Iron and later) or with `ROS_LOCALHOST_ONLY=1` (Humble).
To find them, `scan` reads the local socket table with `ss`, finds the domains where a process holds a DDS port
pair, and starts one read-only observer per such domain on `lo`. These probes send discovery packets to
`localhost` only; nothing leaves the machine. On Lyrical and Rolling a probe finds the Fast DDS processes of such a
system and not its Cyclone DDS processes ([Supported ROS 2 distributions](#supported-ros-2-distributions)).

The scan also probes one domain off the machine: the shell's own, `ROS_DOMAIN_ID` or 0. A DDS process announces
itself by multicast only every few seconds, up to 30 s for Cyclone DDS, but it answers a new participant at once.
So from its first moment the scan runs one read-only observer of that domain on `lo` and one on each physical
interface that holds one IPv4 address, and the listening line names them: `probing dds:0 on eno1, lo`. An
interface with two or more addresses is not probed; its systems come when the scan hears them. On each of
those interfaces the observer announces itself by multicast, as any DDS participant does, and each process that
answers sends it its list of topics once, as it does for `ros2 topic list`. The observer adds no node, publishes
nothing and subscribes to no topic. It leaves when the listening time ends.

The scan also asks the Zenoh router at `127.0.0.1:7447` once, before it listens. Over TCP, a client session that
declares nothing reads the liveliness tokens and the router's record of its sessions, then closes. On the bench this
took 61 ms with a router and 0.1 ms with none.

`roslurk scan --passive` skips the socket table, every probe and the router, so it only listens and sends no DDS
packet.

### What the scan cannot hear

The scan cannot hear:

- systems that use a Fast DDS Discovery Server: the scan names the server and the local domain of its clients
  (`unread:` and `discovery server:` lines), but reads neither,
- systems that talk over shared memory only,
- Zenoh routers on other hosts or ports, and routers that only multicast scouting would find: the scan asks
  `127.0.0.1:7447` only,
- local systems of another user: `ss` likely names the process of a socket only for the same user, unless it
  runs as root (untested).

On the test bench, a running Fast DDS process was first heard after 1.5 s and a Cyclone process after 3.1 s.
The default listening time is 10 s. The scan is tested on one host; a second host on the network is untested.

A scan that hears no system says so on standard error and exits 1. Try a longer `--seconds`, or an address that
names the system's domain and interface, such as `roslurk --on 0:eth0`, or its Zenoh router, such as
`roslurk --on zenoh:0:robot-pc`.

## Architecture

roslurk has five modules. An observer reads one DDS domain, or one Zenoh domain through its router, and hands a raw
graph to `snapshot`, which assembles the snapshot that every reader gets. `cli` prints it, `web` draws it in a browser,
and `scan` finds the systems in reach. The module table and the data flow are in
[spec/capability-map.md](https://github.com/mn297/roslurk/blob/main/spec/capability-map.md). The reasons behind each
choice are in [DECISIONS.md](https://github.com/mn297/roslurk/blob/main/DECISIONS.md).

## Contributing

The docs follow a spec-driven layout:

| Path | What it holds |
|---|---|
| [spec/](https://github.com/mn297/roslurk/blob/main/spec/capability-map.md) | One spec per module: design, requirements, tests and what is deferred |
| [tasks/plan.md](https://github.com/mn297/roslurk/blob/main/tasks/plan.md) | The slices in build order, what is parked, and how to build |
| [tasks/todo.md](https://github.com/mn297/roslurk/blob/main/tasks/todo.md) | The open tasks, each with how to verify it |
| [DECISIONS.md](https://github.com/mn297/roslurk/blob/main/DECISIONS.md) | Each decision in force, with its reason |
| [CONSTRAINTS.md](https://github.com/mn297/roslurk/blob/main/CONSTRAINTS.md) | The quality bar that every change must pass |

Read `CONSTRAINTS.md` before you write code. Update the spec before you change behaviour.
[CONTRIBUTING.md](https://github.com/mn297/roslurk/blob/main/CONTRIBUTING.md) has the set-up and the checks,
[CHANGELOG.md](https://github.com/mn297/roslurk/blob/main/CHANGELOG.md) what each release holds, and
[SECURITY.md](https://github.com/mn297/roslurk/blob/main/SECURITY.md) how to report a vulnerability in private.

```sh
pixi run test                  # fast tests, no network
pixi run -e bench test-slow    # starts real ROS test nodes on domains 71 to 73
pixi run web-install           # once, before the two web commands below
pixi run web-test              # web unit tests
pixi run e2e                   # builds the page, then runs the browser tests on ports 8791 to 8799
```

The slow tests pass the shell's `CYCLONEDDS_URI` on to their ROS nodes. If your shell sets one, for example to bind
Cyclone to `lo`, run them as `env -u CYCLONEDDS_URI pixi run -e bench test-slow`.

`pixi run -e release build` builds the page, then the source archive and the wheel into `dist/`, and checks that both
hold the page and the licence files.

## License

roslurk is licensed under the [Apache License 2.0](https://github.com/mn297/roslurk/blob/main/LICENSE). An installed
roslurk also holds the npm packages its page is built from and the message definitions of 46 ROS 2 message packages,
each under its own licence.
[THIRD_PARTY_NOTICES.md](https://github.com/mn297/roslurk/blob/main/THIRD_PARTY_NOTICES.md) names each one.

roslurk is not affiliated with or endorsed by Open Robotics. ROS is a trademark of Open Robotics.
