"""Record the README's GIFs of roslurk on the mock systems, one scene at a time, light or dark.

Run it as `pixi run -e demo promo`, or `pixi run -e demo promo graph cli` for some scenes; `--list` prints the
scenes. `--theme light`, the default, writes the set the README shows into `docs/media/`; `--theme dark` writes the
same scenes into `docs/media/dark/`. The task runs `python -m tools.promo` from the repository root. For each scene it starts the mock systems of `tools/demo_systems.py` and, for a scene of the page,
`roslurk serve`. Then Playwright runs the scene of that name in `web/promo/scenes.spec.ts`, which drives the real
page and saves each frame Chrome paints. It stops what it started, and ffmpeg makes `docs/media/NAME.gif` from the
frames. The frames and one contact sheet per GIF stay in `build/promo/`, which git ignores, apart per theme.

The scenes filter everything that names this machine out of the frames; `web/promo/redact.ts` holds that filter.
"""

import argparse
import fcntl
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.request
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from tools.demo_systems import BASE_DOMAIN, SERVER_PORT, SHELL, systems

ROOT = Path(__file__).resolve().parent.parent
MEDIA = ROOT / "docs" / "media"
BUILD = ROOT / "build" / "promo"
EVERY = ("amr", "cell", "fleet", "pendant", "hil", "sorter")
THEMES = ("light", "dark")  # the first is the default and the set the README shows
MAX_BYTES = 4_000_000  # the most one GIF may weigh, so the README loads on a slow line
# (frames per second, px wide), tried in order until the GIF fits: the frame rate goes down before the width.
# GitHub draws a README image at most about 840 CSS px wide, so 1600 px gives a 2x screen nearly two px per CSS px.
ENCODINGS = ((12, 1600), (10, 1600), (8, 1600), (8, 1400), (6, 1400))
MAX_LOAD = 8.0  # 1-minute load average; a recording on a busier machine shows a pointer that jumps


@dataclass(frozen=True)
class Scene:
    """One GIF: the mock systems its story needs, and how `roslurk serve` runs for it.

    `on` names the system whose address `serve` opens at once; with None it opens on the systems list. A scene with
    `serve` False shows the command line and gets no server.
    """

    about: str
    names: tuple[str, ...]
    on: str | None = None
    faults: bool = False
    serve: bool = True


SCENES = {
    "graph": Scene("the whole page of a Nav2 robot, then the graph, the topic table and inspect up close", ("amr",),
                   on="amr"),
    "inspect": Scene("a topic's lines, writers, readers, QoS, live rate and live message", ("amr",), on="amr"),
    "search": Scene("search lights topics; the condensed view and the topic table", ("cell",), on="cell"),
    "doctor": Scene("the doctor's findings on three faulty systems, each a click away", ("amr", "cell", "fleet"),
                    faults=True),
    "timeline": Scene("a killed process reads stale, the timeline marks it, the past graph comes back", ("cell",),
                      on="cell"),
    "scan": Scene("the systems list: every way a DDS system is found, and what stays unread", EVERY),
    "cli": Scene("the terminal: scan, a summary and doctor, with their real output", EVERY, faults=True, serve=False),
}


def clean_env() -> dict[str, str]:
    """Give the environment without the shell's DDS variables, so `serve` and `scan` see the mock systems only."""
    return {name: value for name, value in os.environ.items() if name not in SHELL}


@contextmanager
def locked(path: str | None):
    """Hold an exclusive lock on `path` for the block, as `flock PATH COMMAND` does; with None, hold nothing."""
    if path is None:
        yield
        return
    with open(path, "a") as handle:
        print(f"promo: waiting for the lock {path}", flush=True)
        fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def wait_for_calm(limit: float, patience: float) -> None:
    """Wait until the 1-minute load average is under `limit`, at most `patience` s, then go on anyway."""
    deadline = time.monotonic() + patience
    while os.getloadavg()[0] > limit and time.monotonic() < deadline:
        print(f"promo: load average {os.getloadavg()[0]:.1f} is over {limit:g}; waiting", flush=True)
        time.sleep(10)


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def busy_domains(domains: list[int]) -> list[int]:
    """List the domains where a DDS process of this machine already runs, which a recording would show too.

    The first participant of a domain binds the UDP port 7410 + 250 * domain (DDSI-RTPS 2.5, section 9.6.1.1), so a
    domain is busy when that port cannot be bound.
    """
    busy = []
    for domain in domains:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            try:
                probe.bind(("0.0.0.0", 7410 + 250 * domain))
            except OSError:
                busy.append(domain)
    return busy


