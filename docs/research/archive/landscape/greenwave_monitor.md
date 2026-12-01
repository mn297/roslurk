# greenwave_monitor: code notes

Read on 2026-11-23, from the code in `third_party/greenwave_monitor/` (HEAD `525a73b`). Nothing was built or run.
[../cli-use-cases.md](../../cli-use-cases.md) (section "Reference: greenwave_monitor", line 332) holds the README-level
view. This file adds only what the code shows.

Short names for paths in this file:

- `HPP` = `third_party/greenwave_monitor/greenwave_monitor/include/greenwave_diagnostics.hpp`
- `CPP` = `third_party/greenwave_monitor/greenwave_monitor/src/greenwave_monitor.cpp`
- `TEST` = `third_party/greenwave_monitor/greenwave_monitor/test/`

Cites are `HPP:line`, `CPP:line` or `TEST/file:line`. Any other path that does not start with `third_party/` is
relative to `third_party/greenwave_monitor/`, and `ncurses_frontend.py`, `ui_adaptor.py` and `hz.launch.py` sit
under `third_party/greenwave_monitor/greenwave_monitor/` (`greenwave_monitor/` for the Python package, `launch/`
for the launch file).

## 1. What it is

A ROS 2 node (C++17, `rclcpp`) that subscribes to the topics you name. It measures rate and latency per topic. It
publishes one `DiagnosticStatus` per topic on `/diagnostics` once per second. It also ships a header-only C++ library
(`HPP`) so a producer can publish the same diagnostics itself, and an `ncurses` dashboard written in Python (`rclpy`).

Activity (`git -C third_party/greenwave_monitor log`):

| Fact | Value |
|---|---|
| First commit | `bace6d8`, 2025-09-23, Sean Gillen |
| Last commit | `525a73b`, 2026-09-08, "Add ROS 2 Lyrical support (#40)", Blake McHale |
| Commits | 29 |
| Authors | Sean Gillen 17, bmchalenv 9, Blake McHale 2, RobbieG15 1 |
| Tags | `0.1.0`, `1.0.0` (package version 1.0.0, `greenwave_monitor/package.xml:24`) |

The last commit is about 11 weeks old at the read date. A small project with two main authors. All of it is NVIDIA
(`HPP:2`).

## 2. Features

| Feature | Where |
|---|---|
| Generic (type-agnostic) subscription per topic, raw serialized bytes | `CPP:373-380` |
| Type found from the graph: first publisher's type, with retries | `CPP:139-153`, `CPP:365-372` |
| Receive-time rate (`frame_rate_node`) and header-stamp rate (`frame_rate_msg`) | `HPP:413-421`, `HPP:200-206` |
| Latency: node clock minus header stamp | `HPP:208-218` |
| Expected-rate check, three kinds (jitter, window, increasing) | `HPP:482-578` |
| Time-check presets (four) | `HPP:51-57`, `HPP:93-133` |
| `/diagnostics` publish at 1 Hz, STALE detection | `CPP:99-100`, `CPP:163-179`, `HPP:228-315` |
| Service `manage_topic` (add or remove a topic) | `CPP:124-129`, `CPP:194-203`, `greenwave_monitor_interfaces/srv/ManageTopic.srv:19-20` |
| Service `set_expected_frequency` (set, clear, add if missing) | `CPP:131-136`, `CPP:205-253` |
| Start-up config from YAML parameters | `CPP:466-555`, `greenwave_monitor/config/example.yaml:20-42` |
| Skip topics that another node already diagnoses (NITROS) | `CPP:105-108`, `CPP:181-192`, `CPP:343-355` |
| Inline library: any node calls `updateDiagnostics` and `publishDiagnostics` | `docs/DESIGN_AND_IMPLEMENTATION.md:60-112` |
| `ncurses` dashboard (list, add, remove, set rate) | `greenwave_monitor/greenwave_monitor/ncurses_frontend.py:41-509`, `greenwave_monitor/scripts/ncurses_dashboard:20-132` |
| `ros2 topic hz` mode by launch file | `greenwave_monitor/launch/hz.launch.py:24-38` |

