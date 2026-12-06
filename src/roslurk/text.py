"""Plain ASCII tables and lines for the terminal, built from snapshot values and never printed here.

Every name comes from a process on the network, so `printable` escapes each character that is not printable ASCII.
"""

from __future__ import annotations

import re
import time
from collections import Counter
from collections.abc import Iterable, Sequence
from typing import TYPE_CHECKING

from roslurk.address import MAX_DOMAIN, Address, format_address
from roslurk.changes import ROLES, Change, folded
from roslurk.doctor import SEVERITIES, Report, finding_detail, severity_counts
from roslurk.labels import node_list, plural, process_label, source_label
from roslurk.model import Snapshot
from roslurk.programs import program_rows
from roslurk.query import Counts, GraphIndex, Selection, Summary, index, select, vendor_counts
from roslurk.trace import PATHS_MAX, Link, Paths, Walk

if TYPE_CHECKING:  # The scan module pulls in sockets and Cyclone; text needs only its types.
    from roslurk.scan import ScanResult


_NOT_PRINTABLE = re.compile(r"[^\n\x20-\x7e]")
_NOT_PRINTABLE_IN_LINE = re.compile(r"[^\x20-\x7e]")


def _escape(match: re.Match[str]) -> str:
    code = ord(match.group())
    if code < 0x80:
        return f"\\x{code:02x}"
    return f"\\u{code:04x}" if code <= 0xFFFF else f"\\U{code:08x}"


def printable(text: str, keep_newline: bool = True) -> str:
    """Write each character outside printable ASCII as an escape, such as `\\x1b` for ESC.

    An ASCII control character takes `\\xNN`, any other character `\\uXXXX`, or `\\UXXXXXXXX` above U+FFFF. A
    newline stays as it is unless `keep_newline` is false; a backslash always stays. The result is printable ASCII,
    so a second pass changes nothing.
    """
    return (_NOT_PRINTABLE if keep_newline else _NOT_PRINTABLE_IN_LINE).sub(_escape, text)


def lines_text(lines: Iterable[str]) -> str:
    """Join the program's lines with newlines, each line escaped with its own newlines, so a value cannot start one."""
    return "\n".join(printable(line, keep_newline=False) for line in lines)


def table(rows: Sequence[Sequence[str]], numeric: Iterable[int] = (), indent: str = "") -> list[str]:
    """Pad each column to its longest cell with two spaces between columns; numeric columns align right.

    Each cell is escaped by `printable`, newline included, before the widths are taken.
    """
    if not rows:
        return []
    rows = [[printable(cell, keep_newline=False) for cell in row] for row in rows]
    right = set(numeric)
    widths = [max(len(row[i]) for row in rows) for i in range(len(rows[0]))]
    return [
        (indent + "  ".join(
            cell.rjust(width) if i in right else cell.ljust(width) for i, (cell, width) in enumerate(zip(row, widths))
        )).rstrip()
        for row in rows
    ]


def hidden_line(hidden: Counts) -> str:
    """Say how many entries the infrastructure rule hid, or return the empty text when it hid none."""
    parts = [
        plural(n, word)
        for n, word in zip((hidden.nodes, hidden.topics, hidden.services, hidden.actions),
                           ("node", "topic", "service", "action"))
        if n
    ]
    return f"hidden: {', '.join(parts)} (--all shows them)" if parts else ""


def list_text(selection: Selection, graph: GraphIndex) -> str:
    """Print one section per kind with entries, `NODES 5` then one table row per entry."""
    sections = [
        ("NODES", [
            [n.id, ", ".join(map(graph.label, n.participants)),
             ", ".join(sorted({graph.participants[p].vendor for p in n.participants if p in graph.participants}))]
            for n in selection.nodes
        ]),
        ("TOPICS", [
            [t.name, ", ".join(t.types),
             f"{node_list(e.node for e in t.publishers)} -> {node_list(e.node for e in t.subscribers)}"]
            for t in selection.topics
        ]),
        *(
            (header, [[s.name, ", ".join(s.types), f"{node_list(s.clients)} -> {node_list(s.servers)}"]
                      for s in entries])
            for header, entries in (("SERVICES", selection.services), ("ACTIONS", selection.actions))
        ),
    ]
    lines = []
    for header, rows in sections:
        if rows:
            lines += [f"{header} {len(rows)}", *table(rows, indent="  ")]
    return lines_text(lines)