def stop(children: list[subprocess.Popen]) -> None:
    """Send SIGINT to each child's process group, then SIGKILL to a group that still runs after 15 s.

    A killed node leaves no DDS message behind, and its peers list it until its lease ends. So after a SIGKILL this
    waits 25 s more: the next scene must not open on the last one's nodes.
    """
    for child in children:
        if child.poll() is None:
            os.killpg(child.pid, signal.SIGINT)
    deadline = time.monotonic() + 15
    killed = False
    for child in children:
        try:
            child.wait(max(0.0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            os.killpg(child.pid, signal.SIGKILL)
            child.wait()
            killed = True
    if killed:
        time.sleep(25)


def node_count(port: int) -> int:
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/snapshot", timeout=2) as answer:
        return len(json.load(answer)["nodes"])


def wait_for_graph(port: int, expected: int, timeout: float = 60) -> None:
    """Wait until the snapshot of `serve` holds `expected` nodes, so the scene opens on the whole graph."""
    deadline = time.monotonic() + timeout
    seen = -1
    while time.monotonic() < deadline:
        try:
            seen = node_count(port)
        except (OSError, ValueError, KeyError):
            seen = -1
        if seen >= expected:
            return
        time.sleep(0.5)
    sys.exit(f"promo: serve shows {seen} nodes after {timeout:g} s; the scene needs {expected}")


class SceneFailed(Exception):
    """A Playwright scene that ended with an error; its GIF is not written."""


def media(theme: str) -> Path:
    """Give the folder of one theme's GIFs: `docs/media/` for the README's light set, a subfolder for the other."""
    return MEDIA if theme == THEMES[0] else MEDIA / theme


def record(name: str, scene: Scene, base: int, headed: bool, theme: str) -> Path:
    """Start the scene's systems and server, run its Playwright scene, stop everything, and return the frames folder."""
    frames = BUILD / theme / name / "frames"
    known = systems(scene.faults)
    busy = busy_domains(sorted({base + known[system].offset for system in scene.names}))
    if busy:
        sys.exit(f"promo: a DDS process already runs on domain {', '.join(map(str, busy))}; the frames would show it. "
                 "Stop it, or move the mock systems with --base-domain")
    command = [sys.executable, str(ROOT / "tools" / "demo_systems.py"), *scene.names, "--base-domain", str(base)]
    env = clean_env()
    frames.parent.mkdir(parents=True, exist_ok=True)
    # The nodes of a faulty system warn about each other on standard error; the log keeps that off the terminal.
    log = open(frames.parent / "systems.log", "w")
    children = [subprocess.Popen(command + (["--faults"] if scene.faults else []), env=env, cwd=ROOT,
                                 stdout=log, stderr=log, start_new_session=True)]
    scene_env = env | {
        "PROMO_FRAMES": str(frames),
        "PROMO_DOMAINS": ",".join(str(base + offset) for offset in sorted({s.offset for s in known.values()})),
        "PROMO_SERVER_PORT": str(SERVER_PORT),
        "PROMO_BASE_DOMAIN": str(base),
        "PROMO_THEME": theme,
        # `roslurk scan` probes the shell's domain from its first moment; unset, that is domain 0, where a real
        # system may run.
        "ROS_DOMAIN_ID": str(base),
        "PROMO_FONTS": f"{sys.prefix}/fonts",  # where conda-forge's font-jetbrains-mono puts its files
        "PROMO_PATHS": f"{sys.prefix}=/opt/ros/jazzy:{ROOT}=/opt/roslurk",
    }
    try:
        time.sleep(6)  # the nodes announce themselves; `scan` reads the socket table once, at its start
        if scene.serve:
            port = free_port()
            serve = [sys.executable, "-m", "roslurk.cli", "serve", "--port", str(port)]
            if scene.on is not None:
                serve += ["--on", known[scene.on].address(base)]
            # `serve` gets the scene's `ROS_DOMAIN_ID`: its systems list shows the shell's address as its first row.
            children.append(subprocess.Popen(serve, env=scene_env, cwd=ROOT, start_new_session=True))
            if scene.on is not None:
                nodes = {node.full_name for process in known[scene.on].processes for node in process.nodes}
                wait_for_graph(port, len(nodes))
            else:
                time.sleep(3)
            scene_env["PROMO_URL"] = f"http://127.0.0.1:{port}/"
        if children[0].poll() is not None:
            sys.exit("promo: the mock systems ended before the scene began")
        # Playwright matches `-g` against the file name and the test's title, joined by a space.
        playwright = ["npx", "playwright", "test", "-c", "promo/playwright.config.ts", "-g", rf"\s{name}$"]
        done = subprocess.run(playwright + (["--headed"] if headed else []), cwd=ROOT / "web", env=scene_env)
        if done.returncode != 0:
            raise SceneFailed(name)
    finally:
        stop(children[::-1])
        log.close()
    return frames


def encode(frames: Path, gif: Path) -> tuple[int, int]:
    """Make the GIF from the frames with the first encoding of `ENCODINGS` that fits `MAX_BYTES`; return that encoding."""
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        sys.exit("promo: no ffmpeg on PATH; run it as `pixi run -e demo promo`")
    gif.parent.mkdir(parents=True, exist_ok=True)
    for fps, width in ENCODINGS:
        # One palette for the whole GIF from the pixels that change, and no dither: the page is flat colour and text.
        graph = (f"fps={fps},scale={width}:-1:flags=lanczos,split[a][b];[a]palettegen=stats_mode=diff[p];"
                 "[b][p]paletteuse=dither=none:diff_mode=rectangle")
        subprocess.run([ffmpeg, "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i",
                        str(frames / "frames.txt"), "-vf", graph, "-loop", "0", str(gif)], check=True)
        if gif.stat().st_size <= MAX_BYTES:
            return fps, width
    sys.exit(f"promo: {gif.name} is {gif.stat().st_size} bytes with every encoding; shorten the scene")


def probe(gif: Path) -> tuple[float, str]:
    """Read the GIF's length in seconds and its size as `WxH` with ffprobe."""
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-count_packets", "-select_streams", "v:0", "-show_entries",
         "stream=width,height:format=duration", "-of", "json", str(gif)], check=True, capture_output=True, text=True)
    facts = json.loads(out.stdout)
    stream = facts["streams"][0]
    return float(facts["format"]["duration"]), f"{stream['width']}x{stream['height']}"