The paths without a prefix above sit under `third_party/greenwave_monitor/`.

## 3. Data path

**Graph.** The monitor does not build a graph. It asks the ROS graph API for one thing: the publishers of one topic
(`get_publishers_info_by_topic`, `CPP:143`). It takes `publishers[0].topic_type()` (`CPP:145`). A topic with two types
on it gets the first type only, with no warning. A topic with no publisher fails after the retries
(`CPP:365-370`). The dashboard lists topics with `get_topic_names_and_types()` every 5 s and hides names ending
`/nitros` (`ncurses_frontend.py:69`, `ncurses_frontend.py:77-84`).

**Subscription.** `create_generic_subscription(topic, type, QoS(KeepLast(10), rmw_qos_profile_sensor_data), cb)`
(`CPP:373-380`). The callback gets a `SerializedMessage`. Nothing is decoded. `rmw_qos_profile_sensor_data` is best
effort and volatile (my reading of the rclcpp profile, not shown in this repo), so it matches both reliable and best
effort writers. It cannot receive transient-local history.

**Header stamp, read from raw bytes.** `GetTimestampFromSerializedMessage` copies bytes 4 to 7 as `int32` seconds and
bytes 8 to 11 as `uint32` nanoseconds (`CPP:444-456`). Bytes 0 to 3 are the CDR encapsulation header (CDR is the
byte encoding DDS uses). The code assumes three things: the message starts with a `std_msgs/Header`, the host and the
data are little-endian, and nothing in front of the stamp. The source says so at `CPP:434`. It reads no endianness
flag.

**Which types have a header.** A hard-coded table of 40 type names, 29 of them marked as having a header (`CPP:270-322`). An unknown type counts as
"no header" and logs one warning (`CPP:324-336`). The doc admits this (`docs/DESIGN_AND_IMPLEMENTATION.md:160-161`,
`docs/DESIGN_AND_IMPLEMENTATION.md:253`).

**Budget.** Not found. No cap on topic count, message rate or bytes in `CPP`, `HPP`, the services or the dashboard
(a grep for limit, budget, bandwidth and cap found nothing). Every named topic gets a full-payload reader. The README
claims only "more performant" than `ros2 topic hz` (`README.md:8`, no measurement).

**What it adds to the network.**

- One ROS node, so one DDS participant (the RMW layer makes it).
- One reader per monitored topic (`CPP:373`), plus one reader on `/diagnostics` (`CPP:105-108`).
- One writer on `/diagnostics` per monitored topic, because each `GreenwaveDiagnostics` object makes its own
  publisher (`HPP:183-185`). Default reliable QoS, depth 10.
- Two services (`CPP:124-136`) and the node's parameters.
- The monitor reads full payloads. Its cost grows with message size and rate.

## 4. Design

### 4.1 Update push

- **Per message:** the subscription callback calls `updateDiagnostics(stamp_ns)` (`CPP:155-161`). It runs under a
  mutex (`HPP:191`).
- **Per second:** a wall timer calls `publishDiagnostics()` for every topic (`CPP:99-100`, `CPP:169-170`). The monitor
  also logs rate and latency of every topic to the console each second (`CPP:171-177`).
- **STALE:** `outdated_msg_` starts true (`HPP:470`). `updateDiagnostics` clears it (`HPP:224`). `publishDiagnostics`
  sets it again after each publish (`HPP:314`). If no message came in the last second, the next publish sends
  level STALE, message `DIAGNOSTICS STALE`, and an empty value list (`HPP:236-239`). Consequence (my reading): a topic
  slower than 1 Hz flips to STALE between messages.