def _counts_items(c: Counts) -> list[str]:
    return [plural(c.nodes, "node"), plural(c.topics, "topic"), plural(c.services, "service"),
            plural(c.actions, "action")]


def summary_text(summary: Summary) -> str:
    """Print the overview: counts, then processes and vendors, the hidden line and one row per namespace."""
    hosts = summary.hosts
    processes = plural(summary.processes, "process", "processes")
    if hosts:
        names = ", ".join(hosts[:3]) + (", ..." if len(hosts) > 3 else "")
        line2 = f"{processes} on {plural(len(hosts), 'host')} ({names})"
    else:
        line2 = f"{processes}, host unknown"
    if summary.vendors:
        line2 += "  " + _vendor_list(summary.vendors)
    lines = ["  ".join([source_label(summary.source), *_counts_items(summary.visible)]), line2]
    if hidden := hidden_line(summary.hidden):
        lines.append(hidden)
    rows = [["NAMESPACE", "NODES", "TOPICS", "SERVICES", "ACTIONS"]] + [
        [group, str(c.nodes), str(c.topics), str(c.services), str(c.actions)] for group, c in summary.groups
    ]
    return lines_text([*lines, "", *table(rows, numeric=(1, 2, 3, 4))])


def detail_text(selection: Selection, name: str, graph: GraphIndex) -> str:
    """Print one block per entry named exactly `name`: a node with its endpoints, or a topic, service or action."""

    def vendor(pid: str) -> str:
        return graph.participants[pid].vendor if pid in graph.participants else ""

    def section(header: str, rows: list[list[str]]) -> list[str]:
        return [f"  {header}", *table(rows, indent="    ")] if rows else []

    blocks = []
    for node in (n for n in selection.nodes if n.id == name):
        lines = [f"node {node.id}"]
        processes = table([["process", graph.label(p), vendor(p)] for p in node.participants], indent="  ")
        for p, row in zip(node.participants, processes):
            rows = program_rows(graph.participants.get(p), graph.snapshot.local)
            lines += [row, *table([list(r) for r in rows], indent="    ")]
        for header, side, other, arrow in (("publishes", "publishers", "subscribers", "->"),
                                           ("subscribes", "subscribers", "publishers", "<-")):
            lines += section(header, [
                [t.name, e.type, e.reliability, e.durability,
                 f"{arrow} {node_list(x.node for x in getattr(t, other))}"]
                for t in selection.topics for e in getattr(t, side) if e.node == name
            ])
        for header, entries, role in (("serves", selection.services, "servers"),
                                      ("calls", selection.services, "clients"),
                                      ("action server", selection.actions, "servers"),
                                      ("action client", selection.actions, "clients")):
            lines += section(header, [[e.name, ", ".join(e.types)] for e in entries if name in getattr(e, role)])
        blocks.append(lines)
    for topic in (t for t in selection.topics if t.name == name):
        lines = [f"topic {topic.name}", f"  type  {', '.join(topic.types)}"]
        for header in ("publishers", "subscribers"):
            lines += section(header, [
                [e.node or "?", e.reliability, e.durability, graph.label(e.participant)] for e in getattr(topic, header)
            ])
        blocks.append(lines)
    for kind, entries in (("service", selection.services), ("action", selection.actions)):
        for entry in (e for e in entries if e.name == name):
            blocks.append([f"{kind} {entry.name}", f"  type  {', '.join(entry.types)}",
                           f"  servers  {node_list(entry.servers)}", f"  clients  {node_list(entry.clients)}"])
    return "\n\n".join(lines_text(lines) for lines in blocks)


