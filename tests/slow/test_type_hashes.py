import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.slow

FIXTURE = Path(__file__).parents[1] / "fixtures" / "type_hashes.json"


def test_s305_type_hashes_match_the_install(tmp_path):
    out = tmp_path / "type_hashes.json"
    subprocess.run([sys.executable, str(Path(__file__).with_name("type_hashes.py")), str(out)], check=True)
    assert out.read_bytes() == FIXTURE.read_bytes()
    assert len(json.loads(out.read_text())) == 203
