"""Command line for roslurk: find the DDS systems in reach, then summarize, list, show, check, dump or serve one graph."""

import argparse
import asyncio
import difflib
import functools
import logging
import os
import shlex
import signal
import sys
import time
import traceback
from collections.abc import Callable, Collection, Iterable, Mapping
from pathlib import Path

from roslurk import host, scan, sources
from roslurk.address import DEMOS, MAX_DOMAIN, Address, format_address, parse_address, zenoh_router
from roslurk.assemble import assemble
from roslurk.changes import OPS, diff, listed
from roslurk.doctor import CHECKS, DEFAULT_CHECKS, SEVERITIES, diagnose
from roslurk.fake_observer import FakeObserver
from roslurk.feed import HISTORY_COUNT, Follower, read_recording, recording_lines, watch_for
from roslurk.follow import batches, settle, wait_for
from roslurk.labels import plural, source_label
from roslurk.messages import (
    Budget, CheckName, Interface, Start, ascii_json, changes_json, doctor_json, graph_json, paths_json, scan_json,
    selection_json, summary_json,
)
from roslurk.model import RawGraph, Snapshot, from_wire, to_wire
from roslurk.observer import Observer
from roslurk.programs import with_local
from roslurk.query import Selection, describe, hidden_counts, index, select, summarize
from roslurk.text import (
    base_line, change_lines, clock_text, detail_text, doctor_text, graph_text, hidden_line, lines_text, list_text,
    listening_line, mermaid_text, paths_text, printable, scan_text, summary_text,
)
from roslurk.trace import Link, Paths, links, shortest_paths, walk


class CliError(Exception):
    """A failure the user can fix, which `main` prints as one `roslurk: ` line with exit code 2."""


def say(text: str, *, err: bool = False, end: str = "\n", flush: bool = False) -> None:
    """Print a text on standard output, or on standard error with `err`, each unprintable character but newline escaped.

    Names come from processes on the network; a name with a control sequence must not reach the terminal whole. The
    text functions escape a newline inside a value line by line, so the newlines left are the program's own.
    """
    print(printable(text), end=end, file=sys.stderr if err else sys.stdout, flush=flush)


def warn(text: str) -> None:
    """Print one line on standard error with every character outside printable ASCII escaped, newline included."""
    print(printable(text, keep_newline=False), file=sys.stderr)


class _PrintableFormatter(logging.Formatter):
    """Format a log line of roslurk's threads as its message alone, escaped as every other printed text."""

    def format(self, record: logging.LogRecord) -> str:
        return printable(super().format(record))


def default_domain(environ: Mapping[str, str]) -> int:
    """Return `ROS_DOMAIN_ID` as an integer, or 0 when it is unset, as ROS does."""
    return int(environ.get("ROS_DOMAIN_ID") or 0)


def dds_config(interfaces: tuple[str, ...], environ: Mapping[str, str]) -> str | None:
    """Return the Cyclone config of `sources.dds_config`, raising `CliError` for an entry this host lacks."""
    try:
        return sources.dds_config(interfaces, environ)
    except ValueError as error:
        raise CliError(str(error)) from None


def resolve_address(on: str | None, environ: Mapping[str, str]) -> Address:
    """Parse `--on`, or fall back to domain `ROS_DOMAIN_ID` of the shell's RMW with no interface or router named.

    A shell whose `RMW_IMPLEMENTATION` is `rmw_zenoh_cpp` gets the Zenoh domain behind the router at
    `127.0.0.1:7447`; any other shell gets the DDS domain.
    """
    if on is not None:
        try:
            return parse_address(on)
        except ValueError as error:
            raise CliError(str(error)) from None
    value = environ.get("ROS_DOMAIN_ID") or "0"
    if not (value.isascii() and value.isdecimal() and int(value) <= MAX_DOMAIN):
        raise CliError(f"ROS_DOMAIN_ID is '{value}'; it must be a number from 0 to {MAX_DOMAIN}")
    transport = "zenoh" if environ.get("RMW_IMPLEMENTATION") == "rmw_zenoh_cpp" else "dds"
    return Address(transport, default_domain(environ), ())


FOLLOW_THROTTLE = 0.25  # s between two snapshots of `watch`, the pace at which `serve` sends them to a page
# The bare command also lists every node and topic up to this many visible nodes, so a small system needs one call.
LIST_NODES = 12
FROM_HELP = "read a saved snapshot ('-' for standard input) instead of the network"
JSON_HELP = "print one JSON document"
ON_HELP = ("the system to watch, for example 77, 77:lo or dds:77:lo,eno1, or demo or demo-amr for a built-in mock "
           "robot (default: ROS_DOMAIN_ID)")


def _source_options(parser: argparse.ArgumentParser, top: bool, from_help: str = FROM_HELP,
                    json_help: str = JSON_HELP) -> None:
    # A copy on a subcommand must not set a default, or it overwrites the value given before the command name.
    def default(value):
        return value if top else argparse.SUPPRESS

    parser.add_argument("--on", metavar="ADDR", default=default(None), help=ON_HELP)
    parser.add_argument("--from", dest="from_file", metavar="FILE", default=default(None), help=from_help)
    parser.add_argument("--seconds", type=float, default=default(4.0), help="how long to watch (default 4)")
    parser.add_argument("--json", action="store_true", default=default(False), help=json_help)
    parser.add_argument("--all", action="store_true", default=default(False),
                        help="also show ROS infrastructure such as /rosout and parameter services")


