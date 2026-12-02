# Polish: look, fonts, demo network, Wireshark table

Written 2026-12-01 on `release` at `9c53ee8`. This note is a design, not a spec: nothing here has a spec id or a
task yet. To build a part, write its spec rows and its ADR first, then its task in [todo.md](../../tasks/todo.md).

## Ruled by the owner on 2026-12-01

| Question | Ruling |
|---|---|
| A click on a timeline mark | It shows that mark's own snapshot: "we click a snapshot we see the snapshot". Being built now; it supersedes the mark-click half of R815. |
| The demo's source | A fake scenario shaped like the `amr` mock robot, not a recording. |
| Where the demo shows | In the page of a plain `roslurk serve`, with no flag. Nobody may take it for a live system. |
| Wireshark ideas for the table | All four: field filters, a filter from a cell, keyboard rows, row colours by state. Also: a click on the sorted column swaps the direction. |
| Fonts | A setting in the page with a few good fonts. Its default is the font the owner picks in the look lab. |

Being built now, outside this note: the topic table on by default, its filter field, its draggable height, and a
theme switch in the top bar.

## 1. The look lab: the owner's picks

The look is a set of visual choices, so the owner picks each one on real data, one tick box at a time. The lab is
the real page with a panel of tick boxes added. It changed no file of the page: each tick set a class or a CSS
variable on `<html>`. The lab was a development overlay (`web/lab/`, served by a second vite config) and was deleted
once the picks were built; a later round on the look of atproto.com was dropped by the owner.

What it asks:

| Group | Choices |
|---|---|
| Theme | Seven grounds, one shown at a time: light cool (today), light neutral, paper, sepia, dark slate (today), dark near black (Rerun-like), sequoia. A `keep` box on each: tick about three for the switch |
| Accent | The theme's own, blue, teal, violet, amber, rust, ink |
| UI font | system-ui (today), Inter, IBM Plex Sans |
| Mono font | ui-monospace (today), JetBrains Mono, IBM Plex Mono |
| UI size, corners | 12 or 13 px; 4 px, 2 px or square |
| Type | mono everywhere, digits of one width, small capital headings |
| Surfaces | ghost buttons, card title on a strip of its colour, flat panels, calmer process colours, thin scrollbars, a focus ring, a wordmark, thin timeline marks |
| Topic table | dense rows, zebra, row ground by state, column lines, header bar, UI font in the table |

The text box at the bottom of the panel lists the choices. `copy my choices` copies it; paste it back.

**The owner's picks (2026-12-01).**

| Group | Pick |
|---|---|
| Themes kept | light neutral, sepia, dark near black, sequoia. With `system`, the switch has five values; there is no `paper` |
| Accent | each theme's own |
| Fonts | UI font Inter, mono font the machine's own; with `mono everywhere` and `UI font in the table` both ticked. So the owner saw: every text in the machine's mono font, and only the table's rows in Inter. The owner confirmed the picks as pasted |
| UI size, corners | 13 px; 4 px as today |
| Fixed look | small capital headings, card title on a strip of its colour, dense rows, zebra, row ground by state, header bar, digits of one width |
| Not ticked | ghost buttons, flat panels, calmer process colours, thin scrollbars, the focus ring, the wordmark, thin timeline marks, column lines |

What the picks change below: no mono font ships, so `CHAR_PX` stays one value and the layout key does not change.
Only Inter ships (72 KB). The doctor panel's heading overlaps its counts when the panels use a mono font; the
build must fix that heading.

Limits of the lab:

- The palette values are first passes. "Rerun-like" means near black with neutral greys; no value is copied from
  Rerun.
- The ten process colours were checked for colour-blind separation on today's two grounds only. Each kept theme
  needs that check on its own ground before it ships.
- `Row ground by state` knows `loose` and `bus` only. The built one also needs `silent` and the doctor's severity.
- The cards keep today's width. See the font section.

## 2. Fonts as a setting

**Shape.** One setting, `font`, with pairs, not two free lists: a pair always fits together, and the owner asked
for a few.

| Value | UI text | Names, cards, table |
|---|---|---|
| `system` | system-ui | ui-monospace |
| `inter` | Inter | JetBrains Mono |
| `plex` | IBM Plex Sans | IBM Plex Mono |
| `mono` | JetBrains Mono | JetBrains Mono |

The default is the pair of the owner's lab pick. Drop a row the owner does not want.

**What it costs.** ADR-128 left JetBrains Mono out of the page for three reasons. Each has an answer:

- *The wheel.* The latin files at weights 400, 600 and 700 are 72 KB for Inter, 65 KB for JetBrains Mono, 70 KB
  for IBM Plex Sans and 45 KB for IBM Plex Mono: 252 KB for all four. ROS names are ASCII, so the latin subset
  covers every name; other text in a message falls back to the machine's font.
- *The notices.* All four are under the SIL Open Font License 1.1. Their licence texts go where the npm notices go.
- *The text widths.* The card layout sizes text at `CHAR_PX = 6.82` px a character
  ([cardGeometry.ts:15](../../web/src/cardGeometry.ts)), which is 0.62 em at 11 px. JetBrains Mono and IBM Plex
  Mono advance 0.60 em, 6.6 px at 11 px. So `CHAR_PX` becomes a value per font, and the font joins the layout key.
  A shipped font also makes the width exact: today `ui-monospace` is whatever the machine has. Not checked: which
  font the 6.82 was measured on.

**Also needed.** `styles.css` names its font stacks in about 25 rules. Two variables, `--font-ui` and `--font-mono`,
replace them; the setting then sets two variables.

