import json

import pytest

from roslurk.model import Node, Snapshot, from_wire, to_wire
from tests.helpers import FIXTURES


@pytest.mark.parametrize("name", ["snapshot_small.json", "snapshot_300.json"])
def test_f104_round_trip(name):
    text = (FIXTURES / name).read_text()
    snapshot = from_wire(text)
    assert isinstance(snapshot, Snapshot)
    assert isinstance(snapshot.nodes, tuple) and all(isinstance(n, Node) for n in snapshot.nodes)
    assert to_wire(snapshot) == text.rstrip("\n")


def _small(**changes) -> str:
    obj = json.loads((FIXTURES / "snapshot_small.json").read_text())
    return json.dumps(obj | changes)


@pytest.mark.parametrize(
    "text",
    [
        "[]",
        "not json",
        _small(schema=3),
        _small(type="selection"),
        '{"type":"snapshot","schema":1}',
        _small(nodes=3),
    ],
)
def test_f105_rejects(text):
    with pytest.raises(ValueError):
        from_wire(text)