class _Version(argparse.Action):
    """Print `roslurk X.Y.Z`, the version of the installed distribution, and end the process with code 0."""

    def __init__(self, option_strings: list[str], dest: str, help: str | None = None) -> None:
        super().__init__(option_strings, dest, nargs=0, default=argparse.SUPPRESS, help=help)

    def __call__(self, parser: argparse.ArgumentParser, namespace: argparse.Namespace, values: object,
                 option_string: str | None = None) -> None:
        # Loading importlib.metadata takes 22 ms, half as long as every other import of this module together.
        from importlib import metadata

        try:
            version = metadata.version("roslurk")
        except metadata.PackageNotFoundError:
            version = "unknown"  # A source tree on PYTHONPATH has no installed distribution to ask.
        say(f"roslurk {version}")
        parser.exit(0)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="roslurk", description="Watch a ROS 2 graph without joining it as a node.")
    parser.set_defaults(run=cmd_summary)
    parser.add_argument("--version", action=_Version, help="print the version of roslurk and exit")
    _source_options(parser, top=True)
    commands = parser.add_subparsers(dest="command", metavar="COMMAND",
                                     help="with no command, roslurk prints a summary of the graph")
    ls = commands.add_parser("ls", help="list the nodes, topics, services and actions that match")
    ls.add_argument("pattern", nargs="?", help="'/perception' matches that namespace; 'talk' matches anywhere")
    ls.add_argument("--type", dest="type_glob", metavar="GLOB", help="keep entries with a type that holds GLOB")
    ls.set_defaults(run=cmd_ls)
    _source_options(ls, top=False)
    show = commands.add_parser("show", help="show everything about one node, topic, service or action")
    show.add_argument("name", help="the full name; a leading '/' may be left out")
    show.add_argument("--cmdline", action="store_true",
                      help="read every word of the command line of a process on this host, not only its program")
    show.set_defaults(run=cmd_show)
    _source_options(show, top=False)
    graph = commands.add_parser("graph", help="print who feeds what: the links into and out of the nodes that match")
    graph.add_argument("pattern", nargs="?", help="the nodes to start from, as for ls; with none, every node")
    for direction, where in (("up", "upstream, to the publishers"), ("down", "downstream, to the subscribers")):
        graph.add_argument(f"--{direction}", type=_hops, default=1, metavar="N",
                           help=f"links to follow {where}; a number or 'all' (default 1)")
    graph.add_argument("--mermaid", action="store_true", help="print a Mermaid flowchart")
    graph.add_argument("--services", action="store_true", help=SERVICES_HELP)
    graph.set_defaults(run=cmd_graph)
    _source_options(graph, top=False)
    path = commands.add_parser("path", help="print every shortest path from one node to another")
    path.add_argument("from_node", metavar="FROM", help="the node to start from; a leading '/' may be left out")
    path.add_argument("to_node", metavar="TO", help="the node to reach; a leading '/' may be left out")
    path.add_argument("--services", action="store_true", help=SERVICES_HELP)
    path.set_defaults(run=cmd_path)
    _source_options(path, top=False)
    diff_cmd = commands.add_parser("diff", help="list what differs between two snapshots; exit 1 when something does")
    diff_cmd.add_argument("old", metavar="OLD", help="a saved snapshot ('-' for standard input)")
    diff_cmd.add_argument("new", metavar="NEW", nargs="?", help="a second one; with none, the live graph of --on")
    diff_cmd.add_argument("--processes", action="store_true",
                          help="also compare each node's processes, which differ in every two launches")
    diff_cmd.add_argument("-v", "--verbose", action="store_true", help="print every change; fold nothing")
    diff_cmd.set_defaults(run=cmd_diff)
    _source_options(diff_cmd, top=False, from_help=argparse.SUPPRESS)
    watch = commands.add_parser("watch", help="print one line per change of a live graph until Ctrl-C")
    watch.add_argument("pattern", nargs="?", help="keep the changes whose name or node matches, as for ls")
    watch.add_argument("-v", "--verbose", action="store_true", help="print every change; fold nothing")
    watch.set_defaults(run=cmd_watch)
    _source_options(watch, top=False, from_help=argparse.SUPPRESS, json_help="print one JSON document per line")
    wait = commands.add_parser("wait", help="block until names are up: nodes, published topics, served services")
    wait.add_argument("names", metavar="NAME", nargs="+", help="a full name; a leading '/' may be left out")
    wait.add_argument("--gone", action="store_true", help="wait until none of the names is up")
    wait.add_argument("--timeout", type=float, metavar="S", help="give up and exit 1 after S seconds (default: never)")
    wait.add_argument("--on", metavar="ADDR", default=argparse.SUPPRESS, help=ON_HELP)
    wait.add_argument("--seconds", type=float, default=argparse.SUPPRESS,
                      help="with --gone, how long to watch before a name counts as gone (default 4)")
    wait.add_argument("--from", dest="from_file", default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    wait.set_defaults(run=cmd_wait)
    doctor = commands.add_parser("doctor", help="flag wiring mistakes: QoS pairs that never match, two types on a "
                                                "topic, duplicate node names, likely typos")
    doctor.add_argument("pattern", nargs="?", help="keep the findings whose topic or node matches, as for ls")
    doctor.add_argument("--check", action="append", default=[], metavar="NAME",
                        help="also run a check that is off by default: dead-end; repeat for more")
    doctor.add_argument("--skip", action="append", default=[], metavar="NAME", help="leave a check out; repeat for more")
    doctor.add_argument("--ignore", action="append", default=[], metavar="PATTERN",
                        help="drop the findings whose topic or node matches; repeat for more")
    doctor.add_argument("--fail-on", choices=SEVERITIES, default="error",
                        help="the lowest severity that makes the exit code 1 (default error)")
    doctor.set_defaults(run=cmd_doctor)
    _source_options(doctor, top=False)
    dump = commands.add_parser("dump", help="watch a DDS domain for a while and print its last snapshot")
    dump.add_argument("--on", metavar="ADDR", default=argparse.SUPPRESS, help=ON_HELP)
    dump.add_argument("--seconds", type=float, default=argparse.SUPPRESS, help="how long to watch (default 4)")
    dump.set_defaults(run=cmd_dump)
    scan_cmd = commands.add_parser("scan", help="list the DDS systems this machine can hear")
    scan_cmd.add_argument("--seconds", type=float, default=10.0, help="how long to listen (default 10)")
    scan_cmd.add_argument("--passive", action="store_true",
                          help="only listen: do not read the socket table and do not probe local domains on lo")
    scan_cmd.add_argument("-v", "--verbose", action="store_true", help="list the processes of each system")
    scan_cmd.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="print one JSON document")
    scan_cmd.add_argument("--stream", action="store_true",
                          help="with --json: print the result so far as one line each time it changes, then the last")
    # serve passes its own PID, so the scan it runs leaves out serve's observers.
    scan_cmd.add_argument("--drop-pid", dest="drop_pids", type=int, action="append", default=[], help=argparse.SUPPRESS)
    scan_cmd.set_defaults(run=cmd_scan)
    env = commands.add_parser("env", help="print the shell lines that put ros2 tools on an address")
    env.add_argument("address", metavar="ADDR", help="an address that 'roslurk scan' printed, for example dds:77:lo")
    env.set_defaults(run=cmd_env)
    serve = commands.add_parser("serve", help="serve the live graph to a browser")
    serve.add_argument("--on", metavar="ADDR", default=argparse.SUPPRESS, help=ON_HELP)
    serve.add_argument("--source", default="dds", help="'dds' (default) or 'fake:PATH' to replay a scenario file")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=_port, default=8767,
                       help="the port to serve on (default 8767; foxglove_bridge takes 8765)")
    serve.add_argument("--rate-msgs", type=_cap, default=5000, metavar="N",
                       help="messages per second the topics in view may take in sum (default 5000)")
    serve.add_argument("--rate-bytes", type=_cap, default=4_000_000, metavar="N",
                       help="bytes per second the topics in view may take in sum (default 4000000)")
    serve.add_argument("--msgs", action="append", default=[], metavar="DIR",
                       help="a share/ folder with message definitions, or a whole colcon install/ folder such as "
                            "~/ws/install; repeat for more")
    serve.add_argument("--no-subscribe", dest="subscribe", action="store_false",
                       help="read no topic: no rates and no messages, as every other command")
    serve.add_argument("--scan-seconds", type=float, default=10.0, metavar="S",
                       help="how long each scan of the systems list listens (default 10)")
    # The browser tests show a saved 'roslurk scan --json' message in the systems list in place of a scan.
    serve.add_argument("--scan-file", metavar="PATH", help=argparse.SUPPRESS)
    # s the scan of a `--scan-file` of several lines waits after each line but the last, as a running scan would.
    serve.add_argument("--scan-file-pause", type=float, default=0.0, metavar="S", help=argparse.SUPPRESS)
    serve.add_argument("--history", type=_cap, metavar="N",
                       help=f"past graphs each address keeps for the page's timeline; 0 keeps none "
                            f"(default {HISTORY_COUNT})")
    serve.add_argument("--record", metavar="FILE",
                       help="also write each graph of the --on address to FILE, a new file, one JSON line each")
    serve.add_argument("--from", dest="from_file", metavar="FILE", default=argparse.SUPPRESS,
                       help="show a file of 'serve --record' in the page, with no live system")
    serve.set_defaults(run=cmd_serve)
    return parser


