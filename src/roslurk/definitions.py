"""Find a ROS type's text and every nested type's in `share/` folders, then in a built-in set.

A message type's text is its `.msg` file. A service or an action is looked up part by part: `pkg/srv/X_Request` is
the first section of `X.srv`, and `pkg/action/X_Goal` the first of `X.action`.

The folders are the ones `serve --msgs DIR` names, in order, then `<entry>/share` for each entry
of `AMENT_PREFIX_PATH`. A named folder with no `<pkg>/msg/` folder, such as a colcon `install/`
folder, stands for the `share/` folders inside it. After every folder comes the built-in set: the
`.msg` texts of RoboStack's message packages for ROS 2 Humble, Jazzy, Kilted and Lyrical, and of the Unitree
packages of `PINNED` at one commit, with the RIHS01 hash each distribution but Humble gives a type, in
`ros_msgs.json.gz`, which `tools/build_msgdb.py` writes. Where two distributions' texts of a type differ, the hashes the
topic's writers announce pick the text; Humble's writers announce none, so no hash picks Humble's.
With no announced hash, a type a folder holds always comes from the folder. With one, each source
gives a candidate, and the built-in text with that hash comes before the `AMENT_PREFIX_PATH`
folders, so the page, which checks each candidate's hash, finds it behind a sourced install of
another distribution. The type name always comes from the snapshot, never from a page, so a page
cannot make the server read a file it names.
"""

import functools
import gzip
import json
import re
from collections.abc import Collection, Mapping, Sequence
from importlib import resources
from pathlib import Path

from roslurk.messages import Definitions, Texts

PRIMITIVES = frozenset({
    "bool", "byte", "char", "float32", "float64", "int8", "uint8", "int16", "uint16",
    "int32", "uint32", "int64", "uint64", "string", "wstring",
})
# The parts of a service and an action in file order, each with the type whose RIHS01 hash the endpoints announce for
# it: an action's parts travel inside other types, which hold the part whole. `tools/build_msgdb.py` has the same table.
PARTS = {
    "srv": (("_Request", "_Request"), ("_Response", "_Response")),
    "action": (("_Goal", "_SendGoal_Request"), ("_Result", "_GetResult_Response"), ("_Feedback", "_FeedbackMessage")),
}
MAX_TYPES = 100  # a type with more nested types than this is cut there
MAX_FILE_BYTES = 64 * 1024  # a larger .msg file is left out; the largest in the bench Jazzy install is 6351 bytes
BUILTIN_FILE = "ros_msgs.json.gz"
BUILTIN_SOURCE = "roslurk's built-in set"
DISTROS = ("humble", "jazzy", "kilted", "lyrical")  # the distributions of the built-in set, oldest first
# The packages the built-in set takes from a repository at one commit, not from RoboStack, with the origin a source
# names in place of the distributions. `tools/build_msgdb.py` pins the commit (UNITREE_COMMIT).
PINNED = dict.fromkeys(("unitree_api", "unitree_go", "unitree_hg"), "unitree_ros2 668d1ec")
MAX_CANDIDATES = 4  # candidates one `definitions` message carries; four of the largest built-in tree are 112 kB


def part_types(ros_type: str) -> list[tuple[str, str]]:
    """Name each part of a service or action type with the type whose hash its endpoints announce; none for others."""
    parts = ros_type.split("/")
    kind = parts[1] if len(parts) == 3 else ""
    return [(ros_type + suffix, ros_type + announced) for suffix, announced in PARTS.get(kind, ())]


def share_folders(msgs: Sequence[str | Path], environ: Mapping[str, str]) -> list[Path]:
    """List the folders to look in: the named ones, each install folder as its `share/` folders, then each prefix's."""
    return _named_folders(msgs) + _prefix_folders(environ)


def _named_folders(msgs: Sequence[str | Path]) -> list[Path]:
    return [found for folder in msgs for found in _share_folders_in(Path(folder))]


def _prefix_folders(environ: Mapping[str, str]) -> list[Path]:
    prefixes = [entry for entry in environ.get("AMENT_PREFIX_PATH", "").split(":") if entry]
    return [Path(prefix) / "share" for prefix in prefixes]


