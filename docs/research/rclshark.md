# rclshark (Ar-Ray-code): one ROS 2 node per computer that carries its IP address in its name

Short forms for the two clones, both read only and not run:

- `K/` = `/tmp/claude-1000/s/352505877423/scratchpad/rclshark/repo/`: `github.com/Ar-Ray-code/rclshark` at `14c21c1`
  (2022-02-20).
- `M/` = `/tmp/claude-1000/s/352505877423/scratchpad/rclshark/rclshark-smi/`: its submodule
  `github.com/Ar-Ray-code/rclshark-smi` at `8e451de` (2021-09-08), the pointer `K/` holds.

Paths with no prefix are relative to the roslurk repository root, checked at `ec6133e` (branch `docs-purge`). The
scratchpad is temporary: clone the two commits again to follow a `K/` or `M/` reference.

The code blocks that quote rclshark are Apache-2.0 (Ar-Ray-code). Each names its file and lines.

Marks used below: **read** (the line says so), **deduced** (follows from the code plus what I know of rclpy, psutil or
DDS; not run), **ran** (I executed my own script, never rclshark's code).

## Verdict

- rclshark is a 115-line rclpy node that runs as a systemd service on every computer. Its node name holds the
  computer's IPv4 address (`ip_192_168_11_10_end`), and it serves CPU, memory and temperature through one ROS service.
  A 182-line client, `rclshark-smi`, prints one table row per computer. Development stopped in 2022; the README points
  to a successor, rclshark2, which this study did not read.
- Worth absorbing, as ideas only: (1) name the IP address of each process the scan hears, (2) use that address as the
  host when no host name is announced, (3) carry the addresses Cyclone DDS announces in the snapshot, (4) CPU and memory
  of processes on roslurk's own host, and later (5) one line per host in `scan -v`. roslurk already holds the raw data
  for 1 to 3 and throws it away.
- No decision bars a feature any more (the note at the top of `DECISIONS.md`; ADR-001 and ADR-052 now state defaults).
  So the agent itself is open: idea (6), `host-agent`, is the only way to get the load of a remote host with no SSH.
  It is graded on cost, not on a rule: section 4.6.
- Not worth absorbing, on merit: rclshark's own node and service (unmaintained, one byte per field, a table that one
  bad host blanks), the client's helper nodes, `ros2 node list`, the remote-control fields, the root installer, the
  Docker image and the message package.
- The landscape study did not cover rclshark: `git grep -i rclshark docs-history` finds nothing.
- Total size: ideas 1 and 2 are days together. All five ideas of section 4 are about three to four weeks.

## 1. What it is

| Part | Where | Size | What it does |
|---|---|---|---|
| `rclshark` node | `K/rclshark/rclshark/rclshark.py` | 115 lines | Names itself after the host's IPv4 address; serves `PcStatusSrv` |
| `computer_msgs` | `K/computer_msgs/msg/PcStatus.msg`, `K/computer_msgs/srv/PcStatusSrv.srv` | 6 + 4 lines | The status message and the service |
| `rclshark-smi` client | `M/rclshark_smi/rclshark_smi.py` | 182 lines | Lists the hosts and prints one row each |
| Installer | `K/install.bash`, `K/rclshark/rclshark.bash`, `K/rclshark/service/rclshark.service` | 118 + 11 + 12 lines | Builds in `/opt/rclshark_ws`, enables a systemd unit |
| Docker | `K/Dockerfile`, `K/rclshark/supervisor/rclshark_supervisor.conf` | 53 + 5 lines | A Foxy image that starts the node under `supervisord` |

- Stack: ROS 2 Foxy, rclpy, `psutil`, `netifaces` (`K/README.md:25-28`; `K/rclshark/rclshark/rclshark.py:2-12`).
- `package.xml` declares only `rclpy` (`K/rclshark/package.xml:11`). `psutil`, `netifaces` and `computer_msgs` are
  undeclared, so `rosdep` cannot install them (deduced).
- No test file exists in either clone (read: the file lists).
- Both clones are depth 1: one commit each. No tag is in the clones. Versions named in files: package 1.0.2
  (`K/rclshark/setup.py:7`), README "latest: v1.0.3" (`K/README.md:5`), client banner 1.0.1
  (`M/rclshark_smi/rclshark_smi.py:16-19`).
- The README also names two packages that are not in the clones: `rclshark-bridge` (CSV export) and `rclshark-web` (a
  Flask page) (`K/README.md:161-193`). Section 2.8 covers what the README shows of them.

## 2. Features

Running example, carried through: two computers at `192.168.11.10` and `192.168.11.22` (the README's addresses,
`K/README.md:117-118`), each running the node, and a laptop that runs the client. Status values in the example are
illustrative.

### 2.1 The node: one process per computer

**What the user sees.** Nothing on screen. After the install and a reboot, each computer runs
`rclshark.service`. The README's check is `ros2 node list | grep ip_` (`K/README.md:114-118`).

**Mechanism.**

1. `ros_main` calls `rclpy.init`, builds `sub_empty()` and spins it (`K/rclshark/rclshark/rclshark.py:102-107`).
2. `sub_empty.__init__` passes `self.ip_get()` as the node name with `enable_rosout=False` (`:17`).
3. It creates the service `self.ip_get() + 'cb'` of type `PcStatusSrv` with the callback `status_cb` (`:19`).

**Cost on the network (deduced from rclpy defaults, not measured).** One DDS participant per computer. The node keeps
rclpy's parameter services and its `/parameter_events` writer, since the code passes no option that turns them off
(`:17`). It adds one request reader and one reply writer for the status service.

**Failure points.**

- `ip_get()` runs twice (`:17`, `:19`). If the interface list changes between the calls, node and service names
  differ (deduced; unlikely).
- A computer with no IPv4 address but loopback gives an empty `result`, and `result[0]` raises `IndexError` at
  start (`:39`; deduced). The start script guards this: section 2.6.

### 2.2 The IP address in the node name

**What the user sees** (`K/README.md:114-122`):

```text
$ ros2 node list | grep ip_
/ip_192.168.11.10_end
/ip_192.168.11.22_end
```

The README prints dots. The code writes underscores (`K/rclshark/rclshark/rclshark.py:32`), and a ROS node name
cannot hold a dot (deduced). So the real names are `/ip_192_168_11_10_end` and `/ip_192_168_11_22_end`.

**Naming scheme** (read):

```text
node name     ip_192_168_11_10_end
              ^^^               ^^^^
              |   ^^^^^^^^^^^^^ suffix "_end"                     rclshark.py:39
              |   IPv4 address, each "." written as "_"           rclshark.py:32
              prefix "ip_"                                        rclshark.py:39

service name  ip_192_168_11_10_endcb     = node name + "cb"       rclshark.py:19
client node   get192_168_11_10           = "get" + address part   rclshark_smi.py:27
```