def _cap(text: str) -> int:
    value = int(text)
    if value < 0:
        raise argparse.ArgumentTypeError(f"must be 0 or more, not {value}")
    return value


def _port(text: str) -> int:
    value = int(text)
    if not 0 <= value <= 65535:
        raise argparse.ArgumentTypeError(f"must be a port number from 0 to 65535, not {value}")
    return value


def _hops(text: str) -> int | None:
    if text == "all":
        return None
    if not (text.isascii() and text.isdecimal()):
        raise argparse.ArgumentTypeError(f"must be a whole number from 0, or 'all', not {text!r}")
    return int(text)


def scan_command(seconds: float, pid: int) -> list[str]:
    """Return the command line of one `roslurk scan --json --stream` child that leaves out the processes of `pid`."""
    return [sys.executable, "-m", "roslurk.cli", "scan", "--json", "--stream", "--seconds", f"{seconds:g}",
            "--drop-pid", str(pid)]


def export_line(config: str) -> str:
    """Return the shell line that hands a Cyclone config to the ROS 2 tools, quoted for the shell."""
    return f"export CYCLONEDDS_URI={shlex.quote(sources.shell_config(config))}"


def env_text(address: Address, environ: Mapping[str, str]) -> str:
    """Return the `export` lines that put a shell's ROS 2 tools on the address, as `roslurk env` prints them.

    A Zenoh address also puts the shell on rmw_zenoh, and on its router when it names one. Raise `ValueError` for an
    interface or IPv4 address this host lacks, and for a demo, which has no domain.
    """
    if address.transport in DEMOS:
        raise ValueError(f"{address.transport} is a mock robot built into roslurk; no shell joins it")
    if address.transport == "zenoh":
        text = f"export RMW_IMPLEMENTATION=rmw_zenoh_cpp\nexport ROS_DOMAIN_ID={address.domain}\n"
        if address.interfaces:
            host, port = zenoh_router(address)
            override = f'connect/endpoints=["tcp/{host}:{port}"]'
            text += f"export ZENOH_CONFIG_OVERRIDE={shlex.quote(override)}\n"
        return text
    # Checked before any text is built, so `eval "$(roslurk env ...)"` changes nothing when the address is bad.
    config = sources.dds_config(address.interfaces, environ) if address.interfaces else None
    text = f"export ROS_DOMAIN_ID={address.domain}\n"
    if config is not None:
        text += export_line(config) + "\n"
    return text


