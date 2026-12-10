# Changelog

Each release of roslurk, the newest first.

## 0.4.2 (2026-12-09)

- **The TF tree.** A `TF` tab beside `Topics` lists every transform as a tree table: kind, topic, rate, age, delay,
  the node that writes it, what feeds that node, and the value. It can also group the transforms by writer. roslurk
  checks the tree: a transform two nodes send, a frame with two parents, a second root and a stale transform join the
  doctor list while the tab is open, and the writer's card wears a pill for each. A click on a transform says who is
  responsible for it and lights its writers' cards; a node's panel lists the transforms it writes. It reads the
  writers on Fast DDS, Cyclone DDS and rmw_zenoh.
- **Unitree messages built in.** A Unitree robot's ROS 2 topics decode with no `--msgs`: the built-in set holds
  `unitree_api`, `unitree_go` and `unitree_hg` of Unitree's `unitree_ros2` at commit `668d1ec`. On Jazzy and later
  the hash check refuses a node built from other texts; on Humble nothing checks them. Name the robot's own `share/`
  folder with `--msgs`, which still comes first.
- **Services on by default.** The graph draws a dotted line from each service's clients to its servers from the
  start. The table lists every topic, action and service, whatever the graph hides, and opens 360 px high.
- The message box wraps long lines, copies its text, and takes its height from a handle on its bottom border; a
  double click fits it to its text again.

## 0.4.1 (2026-12-06)

- **Runs on a Mac.** `roslurk serve`, `scan` and the other commands run on macOS. The scan stopped there with
  `no interface lo on this host`: macOS calls its loopback interface `lo0`, and an address's `lo` now binds it. The
  scan's own probe no longer fails to bind the port its listener holds. On a Mac the scan finds the systems on that
  Mac and hears multicast on one interface only; name a robot's address yourself, such as `--on 0:en0`.
- **Quick filters.** A strip over the graph's top left corner shows and hides parts of the graph, sets the layout and
  opens the panels, each with a count of what it would draw. `Systems` holds a blinking dot while a scan runs, and `/`
  focuses the search field.
- The systems list's head shows the version of the roslurk that serves the page, such as `v0.4.1`.
- The theme button shows a sun and the word `theme`, and only the sun when the bar is narrow.
- A checkout runs with pixi on a Mac with Apple silicon, and the page builds there.

## 0.4.0 (2026-12-05)

- **One command, the whole network.** The README and the package page now open with `uvx roslurk serve`: one line,
  and your whole ROS 2 network shows as a live graph in your browser.
- **See an action's goals.** A click on an action shows who calls it, then each goal its server knows, newest first:
  the id, the status in colour, the start and the duration in tenths, with a bar of the last 60 s. A goal flashes
  when its status changes, and the goals the server forgot are folded. A line under them counts the goals by outcome
  and gives the avg, p95 and max of the finished ones. A running goal past `slowAfter` (a setting, 5 s by default)
  turns the warning colour and adds a `slow` entry to the doctor list. The page gets the server's stored status at
  the click, on Fast DDS, Cyclone DDS and rmw_zenoh.
- **Call a service by hand.** Open a service a node serves, edit the request and press `Call`: `serve` sends it once
  and the page decodes the response. `Reset` puts the default request back. It calls servers on Fast DDS, Cyclone DDS
  and rmw_zenoh, Humble to Rolling. A call acts on the robot: the page sends nothing until you press, and never
  repeats a call.
- A message's head shows its age: how old the sample was when roslurk took it.
- `roslurk doctor` warns of a service or an action with a client and no server (`no-server`); the page marks each
  client's card.
- `roslurk graph` and `roslurk path` take `--services` to follow services from client to server; `--mermaid` draws
  them `--o`.
- The page shows the systems list by default on a `serve` that scans; `systems=0` hides it. `Count of the services a
  node serves` adds `2 srv` to a card's header.

## 0.3.0 (2026-12-02)

- **Zenoh systems.** roslurk reads an `rmw_zenoh` system through its Zenoh router, from a client session that
  declares no liveliness token. Every command takes `--on zenoh:80`, and `zenoh:80:HOST` or `zenoh:80:HOST:PORT`
  for a router on another host or port. With `RMW_IMPLEMENTATION=rmw_zenoh_cpp` the default address is `zenoh:`
  and `ROS_DOMAIN_ID`. `roslurk scan` and the page's systems list ask the router at `127.0.0.1:7447` and list one
  row per domain, found by `router`. `serve` shows the graph, the live rates and the live messages of a Zenoh
  system, beside a DDS system of the same domain. `roslurk env zenoh:80` prints the rmw_zenoh shell lines. Measured
  on Jazzy, on one host, with `rmw_zenoh_cpp` 0.2.11 and 0.2.13.
