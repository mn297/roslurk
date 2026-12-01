import json
from dataclasses import fields, replace
from pathlib import Path

from roslurk.model import Action, Endpoint, Local, Node, Participant, Program, Service, Snapshot, Source, Topic

SPEC = Path(__file__).parent.parent / "spec" / "SPEC-snapshot.md"


def test_f22_spec_names_every_wire_field():
    text = SPEC.read_text()
    wire = (Snapshot, Source, Participant, Node, Topic, Endpoint, Service, Action, Local, Program)
    missing = [f"{cls.__name__}.{f.name}" for cls in wire for f in fields(cls) if f"`{f.name}`" not in text]
    missing += [key for key in ("type", "schema") if f"`{key}`" not in text]  # the envelope keys to_wire adds
    assert not missing, f"spec/SPEC-snapshot.md does not name these wire fields in backticks: {missing}"


def test_f306_spec_names_every_message_field():
    from roslurk.messages import (
        Budget, Definitions, Inspect, Interface, RateEntry, Rates, Refused, SampleHeader, Start, Use, Watch,
    )

    text = SPEC.read_text()
    kinds = (Inspect, Watch, Rates, Budget, Use, RateEntry, Definitions, SampleHeader, Start, Interface, Refused)
    missing = [f"{cls.__name__}.{f.name}" for cls in kinds for f in fields(cls) if f"`{f.name}`" not in text]
    assert not missing, f"spec/SPEC-snapshot.md does not name these message fields in backticks: {missing}"


def test_f716_spec_names_every_change_field_and_key(small):
    from roslurk.changes import Change, diff
    from roslurk.messages import changes_json

    text = SPEC.read_text()
    message = json.loads(changes_json(diff(small, replace(small, nodes=())), small, small))
    names = [f.name for f in fields(Change)] + list(message) + list(message["counts"]) + list(message["changes"][0])
    missing = [name for name in names if f"`{name}`" not in text]
    assert not missing, f"spec/SPEC-snapshot.md does not name these in backticks: {missing}"