def start_interfaces() -> tuple[Interface, ...]:
    """List the host's network interfaces in the order the scan joins them: physical ones, then `lo`, then the rest."""
    physical = host.physical_interfaces()
    order = host.interface_order(host.interface_names(), physical)
    return tuple(Interface(name, name in physical) for _, name in order)


def _file_scanner(path: str, pause: float = 0.0):
    """Build a scanner that plays a file of scan messages, one per line, as the partial results and the end of a scan.

    It reports each line but the last, waits `pause` s after each, and returns the last line. A file of one line
    comes back whole, with no report.
    """
    async def scanner(report: Callable[[str], None]) -> str:
        *early, last = Path(path).read_text(encoding="utf-8").splitlines(keepends=True) or [""]
        for line in early:
            report(line.strip())
            await asyncio.sleep(pause)
        return last

    return scanner


# The observers this command opened, by address: the empty-graph line asks a Zenoh one whether its router answered.
_opened: dict[Address, Observer] = {}


def open_observer(address: Address, environ: Mapping[str, str]) -> Observer:
    """Build the observer of `sources.open_observer`, raising `CliError` for an interface this host lacks."""
    try:
        observer = sources.open_observer(address, environ)
    except ValueError as error:
        raise CliError(str(error)) from None
    _opened[address] = observer
    return observer


def observe(address: Address, seconds: float, environ: Mapping[str, str], cmdline: bool = False) -> Snapshot:
    """Watch the address for `seconds` and return the snapshot of the last raw graph, or of the empty graph.

    The snapshot carries the programs of the participants on this host, read once the observer stopped: their program
    words, or with `cmdline` every word of each command line.
    """
    observer = open_observer(address, environ)
    raw = watch_for(observer, seconds)
    if raw is None:
        snapshot = assemble(RawGraph(), observer.source, seq=0)
    else:
        snapshot = assemble(raw, observer.source, seq=1)
    return with_local(snapshot, host.processes_of(observer), cmdline)


def live_follower(args: argparse.Namespace) -> Follower:
    """Follow the `--on` address, refusing `--from`: a file holds one snapshot and never changes."""
    if args.from_file is not None:
        raise CliError(f"{args.command} reads a live system; --from does not apply")
    return Follower(open_observer(resolve_address(args.on, os.environ), os.environ), FOLLOW_THROTTLE)


def read_snapshot(path: str) -> Snapshot:
    """Read a saved snapshot, `-` for standard input, raising `CliError` that names the file and the fault."""
    name = "standard input" if path == "-" else path
    try:
        return from_wire(sys.stdin.read() if path == "-" else Path(path).read_text("utf-8"))
    except (OSError, ValueError) as error:
        raise CliError(f"cannot read a snapshot from {name}: {error}") from None


