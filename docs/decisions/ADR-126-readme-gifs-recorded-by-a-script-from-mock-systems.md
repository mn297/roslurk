# ADR-126: A script records the README's GIFs from the mock systems, behind a privacy filter

## Status
Proposed: a builder's ruling, open for the owner. Its ruling on the GIFs' URLs is replaced by
[ADR-127](ADR-127-readme-images-by-path-full-urls-in-the-package.md). Its ruling on one dark colour scheme is replaced
by [ADR-141](ADR-141-light-readme-gifs-and-a-dark-set.md): the README shows a light set, with a dark set beside it.
On the owner's request of 2026-12-01 the `graph` scene adds a fourth thing, a camera: a CSS transform on the page's
root that shows the whole page and then moves in on its parts (the Design of R990 in
[SPEC-cli.md](../../spec/SPEC-cli.md)).

## Date
2026-11-30

## Context
The README described the page in words only. The owner asked for promotional GIFs that show the graph, the rates,
the inspect panel, search, the doctor, the timeline, the scan and the command line, each as a short story with a big
caption per step.

Three things constrain how such GIFs are made.

- The page changes. The systems list is being rebuilt, so a GIF made by hand is stale within days.
- The page shows facts about the machine it runs on: its host name, the path of each local executable, its network
  interfaces and addresses. A scan on the builder's machine also hears real systems on the LAN. The repository is
  about to go public.
- A GIF that shows something roslurk does not do is worse than no GIF.

Decided by: the builder, on the owner's request.

## Decision
- **A script records every GIF.** `pixi run -e demo promo [SCENE ...]` starts the mock systems of
  `tools/demo_systems.py` and `roslurk serve`, runs one Playwright scene per GIF on the real page, stops what it
  started and writes `docs/media/SCENE.gif`. No frame is drawn or edited by hand. The terminal GIF replays the text
  that the real commands printed, in a page that looks like a terminal.
- **The recorder adds three things to the page, and nothing else:** a caption bar under the page, a mouse pointer
  with a ripple on a click, and the privacy filter below. The page's root ends above the bar, so the bar covers
  nothing.
- **The frames come from Chrome's screencast as PNG files**, each with the time Chrome painted it, and ffmpeg makes
  the GIF from them with one palette and no dither. Playwright's own video is VP8 at a low bit rate; its noise blurs
  12 px text and makes a GIF several times larger.
- **A privacy filter sits between `serve` and the page.** Every `/api/*` answer and every WebSocket message passes
  through `web/promo/redact.ts`. It replaces this machine's host name, user name, home directory, repository path,
  machine ID, and each network interface name and address with an invented one. It reads the real values when a
  recording starts; no file holds them. After the replacement it looks for each real value once more, and a payload
  that still holds one stops the recording. The terminal GIF passes its text through the same filter. The scan
  that `serve` streams line by line passes a relay in the recorder, which filters each line as it comes, so the
  list fills in the GIF as it does for a user.
- **The filter removes real systems; it invents nothing about roslurk.** From a scan it keeps the tranches, the
  unread domains and the Discovery Servers of the mock domains (41 to 45 by default), and drops every other one. It
  renames interfaces and addresses. It does not add a system, a node, a row or a number, and the counts that the scan
  states about the whole machine, such as `on 233 domains and N interfaces`, stay as the scan gave them. `serve` and
  the terminal's commands run with `ROS_DOMAIN_ID` set to the first mock domain: the scan probes the shell's domain
  from its first moment ([ADR-122](ADR-122-quick-look-at-the-shells-domain.md)), and unset that is domain 0.
- **The README links each GIF by an absolute URL**,
  `https://raw.githubusercontent.com/mn297/roslurk/main/docs/media/SCENE.gif`, since PyPI renders the same README and
  resolves no relative path. A fast test checks that each such URL names a file in the tree.
- **One colour scheme, dark, for the whole set.** A lit line, a doctor's bar and a stale card stand out most on the
  dark page, and a dark GIF reads on GitHub's light and dark themes alike.

## Alternatives Considered
### Record the fake source of the browser tests
`serve --source fake:FILE` needs no ROS and no filter. Rejected: the GIFs would show five invented nodes, no scan, no
vendor mix and no `kill -9`. The mock systems are real `rclpy` nodes on real DDS domains, so every frame is what a
user sees on a real system.

### Filter in `serve`, or run `serve` with invented interfaces as `web/e2e/serve.py` does
Rejected: the scan must bind the real interfaces to hear anything, and a redaction switch in the product is one more
thing to keep right. The filter belongs to the recorder.

### Blur or crop the frames after the recording
Rejected: an edited frame is no longer the page, and a blur that misses one frame leaks.

### Screenshots in place of GIFs
`docs/shots/` already holds screenshots of the fake source. They cannot show a click, a rate that counts or a node
that dies.

## Consequences
- A change of the page needs `pixi run -e demo promo` again, about one minute per GIF. The scenes use the selectors
  of the browser tests, so a renamed `data-testid` stops a scene with a clear error and no GIF is written.
- The GIFs add about 12 MB to the repository, and each new recording adds its size again to the history. The public
  repository gets one commit per release (ADR-119), so its history grows once per release.
- The GIFs are in the source archive only if its allow-list names `docs/media/`; it does not, so PyPI shows them from
  GitHub and a reader offline sees the alt text.
- The filter knows the facts it was told to look for. A new place where the page shows a machine fact of another kind
  needs a new rule and a look at the frames. The builder looked at the frames of each GIF of this recording.
- The recorder needs installed Chrome and the `demo` environment with ffmpeg. It is not in CI.