**Mechanism** (`ip_get`, `K/rclshark/rclshark/rclshark.py:24-39`):

```python
address_list = psutil.net_if_addrs()                      # :26  every interface of the host
for nic in address_list.keys():
    try:
        ip = ni.ifaddresses(nic)[ni.AF_INET][0]['addr']   # :30  first IPv4 address of this interface
        if ip not in ["127.0.0.1"]:                       # :31  loopback adds nothing
            result.append(ip.replace(".", "_"))           # :32-33
    except KeyError as err:                               # :34  the interface has no IPv4 address
        result.append("0_0_0_0")                          # :35-36
return "ip_" + str(result[0]) + "_end"                    # :39  the FIRST entry wins
```

The discovery itself is plain DDS: the node name travels in ROS 2's discovery data, so every tool that lists nodes
shows the address. rclshark sends nothing of its own for this.

**Trade-offs.**

- For: any ROS 2 tool reads the address with no client code and no message package. A passive tool reads it too.
- Against: the name is fixed at start, so an address that changes later (DHCP) stays wrong until a restart. The unit
  restarts only on failure (`K/rclshark/service/rclshark.service:10`).
- Against: one name holds one fact. Everything else needs the service of section 2.3.

**Failure points.**

- The first interface decides. An interface with no IPv4 address that comes before the connected one makes the name
  `ip_0_0_0_0_end` (read: `:34-36`, `:39`). A Raspberry Pi on Wi-Fi with an unplugged Ethernet port likely hits this
  (deduced: it depends on the order `psutil` lists interfaces). Two such computers then share one node name and one
  service name.
- A Docker bridge listed first gives the bridge's address, which is the same on every Docker host (deduced).
- Only `127.0.0.1` is skipped (`:31`); any other loopback address would pass.

### 2.3 The status service

**What the user sees.** `ros2 service list | grep endcb` shows `/ip_192_168_11_10_endcb` (`K/README.md:119-122`, with
the dots corrected). The user normally reads it through the client of section 2.4.

**Definitions** (read; whole files):

```text
# K/computer_msgs/srv/PcStatusSrv.srv:1-4
int8 system_ctrl
int16 ctrl_param
---
computer_msgs/PcStatus callback_status

# K/computer_msgs/msg/PcStatus.msg:1-6
uint8 cpu_percent
uint8 mem_percent
uint8 core_temp
string user_name
string ip_address
uint8 local_tag
```

**Mechanism** (`K/rclshark/rclshark/rclshark.py`):

| Field | Source | Line |
|---|---|---|
| `cpu_percent` | `int(psutil.cpu_percent(interval=0.5))`: blocks 0.5 s inside the callback | `:60` |
| `mem_percent` | `int(psutil.virtual_memory().percent)` | `:64` |
| `core_temp` | The first entry of the first sensor group of `psutil.sensors_temperatures()`; 0 on any exception | `:56-59` |
| `user_name` | `os.environ.get("USER")`; `"docker?"` on `AssertionError` | `:66-70` |
| `ip_address` | `ip_get_raw()`: the first IPv4 address that is not `127.0.0.1`, with dots | `:63`, `:41-52` |
| `local_tag` | Not set by the node. The client writes the last octet into it to sort | `M/rclshark_smi/rclshark_smi.py:104-105` |

`status_cb` fills `response.callback_status` and never reads the request (`:94-100`).

Example reply for the first computer (illustrative values):
`cpu_percent=7, mem_percent=30, core_temp=41, user_name="ubuntu", ip_address="192.168.11.10", local_tag=0`.

**Trade-offs.**

- A service sends nothing until a client asks, so 15 idle computers cost no traffic. A status topic would cost
  traffic all the time.
- A reply goes to the caller only. A tool that only listens cannot read the status. A
  topic would have been readable by any passive tool.
- Each field is one byte, so no value passes 255 and no fraction survives.

**Failure points.**

- Each call takes at least 0.5 s (`:60`). The node spins on rclpy's default executor (`:107`), so calls queue: at most
  about two replies per second per computer (deduced).
- `core_temp` is whichever sensor `psutil` lists first, which need not be the CPU (read: `:57`; which sensor comes
  first is deduced).
- `ip_get_raw` skips an interface with no IPv4 address (`:50-51`) where `ip_get` writes `0_0_0_0` (`:34-36`). So a
  node named `ip_0_0_0_0_end` still reports its real address in `ip_address` (read).
- No authentication. Every participant on the domain can read the user name, address and load (deduced: nothing in
  the code sets up DDS security).
- `K/computer_msgs/README.md:11-13` documents `disk_percent` and `process_count`. The message has neither, and the
  node's lines for them are commented out (`:61-62`). The README screenshot of v1.0.0 still shows `disk(%)` and
  `ps-cnt` columns (`K/images_for_readme/rclshark-smi-docker.png`).

### 2.4 The client table, `rclshark-smi`

**What the user sees.** One command, `rclshark-smi` (`K/README.md:147-148`), prints one table and exits. The layout
at this commit (`M/rclshark_smi/rclshark_smi.py:71-81`, `:108`), filled with the example (illustrative values and
time; tabs drawn as spaces):

```text
+----------------------------------------------------------------------------+
| RCLSHARK-SMI 1.0.1    ROS-DISTRO foxy         2021-07-08T11:36:44          |
|============================================================================|
| username              ip_address      cpu(%)  tmp(*C) mem(%)               |
|============================================================================|
| ubuntu                192.168.11.10       7      41      30                |
| ubuntu                192.168.11.22       3      53      44                |
|============================================================================|
| Press 'q'-> Enter Key to quit                                              |
+----------------------------------------------------------------------------+
```

The README says rows "are sorted in ascending order and are dynamically added and removed" (`K/README.md:135`) and
that "v1.0.2 limits the display to only one time" (`K/README.md:157`). The code prints once: the refresh loop and the
`q` key are commented out (`M/rclshark_smi/rclshark_smi.py:165-179`), so the footer's hint does nothing (read).

**Mechanism.** Line numbers are in `M/rclshark_smi/rclshark_smi.py` unless a file is named.

```mermaid
sequenceDiagram
  participant U as user shell
  participant C as rclshark_smi.py
  participant L as ros2 node list, a child process
  participant N as rclshark node on 192.168.11.10
  U->>C: rclshark-smi
  C->>C: show_header, line 71
  loop 3 rounds, lines 99-100
    C->>L: subprocess.run, line 135
    L-->>C: /ip_192_168_11_10_end and /ip_192_168_11_22_end
    C->>C: regex gives 192_168_11_10 and 192_168_11_22, line 135
    C->>C: when the host list grew, one node get192_168_11_10 per host, lines 89-92 and 27
    C->>N: create_client /ip_192_168_11_10_endcb, then service_is_ready, lines 36-37
    alt not ready yet
      C->>C: return -1 and drop the host from the list, lines 56 and 126-127
    else ready
      C->>N: call_async with system_ctrl 0, lines 44-45
      N->>N: status_cb, cpu_percent blocks 0.5 s, rclshark.py lines 95 and 60
      N-->>C: PcStatus
      C->>C: spin_once, then future.result().callback_status, lines 59 and 65
    end
  end
  C->>U: rows sorted by the last octet, lines 104-110, then the footer, line 78
```