def read_source(args: argparse.Namespace) -> Snapshot:
    """Load the snapshot that `--from` names, or watch the `--on` address for `--seconds`."""
    if args.on is not None and args.from_file is not None:
        raise CliError("give --on or --from, not both")
    if args.from_file is not None:
        return read_snapshot(args.from_file)
    on = (resolve_address(args.on, os.environ), args.seconds, os.environ)
    # Only `show` takes `--cmdline`; every other command calls `observe` with its three arguments, as its fakes do.
    return observe(*on, cmdline=True) if getattr(args, "cmdline", False) else observe(*on)


def doctor_checks(check: list[str], skip: list[str]) -> tuple[CheckName, ...]:
    """Return the checks `doctor` runs: the default ones plus each `--check`, minus each `--skip`."""
    for name in (*check, *skip):
        if name == "silent":
            raise CliError("the silent check runs only in the page of roslurk serve")
        if name not in CHECKS:
            raise CliError(f"unknown check '{name}'; checks are {', '.join(CHECKS)}")
    return tuple(c for c in CHECKS if (c in DEFAULT_CHECKS or c in check) and c not in skip)


def warn_if_empty(snapshot: Snapshot, args: argparse.Namespace) -> bool:
    """Explain on standard error that the graph holds no participant and no node, and say whether it did.

    On a Zenoh address the line also says whether its router answered.
    """
    if snapshot.participants or snapshot.nodes:
        return False
    seen = f"roslurk: nothing seen on {source_label(snapshot.source)} in {args.seconds:g} s"
    if args.from_file is not None:
        warn("roslurk: the snapshot is empty.")
    elif snapshot.source.transport == "zenoh":
        address = resolve_address(args.on, os.environ)
        host, port = zenoh_router(address)
        if getattr(_opened.get(address), "answered", False):
            warn(f"{seen}; the Zenoh router at {host}:{port} answered. Run 'roslurk scan' to find active systems.")
        else:
            warn(f"{seen}; no Zenoh router answered at {host}:{port}.")
    else:
        warn(f"{seen}. Run 'roslurk scan' to find active systems.")
    return True


def _full_name(name: str) -> str:
    return name if name.startswith("/") else "/" + name


def _close_names(name: str, candidates: Iterable[str]) -> str:
    close = difflib.get_close_matches(name, list(dict.fromkeys(candidates)), n=5)
    return f" Close names: {', '.join(close)}" if close else ""


def warn_if_unnamed(snapshot: Snapshot, name: str, selection: Selection) -> bool:
    """Explain on standard error that nothing is named `name`, with up to five close names, and say whether none was."""
    if not selection.empty:
        return False
    candidates = [n.id for n in snapshot.nodes] + [
        e.name for e in (*snapshot.topics, *snapshot.services, *snapshot.actions)
    ]
    warn(f"roslurk: nothing is named {name}.{_close_names(name, candidates)}")
    return True


def warn_if_no_seed(snapshot: Snapshot, pattern: str | None, seeds: tuple[str, ...]) -> bool:
    """Explain on standard error that no node is there to start from, and say whether none was."""
    if seeds:
        return False
    if pattern is None:
        warn(f"roslurk: no node to show{' (--all shows hidden ones)' if snapshot.nodes else ''}.")
        return True
    close = _close_names(pattern, [n.id for n in snapshot.nodes])
    warn(f"roslurk: no node matches {pattern}.{close}")
    return True


def warn_if_no_path(nodes: Collection[str], found: Paths, all_links: tuple[Link, ...]) -> bool:
    """Explain on standard error which end is no node, or that no path joins the two, and say whether one does not."""
    if found.hops is not None:
        return False
    missing = [name for name in dict.fromkeys((found.source, found.target)) if name not in nodes]
    for name in missing:
        warn(f"roslurk: no node is named {name}.{_close_names(name, nodes)}")
    if not missing:
        back = shortest_paths(all_links, found.target, found.source)
        other = f" There is one from {found.target} to {found.source}." if back.hops is not None else ""
        warn(f"roslurk: no path from {found.source} to {found.target}.{other}")
    return True


def print_answer(args: argparse.Namespace, document: Callable[[], str], text: Callable[[], str], *, found: bool,
                 empty: Callable[[], bool], empty_code: int = 1, answer: int | None = None) -> int:
    """Print the JSON document with `--json`, else the text of what was found; return 0 found, 1 found nothing.

    `empty` runs after the document and warns when the source held nothing to answer from; then no text follows
    and the code is `empty_code`. Before it writes, it keeps `answer`, by default the code of `found`, as
    `args.answer`: the exit code when standard output closes during the write.
    """
    args.answer = (0 if found else 1) if answer is None else answer
    if args.json:
        say(ascii_json(document()))
    if empty():
        return empty_code
    if found and not args.json:
        say(text())
    return 0 if found else 1


def cmd_summary(args: argparse.Namespace) -> int:
    """Print the overview of the graph, and every node and topic too when it has few nodes."""
    snapshot = read_source(args)
    summary = summarize(snapshot, args.all)

    def text() -> str:
        listing = list_text(select(snapshot, show_hidden=args.all), index(snapshot))
        if summary.visible.nodes <= LIST_NODES and listing:
            return f"{summary_text(summary)}\n\n{listing}"
        return summary_text(summary)

    return print_answer(args, lambda: summary_json(summary), text, found=True,
                        empty=lambda: warn_if_empty(snapshot, args))


