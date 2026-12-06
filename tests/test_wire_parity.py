import re
from pathlib import Path

from roslurk import address, budget, doctor, messages, query

WIRE = Path(__file__).parent.parent / "web" / "src" / "wire.ts"

_texts = re.compile(r"'([^']*)'")


def _names(value: str) -> list[str]:
    return _texts.findall(value)


# Each copy in wire.ts maps to the Python constant its comment names, that constant's value, and the reader of its text.
COPIES = {
    "CHECKS": ("doctor.CHECKS", tuple(doctor.CHECKS), lambda value: tuple(_names(value))),
    "INFRA_TOPICS": ("query.INFRA_TOPICS", frozenset(query.INFRA_TOPICS), lambda value: frozenset(_names(value))),
    "PARAMETER_SERVICES": (
        "query.PARAMETER_SERVICES", frozenset(query.PARAMETER_SERVICES), lambda value: frozenset(_names(value))),
    "QUIET_SECONDS": ("budget.QUIET_SECONDS", budget.QUIET_SECONDS, float),
    "WATCH_MAX": ("messages.WATCH_MAX", messages.WATCH_MAX, int),
    "CALL_MAX": ("messages.CALL_MAX", messages.CALL_MAX, int),
    "DOMAIN_COUNT": ("address.MAX_DOMAIN + 1", address.MAX_DOMAIN + 1, int),
}


def test_f603_wire_ts_copies_its_python_facts_exactly():
    text = WIRE.read_text()
    wrong = []
    for name, (source, value, read) in COPIES.items():
        line = re.search(rf"^export const {name}\b[^=]*= (.+?) // (?:.*; )?copies (.+)$", text, re.MULTILINE)
        if line is None:
            wrong.append(f"{name}: wire.ts has no line `export const {name} = ... // copies {source}`")
        elif line[2] != source:
            wrong.append(f"{name}: the comment names {line[2]}, not {source}")
        elif read(line[1]) != value:
            wrong.append(f"{name} is {line[1]} in wire.ts, but {source} is {value!r}")
    assert not wrong, wrong


def test_f801_wire_ts_reads_the_version_python_writes_of_each_type():
    text = WIRE.read_text()
    line = re.search(r"^export const READS\b[^=]*= \{(.+?)\} (?:as const )?// (?:.*; )?copies messages\.SCHEMAS$",
                     text, re.MULTILINE)
    assert line is not None, "wire.ts has no line `export const READS = {...} // copies messages.SCHEMAS`"
    reads = {kind: [int(v) for v in versions.split(",") if v.strip()]
             for kind, versions in re.findall(r"(\w+): \[([\d, ]*)\]", line[1])}
    assert reads, line[1]
    wrong = {kind: versions for kind, versions in reads.items() if messages.SCHEMAS.get(kind) not in versions}
    assert not wrong, f"the page does not read the version Python writes: {wrong}"