Step by step:

1. `ros_main` starts one thread that runs `loop` and joins it with no timeout (`:158-161`). `loop` is
   `show_header`, `show_data`, `show_footer` (`:139-142`).
2. `show_data` calls `get_data_list` three times and keeps the last answer (`:99-100`).
3. `get_ip_list` is one line (`:135`): it runs `ros2 node list`, turns the bytes into their Python text form and cuts
   the names apart. I replayed this expression on sample text (ran):

   | `ros2 node list` output | Result |
   |---|---|
   | the two rclshark nodes | `['192_168_11_10', '192_168_11_22']` |
   | the same, with `/camera` before and `/lidar` after | the same |
   | the same, plus `/tool_end_effector` | `['192_168_11_10', '192_168_11_22_end\\n/tool']` |
   | the same, with `/ip_camera` between them | `['192_168_11_10', 'camera\\n/ip_192_168_11_22']` |
   | no rclshark node | `[]` |

4. `get_data_list` rebuilds its list of `srv_main` objects only when the host list grew (`:89-92`). Each `srv_main`
   owns one node, `Node('get' + ip)` (`:27`, `:50`).
5. `get_from_srv` calls `using_srv_fnc` for each host in turn (`:123-128`).
6. `using_srv_fnc` creates a new client on every call (`:36`) and checks `service_is_ready()` at once (`:37`). Not
   ready returns -1 (`:55-56`), and the caller removes the host (`:126-127`). Ready sends the request (`:44-45`),
   spins once with no timeout (`:59`) and returns `future.result().callback_status` (`:65`).
7. `show_data` writes the last octet of `ip_address` into `local_tag` (`:104-105`), sorts by it (`:107`), prints each
   row (`:108-110`) and pads the table to 20 lines (`:113-114`).

**Rates and timeouts, real values.**

| What | Value | Where |
|---|---|---|
| Rounds per run | 3 | `:99` |
| Wait for a service to appear | none: one check right after `create_client` | `:36-37` |
| Wait for a reply | none set: `spin_once` with no timeout | `:59`, `:62` |
| CPU sample on the server | 0.5 s per request | `K/rclshark/rclshark/rclshark.py:60` |
| Refresh | none: one table per run | `:158-161`, `:165-179` |

The three rounds likely exist to give discovery time: in round one no client has matched its server yet (deduced; no
comment says why). With 15 hosts, two answering rounds cost at least 2 x 15 x 0.5 s = 15 s, plus three `ros2 node
list` runs (deduced by arithmetic; not measured).

**Trade-offs.**

- It finds hosts by spawning the `ros2` CLI, so it needs a sourced ROS install and inherits the CLI daemon's cache
  (deduced). It needs no discovery code of its own.
- One helper node per target host: 15 hosts add 15 nodes to the graph while the client runs, each with rclpy's default
  parameter services and `/rosout` writer (deduced: `:27` passes no option).
- Hosts are polled one after another in one thread, so a slow host delays every row after it.

**Failure points.**

- A node whose name holds `_end` and sorts after the rclshark nodes, or a node named `/ip_...` between them, corrupts
  the last host entry (ran: table above). The corrupt entry then becomes a node name (`:27`), which rclpy likely
  refuses with an exception that nothing catches in `get_data_list` (deduced, not run).
- One host that is not ready puts `-1` into the data (`:128`). `-1` has no `ip_address`, the bare `except` around both
  print loops swallows the error (`:102-116`), and the table prints with no rows at all (deduced, not run).
- A reply that is not back after one `spin_once` makes `future.result()` return `None`; the bare `except` in
  `get_from_srv` hides the host for that round (`:65`, `:129-130`; deduced).
- A lost reply can block the client for good: neither `spin_once` has a timeout (`:59`, `:62`; deduced).
- The sort key is the last octet only (`:104`), so hosts on two subnets interleave (read).
- `__dell__` is a typo for `__del__` (`:30`, `:51`), so no node or client is ever destroyed (read).
- `os.environ['ROS_DISTRO']` raises `KeyError` in a shell with no ROS sourced (`:73`; deduced).

### 2.5 Remote control (declared, not built)

**What the user sees.** Two request fields, `system_ctrl` and `ctrl_param`, described as "Extended variables for
controlling the computer (reboot, shutdown, etc.)" (`K/computer_msgs/README.md:24-25`).

**Mechanism.** None. `systemcall` lists codes 0 reboot, 1 shutdown, 2 update, 10 and 11 for the PC, and every branch
is `pass` (`K/rclshark/rclshark/rclshark.py:74-92`). Nothing calls it. `status_cb` ignores the request (`:97-99`).
The client always sends `system_ctrl = 0` (`M/rclshark_smi/rclshark_smi.py:44`).

**Trade-off.** Built as planned, it would let any participant on the domain reboot a computer, with no
authentication (deduced).

### 2.6 Install as a daemon

**What the user sees** (`K/README.md:69-93`):

```sh
git clone https://github.com/Ar-Ray-code/rclshark.git
sudo bash rclshark/rclshark/install.bash /opt/ros/foxy     # the README's path
sudo systemctl start rclshark.service
sudo bash ~/ros2_ws/src/rclshark/rclshark/install.bash uninstall
```

At this commit `install.bash` sits at the repository root (read: `git ls-tree`), so the README's path
`rclshark/rclshark/install.bash` does not exist.

**Mechanism** (`K/install.bash`):

1. Refuse to run unless root (`:23-27`) and unless there is exactly one argument (`:30-33`).
2. Source `$1/setup.bash` (`:53`); stop if `ROS_DISTRO` is unset (`:61-64`).
3. Copy `$PROJECT_DIR/../rclshark/` to `/opt/rclshark_ws/src/rclshark/` (`:66-67`) and run
   `colcon build --symlink-install` there as root (`:69`).
4. For each unit file: append `User=$USER`, copy it to `/etc/systemd/system/` and `systemctl enable` it (`:71-80`).
   `USER` is cut from the script's own path: the folder name after `home/` (`:16-18`).
5. Copy the client's start script to `/usr/local/bin/rclshark-smi` (`:81-82`).
6. `uninstall` stops and disables the unit, then removes the unit, the workspace and the client script (`:35-49`).

The unit runs `rclshark.bash` with `Restart=on-failure` and `WantedBy=default.target`
(`K/rclshark/service/rclshark.service:5-10`). `rclshark.bash` sources the workspace, polls every 2 s until the host
has an IPv4 address outside loopback, then starts the node (`K/rclshark/rclshark.bash:3-11`).