- **Dashboard:** the Python `GreenwaveUiAdaptor` subscribes to `/diagnostics` (depth 100) and keeps one record per
  topic (`greenwave_monitor/greenwave_monitor/ui_adaptor.py:121-126`, `ui_adaptor.py:166-185`). Frontends read the
  dictionary, not the stream (`docs/DESIGN_AND_IMPLEMENTATION.md:58`).

### 4.2 Rate and latency algorithm (task 1)

Two series per topic: "node time" (the receive time on the node's clock) and "message time" (the header stamp)
(`HPP:432-453`, `HPP:466-467`). Both use the same code.

1. **Interval.** On each message: `dt = now_us - prev_us` for node time, `stamp_us - prev_stamp_us` for message time
   (`HPP:588-589`). The first message only stores the time (`HPP:584-587`).
2. **Window.** The last 300 intervals (`filter_window_size{300}`, `HPP:85`). It is a count of messages, not a time
   span. A `std::queue` and a running sum (`HPP:386-394`).
3. **Rate.** `rate_hz = 1e6 / (sum_dt_us / n)`, so the mean interval over the window (`HPP:413-421`). It is 0 when
   the sum is 0 (`HPP:415-417`). At 1 Hz the window spans five minutes, so a change shows slowly (my reading).
4. **Always on.** The interval enters the window before the `enabled` test (`HPP:590-595`). Rates exist even with no
   expected rate and with preset `none`.
5. **Headerless topics.** The message-time series is never updated (`HPP:204-206`), so `frame_rate_msg` stays 0.
6. **Latency.** `now_us - header_stamp_us`, divided by 1000, in ms (`HPP:209-214`). `now` is the node clock
   (`clock_->now()`), so with `use_sim_time` it is sim time (`greenwave_monitor/launch/hz.launch.py:29`,
   `hz.launch.py:36-37`). The code subtracts unsigned integers. A stamp in the future wraps to a huge number. Any
   value above 365 days becomes NaN, shown as `N/A` (`HPP:46-48`, `HPP:215-217`, `HPP:274-277`). The doc says the
   stamp must be epoch time, not boot time (`docs/DESIGN_AND_IMPLEMENTATION.md:242-251`).
7. **Jitter stats.** `|dt - expected_dt|` goes into a second window with a running sum and a max that is never reset
   (`HPP:397-411`, `HPP:423-429`).

No percentiles and no histogram. The published values are the mean and the max.

### 4.3 Expected-rate checks (task 2)

How an expected rate is set: `setExpectedDt(hz, tolerance_percent)` (`HPP:332-360`):

```
expected_dt_us = int64(1e6 / hz)                              // HPP:350-351
tolerance_us   = int(expected_dt_us_float * pct / 100)        // HPP:355-357
expected_frequency_ = hz;  tolerance_ = pct                   // HPP:352, 358
```

The service rejects `hz <= 0` and `tolerance < 0` (`CPP:235-245`). The YAML path clamps a negative tolerance to 0
and skips a rate that is 0 or less (`CPP:531-538`, `CPP:545-552`). The YAML default tolerance is 0 (`CPP:524`).
The dashboard prompt defaults to 5 percent (`greenwave_monitor/greenwave_monitor/ncurses_frontend.py:229`). `setExpectedDt` also sets `enabled = true` on
both series (`HPP:335-336`).

Three checks exist. All three run only on message arrival, inside `updateTimeSource` (`HPP:580-603`). A check hit
holds ERROR for 5 s of node-clock time (`kDropWarnTimeoutSeconds = 5`, `HPP:46`).

| Check | Rule | Message on the wire | Where |
|---|---|---|---|
| Jitter ("frame drop") | Hit when `abs(dt - expected_dt_us) > tolerance_us` for one interval. Two-sided: a message that comes early also hits. | `FRAME DROP DETECTED` (message time) or `FRAME DROP DETECTED (NODE TIME)` | `HPP:482-511`, `HPP:397-410`, `HPP:157`, `HPP:170` |
| FPS window | Hit when the window rate is below `expected * max(0, 1 - pct/100)` or above `expected * (1 + pct/100)`. Needs at least one interval. | `FPS OUT OF RANGE` or `FPS OUT OF RANGE (NODE TIME)` | `HPP:538-578`, `HPP:159`, `HPP:172` |
| Increasing | Hit when `current_us <= prev_us`. Equal stamps hit too. Counted in `num_non_increasing`. Needs no expected rate. | `NONINCREASING TIMESTAMP` or `... (NODE TIME)` | `HPP:513-536`, `HPP:158`, `HPP:171` |

Which check runs on which series depends on the preset (`HPP:93-133`):

| Preset | Message-time series | Node-time series |
|---|---|---|
| `header_with_nodetime_fallback` (default, `CPP:76-79`), topic has a header | jitter, increasing | increasing only |
| same preset, headerless topic | not updated | window, increasing |
| `header_only` | jitter, increasing | off |
| `nodetime_only` | off | window, increasing |
| `none` | all checks off. Rates still computed. | same |

The jitter check on node time is always off in every preset (`HPP:100`, `HPP:110`, `HPP:124`), because receive times
jitter too much (comment at `HPP:119-121`). Tests pin the table (`TEST/test_greenwave_diagnostics.cpp:371-450`).

**Levels (task 2).** `ERROR`, `OK` and `STALE` are the ones the code sets in practice.

| Level | Set when | Message | Where |
|---|---|---|---|
| `ERROR` | A check hit in the last 5 s | The hit texts, joined by `", "`. Several can show: `FRAME DROP DETECTED, NONINCREASING TIMESTAMP` (asserted at `TEST/test_greenwave_diagnostics.cpp:218`). | `HPP:506-508`, `HPP:473-480` |
| `OK` | `updateDiagnostics` found no hit | `OK` | `HPP:220-223` |
| `STALE` | No message since the last publish | `DIAGNOSTICS STALE`, empty values | `HPP:236-239` |
| `WARN` | Set at construction, text `UNDEFINED STATE` (`HPP:177-178`) | n/a | likely never on the wire: the first publish runs before any message, so it sends STALE (`outdated_msg_` starts true, `HPP:470`), and each update sets OK or ERROR. The dashboard maps WARN anyway (`ui_adaptor.py:74-75`). Untested. |

**Evidence in the diagnostic (task 2).** The message holds the rule name only. It holds no number. The numbers that
explain a hit (`dt`, `expected`, `tolerance`, `excess`, the window rate and the allowed range) go to DEBUG log lines
on the monitor's console (`HPP:496-501`, `HPP:554-566`), not into the diagnostic. The values list (published only
when not STALE, `HPP:240-293`) holds these keys:

`num_non_increasing_msg`, `num_jitter_outliers_msg`, `num_jitter_outliers_node`, `max_abs_jitter_msg`,
`max_abs_jitter_node`, `mean_abs_jitter_msg`, `mean_abs_jitter_node` (all in us), `frame_rate_msg`, `frame_rate_node`,
`current_delay_from_realtime_ms`, `total_dropped_frames`, `expected_frequency`, `tolerance`.

Quirks found (each from the lines cited):

- `total_dropped_frames` is `msg_ts_series_.window.outlier_count` (`HPP:285`). It is the jitter-outlier count, not a
  count of lost messages. It is cumulative, and `clearExpectedDt` does not reset it (`HPP:362-373`).
- Outliers are counted even when the jitter check is off for that series (`HPP:490` runs before the `check_fps_jitter`
  test at `HPP:491`). The series must still be `enabled`.
- With tolerance 0 (the YAML default), the jitter check hits on any deviation of 1 us or more. Integer truncation of
  `expected_dt_us` (`HPP:350-351`) can make a perfect publisher hit.
- A topic that stops sending gets no check (checks run per message). It shows STALE, and an ERROR is hidden.
- `topic_callback` reads `greenwave_diagnostics_[topic]` with no lock (`CPP:160`), while `remove_topic` erases from the
  same map (`CPP:428`). Likely a race. Untested.

