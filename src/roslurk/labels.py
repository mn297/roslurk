"""Words for counts, processes, node lists and sources, shared by the terminal tables and the doctor's details."""

from collections.abc import Iterable

from roslurk.model import Participant, Source


def plural(count: int, word: str, words: str | None = None) -> str:
    return f"{count} {word}" if count == 1 else f"{count} {words or word + 's'}"


def process_label(participant: Participant) -> str:
    """Name a participant as `talker[1003] on robot`, falling back to its pid or its id prefix."""
    p = participant
    if p.process_name is not None and p.pid is not None:
        label = f"{p.process_name}[{p.pid}]"
    elif p.pid is not None:
        label = f"pid {p.pid}"
    else:
        label = p.process_name or p.id[:8]
    return f"{label} on {p.host}" if p.host is not None else label


def node_list(nodes: Iterable[str | None]) -> str:
    """Join the distinct node ids of one side, `?` for an endpoint with no node, as `/a, /b, /c (+2)`."""
    ids = sorted({"?" if node is None else node for node in nodes})
    if not ids:
        return "-"
    return ", ".join(ids[:3]) + (f" (+{len(ids) - 3})" if len(ids) > 3 else "")


def source_label(source: Source) -> str:
    return f"{source.transport}:{source.domain}" if source.transport in ("dds", "zenoh") else source.transport