@functools.cache
def builtin_types() -> dict[str, list[dict]]:
    """Load the built-in set once per process: each `pkg/msg/Name` to one entry per distinct `.msg` text.

    An entry holds the `text` and, under `in`, each distribution with that text mapped to the RIHS01
    hash it gives the type; Humble maps to None, since it has no hashes.
    """
    try:
        data = (resources.files("roslurk") / BUILTIN_FILE).read_bytes()
        return json.loads(gzip.decompress(data))["types"]
    except (OSError, EOFError, ValueError, KeyError):
        return {}


def builtin_choice(ros_type: str, hashes: Collection[str] = ()) -> tuple[str, ...]:
    """Name the distributions whose built-in text of `ros_type` fits the hashes its writers announce, oldest first.

    With a hash announced, they are the distributions that give the type one of the hashes. When none
    does, it is the newest distribution that holds the type; the page then refuses that text by its
    hash. With no hash announced, as from Humble's writers, it is the oldest distribution that holds
    the type. The tuple is empty when the set lacks the type.
    """
    entries = builtin_types().get(ros_type, ())
    holding = [distro for distro in DISTROS if any(distro in entry["in"] for entry in entries)]
    if not hashes:
        return tuple(holding[:1])
    return builtin_match(ros_type, hashes) or tuple(holding[-1:])


def builtin_match(ros_type: str, hashes: Collection[str]) -> tuple[str, ...]:
    """Name the distributions that give `ros_type` one of `hashes` in the built-in set, oldest first; none for no hash."""
    entries = builtin_types().get(ros_type, ())
    return tuple(distro for distro in DISTROS if any(entry["in"].get(distro) in hashes for entry in entries))


def builtin_text(ros_type: str, distro: str) -> str | None:
    """Give the built-in `.msg` text of `ros_type` in one distribution, or None when that distribution lacks it."""
    return next((entry["text"] for entry in builtin_types().get(ros_type, ()) if distro in entry["in"]), None)


def builtin_source(distros: Sequence[str], ros_type: str = "") -> str:
    """Name the built-in set with the distributions a text was taken for, as `roslurk's built-in set (Humble)`.

    A type of a `PINNED` package names its origin instead, as `roslurk's built-in set (unitree_ros2 668d1ec)`.
    """
    origin = PINNED.get(ros_type.split("/")[0]) or ", ".join(distro.capitalize() for distro in distros)
    return f"{BUILTIN_SOURCE} ({origin})"


def find_definitions(ros_type: str, msgs: Sequence[str | Path], environ: Mapping[str, str],
                     hashes: Collection[str] = ()) -> Definitions:
    """Collect the candidate texts of `ros_type` and its nested types, in the order the page tries them.

    With no hash there is one candidate: each type from the first folder holding its file, else the built-in set.
    With `hashes`, the RIHS01 hashes the topic's writers announce, there is one candidate per source that holds the
    type: each `--msgs` folder, then the built-in text that one of the hashes picks, then each folder of
    `AMENT_PREFIX_PATH`. So a sourced install of another distribution cannot hide a built-in text that matches, and
    the page takes the first candidate whose hash matches. A folder's candidate takes each type it holds from it,
    the rest as with no hash. At most `MAX_CANDIDATES` with distinct texts are kept; the first is `source` and
    `texts`, the rest `others`.
    """
    named, prefixed = _named_folders(msgs), _prefix_folders(environ)
    folders = named + prefixed
    starts: list[tuple[list[Path], bool]] = [(folders, False)]  # (folders to read, root type from the built-in set)
    if hashes:
        def first(group: list[Path]) -> list[tuple[list[Path], bool]]:
            return [([folder, *folders], False) for folder in group if _read(ros_type, [folder]) is not None]

        # The built-in candidate skips the sourced install, and takes only nested types from the `--msgs` folders.
        built_in = [(named, True)] if builtin_match(ros_type, hashes) else []
        starts = first(named) + built_in + first(prefixed) or [(named, True)]
    found: list[tuple[str, tuple[tuple[str, str], ...]]] = []
    for start, builtin_root in starts:
        candidate = _collect(ros_type, start, hashes, builtin_root)
        if candidate is not None and all(candidate[1] != texts for _, texts in found):
            found.append(candidate)
        if len(found) == MAX_CANDIDATES:
            break
    if not found:
        return Definitions(ros_type, None, ())
    (source, texts), *others = found
    return Definitions(ros_type, source, texts, others=tuple(Texts(where, more) for where, more in others))