def contact_sheet(gif: Path, seconds: float, theme: str) -> Path:
    """Tile nine frames of the GIF, evenly spaced, into one PNG beside the frames, to check a recording by eye."""
    sheet = BUILD / "sheets" / theme / f"{gif.stem}.png"
    sheet.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(gif), "-vf",
                    f"fps=9/{seconds:.3f},scale=640:-1,tile=3x3", "-frames:v", "1", str(sheet)], check=True)
    return sheet


def arguments() -> argparse.ArgumentParser:
    """Build the parser of the recorder's command line."""
    parser = argparse.ArgumentParser(description="Record the README's GIFs of roslurk on the mock systems.")
    parser.add_argument("names", nargs="*", metavar="SCENE", help=f"which scenes; all by default: {', '.join(SCENES)}")
    parser.add_argument("--list", action="store_true", help="print the scenes and record nothing")
    parser.add_argument("--base-domain", type=int, default=BASE_DOMAIN, help=f"the first DDS domain ({BASE_DOMAIN})")
    parser.add_argument("--lock", metavar="FILE", help="hold an exclusive lock on FILE while a scene's systems run")
    parser.add_argument("--headed", action="store_true", help="show the browser while it records")
    parser.add_argument("--max-load", type=float, default=MAX_LOAD, metavar="N",
                        help=f"before each scene, wait up to 5 min for a 1-minute load average under N ({MAX_LOAD:g})")
    parser.add_argument("--encode-only", action="store_true", help="make the GIFs again from the frames of the last run")
    parser.add_argument("--theme", choices=THEMES, default=THEMES[0],
                        help="the page's theme: light writes the README's set into docs/media/, dark into "
                             "docs/media/dark/ (light)")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = arguments()
    args = parser.parse_args(argv)
    unknown = [name for name in args.names if name not in SCENES]
    if unknown:
        parser.error(f"no scene named {unknown[0]}; the scenes are {', '.join(SCENES)}")
    if args.list:
        print("\n".join(f"{name:9} {scene.about}" for name, scene in SCENES.items()))
        return 0
    failed = []
    for name in args.names or SCENES:
        scene = SCENES[name]
        frames = BUILD / args.theme / name / "frames"
        if not args.encode_only:
            wait_for_calm(args.max_load, patience=300)
            try:
                with locked(args.lock):
                    frames = record(name, scene, args.base_domain, args.headed, args.theme)
            except SceneFailed:
                print(f"promo: the scene {name} failed; its GIF stays as it was", flush=True)
                failed.append(name)
                continue
        gif = media(args.theme) / f"{name}.gif"
        fps, width = encode(frames, gif)
        seconds, pixels = probe(gif)
        sheet = contact_sheet(gif, seconds, args.theme)
        print(f"promo: {gif.relative_to(ROOT)}  {seconds:.1f} s  {pixels}  {gif.stat().st_size} bytes  {fps} fps  "
              f"sheet {sheet.relative_to(ROOT)}", flush=True)
    if failed:
        print(f"promo: failed: {', '.join(failed)}", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
