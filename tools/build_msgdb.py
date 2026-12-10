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

`fetch` clones the pinned commit of Unitree's `unitree_ros2` into `build/unitree_ros2/`, which RoboStack does not
package. Each `part` then adds the `.msg` types of `UNITREE_PACKAGES`, hashed with the running install's own
`rosidl_generator_type_description`, or with no hash where the install's own types have none (Humble). It stops
unless the checkout's HEAD is the pinned commit.
"""

import contextlib
import gzip
import io
import json
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UNITREE_REPOSITORY = "https://github.com/unitreerobotics/unitree_ros2"
UNITREE_COMMIT = "668d1ec5a05d1c38d3306bdca7d59f2ba3581a88"  # 2026-07-02; `roslurk.definitions.PINNED` names it too
UNITREE_CHECKOUT = ROOT / "build" / "unitree_ros2"
UNITREE_FOLDER = "cyclonedds_ws/src/unitree"  # the packages' folder in the repository
UNITREE_PACKAGES = ("unitree_api", "unitree_go", "unitree_hg")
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


def share_types(share: Path) -> dict[str, dict]:
    """Read each type's text and hash in a `share/` folder: each `.msg`, and each part of each `.srv` and `.action`."""
    types = {}
    for msg in sorted(share.glob("*/msg/*.msg")):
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
        for path in sorted(share.glob(f"*/{kind}/*.{kind}")):
            types.update(part_entries(path, kind))
    return types


def part(prefix: Path, distro: str, checkout: Path = UNITREE_CHECKOUT) -> dict:
    """Collect each type's text and hash under `prefix` and of the Unitree packages, with the facts of each package."""
    share = prefix / "share"
    types = share_types(share)
    pinned = share_types(unitree_share(checkout, share, ROOT / "build" / "msgdb" / f"unitree-{distro}"))
    if clash := sorted(set(types) & set(pinned)):
        sys.exit(f"the install already holds {', '.join(clash[:3])}: take the Unitree packages out of UNITREE_PACKAGES")
    types.update(pinned)
    for name, entry in types.items():
        missing = [t for t in nested_types(name, entry["text"]) if t not in types]
        if missing:
            sys.exit(f"{name} uses {', '.join(missing)}, which the install does not hold")
    packages = {name: unitree_facts(checkout, name) if name in UNITREE_PACKAGES else package_facts(
        share / name / "package.xml") for name in sorted({ros_type.split("/")[0] for ros_type in types})}
    return {"distro": distro, "packages": packages, "types": types}


def git(checkout: Path, *args: str) -> str:
    """Run one git command in `checkout` and give its output, stopping on a failure."""
    done = subprocess.run(["git", "-C", str(checkout), *args], capture_output=True, text=True)
    if done.returncode != 0:
        sys.exit(f"git {' '.join(args)} in {checkout}: {done.stderr.strip()}")
    return done.stdout.strip()


def fetch(checkout: Path) -> None:
    """Clone the pinned Unitree commit into `checkout` when it is missing, then check the checkout's HEAD."""
    if not checkout.exists():
        checkout.mkdir(parents=True)
        git(checkout, "init", "--quiet")
        git(checkout, "fetch", "--quiet", "--depth", "1", UNITREE_REPOSITORY, UNITREE_COMMIT)
        git(checkout, "checkout", "--quiet", "--detach", "FETCH_HEAD")
    pinned_head(checkout)


def pinned_head(checkout: Path) -> None:
    """Stop unless `checkout` exists and its HEAD is the pinned Unitree commit."""
    if not checkout.is_dir():
        sys.exit(f"{checkout} is missing: run `pixi run msgdb`, whose first step fetches it")
    head = git(checkout, "rev-parse", "HEAD")
    if head != UNITREE_COMMIT:
        sys.exit(f"{checkout} is at {head}, not the pinned {UNITREE_COMMIT}: delete it and run `pixi run msgdb`")