**Trade-offs.** The agent survives reboots and needs no login. It costs a root install, a fixed path under `/opt` and
one more ROS process on every computer for good.

**Failure points.**

- Step 3 copies the folder named `rclshark` beside the script's parent (`:67`), so a clone under any other folder name
  fails (deduced).
- A clone outside `/home` gives an empty `User=` line (`:16-18`, `:72`; deduced).
- `grep -v 127` in the wait loop drops every address that holds `127` anywhere, such as `192.168.1.127`
  (`K/rclshark/rclshark.bash:5-7`). On such a host the loop never ends and the node never starts (deduced).
- The install does not start the unit; the README says both "will start automatically" and "run `systemctl start`"
  (`K/README.md:67`, `:75`).
- The unit's key `Descripton` is misspelled (`K/rclshark/service/rclshark.service:2`).

### 2.7 Docker

**What the user sees.** `docker pull ray255ar/rclshark`, then `docker run -it --rm rclshark` (`K/README.md:99-106`).
The README says the container serves "viewer testing and communication load testing" and can stand in for a
Raspberry Pi (`K/README.md:97`). The README screenshot shows 15 rows, `172.17.0.2` to `172.17.0.16`: 15 containers on
one Docker bridge (`K/images_for_readme/rclshark-smi-docker.png`).

**Mechanism** (`K/Dockerfile`): base `ros:foxy-ros-core-focal` (`:3`); install `supervisor`, `iproute2` and
`python3-psutil` (`:43-47`); add the repository to `/opt/rclshark_ws/src/` and build it (`:50-52`); copy the
supervisor config (`:53`); append `supervisord &` to `~/.bashrc` (`:54`). So the node starts when an interactive
shell starts (deduced).

**Failure point.** The paths disagree at this commit. In the image, the start script is at
`/opt/rclshark_ws/src/rclshark/rclshark.bash` (`K/rclshark/supervisor/rclshark_supervisor.conf:5`), but that script
runs `/opt/rclshark_ws/src/rclshark/rclshark/rclshark/rclshark.py` (`K/rclshark/rclshark.bash:11`), one folder deeper
than where `ADD .` puts the file (`K/Dockerfile:51`). An image built from this commit likely fails to start the node
(deduced; not built). The published image may differ.

### 2.8 Named in the README only: `rclshark-bridge` and `rclshark-web`

Neither is in the clones, so this is what the README says, not what code does.

- `rclshark-bridge` "performs CSV conversion of data in order to use rclshark on other platforms"
  (`K/README.md:163-167`).
- `rclshark-web` is a Flask page on port 5000, fed by the bridge (`K/README.md:169-189`). Its screenshot shows three
  gauges (CPU, temperature, RAM) and three line plots over time (`K/images_for_readme/rclshark-web-gui.png`).

### 2.9 Platforms

The README claims Ubuntu 20.04 on x86_64 and Armv8, Raspberry Pi OS on aarch64, and Windows 11 for the client only
(`K/README.md:30-34`). No CI file and no test back this (read: the file lists).

## 3. What roslurk has today

| rclshark feature | roslurk today | Evidence |
|---|---|---|
| Find the computers that run ROS (2.1) | Has it, with no agent | `roslurk scan` hears the discovery announcements that reach this machine (`src/roslurk/scan.py:215-268`) and probes local domains (`src/roslurk/scan.py:393-436`); R127 |
| Host name of each process | Has part: Fast DDS on Humble announces no host or PID, so the host reads unknown; another machine's Fast DDS 3 process shows 32 hex digits | `src/roslurk/assemble.py:112-122`; `spec/SPEC-observer.md:83`; ADR-115; `tasks/todo.md:515-522` |
| IP address of each computer (2.2) | Has part: the address is in hand twice and dropped twice | Sender of each announcement: read at `src/roslurk/scan.py:256`, used only to pick the arrival entry at `:262`, never stored (`Sighting`, `:53-60`). Cyclone's `__NetworkAddresses` property: kept in the raw graph (`src/roslurk/dds_observer.py:220-223`), dropped at `src/roslurk/assemble.py:112-122`. ADR-040 keeps arrival facts out of the scan JSON |
| An rclshark node on a watched system | Has it by accident: `roslurk ls` lists `/ip_192_168_11_10_end` and the service `/ip_192_168_11_10_endcb`, so the address shows in the name | Deduced from the name rules (`spec/SPEC-snapshot.md:215-225`); not run. Services are in the snapshot, not drawn (ADR-021) |
| User name per process (2.3) | None. Fast DDS announces `fastdds.physical_data.user`; roslurk drops it. The scan spec parks "user names per row" | `tests/test_assemble.py:33-34`; `spec/SPEC-scan.md:467` |
| CPU, memory, temperature (2.3) | None. Parked: "Process stats (CPU, memory) for local nodes" and "A per-host agent" | `tasks/plan.md:89`, `:92`; `spec/SPEC-cli.md:580` (U33) |
| Status of a remote host through a topic | Has it on a click: a topic the page names is tapped and decoded | ADR-052; wishlist row `system-stats` (`tasks/wishlist.md:83`) |
| One table row per computer (2.4) | Has part: `scan` prints one row per tranche (one transport, domain and interface set) with a `HOSTS` count, and `scan -v` one line per process. No row per host | `src/roslurk/text.py:197-226`; `src/roslurk/labels.py:12-21` |
| A table in the terminal that refreshes | None. Parked: "A terminal dashboard" | `tasks/plan.md:88` |
| Remote control (2.5) | None | Not built; see F2 in section 4.6 |
| Install as a daemon (2.6) | None. `pip install roslurk` installs a command | ADR-027 (no daemon today); ADR-101, ADR-102 |
| Docker image (2.7) | None for the product. One image exists for the Iron test bench only | `tests/slow/docker/iron/Dockerfile`; ADR-110 |
| Gauges and plots of host load (2.8) | None. The wishlist row `plot-fields` would plot fields of a clicked topic | `tasks/wishlist.md:59` |
| Process facts of a remote host with no agent | Has it over SSH: `ssh HOST roslurk dump` reads that host's `/proc`, and `--from -` reads the result here (not run) | `src/roslurk/cli.py:346-359`, `:369-375`; ADR-002 |

Two facts behind the table:

- The capture `dds.json` (git-ignored, read with its values masked) holds 9 Cyclone participants. All 9 carry
  `__NetworkAddresses` with the shape `udp/N.N.N.N:PORT@N` (ran: my own key count). The part after `@` is likely the
  interface index (not checked).
- Cyclone's Python reader of discovered participants returns a key and QoS only, no locator
  (`.pixi/envs/default/lib/python3.12/site-packages/cyclonedds/builtin_types.py:25-38`). So an observer on one domain
  cannot read a Fast DDS participant's address. Only the scan listener, which reads raw announcements, can.