def cmd_ls(args: argparse.Namespace) -> int:
    """List the nodes, topics, services and actions that match, then how many the infrastructure rule hid."""
    snapshot = read_source(args)
    selection = select(snapshot, args.pattern, args.type_glob, args.all)

    def text() -> str:
        lines = [list_text(selection, index(snapshot))]
        if not args.all and (line := hidden_line(hidden_counts(snapshot, args.pattern, args.type_glob))):
            lines.append(line)
        return "\n".join(lines)

    return print_answer(args, lambda: selection_json(selection, snapshot.source), text, found=not selection.empty,
                        empty=lambda: warn_if_empty(snapshot, args))


def cmd_show(args: argparse.Namespace) -> int:
    """Print everything about the node, topic, service or action of one name."""
    snapshot = read_source(args)
    name = _full_name(args.name)
    graph = index(snapshot)
    selection = describe(graph, name, args.all)
    return print_answer(args, lambda: selection_json(selection, snapshot.source),
                        lambda: detail_text(selection, name, graph), found=not selection.empty,
                        empty=lambda: warn_if_unnamed(snapshot, name, selection))


MERMAID_LINKS = 100  # links; a flowchart with more gets a hint to narrow it
SERVICES_HELP = "also follow the links of services, from each client to each server"


def cmd_graph(args: argparse.Namespace) -> int:
    """Print the links within `--up` and `--down` hops of the nodes that match."""
    if args.json and args.mermaid:
        raise CliError("give --json or --mermaid, not both")
    snapshot = read_source(args)
    seeds = tuple(n.id for n in select(snapshot, args.pattern, show_hidden=args.all).nodes)
    walked = walk(links(index(snapshot), args.all, args.services), seeds, args.up, args.down)

    def text() -> str:
        return mermaid_text(walked) if args.mermaid else graph_text(walked, source_label(snapshot.source), args.pattern)

    code = print_answer(args, lambda: graph_json(walked, snapshot.source, args.pattern), text, found=True,
                        empty=lambda: warn_if_empty(snapshot, args) or warn_if_no_seed(snapshot, args.pattern, seeds))
    if args.mermaid and code == 0 and len(walked.steps) > MERMAID_LINKS:
        warn(f"roslurk: {len(walked.steps)} links; narrow the pattern or the hops for a readable diagram")
    return code


def cmd_path(args: argparse.Namespace) -> int:
    """Print every shortest path from one node to another; return 1 when there is none."""
    snapshot = read_source(args)
    graph = index(snapshot)
    all_links = links(graph, args.all, args.services)
    source, target = _full_name(args.from_node), _full_name(args.to_node)
    if source in graph.nodes and target in graph.nodes:
        found = shortest_paths(all_links, source, target)
    else:
        found = Paths(source, target, None, 0, (), ())
    return print_answer(
        args, lambda: paths_json(found, snapshot.source), lambda: paths_text(found, source_label(snapshot.source)),
        found=True, empty=lambda: warn_if_no_path(graph.nodes, found, all_links))


def cmd_diff(args: argparse.Namespace) -> int:
    """Print what differs between two snapshots, saved or one live; return 1 when a listed change does."""
    if args.from_file is not None:
        raise CliError("diff takes its snapshots as OLD and NEW; --from does not apply")
    if args.new is not None and args.on is not None:
        raise CliError("give NEW or --on, not both")
    if args.old == args.new == "-":
        raise CliError("only one of OLD and NEW may be '-'")
    old = read_snapshot(args.old)
    if args.new is not None:
        new, seen = read_snapshot(args.new), None
    else:
        new, seen = read_source(args), time.time()
        warn_if_empty(new, args)
    every = diff(old, new, args.processes)
    shown = listed(every, args.all)
    hidden = len(every) - len(shown)
    args.answer = 1 if shown else 0
    if args.json:
        say(ascii_json(changes_json(shown, old, new, seen, hidden)))
    else:
        counts = "  ".join(f"{sum(c.op == op for c in shown)} {op}" for op in OPS)
        lines = [f"{source_label(old.source)} -> {source_label(new.source)}  {counts}"]
        lines += change_lines(shown, old, new, args.verbose)
        if hidden:
            lines.append(f"hidden: {plural(hidden, 'change')} (--all shows them)")
        say(lines_text(lines))
    return args.answer


def cmd_watch(args: argparse.Namespace) -> int:
    """Print the graph's counts after `--seconds`, then the changes of each later snapshot until Ctrl-C."""
    with live_follower(args) as follower:
        at = settle(follower, args.seconds)
        base = follower.snapshot
        say(ascii_json(to_wire(base)) if args.json else base_line(base, at, args.all), flush=True)
        warn_if_empty(base, args)
        for b in batches(follower, args.all, args.pattern):
            if args.json:
                say(ascii_json(changes_json(b.shown, b.before, b.new, b.at, b.hidden)), flush=True)
                continue
            for line in change_lines(b.shown, b.before, b.new, args.verbose):
                say(lines_text([f"{clock_text(b.at)}  {line}"]))
            sys.stdout.flush()
    return 0