- roslurk needs a third package from PyPI: `eclipse-zenoh`, under EPL-2.0 or Apache-2.0.
- A process with no PID, such as one of another user, is named by the first 8 hex digits of its id on the page, not
  by its host, so two such processes on one host read apart.
- A scan that finds nothing says `found no DDS or Zenoh system`; `scan --passive` still says `heard no DDS system`.

## 0.2.0 (2026-12-01)

- **Two demos with no robot.** `roslurk serve` lists `demo` (turtlesim) and `demo-amr` (a mock mobile robot) under
  the systems it finds, each marked `not a live system`. `roslurk --on demo` works in every command.
- **The topic table** opens by default, with a height you drag. Its filter takes fields
  (`type:Image -topic:raw rate<1 doctor:error`), turns green or red as you type and is kept in the link. A right click
  on a cell filters by its value. A second click on a column's header reverses it, and the arrow keys walk the rows.
  Silent rows and rows with a doctor finding have their own ground.
- **Themes and fonts.** The `◐` button in the bar opens the list of themes: `system`, `light`, `dark`, `sepia` and `sequoia`.
  The setting `font` picks `mono`, `inter`, `plex` or `system`; Inter and IBM Plex Sans ship in the package.
- **A new look:** 13 px text, small capital headings, card titles on a strip of their colour, dense table rows.
- **The inspect panel** is easier to read: names stand over details, a line parts its blocks, and a message shows its
  field names muted and its values plain.
- **A steadier graph.** When the graph changes, the view moves with the card you selected, or the one nearest the
  centre, so it stays where it was on the screen. A double click on a table row, or Enter, moves the canvas to that
  topic's cards.
- **A click on a timeline mark** now shows the graph at that mark; before, it showed the graph before the change.
- The built-in definitions hold turtlesim's types.

## 0.1.2 (2026-12-01)

- A click on an action shows its goal, result and feedback types in the panel, and each service in a node's panel
  opens to its request and response types. The built-in definitions now also hold 128 services and 38 actions, and
  `--msgs` folders are read for `.srv` and `.action` files.
- A fresh page whose view stays empty moves to the system with the most processes that the scan found, until you
  click or press a key.
- The README no longer shows a line that `roslurk serve` prints in a box that looks like a command.

## 0.1.1 (2026-12-01)

The README opens with how to launch the browser page, and says what to do when pip refuses on Ubuntu or Debian.

## 0.1.0 (2026-12-01)

The first public release. `pip install roslurk` gives the command and the browser page; no ROS install is needed.
roslurk only listens: it joins a DDS domain as a read-only participant and adds no node.

Commands:

- `roslurk` with no command prints a one-screen summary of a graph.
- `roslurk scan` lists the DDS systems this machine can reach, each with an address. It probes the domain of
  `ROS_DOMAIN_ID` on `lo` and on each physical interface from its first moment, so the systems of that domain come in
  the first second; `--passive` only listens. `scan --json --stream` prints the result so far as one JSON line each
  time it changes, then the final one.
- `roslurk ls` lists the nodes, topics, services and actions that match a pattern or a type.
- `roslurk show` prints everything about one node, topic, service or action. A node whose process runs on the same
  machine also shows its executable; `--cmdline` adds the whole command line.
- `roslurk graph` prints who feeds what, as text, JSON or a Mermaid flowchart.
- `roslurk path` prints every shortest path from one node to another.
- `roslurk doctor` flags wiring mistakes: QoS pairs that never match, two types on a topic, duplicate node names,
  likely typos.
- `roslurk diff` lists what differs between two snapshots and exits 1 when something does.
- `roslurk watch` prints one line per change of a live graph.
- `roslurk wait` blocks until names are up, or gone.
- `roslurk dump` prints one snapshot of the graph as JSON, which `--from` reads back.
- `roslurk env` prints the shell lines that put a `ros2` shell on an address.
- `roslurk serve` shows the systems list and the live graph in a browser, with live messages and rates of the topics
  the page shows. A node whose process runs on the machine of `serve` shows its executable in the page's panel.
  The systems list fills while the scan runs, and a page that opens later shows the rows of the last scan, with
  their age, until the new scan has a row.