**Gain for the GIFs.** ADR-128 notes that the page in the GIFs shows the recording machine's fonts. With a shipped
default font, the GIFs and every user's page show the same face.

## 3. Themes

The switch being built gives `system`, `light`, `dark` and `paper`, with `paper` as a first pass. After the lab:

1. Replace the palette of each kept theme with the lab's values, tuned.
2. Run the colour-blind check of the ten process colours on each new ground.
3. Name the themes by what they are (`paper`, `sequoia`), not by number.

The single ticks of the lab (corners, ghost buttons, dense rows and so on) become the one fixed look, not settings:
the page has many settings already, and a look made of twelve switches is no look. The exception is a tick the owner
wants to keep as a switch.

## 4. The demo network

**What a person sees.** Plain `roslurk serve` shows the systems list. Under the scanned rows it has one more row:

```
demo    mock AMR, not a live system        [demo]
```

The scan never fills this row and the page never opens it by itself. A fresh page with an empty view still moves to
the busiest *scanned* system (R1044); the demo is not a candidate. While the demo is open, the status bar reads
`demo` where the address goes, with a `not a live system` mark in the colour of `connecting`, and every process
runs on the host `demo-host`.

**How it works.** The fake source already does everything the page needs: `serve --source fake:FILE` plays a
scenario's frames on a clock, loops it (`loop_seconds`), ends a process at a second (`ended`), names programs
(`programs`) and plays message samples at a rate (`taps`) ([fake_observer.py](../../src/roslurk/fake_observer.py)).
So rates tick, a click shows messages, the doctor has findings and the timeline has marks. The new parts:

1. An address word, `demo`, beside the DDS forms. The server's `opener` builds a `FakeObserver` on the bundled
   scenario for it and a DDS observer for any other address ([cli.py:706-710](../../src/roslurk/cli.py)).
2. The scenario and its sample files as package data, as `ros_msgs.json.gz` is today.
3. The row and the mark in the page.

The demo opens no DDS participant, so "observe only" holds with no new rule.

**The scenario.** One source of truth: a tool writes it from the `amr` table of
[demo_systems.py](../../tools/demo_systems.py), so the demo and the mock network keep the same node names, topic
names, types, QoS and rates. A sample file per scripted topic comes from one capture of the running mock `amr`.
The story it plays, on a loop of about 90 s:

| Second | Event | What it shows off |
|---|---|---|
| 0 | The full AMR: lidar, IMU, wheel base, state estimation, the Nav2 servers | The graph, rates, messages on click |
| 0 | One reliable reader on a best-effort writer; one topic with no reader | Two doctor findings |
| 40 | The lidar driver's process ends and stays announced | A stale mark, a `silent` topic, the timeline |
| 60 | The lidar driver comes back | A second mark to click |

**Open points.** How large the sample files are (a `LaserScan` and an `Image` can be large; the demo may script
small types only). Whether `roslurk ls --on demo` and the other commands take the word too: cheap, and it gives the
README a command that works with no robot.

This answers `bundled-recording` in [wishlist.md](../../tasks/wishlist.md) with a scenario instead of a recording:
a recording holds graphs only, so a click would show no message and no rate.

## 5. The topic table, after Wireshark

Wireshark's packet list earns its place by five habits: one filter line that says what you see, a count of shown
against all, rows you walk with the keyboard while the detail follows, colour that sorts rows before you read them,
and a filter you build by pointing at a value. The table takes them in this order; each step works alone.

| Step | What | Notes |
|---|---|---|
| 1 | A click on the sorted column swaps its direction | Today a column has one fixed direction (`MOST_FIRST`, [TopicTable.tsx](../../web/src/TopicTable.tsx)). A setting `tableDir`; a click on another column sorts by it in its natural direction |
| 2 | Keyboard rows | Up and down move the selection, Home and End jump; the graph and the right panel follow. Left and right stay with the timeline |
| 3 | Row ground by state | `loose`, `silent` and the doctor's severity, faint; a lit row keeps its light. The lab's tick previews it |
| 4 | Field filters | Below |
| 5 | A filter from a cell | A right click on a cell: `filter by this value`, `hide this value`. It writes a term of step 4 into the field |

**The filter language (step 4).** The plain filter being built now stays valid: a bare word is a term.

```
scan                      name or type contains "scan"
type:Image                the type contains "Image"
node:amcl                 a writer or a reader contains "amcl"
state:loose  qos:reliable
writers:0   readers>2   rate<1
-type:Log                 not
doctor:error
```

Terms are joined by "and"; Wireshark's `or` and brackets wait for a real need. The field's ground is green when
the text parses and red when it does not, with the bad term named. The text lives in the URL, so a link gives the
same rows. The parser is one pure function with its tests.

**Not taken from Wireshark.** The bytes pane (the message panel does that job), capture filters (the rate budget
does), profiles, and a second window.

## 6. The GIFs

Ruled by the owner on 2026-12-01, replacing the plan to keep them dark: the README of 0.2.0 shows a light set in
`docs/media/`, and a dark set of the same scenes stays in `docs/media/dark/`
([ADR-141](../decisions/ADR-141-light-readme-gifs-and-a-dark-set.md)).

## Order

1. The owner's lab picks.
2. Fonts as a setting, with the two font variables (it changes the layout key, so it goes first).
3. The kept themes with tuned palettes, and the fixed look.
4. The table steps 1 to 3, then 4 and 5.
5. The demo network.
6. The GIFs, once.
