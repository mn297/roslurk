"""Write roslurk's built-in database from the `.msg`, `.srv` and `.action` files of one ROS 2 install per distribution.

`pixi run msgdb` runs it in two steps. `part DISTRO OUT.json` runs in the msgdb environment of one
distribution. It reads every `share/<pkg>/msg/<Name>.msg` under the running interpreter's prefix, the
RIHS01 hash that the `<Name>.json` beside it lists (a Humble install holds no such file), and each
package's version, licence names and URLs from its `package.xml`. Each part of a `.srv` or `.action`
file is one type, such as `pkg/srv/Name_Request`, with the hash of the type its endpoints announce. It
stops when a type uses a nested type that the install does not hold.

`merge OUT.json.gz PART.json...` joins the parts, oldest distribution first, into the gzipped JSON
file that `roslurk.definitions` reads. A type has one entry per distinct text, and each entry names
the distributions that hold that text with the hash each gives it. The output is the same bytes for
the same packages: sorted keys and a zero gzip time.
"""

import gzip
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HASH = re.compile(r"RIHS01_[0-9a-f]{64}")
PRIMITIVES = frozenset({
    "bool", "byte", "char", "float32", "float64", "int8", "uint8", "int16", "uint16",
    "int32", "uint32", "int64", "uint64", "string", "wstring",
})

# The parts of a `.srv` and an `.action` file in order, each with the type whose hash a ROS endpoint announces for it:
# an action's parts travel inside other types. `roslurk.definitions.PARTS` is the same table.
PARTS = {
    "srv": (("_Request", "_Request"), ("_Response", "_Response")),
    "action": (("_Goal", "_SendGoal_Request"), ("_Result", "_GetResult_Response"), ("_Feedback", "_FeedbackMessage")),
}


def nested_types(ros_type: str, text: str) -> list[str]:
    """List the message types a `.msg` text's fields use, as `pkg/msg/Name`, in field order."""
    package = ros_type.split("/")[0]
    out = []
    for line in text.splitlines():
        words = line.split("#", 1)[0].split()
        if len(words) < 2 or "=" in "".join(words[1:]):
            continue
        base = words[0].split("[", 1)[0].split("<=", 1)[0]
        if base in PRIMITIVES:
            continue
        parts = base.split("/")
        out.append(f"{package}/msg/{parts[0]}" if len(parts) == 1 else f"{parts[0]}/msg/{parts[-1]}")
    return out


def package_facts(manifest: Path) -> dict:
    """Read a package's version, its licence names in order, and its URLs by kind from its `package.xml`."""
    root = ET.parse(manifest).getroot()
    licences = list(dict.fromkeys((e.text or "").strip() for e in root.findall("license")))
    urls = {e.get("type") or "website": (e.text or "").strip() for e in root.findall("url")}
    return {"version": (root.findtext("version") or "").strip(), "licences": licences, "urls": urls}


def part_entries(path: Path, kind: str) -> dict[str, dict]:
    """Read each part of one `.srv` or `.action` file as a type with its text and its announced hash."""
    name = f"{path.parent.parent.name}/{kind}/{path.stem}"
    texts = re.split(r"(?m)^---(?:\n|\Z)", path.read_text(encoding="utf-8"))
    if len(texts) != len(PARTS[kind]):
        sys.exit(f"{path}: {len(texts)} parts, not {len(PARTS[kind])}")
    described = path.with_suffix(".json")
    if not described.exists():
        return {name + suffix: {"hash": None, "text": text} for (suffix, _), text in zip(PARTS[kind], texts)}
    listed = json.loads(described.read_text(encoding="utf-8"))["type_hashes"]
    hashes = {h["type_name"]: h["hash_string"] for h in listed}
    entries = {}
    for (suffix, announced), text in zip(PARTS[kind], texts):
        if not HASH.fullmatch(hashes[name + announced]):
            sys.exit(f"{path}: hash {hashes[name + announced]!r} is not RIHS01_<64 hex>")
        entries[name + suffix] = {"hash": hashes[name + announced], "text": text}
    return entries


def part(prefix: Path, distro: str) -> dict:
    """Collect each type's text and hash under `prefix`, with the facts of each package."""
    types = {}
    for msg in sorted((prefix / "share").glob("*/msg/*.msg")):
        name = f"{msg.parent.parent.name}/msg/{msg.stem}"
        text = msg.read_text(encoding="utf-8")
        described = msg.with_suffix(".json")
        if not described.exists():
            types[name] = {"hash": None, "text": text}
            continue
        description = json.loads(described.read_text(encoding="utf-8"))
        own = description["type_description_msg"]["type_description"]["type_name"]
        if own != name:
            sys.exit(f"{msg}: its .json describes {own}")
        hashes = {h["type_name"]: h["hash_string"] for h in description["type_hashes"]}
        if not HASH.fullmatch(hashes[name]):
            sys.exit(f"{msg}: hash {hashes[name]!r} is not RIHS01_<64 hex>")
        types[name] = {"hash": hashes[name], "text": text}
    for kind in PARTS:
        for path in sorted((prefix / "share").glob(f"*/{kind}/*.{kind}")):
            types.update(part_entries(path, kind))
    for name, entry in types.items():
        missing = [t for t in nested_types(name, entry["text"]) if t not in types]
        if missing:
            sys.exit(f"{name} uses {', '.join(missing)}, which the install does not hold")
    packages = {name: package_facts(prefix / "share" / name / "package.xml")
                for name in sorted({ros_type.split("/")[0] for ros_type in types})}
    return {"distro": distro, "packages": packages, "types": types}


def merge(parts: list[dict]) -> dict:
    """Join the parts into the database: per type one entry per distinct text, with its distributions and hashes."""
    distros = [p["distro"] for p in parts]
    if len(set(distros)) != len(distros):
        sys.exit(f"two parts name one distribution: {', '.join(distros)}")
    types: dict[str, list[dict]] = {}
    packages: dict[str, dict] = {}
    for p in parts:
        for name, entry in p["types"].items():
            variants = types.setdefault(name, [])
            same = next((v for v in variants if v["text"] == entry["text"]), None)
            if same is None:
                same = {"text": entry["text"], "in": {}}
                variants.append(same)
            same["in"][p["distro"]] = entry["hash"]
        for name, facts in p["packages"].items():
            packages.setdefault(name, {})[p["distro"]] = facts
    return {"schema": 2, "distros": distros, "packages": packages, "types": types}


def main() -> None:
    usage = "usage: build_msgdb.py part DISTRO OUT.json | build_msgdb.py merge OUT.json.gz PART.json..."
    if len(sys.argv) == 4 and sys.argv[1] == "part":
        out = Path(sys.argv[3])
        found = part(Path(sys.prefix), sys.argv[2])
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(found, sort_keys=True, ensure_ascii=False), encoding="utf-8")
        print(f"{out}: {len(found['types'])} types of {len(found['packages'])} {sys.argv[2]} packages")
    elif len(sys.argv) >= 4 and sys.argv[1] == "merge":
        database = merge([json.loads(Path(path).read_text(encoding="utf-8")) for path in sys.argv[3:]])
        body = json.dumps(database, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        out = Path(sys.argv[2])
        with open(out, "wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, compresslevel=9, mtime=0) as gz:
            gz.write(body)
        texts = sum(len(variants) for variants in database["types"].values())
        print(f"{out}: {len(database['types'])} types, {texts} texts of {', '.join(database['distros'])}, "
              f"{len(body)} bytes of JSON, {out.stat().st_size} bytes gzipped")
    else:
        sys.exit(usage)


if __name__ == "__main__":
    main()