- `roslurk --version` prints the installed version.

Timeline:

- `roslurk serve` keeps the last graphs of each address it shows, each with the time it saw it. The page draws a
  timeline strip with one mark per change, such as a node that left or restarted. A click on a mark shows the graph
  just before that change; the arrow keys step one graph, and `Esc` returns to the live graph.
- A node whose process ran on the machine of `serve` and ended reads `process ended, still announced` within about a
  second, while DDS still announces it.
- `serve --history N` sets how many graphs each address keeps (default 1000; `--history 0` keeps none).
- `serve --on ADDR --record FILE` also writes each graph of that address to a new file, one JSON line each.
- `serve --from FILE` shows such a file in the page with no live system, and scrubs through it. A file packed with
  `gzip` reads as it is.

Security:

- `roslurk serve` has no login; it binds `127.0.0.1` by default, and a `--host` that is not loopback prints a warning.
- `serve` refuses a request whose `Host` names another address or port, a WebSocket from another origin, and an
  `/api/` request from another site's page, so a web page cannot reach it through the browser or DNS rebinding.
- Every answer of `serve` carries `X-Content-Type-Options: nosniff` and a Content-Security-Policy of its own origin;
  the page and `/api/` answers are not cached. A path with a NUL is 404, not 500.
- A page's frames to `serve` are at most 256 KiB, and `serve` pings each page every 30 s. A page that reads slowly
  gets the newest frame of each kind; past 100 waiting change messages its socket closes and the page reconnects.
- Names from the watched system print escaped: a name with a control sequence cannot reach the terminal, and a newline
  inside a name prints as `\x0a`, so it cannot start a line of its own. Every JSON document of the command line is
  ASCII.
- A broken discovery packet does not end `roslurk scan`. The scan keeps at most 10 000 sightings per domain and the
  observer at most 4096 discovery samples.
- A snapshot, the output of `dump` and a recording hold the host names of the processes in the graph and the
  executable paths of the local ones. `SECURITY.md` says so.
- The page checks each sequence count of a message before it decodes it, and matches the `ignore` patterns of the URL
  without a regular expression that could run for minutes.
- A refusal or an address error repeats at most 200 characters of the address it names.

ROS 2 distributions:

- Measured on Humble, Iron, Jazzy, Kilted, Lyrical and Rolling, each with Fast DDS and Cyclone DDS nodes: topics,
  types, QoS, node names, services, actions, live messages, `doctor` and `scan`. The README's table gives each
  result.
- The built-in message definitions cover Humble, Jazzy, Kilted and Lyrical. The type hash that a writer announces
  picks the definition; a Humble writer announces none and gets Humble's. A matching built-in definition wins over the
  one of a ROS install that the shell sourced, and a `--msgs` folder wins only when its definition matches too.
- roslurk reads the Fast DDS nodes of Kilted, whose announced message types Cyclone DDS refuses.
- A system started with `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` (Iron and later) or `ROS_LOCALHOST_ONLY=1`
  (Humble) is read by a roslurk started with the same variable.
- The `CYCLONEDDS_URI` line of `roslurk env` is one that Cyclone DDS 0.10 accepts, the version that Humble, Iron,
  Jazzy and Kilted ship.

Limits of this release:

- Linux only, on Python 3.12 or 3.13: `cyclonedds` has no ready-built file for Python 3.14. Tested on Linux x86_64
  with Python 3.12.
- DDS systems only: Fast DDS and Cyclone DDS. No Zenoh, and no system behind a Fast DDS Discovery Server. RTI
  Connext is untested.
- On Lyrical and Rolling, `roslurk scan` and an address that names `lo` do not show the Cyclone DDS nodes of a
  system started with `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`.
- Humble's Fast DDS announces no host and no PID, so roslurk shows neither for its nodes.
- The text output may change between releases. Scripts should read `--json`, whose documents carry a `schema` number.
- A snapshot is schema 2: it adds the `local` section with the programs of processes on roslurk's machine. roslurk
  still reads a snapshot of schema 1.
- The program of a Fast DDS process is not checked against its PID: Fast DDS announces no process name, so a PID
  that passed to another process shows that process's program.