def listening_line(seconds: float, interfaces: tuple[str, ...], skipped: tuple[str, ...],
                   probed: tuple[int, ...], quick: Address | None = None) -> str:
    """Say how long and where the scan listens, which interfaces it could not join, and which domains it probes.

    `quick` is the shell's domain with the entries the scan probes from its first moment, named before the local
    domains.
    """
    line = f"roslurk: listening {seconds:g} s on {MAX_DOMAIN + 1} domains and {plural(len(interfaces), 'interface')}"
    if skipped:
        line += f"; skipped {', '.join(skipped)}"
    if quick is not None:
        line += f"; probing dds:{quick.domain} on {', '.join(quick.interfaces)}"
    if probed:
        line += f"; probing local domains {', '.join(map(str, probed))} on lo"
    return lines_text([line])


def _vendor_list(vendors: Iterable[tuple[str, int]]) -> str:
    return ", ".join(f"{vendor} {n}" for vendor, n in vendors)


def scan_text(result: ScanResult, verbose: bool) -> str:
    """Print one row per tranche, its processes when verbose, then the unread, server and not-checked lines."""
    lines = []
    if result.tranches:
        rows = [["TRANCHE", "PROCESSES", "HOSTS", "VENDORS", "FOUND BY"]] + [
            [format_address(t.address), str(len(t.participants)),
             str(len({p.host for p in t.participants if p.host is not None})),
             _vendor_list(vendor_counts(t.participants)), ", ".join(t.found_by)]
            for t in result.tranches
        ]
        header, *body = table(rows, numeric=(1, 2))
        lines.append(header)
        for row, t in zip(body, result.tranches):
            lines.append(row)
            if verbose:
                lines += [f"  {process_label(p)}  {p.vendor}" for p in t.participants]
    for unread in result.unread:
        holders = ", ".join(f"{h.process_name}[{h.pid}]" if h.process_name else f"pid {h.pid}"
                            for h in unread.processes)
        lines.append(f"unread: dds:{unread.domain} is held by {holders}; the lo probe read nothing")
    for server in result.servers:
        if server.found_by == "environment":
            where = f"{server.address} in ROS_DISCOVERY_SERVER"
        else:
            where = f"{server.process_name}[{server.pid}]"
            if server.ports:
                where += f" on udp {', '.join(map(str, server.ports))}"
        lines.append(f"discovery server: {where}; roslurk cannot read its clients")
    lines.append(f"not checked: {', '.join(result.not_checked)}")
    return lines_text(lines)


def doctor_text(report: Report, graph: GraphIndex) -> str:
    """Print the answer line, then one section of check, subject and detail rows per severity, then the hidden line."""
    counts = severity_counts(report)
    lines = ["  ".join([
        source_label(report.source), plural(counts["error"], "error"), plural(counts["warning"], "warning"),
        f"{counts['info']} info",
        f"({plural(len(graph.snapshot.nodes), 'node')}, {plural(len(graph.snapshot.topics), 'topic')}, "
        f"{plural(len(report.checks), 'check')})",
    ])]
    for severity, header in zip(SEVERITIES, ("ERRORS", "WARNINGS", "INFO")):
        rows = [[f.check, f.subject, finding_detail(f, graph)] for f in report.findings if f.severity == severity]
        if rows:
            lines += [f"{header} {len(rows)}", *table(rows, indent="  ")]
    if report.hidden:
        lines.append(f"hidden: {plural(report.hidden, 'finding')} (--all shows them)")
    return lines_text(lines)


SECTION_ROWS = 20  # links that one section of `graph_text` lists before it counts the rest
PATHS_SHOWN = 20  # paths that `paths_text` prints before it counts the rest
LABEL_NAMES = 5  # link names that one arrow of `mermaid_text` lists before it counts the rest


def _link_name(link: Link) -> str:
    return link.name if link.kind == "topic" else f"{link.kind} {link.name}"