def unitree_share(checkout: Path, share: Path, out: Path) -> Path:
    """Write the Unitree packages into `out/share` as an install would hold them, and give that folder.

    Each `.msg` is a byte copy. When the install's own `std_msgs` types carry a `.json` hash file, each Unitree type
    gets one too, from the install's `rosidl_adapter` and `rosidl_generator_type_description`, as colcon writes it.
    A package goes after the Unitree packages it uses, so its hashes can read theirs.
    """
    pinned_head(checkout)
    shutil.rmtree(out, ignore_errors=True)
    mirror = out / "share"
    for name in UNITREE_PACKAGES:
        (mirror / name / "msg").mkdir(parents=True)
        for msg in sorted((checkout / UNITREE_FOLDER / name / "msg").glob("*.msg")):
            shutil.copyfile(msg, mirror / name / "msg" / msg.name)
    if not any(share.glob("std_msgs/msg/*.json")):
        return mirror  # the install's own types have no hash, as on Humble
    from rosidl_adapter import convert_to_idl
    from rosidl_generator_type_description import generate_type_hash

    uses = {name: {t.split("/")[0] for msg in (mirror / name / "msg").glob("*.msg")
                   for t in nested_types(f"{name}/msg/{msg.stem}", msg.read_text(encoding="utf-8"))} - {name}
            for name in UNITREE_PACKAGES}
    includes = [f"{p.name}:{p}" for p in sorted(share.iterdir()) if (p / "msg").is_dir()]
    includes += [f"{name}:{mirror / name}" for name in UNITREE_PACKAGES]
    done: list[str] = []
    while len(done) < len(UNITREE_PACKAGES):
        ready = [n for n in UNITREE_PACKAGES if n not in done and uses[n] & set(UNITREE_PACKAGES) <= set(done)]
        if not ready:
            sys.exit(f"the Unitree packages use each other in a cycle: {uses}")
        name = ready[0]
        idl = out / "idl" / name
        with contextlib.redirect_stdout(io.StringIO()):  # the adapter prints two lines per file
            made = [convert_to_idl(checkout / UNITREE_FOLDER / name, name, Path("msg") / msg.name, idl)
                    for msg in sorted((mirror / name / "msg").glob("*.msg"))]
        tuples = [f"{idl}:{path.relative_to(idl)}" for path in made]
        arguments = out / f"{name}.json"
        arguments.write_text(json.dumps({"package_name": name, "output_dir": str(mirror / name),
                                         "idl_tuples": tuples, "include_paths": includes}), encoding="utf-8")
        generate_type_hash(str(arguments))
        done.append(name)
    return mirror


def unitree_facts(checkout: Path, name: str) -> dict:
    """Give a Unitree package's facts: its `package.xml` licence, the commit as its version, and its source.

    Its `package.xml` says version `0.0.0` and names no URL, so the version is the commit's first 7 digits and the
    URL is the repository at the commit. `rights` holds the copyright lines of the repository's `LICENSE`.
    """
    facts = package_facts(checkout / UNITREE_FOLDER / name / "package.xml")
    licence = (checkout / "LICENSE").read_text(encoding="utf-8")
    rights = [line.strip() for line in licence.splitlines() if line.strip().startswith("Copyright")]
    source = f"{UNITREE_REPOSITORY}/tree/{UNITREE_COMMIT}"
    return {**facts, "version": UNITREE_COMMIT[:7], "urls": {"repository": source}, "rights": rights}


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
    usage = ("usage: build_msgdb.py fetch | build_msgdb.py part DISTRO OUT.json | "
             "build_msgdb.py merge OUT.json.gz PART.json...")
    if sys.argv[1:] == ["fetch"]:
        fetch(UNITREE_CHECKOUT)
        print(f"{UNITREE_CHECKOUT}: {UNITREE_COMMIT}")
    elif len(sys.argv) == 4 and sys.argv[1] == "part":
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