### 4.4 History

None in the tool. It keeps the last 300 intervals and the counters since start. The dashboard keeps the latest
`DiagnosticStatus` per topic and a last-update time (`ui_adaptor.py:49-94`). No time series, no replay, no export.

## 5. Interfaces

| Interface | Detail | Where |
|---|---|---|
| Topic `/diagnostics` | `diagnostic_msgs/DiagnosticArray`, one status per topic, 1 Hz. `name` = topic name, `hardware_id` = `"nvidia"`. The array stamp is time since the monitor started, not wall time (`HPP:297-310`). | `HPP:174-176`, `HPP:228-315` |
| Services | `~/manage_topic` (`topic_name`, `add_topic`), `~/set_expected_frequency` (`topic_name`, `expected_hz`, `tolerance_percent`, `clear_expected`, `add_topic_if_missing`) | `greenwave_monitor_interfaces/srv/ManageTopic.srv:19-24`, `greenwave_monitor_interfaces/srv/SetExpectedFrequency.srv:19-27` |
| Parameters | `gw_monitored_topics`, `gw_time_check_preset`, `gw_frequency_monitored_topics.<topic>.expected_frequency` and `.tolerance` | `CPP:59-61`, `CPP:73-79`, `CPP:520-521` |
| Python API | `GreenwaveUiAdaptor` (subscribe plus two service clients), `UiDiagnosticData` | `ui_adaptor.py:49-285` |
| Terminal UI | `ncurses_dashboard`: list, enter toggles a topic, `f` sets a rate, `c` clears it, `h` hides unmonitored topics. Rows: name, status, rate, latency, expected rate, colour by level. | `greenwave_monitor/scripts/ncurses_dashboard:42-48`, `ncurses_frontend.py:350-363` |
| Web UI | Not found. `r2s_gw` (a Textual terminal UI) is a separate repo and not here (README says, `README.md:65-96`). | |
| CLI with JSON, exit codes | Not found. `ncurses_dashboard` has `--demo`, `--log-dir`, `--hide-unmonitored`. | `greenwave_monitor/scripts/ncurses_dashboard:29-49` |

The key names are a contract with the dashboard. The doc states there is no schema stability guarantee
(`docs/DESIGN_AND_IMPLEMENTATION.md:114-124`). The dashboard also parses NITROS names of the form `node/ns/topic`
(`ui_adaptor.py:143-164`; the source calls this "a temporary hack").

## 6. Packaging and tests

**Packaging.** Two `ament_cmake` packages: `greenwave_monitor` and `greenwave_monitor_interfaces`
(`third_party/greenwave_monitor/AGENTS.md:4-5`). Depends on `rclcpp`, `rclpy`, `diagnostic_msgs`, `sensor_msgs`
(`greenwave_monitor/package.xml:34-39`). Build and install: `colcon build`, or apt (README says,
`README.md:26-45`). CI builds Debian packages for six distros nightly (`.github/workflows/debian-packages.yml:29-30`,
`.github/workflows/debian-packages.yml:47-50`). A ROS install of the same distro is required, both to build and to run.

**Tests.**