def cmd_wait(args: argparse.Namespace) -> int:
    """Block until every name is up, or with `--gone` until none is; return 1 when `--timeout` passes first."""
    names = list(dict.fromkeys(map(_full_name, args.names)))
    if args.gone and args.timeout is not None and args.timeout < args.seconds:
        raise CliError(f"--timeout {args.timeout:g} is shorter than --seconds {args.seconds:g}; "
                       "a name cannot be known gone sooner")
    with live_follower(args) as follower:
        start = time.monotonic()
        left = wait_for(follower, names, args.timeout, args.gone, args.seconds)
        seconds = time.monotonic() - start
    if left:
        warn(f"roslurk: still {'there' if args.gone else 'missing'} after {args.timeout:.1f} s: {', '.join(left)}")
        return 1
    say(f"{'gone' if args.gone else 'there'} after {seconds:.1f} s")
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    """Print the findings of the wiring checks; return 1 for a finding at `--fail-on` or worse, 2 for an empty graph."""
    checks = doctor_checks(args.check, args.skip)  # Checked before the command watches the network.
    snapshot = read_source(args)
    graph = index(snapshot)
    report = diagnose(snapshot, checks, args.all, args.pattern, tuple(args.ignore))
    fail = SEVERITIES[:SEVERITIES.index(args.fail_on) + 1]
    failed = 1 if any(f.severity in fail for f in report.findings) else 0
    code = print_answer(args, lambda: doctor_json(report, graph), lambda: doctor_text(report, graph),
                        found=True, empty=lambda: warn_if_empty(snapshot, args), empty_code=2, answer=failed)
    if code:  # 2: the graph held nothing to check
        return code
    return failed


def cmd_dump(args: argparse.Namespace) -> int:
    """Watch the address for `--seconds` and print its last snapshot as one JSON line."""
    address = resolve_address(args.on, os.environ)
    if address.transport == "dds" and address.interfaces and (
            config := dds_config(address.interfaces, os.environ)) is not None:
        warn(export_line(config))
    say(ascii_json(to_wire(observe(address, args.seconds, os.environ))))
    return 0


def cmd_scan(args: argparse.Namespace) -> int:
    """Listen for the DDS systems this machine can hear, and print one row per system or one scan message."""
    def started(interfaces, skipped, probed, quick):
        warn(listening_line(args.seconds, interfaces, skipped, probed, quick))

    def first(domain, interface, seconds):
        warn(f"roslurk: heard dds:{domain} on {interface} after {seconds:.1f} s")

    def partial(result):
        # Flushed, so a reader of the pipe gets each line when it is printed, not when the scan ends.
        say(ascii_json(scan_json(result)), flush=True)

    if args.stream and not args.json:
        raise CliError("--stream prints JSON lines; give it with --json")
    result = scan.scan(args.seconds, started, first, passive=args.passive, drop_pids=args.drop_pids,
                       environ=os.environ, on_partial=partial if args.stream else None)
    for domain, count in result.dropped:
        warn(f"roslurk: dds:{domain}: kept the first {scan.SIGHTINGS_MAX} sightings; dropped {count} announcements "
             "of others")
    args.answer = 0 if result.tranches else 1
    say(ascii_json(scan_json(result)) if args.json else scan_text(result, args.verbose))
    if not result.tranches:
        # A scan that is not passive also asked a Zenoh router.
        found = "heard no DDS system" if args.passive else "found no DDS or Zenoh system"
        warn(f"roslurk: {found} in {args.seconds:g} s. Try a longer --seconds, or name the domain and "
             'interface: roslurk --on DOMAIN:INTERFACE. The README section "What the scan cannot hear" lists what a '
             "scan misses")
    return args.answer


def cmd_env(args: argparse.Namespace) -> int:
    """Print the `export` lines that put a shell's ROS 2 tools on the address."""
    address = resolve_address(args.address, os.environ)
    try:
        text = env_text(address, os.environ)
    except ValueError as error:
        raise CliError(str(error)) from None
    say(text, end="")
    if address.transport == "zenoh" and address.interfaces:
        warn("roslurk: ZENOH_CONFIG_OVERRIDE was checked on rmw_zenoh_cpp 0.2.11; older releases may ignore it")
    elif address.interfaces:
        warn("roslurk: CYCLONEDDS_URI applies to shells that use rmw_cyclonedds_cpp")
    return 0


def read_replay(path: str) -> tuple[str, list[tuple[float, Snapshot]]]:
    """Read a recording's first line and its frames, raising `CliError` for a file that holds none."""
    try:
        frames = read_recording(path)
        head = recording_lines(path)[0]
    except (OSError, ValueError) as error:
        raise CliError(f"cannot read a recording from {path}: {error}") from None
    if not frames:
        raise CliError(f"{path} holds no graph to show")
    return head, frames