def _hops(hops: int | None) -> str:
    return "all" if hops is None else str(hops)


def graph_text(walk: Walk, label: str, pattern: str | None) -> str:
    """Print the counts and the seeds, then one section of links per hop, from the furthest upstream down."""
    if pattern is None:
        where = "every node"
    else:
        seeds = walk.seeds[0] if len(walk.seeds) == 1 else f"{pattern}: {plural(len(walk.seeds), 'node')}"
        where = f"{seeds}, up {_hops(walk.up)}, down {_hops(walk.down)}"
    lines = ["  ".join([label, plural(len(walk.nodes), "node"), plural(len(walk.steps), "link"), f"({where})"])]
    sections: dict[tuple[int, int], list[Link]] = {}  # (UP, INSIDE or DOWN; place in it) -> its links
    for step in walk.steps:
        if step.up == step.down == 0:
            sections.setdefault((1, 0), []).append(step.link)
            continue
        if step.up is not None:
            sections.setdefault((0, -step.up), []).append(step.link)
        if step.down is not None:
            sections.setdefault((2, step.down), []).append(step.link)
    for (side, hop), found in sorted(sections.items()):
        title = "INSIDE" if side == 1 else f"{'UP' if side == 0 else 'DOWN'} {abs(hop)}"
        lines.append(f"{title}  {plural(len(found), 'link')}")
        lines += table([[link.source, "->", link.target, _link_name(link), ", ".join(link.types)]
                        for link in found[:SECTION_ROWS]], indent="  ")
        if len(found) > SECTION_ROWS:
            lines.append(f"  ... {len(found) - SECTION_ROWS} more (--json lists all)")
    return lines_text(lines)


_ARROWS = {"topic": "-->", "action": "-.->", "service": "--o"}  # the Mermaid arrow of each kind of link


def mermaid_label(text: str) -> str:
    """Write a name for a quoted Mermaid label: `#` as `#35;`, then `"` as `#quot;`, Mermaid's entity codes."""
    return text.replace("#", "#35;").replace('"', "#quot;")


def mermaid_text(walk: Walk) -> str:
    """Write the walk as a Mermaid flowchart, one arrow per pair of nodes and kind of link.

    An action's arrow is dotted, and a service's line ends in a circle.
    """
    ids = {node.id: f"n{i}" for i, node in enumerate(walk.nodes)}
    names: dict[tuple[str, str, str], list[str]] = {}
    for step in walk.steps:
        names.setdefault((step.link.source, step.link.target, step.link.kind), []).append(step.link.name)
    lines = ["flowchart LR", *(f'  {key}["{mermaid_label(node)}"]' for node, key in ids.items())]
    for (source, target, kind), found in sorted(names.items()):
        label = "<br/>".join(map(mermaid_label, sorted(found)[:LABEL_NAMES]))
        if len(found) > LABEL_NAMES:
            label += f"<br/>+{len(found) - LABEL_NAMES} more"
        arrow = _ARROWS[kind]
        lines.append(f'  {ids[source]} {arrow}|"{label}"| {ids[target]}')
    return lines_text(lines)


def _first_three(words: Sequence[str]) -> str:
    return ", ".join(words[:3]) + (f" (+{len(words) - 3})" if len(words) > 3 else "")


def paths_text(found: Paths, label: str) -> str:
    """Print how many paths there are, then one table per path: each node with its links to the next one."""
    hops = 0 if found.hops is None else found.hops
    lines = ["  ".join([label, f"{found.source} -> {found.target}", plural(hops, "hop"), plural(found.count, "path")])]
    between: dict[tuple[str, str], list[Link]] = {}
    for link in found.links:
        between.setdefault((link.source, link.target), []).append(link)
    for number, path in enumerate(found.paths[:PATHS_SHOWN], 1):
        lines.append(f"PATH {number}")
        rows = []
        for node, after in zip(path, path[1:]):
            over = between[(node, after)]
            rows.append([node, _first_three([_link_name(link) for link in over]),
                         _first_three(sorted({t for link in over for t in link.types}))])
        lines += table([*rows, [path[-1], "", ""]], indent="  ")
    if (more := found.count - PATHS_SHOWN) > 0:
        lines.append(f"... {more} more {'path' if more == 1 else 'paths'} (--json lists up to {PATHS_MAX})")
    return lines_text(lines)