## 4. Absorption plan

rclshark answers one question that roslurk does not: **which IP address is that computer?** It answers a second one
that roslurk parked: **how loaded is it?** Ideas 1 to 5 take the passive source of the same fact, which costs the watched
system nothing and needs no install. Idea 6 is the active one, open since no decision limits the feature scope.

### Ranked, cheapest high-value first

| Rank | Name | Wish | Today | Size | Waits on |
|---|---|---|---|---|---|
| 1 | `heard-address` | `scan -v` and the scan JSON name the IPv4 address each process was heard from | The sender is read and dropped (`src/roslurk/scan.py:256-264`) | S | Question A1; it edits ADR-040 |
| 2 | `host-by-address` | A process with no announced host name, or with another machine's ID as its name, counts under its address | `HOSTS` counts announced names only (`src/roslurk/text.py:203`); Task 236 is open | S | `heard-address`; Task 236's ruling |
| 3 | `announced-address` | The snapshot carries the addresses a Cyclone process announces; `show` and the panel print them | The property is dropped (`src/roslurk/assemble.py:112-122`) | S est. | Question A3; a second host to check on |
| 4 | `local-process-stats` | The panel shows CPU and memory of each process on roslurk's own host. Also in Parked | `/proc/PID/stat` is read for aliveness only (`src/roslurk/host.py:85-96`) | M | Promotion from Parked; question A4 |
| 5 | `hosts-fold` | `scan -v` prints one line per host, sorted by address, with its processes under it | One line per process (`src/roslurk/text.py:211-212`) | S | A real multi-host case; `heard-address` |
| 6 | `host-agent` | `roslurk agent` on a host publishes its load once a second; `roslurk hosts` and the page show one row per host. Also in Parked | None | M | Question F1: does the owner want the load of a remote host at all |

Remote host load with no install stays possible two ways: the wishlist row `system-stats` (a click taps a topic the
system already publishes) and SSH (section 3, last row). `host-agent` is for a fleet where neither is enough.

Slices: ideas 1, 2, 3 and 5 fit one new slice; `addresses` is a free name. Idea 4 is the parked item, promoted under
a name such as `process-stats`. The order goes into `tasks/plan.md` only.

### 4.1 `heard-address`

**Mechanism.** SPDP is the DDS announcement each participant multicasts so others find it. `listen` already gets the
sender of each one from the kernel:

```python
# src/roslurk/scan.py:256-264
datagram, ancillary, _, sender = key.fileobj.recvmsg(65535, socket.CMSG_SPACE(12))
...
entry = arrival_entry(names.get(index, f"if{index}"), sender[0], addresses)   # the only use of the sender
if first_sighting(seen, key.data, (raw.guid, entry)):
    yield Sighting(key.data, raw, entry, "multicast")
```

```mermaid
flowchart LR
  spdp["SPDP datagram from 192.168.11.10"] -->|"recvmsg gives datagram and sender, scan.py:256"| listen["listen"]
  listen -->|"today: sender only picks the arrival entry, scan.py:262"| sight["Sighting"]
  listen -.->|"wish: keep the sender"| sight
  sight --> tr["tranches, scan.py:149"]
  tr --> txt["scan_text -v, text.py:211"]
  tr --> js["scan_json, messages.py:306"]
  js --> page["systems list, systems.ts:43"]
```

Changes, in the `scan` module of `spec/capability-map.md`:

- `Sighting` gains the sender's IPv4 text, `None` for a probe sighting (`src/roslurk/scan.py:53-60`, `:433`).
- `tranches` gathers, per participant, the distinct senders (`src/roslurk/scan.py:149-182`). A participant found only
  by a probe has no sender; for it, read `__NetworkAddresses` from its properties, which `parse_spdp` and the observer
  both keep (`src/roslurk/spdp.py:91-98`; `src/roslurk/dds_observer.py:220-223`). Drop loopback addresses.
- `Tranche` gains the addresses by participant id. `Participant` stays unchanged, which is ADR-040's reason.
- `scan_text` adds the address to each `-v` line (`src/roslurk/text.py:211-212`); `scan_json` adds one tranche key
  (`src/roslurk/messages.py:306-323`); the page adds it to the process labels (`web/src/systems.ts:29-33`, `:43-51`).