| Test | What it covers | Live? | Where |
|---|---|---|---|
| gtest `test_greenwave_diagnostics` | rate (exact 100 Hz), latency (within 1 ms), publish and receive over `/diagnostics`, a forced drop and non-increasing stamp, presets | Yes: a real `rclcpp` node, no separate process | `TEST/test_greenwave_diagnostics.cpp:65-125`, `:128-280`, `:323-450` |
| launch test, presets | five cases: monitor plus demo publisher, checks the level on `/diagnostics` (for example 40 Hz against an expected 100 Hz at 30 percent gives ERROR and `FPS OUT OF RANGE (NODE TIME)`) | Yes | `TEST/test_greenwave_monitor_preset.py:47-53`, `:155-189` |
| launch test, monitor | rate by message type, add and remove one and many topics, YAML load, refuse NITROS-diagnosed topics | Yes | `TEST/test_greenwave_monitor.py:230-312`, `:420-456` |
| launch test, integration | adaptor and services against 3 test publishers plus 2 more | Yes | `TEST/test_topic_monitoring_integration.py:95-110` |
| lint, argparse | flake8, pep257, copyright, dashboard args | No | `greenwave_monitor/CMakeLists.txt:117-143` |

CI runs on pull requests for six ROS distros with `ROS_LOCALHOST_ONLY=1` (`.github/workflows/ros-tests.yml:25-26`,
`.github/workflows/ros-tests.yml:51-62`). The tests monitor at most 3 to 5 topics. No test of 100 topics, no test of
load. The README states no topic count.

## 7. Licence

Apache-2.0. `third_party/greenwave_monitor/LICENSE` is the standard text (202 lines). The source headers say
`SPDX-License-Identifier: Apache-2.0` and "Copyright (c) 2025-2026 NVIDIA CORPORATION & AFFILIATES"
(`HPP:1-16`, `greenwave_monitor/package.xml:27`). The files without that header are docs and config
(`README.md`, `AGENTS.md`, `Contributing.md`, `ament_code_style.cfg`, `.gitignore`, two CHANGELOGs). No header that
differs from Apache-2.0 was found. Apache-2.0 allows copying with the licence text, the notice, and a mark on changed
files. roslurk has not picked its own licence yet (`release` slice), so a copy must wait for that choice.

## 8. roslurk checklist

| Question | greenwave_monitor | Evidence |
|---|---|---|
| Needs a ROS install | Yes | `greenwave_monitor/package.xml:30-39`, `README.md:24-45` |
| Adds a ROS node | Yes: one, named `greenwave_monitor`. The dashboard adds a second (`greenwave_ncurses_frontend`). | `CPP:66`, `ncurses_frontend.py:46` |
| Adds a DDS participant | Yes: one per node, through the RMW layer | `CPP:66` |
| Sees more than one domain | No: one domain, from the environment | no domain code found |
| Finds domains by itself | No | no scan code found |
| Decodes messages | No full decode. It reads 12 raw bytes of a header, for 40 known types only. | `CPP:444-456`, `CPP:270-322` |
| A rate budget | No | no cap found (section 3) |
| CLI with JSON and exit codes | No: a `ros2 launch` mode, a `ncurses` UI, and ROS services. No JSON, no exit code. | `greenwave_monitor/scripts/ncurses_dashboard:29-49` |
| A stated, tested topic count | No. Tests use 3 to 5 topics. | `TEST/test_topic_monitoring_integration.py:95-110` |
| Publishes | Yes: `/diagnostics`, plus two services | `HPP:183-185`, `CPP:124-136` |

## 9. Ideas for roslurk

