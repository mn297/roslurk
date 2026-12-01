"""Write the RIHS01 hash of every message type a ROS install holds, read from its `share/*/msg/*.json` type descriptions.

Run in the bench environment: `pixi run -e bench type-hashes tests/fixtures/type_hashes.json`. The page's own RIHS01
code (`web/src/decode.ts`) is checked against this table, so the table comes from the install, not from that code.
"""

import json
import sys
from pathlib import Path


def table(share: Path) -> dict[str, str]:
    """Map each `pkg/msg/Name` under `share` to the hash its `.json` gives for the type itself."""
    out = {}
    for path in sorted(share.glob("*/msg/*.json")):
        description = json.loads(path.read_text(encoding="utf-8"))
        name = description["type_description_msg"]["type_description"]["type_name"]
        out[name] = next(h["hash_string"] for h in description["type_hashes"] if h["type_name"] == name)
    return dict(sorted(out.items()))


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("usage: type_hashes.py OUT.json")
    text = json.dumps(table(Path(sys.prefix) / "share"), indent=1) + "\n"
    Path(sys.argv[1]).write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