def _collect(ros_type: str, folders: Sequence[Path], hashes: Collection[str],
             builtin_root: bool = False) -> tuple[str, tuple[tuple[str, str], ...]] | None:
    """Collect `ros_type` and its nested types, each from the first of `folders` holding its file, else built in.

    With `builtin_root`, `ros_type` itself comes from the built-in set. `builtin_choice` picks the built-in text of
    `ros_type` by `hashes`, and every nested type the built-in set gives comes from the same distribution, so the
    texts are one distribution's whole type. Return the source of `ros_type` with the texts sorted by type, or None
    when no source holds it.
    """
    texts: dict[str, str] = {}
    source = None
    chosen: tuple[str, ...] = ()  # the distributions of the first type the built-in set gave
    queue, seen = [ros_type], {ros_type}
    while queue and len(texts) < MAX_TYPES:
        name = queue.pop(0)
        found = None if builtin_root and name == ros_type else _read(name, folders)
        if found is None:
            held = chosen if chosen and builtin_text(name, chosen[0]) is not None else builtin_choice(
                name, hashes if name == ros_type else ())
            if not held:
                continue
            chosen = chosen or held
            found = builtin_source(held, name), builtin_text(name, held[0])
        where, text = found
        if name == ros_type:
            source = where
        texts[name] = text
        for nested in nested_types(name, text):
            if nested not in seen:
                seen.add(nested)
                queue.append(nested)
    return None if source is None else (source, tuple(sorted(texts.items())))


def nested_types(ros_type: str, text: str) -> list[str]:
    """List the message types a `.msg` text's fields use, as `pkg/msg/Name`, in field order."""
    package = ros_type.split("/")[0]
    out = []
    for line in text.splitlines():
        words = line.split("#", 1)[0].split()
        if len(words) < 2 or "=" in "".join(words[1:]):
            continue  # a blank line, a comment or a constant `TYPE NAME=VALUE`
        base = words[0].split("[", 1)[0].split("<=", 1)[0]
        if base in PRIMITIVES:
            continue
        parts = base.split("/")
        if len(parts) == 1:
            out.append(f"{package}/msg/{parts[0]}")
        elif len(parts) == 2:
            out.append(f"{parts[0]}/msg/{parts[1]}")
        else:
            out.append(base)
    return out


def _share_folders_in(folder: Path) -> list[Path]:
    if any(path.is_dir() for path in folder.glob("*/msg")):
        return [folder]
    merged = [folder / "share"] if (folder / "share").is_dir() else []
    isolated = sorted(path for path in folder.glob("*/share") if path.is_dir())
    return merged + isolated or [folder]


def _read(ros_type: str, folders: Sequence[Path]) -> tuple[str, str] | None:
    parts = ros_type.split("/")
    if len(parts) != 3 or not all(p and p not in (".", "..") for p in parts):
        return None
    package, kind, name = parts
    file, at = f"{name}.msg", None
    for i, (suffix, _) in enumerate(PARTS.get(kind, ())):
        if name.endswith(suffix):
            file, at = f"{name.removesuffix(suffix)}.{kind}", i
    for folder in folders:
        path = folder / package / kind / file
        try:
            if path.stat().st_size > MAX_FILE_BYTES:
                continue
            text = path.read_text(encoding="utf-8")
        # ValueError: a file that is not UTF-8, or a NUL in the type name that a writer announced.
        except (OSError, ValueError):
            continue
        if at is None:
            return str(folder), text
        sections = re.split(r"(?m)^---(?:\n|\Z)", text)  # rosidl splits at each line that is exactly `---`
        if len(sections) == len(PARTS[kind]):
            return str(folder), sections[at]
    return None