SIGNS = {"added": "+", "removed": "-", "changed": "~"}
ROLE_WORDS = {"publisher": "pub", "subscriber": "sub", "server": "server", "client": "client"}


def _qos_pairs(value: tuple[str, ...]) -> str:
    return ", ".join(dict.fromkeys(text.partition(" ")[2] for text in value))


def _link_change(before: tuple[str, ...], after: tuple[str, ...]) -> str:
    """Name each of type, reliability and durability that differs, else how the number of endpoints does."""
    parts = []
    for old, new in zip(zip(*(text.split(" ") for text in before)), zip(*(text.split(" ") for text in after))):
        old, new = dict.fromkeys(old), dict.fromkeys(new)
        if list(old) != list(new):
            parts.append(f"{'/'.join(old)} -> {'/'.join(new)}")
    return "  ".join(parts) or f"{plural(len(before), 'endpoint')} -> {plural(len(after), 'endpoint')}"


def change_lines(changes: tuple[Change, ...], old: Snapshot, new: Snapshot, verbose: bool = False) -> list[str]:
    """Print one row per change, `+` added, `-` removed and `~` changed, without the folded ones unless `verbose`."""
    was, now = index(old), index(new)
    skip = frozenset() if verbose else folded(changes)
    links = Counter((c.node, c.role) for c in skip)

    def labels(ids: Iterable[str]) -> str:
        return ", ".join((now if i in now.participants else was).label(i) for i in ids)

    def node_text(c: Change) -> str:
        if c.op != "changed":
            node = (now if c.op == "added" else was).nodes.get(c.name)
            own = ", ".join(f"{links[c.name, role]} {ROLE_WORDS[role]}" for role in ROLES if links[c.name, role])
            parts = (labels(node.participants) if node is not None else "", f"({own})" if own else "")
            return "  ".join(part for part in parts if part)
        gone = [i for i in c.before if i not in c.after]
        came = [i for i in c.after if i not in c.before]
        if gone and came:
            return f"restarted: {labels(gone)} -> {labels(came)}"
        if came:
            return f"{'second process' if len(c.after) == 2 else 'process added'}: {labels(came)}"
        return f"process gone: {labels(gone)}"

    def row(c: Change) -> list[str]:
        sign = SIGNS[c.op]
        if c.role is not None:
            if c.kind != "topic":
                detail = "action" if c.kind == "action" else ""
            else:
                detail = _link_change(c.before, c.after) if c.op == "changed" else _qos_pairs(c.after or c.before)
            return [f"{sign} {ROLE_WORDS[c.role]}", c.name, c.node or "?", detail]
        if c.kind == "node":
            return [f"{sign} node", c.name, node_text(c), ""]
        if c.op == "changed":
            return [f"{sign} {c.kind}", c.name, f"types: {', '.join(c.before)} -> {', '.join(c.after)}", ""]
        return [f"{sign} {c.kind}", c.name, ", ".join(c.after or c.before), ""]

    return table([row(c) for c in changes if c not in skip])


def clock_text(at: float) -> str:
    """Write a time in seconds since 1970 as the local `HH:MM:SS`."""
    return time.strftime("%H:%M:%S", time.localtime(at))


def base_line(base: Snapshot, at: float, show_hidden: bool) -> str:
    """Say what `roslurk watch` compares with: the source, the nodes and topics shown, and since when."""
    shown = select(base, show_hidden=show_hidden)
    return lines_text(["  ".join([source_label(base.source), plural(len(shown.nodes), "node"),
                                  plural(len(shown.topics), "topic"), f"watching since {clock_text(at)}"])])