| # | Idea | Verdict | Slice | Reason and cite |
|---|---|---|---|---|
| 1 | **Doctor rule shape: rule name, threshold, severity, hold time.** Each rule gets a stable text (`FPS OUT OF RANGE`), a severity (`OK`, `ERROR`, `STALE`), and the numbers beside it in a values list. Improve on it: put the evidence (dt, expected, window rate, allowed range) in the finding, not only in a debug log. | learn | `doctor` | greenwave keeps the numbers off the wire (`HPP:496-501`, `HPP:554-566`) and the message is the rule name only (`HPP:506-508`). roslurk's `doctor` exit code wants the evidence in the row. |
| 2 | **Expected rate as a window check, not a per-message check.** Use mean interval over a count window, with `[expected*(1-pct), expected*(1+pct)]` as the range. Keep jitter (per-interval deviation) separate and off for receive time. | reimplement | later rates slice (after `doctor`) | `HPP:538-578`, `HPP:119-121`. Needs a decoder for header stamps for the message-time series, so only the receive-time series is free for roslurk. The expected rate is a user input, so `doctor` cannot know it without a config. Not a `doctor` rule in the first cut. |
| 3 | **STALE as "no message since the last publish".** A topic that has a writer but no message in the last interval. For roslurk: a topic in view with a live writer and zero received messages over a window. | reimplement | `inspect` rates now, then `doctor` | `HPP:236-239`, `HPP:470`. Caveat: slower than 1 Hz flips to STALE (my reading), so use a window sized from the topic's last known period. ADR-055 already counts a new topic as 0 msg/s until measured. |
| 4 | **Read greenwave's `/diagnostics` instead of subscribing to the topic.** If `/diagnostics` is on the graph and carries a status named like the clicked topic, show its `frame_rate_*`, `expected_frequency` and level, at no extra load on the watched topic. | absorb | `inspect` follow-up or `timeline` | The monitor does the same for itself (`CPP:181-192`). roslurk would still subscribe to one named topic (`/diagnostics`), which ADR-052 allows only if the page names it. A decoder for `DiagnosticArray` is needed. Not a conflict, a decision for the owner. |
| 5 | **Warn on a two-type topic.** greenwave takes the first publisher's type and says nothing. roslurk sees every writer's type from discovery. | learn | `doctor` | `CPP:143-145`. Confirms the `doctor` rule "two types on one topic" is a real gap in the field tool. |
| 6 | **Header-stamp latency from raw bytes.** Bytes 4 to 11 of a CDR message after the 4-byte encapsulation header. | skip | none | Fragile: header first, little-endian, 40 types (`CPP:444-456`). roslurk's page already decodes a clicked topic with the type hash (ADR-052). A latency number needs a clock-sync claim (epoch stamp, same clock), which roslurk cannot check. Also, ADR-001 allows the subscription only for rates. |
| 7 | **Count exposed in the UI as "subscribed" and the byte budget.** greenwave has no cap and no UI note. | learn | `inspect` (done) | Confirms ADR-055's budget is an addition over the field tool. No change. |
| 8 | **Do not copy code.** The core is 600 lines of C++ tied to `rclcpp`. | skip | none | ADR-006 (no rclpy), ADR-004 (no copied code from `ros2graph_explorer`; for other repos the licence decides). Apache-2.0 would allow a copy with notice, but the C++ and the `rclcpp` types do not port to a Python Cyclone reader. Copying the table of 40 header-bearing type names (`CPP:270-322`) would be allowed by the licence, but roslurk does not need it. |
| 9 | **Hand-off line stays.** `roslurk ls --type ... --names` gives greenwave its topic list. | learn | `find-and-look` (done) | `cli-use-cases.md:332`. Section 3 shows why: greenwave needs the names up front (`CPP:73-79`), and it cannot find them itself. |
| 10 | **Inline diagnostics beat a monitor subscriber.** The library lets a producer report its own rate at no extra reader. | skip | none | roslurk observes only (ADR-001). It cannot ask a system to adopt a library. Useful only as a data source for idea 4. `docs/DESIGN_AND_IMPLEMENTATION.md:60-62`. |

Conflicts with ADRs:

- Ideas 2 and 3 need subscriptions and stay inside ADR-052 and ADR-055 (only in `serve`, only topics a page names,
  inside the budget). `doctor` is a CLI slice, and the CLI has no subscription (ADR-034). So a rate-based `doctor`
  rule conflicts with ADR-034 and ADR-052 unless the owner amends them. The graph-only `doctor` rules (idea 5) do not.
- Idea 6 would add a decoder to the CLI path. ADR-034 says the CLI has none.
- Idea 8 is bound by ADR-004 and ADR-006.