def serve_until_stopped(observer: Observer | None, args: argparse.Namespace, **options) -> int:
    """Run `server.run` on `--host` and `--port` until Ctrl-C and return 0; a failed bind is a `CliError`."""
    from roslurk import server  # Only `serve` needs aiohttp.

    try:
        server.run(observer, args.host, args.port, **options)
    except server.ListenFailed as error:
        raise CliError(str(error)) from None
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    """Serve the systems list, the `--on` address, a fake scenario or a recording to a browser until Ctrl-C."""
    from roslurk import server  # Only `serve` needs aiohttp.

    environ = os.environ
    if args.from_file is not None:
        if args.on is not None or args.source != "dds" or args.record is not None or args.history is not None:
            raise CliError("--from shows a recording; give no --on, --source, --record or --history with it")
        replay = read_replay(args.from_file)
        return serve_until_stopped(None, args, label=f"replay of {args.from_file}", opener=None, scanner=None,
                                   env=lambda address: env_text(address, environ), subscribe=False,
                                   replay=replay)
    if args.record is not None:
        if args.on is None or args.source != "dds":
            raise CliError("--record writes the graphs of one live address; give it with --on ADDR")
        if Path(args.record).exists():
            raise CliError(f"{args.record} exists; name a new file")
    scanner = _file_scanner(args.scan_file, args.scan_file_pause) if args.scan_file else None
    if args.source.startswith("fake:"):
        path = args.source.removeprefix("fake:")
        try:
            observer: Observer | None = FakeObserver(path)
        except (OSError, ValueError, KeyError) as error:
            raise CliError(f"cannot read the scenario {path}: {error}") from None
        # The bundled demos open beside the file, so a test server can show them too.
        opener: Callable[[Address], Observer] = lambda address: (
            sources.open_observer(address, environ) if address.transport in DEMOS else FakeObserver(path))
        address_text: str | None = server.FAKE_KEY
        label = "fake source"
    elif args.source == "dds":
        opener = functools.partial(sources.open_observer, environ=environ)
        if scanner is None:
            scanner = server.child_scanner(scan_command(args.scan_seconds, os.getpid()), args.scan_seconds)
        if args.on is None:
            observer, address_text, label = None, None, "systems list"
        else:
            address = resolve_address(args.on, environ)
            # A Zenoh session takes no Cyclone config; its router is in the address.
            if address.transport != "zenoh":
                config = dds_config(address.interfaces, environ)
                if address.interfaces and config is not None:
                    say(export_line(config))
            observer = sources.open_observer(address, environ)
            address_text = label = format_address(address)
    else:
        raise CliError(f"unknown source {args.source!r}; use 'dds' or 'fake:PATH'")
    start = Start(address_text, format_address(resolve_address(None, environ)), start_interfaces(),
                  scanner is not None, args.scan_seconds)
    return serve_until_stopped(observer, args, label=label, start=start, opener=opener, scanner=scanner,
                               env=lambda address: env_text(address, environ),
                               budget=Budget(args.rate_msgs, args.rate_bytes, 200), msgs=args.msgs,
                               subscribe=args.subscribe,
                               history=HISTORY_COUNT if args.history is None else args.history, record=args.record)


def escape_log_lines() -> None:
    """Send the log lines of roslurk's threads, such as a failed observer tick, to standard error escaped.

    It configures logging once per process; a program that set up logging before keeps its own handlers.
    """
    handler = logging.StreamHandler()
    handler.setFormatter(_PrintableFormatter("%(message)s"))
    logging.basicConfig(level=logging.WARNING, handlers=[handler])


INTERRUPTED = 130  # the status a shell reads for a process that SIGINT ended: 128 + 2


def main(argv: list[str] | None = None) -> int:
    """Run one command and return its exit code: 0 found, 1 found nothing, 2 could not run.

    For `doctor` 1 is a finding, and for `diff` a difference. Ctrl-C returns 130 and prints nothing; `entry` turns
    that into the signal itself.
    """
    args = build_parser().parse_args(argv)
    escape_log_lines()
    code = None
    try:
        code = args.run(args)
        sys.stdout.flush()
    except CliError as error:
        warn(f"roslurk: {error}")
        return 2
    except BrokenPipeError:
        # The reader left early, as `head -1` does; point stdout at /dev/null so the flush at exit stays quiet. The
        # code is the answer's: the command's own when it returned, else the one it kept before it wrote.
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return code if code is not None else getattr(args, "answer", 0)
    except KeyboardInterrupt:
        return INTERRUPTED
    except Exception as error:
        say(traceback.format_exc(), err=True, end="")
        warn(f"roslurk: unexpected error: {type(error).__name__}: {error}")
        return 2
    return code


def entry() -> int:
    """Run `main` as the `roslurk` program, and end the process by SIGINT after a Ctrl-C.

    Bash stops a calling script only when its child died by the signal; an exit status of 130 lets the script run on.
    """
    code = main()
    if code == INTERRUPTED:
        signal.signal(signal.SIGINT, signal.SIG_DFL)
        os.kill(os.getpid(), signal.SIGINT)
    return code


if __name__ == "__main__":
    sys.exit(entry())