Running example: `scan -v` on the laptop would print, under the row of `dds:0:eno1`, a line such as
`python3[812] on robot-a  192.168.11.10  Cyclone DDS` (illustrative; the layout is the owner's call).

**Spec.** `spec/SPEC-scan.md`, sections "Scan result", "Listener" and "Text and JSON". Add one rule, next free R id:
the listener keeps the sender's address of each multicast sighting; a tranche lists each participant's distinct
addresses, sorted, heard ones first, then announced ones that are not loopback; a probe sighting adds none; `scan -v`
prints them and the scan message carries them at its next schema number, while the page still reads the older one.
Edit ADR-040's line in place.

**Tests.**

- F: `tranches` merges two sightings of one participant into one sorted address list.
- F: `scan_text` verbose prints the address, in ASCII (ADR-029).
- F: the scan message has the new key and number; `pixi run goldens` leaves the scan fixture equal (the fixture uses
  documentation addresses, never a real one: ADR-025).
- F: a malformed `__NetworkAddresses` value gives no address and no exception.
- S: on a bench domain, the talker's addresses are a subset of this host's own (`host.read_addresses()`), never a
  literal.
- W: the page reads the old and the new scan message; a label shows the address.
- B: the systems list shows the address in a row's process details.
- H: with a second machine, the owner sees that machine's address in `scan -v` (it extends H104).

**Size** S. **ADRs touched:** ADR-040 (edit), ADR-089 (the scan message's own number), ADR-121 (proposed; it set the
number now in force), ADR-029 and ADR-107 (print rules), ADR-126 (the promo redaction must cover other hosts'
addresses; today `pruneScan` drops other systems, `web/promo/redact.ts:7-8`).

**Risks.**

- A multi-homed host gives several addresses; the list shows all, and none is marked "the" address.
- `first_sighting` keys on GUID and arrival entry (`src/roslurk/scan.py:263`), so a second sender of one GUID on one
  entry is dropped. The rule must say whether the key gains the sender.
- An announced address is what the process bound, not what this host can reach (Cyclone announces its first address
  only, `spec/SPEC-scan.md:68`). A heard address is one a packet really came from.
- The alternative source, the announcement's own locator parameters, needs a parser change: `_parameters` keeps the
  first value of each id (`src/roslurk/spdp.py:56`) and a participant repeats the locator id. The parameter ids are
  from memory of the RTPS specification, not checked here. The sender needs no parser change, so take it first.

**Questions for the owner.**

- A1. Tranche key or a new field on `Participant`? Recommendation: the tranche key. A field on `Participant` raises
  every message that embeds one: `snapshot`, `scan`, `changes` and the history entries
  (`src/roslurk/messages.py:317`, `:375`, `:383`, `:392`), the cost ADR-103 named.
- A2. Does the plain `scan` table get an address column? Recommendation: no. ADR-035 fixes five columns; keep it to
  `-v` and JSON.

### 4.2 `host-by-address`

**The gap (read).** `HOSTS` counts distinct announced host names (`src/roslurk/text.py:203`,
`web/src/systems.ts:47`, `src/roslurk/query.py:181`). A Fast DDS process on Humble announces no host
(`spec/SPEC-observer.md:83`), so a tranche of only such processes likely reads `HOSTS 0` (deduced; not run). A Fast DDS
3 process of another machine shows a 32-digit machine ID (ADR-115), and Task 236 asks for a ruling and for "a fast
test with two participants of one address, one of each vendor" (`tasks/todo.md:515-522`).

**Mechanism.** One pure function in the `scan` module gives each participant of a tranche a host label:

1. Participants that share a heard address, or that are one GUID heard from two addresses, are one host.
2. The host's label is an announced name of any member that is not a bare machine ID; else the address.

roslurk already names a host by its address on Zenoh: a remote session's far end "names its IP as the host"
(`src/roslurk/zenoh_observer.py:191-208`). This rule gives DDS the same fallback.

`scan_text` uses the function for the `HOSTS` count and the `-v` labels. The page should read the count from the scan
message instead of copying the rule, so one implementation exists (ADR-071's reason for the doctor checks).

**Limit.** It works in the scan only. A snapshot of one domain has no heard address, and no announced one for Fast DDS
(section 3, second fact), so `show` and the panel still read `host unknown` there.

**Spec.** `spec/SPEC-scan.md`, "Text and JSON": one rule, next free R id, for the host of a participant in a tranche.
Answer Task 236 in place; do not add a second task for it.

**Tests.**

- F: Task 236's case: a Fast DDS 3 participant with a foreign machine ID and a Cyclone participant with a name, at
  one address, give one host with the Cyclone name.
- F: one participant with no host and one address counts as one host, labelled by the address.
- F: two unnamed participants at two addresses give two hosts; one GUID at two addresses gives one.
- S: on the Humble bench (ADR-110), a Fast DDS talker's row reads `HOSTS 1`.
- W: the systems list shows the count the message carries.
- H: the owner's second machine shows as one host.

**Size** S. **ADRs touched:** ADR-035 (what `HOSTS` counts), ADR-115, ADR-040.

**Risks.** Two hosts behind one NAT address merge into one. A host heard on two interfaces with no shared GUID splits
into two.

**Questions for the owner.**

- B1. What does the label of an unnamed host read? Recommendation: the bare address in the name's place, as
  `pid 77 on 192.168.11.10`, which is what Zenoh rows already do.
- B2. Does a Cyclone name beat a foreign machine ID at the same address (Task 236's ruling)? Recommendation: yes.

### 4.3 `announced-address`

**Mechanism.** In the `snapshot` module, `assemble.participant` already holds the property dict
(`src/roslurk/assemble.py:112-122`). Parse `__NetworkAddresses`: take the IPv4 text of each `udp/A.B.C.D:PORT@N`
entry, check it with `ipaddress.IPv4Address`, drop loopback, sort, make distinct. Whether several entries are joined
by a comma is not checked: the capture holds one entry per participant.

Data shape, following ADR-103: a new snapshot key that lists `{participant, addresses}` only for participants that
announce one, as `local.programs` does (`src/roslurk/model.py:119-133`). The snapshot takes its next schema number and
readers keep the older ones (`src/roslurk/model.py:6-7`).

Readers: `show NODE` adds an `address` row under a process (`src/roslurk/text.py:145-147`;
`src/roslurk/programs.py:126-144`); the panel's process block adds it to the host line
(`web/src/InspectPanel.tsx:84`; `web/src/facts.ts:104-114`); the wishlist's `frame-by-host` can use it to tell two
hosts with one name apart (`tasks/wishlist.md:58`).

**Value check first.** On the owner's capture every value has a loopback shape (masked `NNN.N.N.N`), which this rule
drops. The idea pays only on a Cyclone system that spans hosts. Fast DDS processes get nothing from it.

**Spec.** `spec/SPEC-snapshot.md`, "Wire schema" and "Participant rule": one rule, next free R id, for the key and
the parse; the scenario file needs a way to give a fake participant an address (`src/roslurk/scenario.py:47-49`).
`spec/SPEC-cli.md` and `spec/SPEC-web.md`: one rule each for the row and the panel line.

**Tests.**

- F: `assemble` reads one address, drops loopback, and survives a malformed value.
- F: `from_wire` reads every older schema and the new one; F22 names the new wire field; the fixtures match the
  generator.
- F: `show` prints the row, in ASCII.
- S: a bench Cyclone listener on a bench domain has an address of this host, or none when it is bound to `lo`.
- W: the page reads old and new snapshots; the panel shows the address.
- B: the panel shows it on a fake scenario.
- H: the owner sees the robot's address in the panel of a node that runs on the robot.

**Size** S est.; M with a field on `Participant`. **ADRs touched:** ADR-007, ADR-089, ADR-103 (the shape), ADR-025
(fixtures hold no real address), ADR-126 (redaction).

**Questions for the owner.**

- A3. A snapshot travels (`dump`, recordings, `serve --host`); ADR-104 cut command lines for that reason. Is a LAN
  address in it acceptable? Recommendation: yes; it is already visible to every participant of that network. Say so
  in the README.
- C1. Build it now or wait for a second host? Recommendation: wait. Ideas 1 and 2 already answer "which address" in
  the scan, for both vendors.

### 4.4 `local-process-stats` (the parked item)

**What rclshark teaches.** Three numbers per row are enough for a glance. A CPU percentage needs two readings some
time apart: rclshark blocks its callback 0.5 s for it (`K/rclshark/rclshark/rclshark.py:60`). Its temperature is "the
first sensor" (`:57`), which is not reliable: leave temperature out.

**Mechanism.** In the `web` module. `serve` already looks at each own-host participant's PID once a second:
`_stale_rounds` sleeps `rates_every` = 1.0 s and calls `look_stale` (`src/roslurk/server.py:76`, `:588`, `:686-690`);
`StaleLook.look` calls `Processes.alive(pid)` (`src/roslurk/stale.py:77-83`); `pid_alive` reads `/proc/PID/stat`
(`src/roslurk/host.py:85-96`). That file also holds the process's CPU time and memory (field numbers from memory of
`proc(5)`; check them before building). So:

- CPU percent is the CPU time gained between two rounds, over the time between them. No new read, one more parse.
- Memory is the resident set size of the same read.

Data shape: a new message type `stats` with its own schema number (ADR-089), sent beside `stale`. Entries
`{participant, cpu, rss}` exist only for participants whose PID roslurk trusts (the ADR-091 rule; ADR-105's name
check guards a reused PID). The outbox keeps only the newest waiting frame of such a kind by default
(`src/roslurk/server.py:263-265`). Nothing enters the snapshot, which carries no time (ADR-089).

Readers: the panel's process block (`web/src/InspectPanel.tsx:76-93`). A process on another host reads `not on HOST`,
the words `program_rows` already uses (`src/roslurk/programs.py:138-139`). No CLI output: a percentage needs two
reads over an interval, and ADR-034 keeps the CLI to discovery facts.

All reads are local and read-only, which ADR-001 allows (`spec/SPEC-observer.md:227-228`).

**Spec.** `spec/SPEC-observer.md`, "Processes and programs": one rule for the read and the CPU formula.
`spec/SPEC-snapshot.md`, "Message versions": the new message. `spec/SPEC-web.md`: one rule for when the server sends
it and one for the panel line. Each takes the next free R id. Remove the item from Parked in `tasks/plan.md`.

**Tests.**

- F: the `stat` parser handles a process name with spaces and `)`.
- F: two readings give the expected percentage; a vanished PID gives no entry.
- F: the message's shape; a waiting `stats` frame is replaced by a newer one.
- W: the panel shows the two numbers, and `not on HOST` for a remote process.
- B: the panel on the fake observer, which supplies its own processes (`src/roslurk/fake_observer.py:80-87`).
- S: a bench talker has an RSS above 0 and a CPU value from 0 to 100 times the core count.
- C: the cost of one round at 300 participants, in ms.
- H: the owner compares one node's numbers with `top`.

**Size** M. **ADRs touched:** ADR-001 (within it), ADR-057 (which sockets get the frame), ADR-089, ADR-091, ADR-105,
ADR-108.

**Risks.** A node in a container has a PID of another namespace (already a risk row in `tasks/plan.md`). A process
that holds many nodes gives one number for all of them. On several cores the value passes 100.

**Questions for the owner.**

- A4. Per process only, or also one line for roslurk's host (load, memory)? Recommendation: per process only; the
  graph tool's question is "which node burns the CPU".
- D1. Where does it show: the panel only, a mark on the card, a table column? Recommendation: one tick box per place
  on real data, the panel first.

### 4.5 `hosts-fold`

**Mechanism.** In `scan_text`, group the `-v` process lines of a tranche by the host label of 4.2, sort the hosts by
address, and print one host line (label, addresses, process count, vendors) above its processes
(`src/roslurk/text.py:209-212`). This is the client table of section 2.4, built from data the scan already has. No
JSON change: the message of 4.1 and 4.2 holds everything.

**Spec.** `spec/SPEC-scan.md`, "Text and JSON": edit the verbose rule in place; next free R id only if it becomes a
rule of its own. **Tests:** F: the verbose text of the scan fixture; H: the owner reads it on two hosts.

**Size** S. **ADRs touched:** ADR-029, ADR-035. **Risk:** scripts that read the text; the README sends them to
`--json`.

**Question for the owner.** E1. The owner runs one laptop and one robot, and `-v` is short there. Build this only
when a system with many hosts shows up? Recommendation: yes, wait.

### 4.6 `host-agent` (open since the scope limits went)

**Wish.** One command per host reports that host's load; one table shows every host. This is rclshark's whole product,
built so that a passive reader can use it.

**What to change from rclshark's design, and why.**

| rclshark | `host-agent` | Reason |
|---|---|---|
| A service, `PcStatusSrv` (section 2.3) | A topic, 1 message a second | A reply goes to the caller only; a topic is read by `ros2 topic echo`, by a roslurk tap and by a recording. 15 hosts cost 15 small messages a second |
| The address in the node name (section 2.2) | The host name and every address as message fields | A name holds one fact and is fixed at start |
| An rclpy node (section 2.1) | A plain Cyclone DDS participant with one writer, no node | No ROS install on the host (ADR-006); nothing new in `ros2 node list`. `src/roslurk/dds_calls.py:91` already makes a name-matched writer for the service call |
| `uint8` fields | `float32` percentages, a named temperature sensor | One byte loses fractions and stops at 255 |
| `cpu_percent(interval=0.5)` inside a callback (`K/rclshark/rclshark/rclshark.py:60`) | Two reads of `/proc/stat` one period apart | Never block 0.5 s per request |
| A root installer and a unit under `/etc/systemd` (section 2.6) | `pip install roslurk`, then `roslurk agent`; `roslurk agent --print-unit` prints a systemd user unit | No root, no fixed path |

**Mechanism** (not built, not tried).

- `roslurk agent [--on ADDR] [--every 1]`: opens a participant on the address, with no participant index (ADR-012),
  and writes `rt/roslurk/host_status` with a type roslurk ships as message text: `host`, `addresses[]`, `cpu`, `mem`,
  `load1`, `temperature`, `sensor`, `uptime`. Reads: `/proc/stat`, `/proc/meminfo`, `/proc/loadavg`,
  `/sys/class/thermal`. On a Zenoh address it makes one `put` per period on the topic's key, which ADR-148's default
  no longer bars.
- Readers. The page: `serve` taps the topic whenever the snapshot holds it, with no click (an unnamed tap, open under
  ADR-052 as it reads now), and shows the load beside each host in the systems list and in a `frame-by-host` header
  (`tasks/wishlist.md`). The CLI: `roslurk hosts` subscribes for `--seconds`, then prints rclshark-smi's table, one
  row per host sorted by address. It needs a decoder in Python for this one fixed type; the server decodes nothing
  today (ADR-053).
- Without the agent, `roslurk hosts` still prints the hosts and addresses of ideas 1 and 2, with empty load columns.

**Spec.** A new slice, such as `hosts`. `spec/SPEC-cli.md`: the two commands. `spec/SPEC-observer.md`: the writer and
the unnamed tap. `spec/SPEC-web.md`: where the load shows. `CONSTRAINTS.md`: the floor line "Observe by default" and
the rows S1, S301 and S1111 name what a watched system shows with no topic asked for; they stay true for every
command but `agent`, and say so.

**Tests.** F: the message text and its encoding round-trip. F: the CPU formula on two `/proc/stat` readings. F:
`hosts` text, ASCII, with and without load. S: on a bench domain, `agent` adds one writer and no node, and `ros2 topic
echo` reads its message. S: `hosts` reads the bench agent's row. W, B: the load beside a host. H: the owner runs the
agent on the robot and reads the laptop's table.

**Size** M. **Decisions touched:** ADR-001, ADR-027 (a long-running process), ADR-034 (a CLI command that subscribes),
ADR-052, ADR-053 (one decoder in Python), ADR-148.

**Risks.** A second roslurk agent of another version on one system needs a versioned type. The message tells every
participant the host's name, addresses and load, with no authentication, as rclshark's does.

**Questions for the owner.**

- F1. Is the load of a remote host worth one more process on every computer, when `ssh HOST` already gives it?
  Recommendation: build ideas 1 and 2 first; they answer "which computers, at which address" with no install. Build
  the agent when a fleet makes SSH per host slow.
- F2. Remote control (reboot, shutdown) through the agent? Recommendation: no. Not by rule: any participant on the
  domain could then reboot a computer, and DDS has no login here.

### Graded on merit, not taken

No row here cites a rule. Each is weighed on cost and use.

| rclshark idea | Verdict | Why |
|---|---|---|
| rclshark's own node, as is | No | Unmaintained since 2022; first interface wins, so a host can name itself `ip_0_0_0_0_end` (section 2.2). `host-agent` takes the idea, not the node |
| Call rclshark's status service on a timer, to fill a table | Only if a watched system already runs rclshark | The call path of ADR-155 can do it, and a polled call is open (`polled-calls` in `tasks/wishlist.md`). It needs `computer_msgs/srv/PcStatusSrv`, a type roslurk does not ship, and each call blocks the node 0.5 s |
| One helper node per target host in the reader | No | roslurk's call needs no node (ADR-155) |
| Find nodes by spawning `ros2 node list` | No | It needs a ROS install and goes through the CLI's daemon; roslurk's own discovery reads more |
| Remote control fields (reboot, shutdown) | No, see F2 | No authentication |
| A systemd unit and a root install under `/opt` | Part | A printed user unit for `host-agent`; no root installer |
| Subscribe to a host-status topic that no page names | Yes, with `host-agent` | It is the reader half of section 4.6 |
| Read service replies off the wire to see another client's status | No | A reply is addressed to its caller; a tap reads `rt/` topics (`spec/SPEC-web.md:1144`) |
| Ship `computer_msgs` in the built-in message set | Only with the timer row above | A third-party text needs a notice entry (ADR-100) |
| Recognise `ip_..._end` names as an address source | No | The heard address gives the same fact with no agent |
| A Docker image with `supervisord` | No | Nothing asks for it; roslurk runs in a bare container already (ADR-006) |
| Poll hosts one after another with blocking calls and bare `except` | No | A design lesson: one bad host blanks the whole table (section 2.4) |

### Licence

- Both repositories are Apache-2.0: `K/LICENSE`, `M/LICENSE`, `K/computer_msgs/LICENSE`. The appendix template is
  unfilled (line 189 of each). No `NOTICE` file exists, and no source file carries a licence header (read).
- The plan copies nothing. Each idea is written fresh from data roslurk already reads; no rclshark line, message
  definition or name scheme enters roslurk.
- This note quotes the two interface files and one function for study, each marked with its file and lines.
- If code were copied after all: Apache-2.0 asks for the licence text, the kept notices and a statement of changes.
  roslurk's `THIRD_PARTY_NOTICES.md` is generated and must not be edited by hand (`THIRD_PARTY_NOTICES.md:5`), and
  F906 checks it (R906, `spec/SPEC-cli.md:536`). So `tools/build_notices.py` would need a new kind of source, and
  `NOTICE` a new line (ADR-100).
- ADR-004 bars copying from `ros2graph_explorer` only; the wishlist adds Fast-DDS-monitor (`tasks/wishlist.md:93`).
  Neither rule names rclshark.
- `third_party/cyclonedds-insight` reads the same Cyclone property
  (`third_party/cyclonedds-insight/src/dds_access/dds_utils.py:30`). The property is Cyclone's own behaviour; idea 3
  needs no code from that tool either.

## 5. Sources checked

Read in full:

- `K/rclshark/rclshark/rclshark.py`, `K/computer_msgs/msg/PcStatus.msg`, `K/computer_msgs/srv/PcStatusSrv.srv`,
  `K/computer_msgs/README.md`, `K/computer_msgs/CMakeLists.txt`, `K/computer_msgs/package.xml`.
- `K/install.bash`, `K/Dockerfile`, `K/README.md`, `K/.gitmodules`, `K/.github/FUNDING.yml`.
- `K/rclshark/rclshark.bash`, `K/rclshark/service/rclshark.service`, `K/rclshark/supervisor/rclshark_supervisor.conf`,
  `K/rclshark/setup.py`, `K/rclshark/setup.cfg`, `K/rclshark/package.xml`.
- `M/rclshark_smi/rclshark_smi.py`, `M/rclshark-smi.bash`, `M/setup.py`, `M/setup.cfg`, `M/package.xml`,
  `M/README.md`.
- Two screenshots: `K/images_for_readme/rclshark-smi-docker.png`, `K/images_for_readme/rclshark-web-gui.png`.
- The head and the copyright lines of the three `LICENSE` files.

Commits: `K/` at `14c21c1` (2022-02-20), `M/` at `8e451de` (2021-09-08), which is the submodule pointer of `K/`.

In roslurk, at `ec6133e`: `START-HERE.md`, `CONSTRAINTS.md`, `DECISIONS.md`, `spec/capability-map.md`,
`tasks/plan.md`, `tasks/wishlist.md` in full; the parts of `spec/SPEC-snapshot.md`, `spec/SPEC-scan.md`,
`spec/SPEC-observer.md`, `spec/SPEC-cli.md`, `spec/SPEC-web.md` and `tasks/todo.md` cited above; `scan.py`,
`spdp.py`, `host.py`, `programs.py`, `stale.py`, `assemble.py`, `dds_observer.py`, `labels.py` and `model.py` in full;
the cited lines of `text.py`, `messages.py`, `cli.py`, `server.py`, `zenoh_observer.py`, `scenario.py`,
`fake_observer.py`, `web/src/systems.ts`, `web/src/SystemsList.tsx`, `web/src/InspectPanel.tsx`, `web/src/facts.ts`,
`web/src/settings.ts` and `web/promo/redact.ts`. From the tag `docs-history`: the note
`docs/research/archive/landscape/ros_graph_debugger.md` and the headings and host lines of
`docs/research/landscape.md`.

Ran: my own replay of the client's name parser (`M/rclshark_smi/rclshark_smi.py:135`) on sample text; my own key
count over `dds.json`, values masked.

Not checked:

- Nothing of rclshark was run, built, installed or imported. Every "deduced" above is untested.
- rclshark2, `rclshark-bridge`, `rclshark-web`, the Zenn article, the project page and the DockerHub image.
- The history of both repositories: the clones hold one commit each.
- The other README images and the `.pptx` file.
- The RTPS parameter ids for locators, the meaning of `@N` in `__NetworkAddresses`, and how Cyclone joins several
  addresses in that property.
- Whether a Fast DDS process on Humble really yields `HOSTS 0` in a scan today.
- Any second host: every roslurk fact above comes from one machine.
