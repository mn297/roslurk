"""Check that a built roslurk wheel and sdist hold the page, the licence files and nothing outside their allow-lists.

Run it as `python -I tools/check_dist.py dist`, after a build wrote one wheel and one sdist into `dist`. It prints
each archive's size and paths, then one line per problem: a required file that is missing, or a path that the
archive's layout does not allow, or an image of the package's description that PyPI cannot load. It exits 1 when it
found a problem, so a build task that runs it cannot hand over a wheel without the page.
"""

import dataclasses
import re
import sys
import tarfile
import zipfile
from pathlib import Path

LICENCE_FILES = ("LICENSE", "NOTICE", "THIRD_PARTY_NOTICES.md")
MODULES = ("__init__.py", "cli.py", "server.py")  # a build that lost the package itself lacks these
NAMED_ASSET = re.compile(r'(?:src|href)="/(assets/[^"]+)"')  # how the built index.html names a script or style file
IMAGE_TARGET = re.compile(r"!\[[^\]]*\]\(([^)\s]+)\)")  # the target of a Markdown image
# The page's files that index.html does not name, each with `*` for the hash the build adds: the layout worker, and
# the six fonts the stylesheet names.
NEEDED_ASSETS = ("elk-worker.min-*.js", *(f"{family}-latin-{weight}-normal-*.woff2"
                                          for family in ("inter", "ibm-plex-sans") for weight in (400, 600, 700)))


@dataclasses.dataclass(frozen=True)
class Layout:
    """Where one kind of archive keeps the package, the page, the licence files and its own metadata files."""

    package: str
    page: str
    licences: str  # the folder of the licence files, with its final slash, or "" for the archive's root
    metadata: tuple[str, ...]  # every one of them is required
    optional: tuple[str, ...] = ()


# A wheel's metadata folder is `roslurk-VERSION.dist-info`, written here as `*.dist-info`. An sdist's paths are
# written without its root folder `roslurk-VERSION`.
LAYOUTS = {
    "wheel": Layout("roslurk", "roslurk/web", "*.dist-info/licenses/",
                    tuple(f"*.dist-info/{name}" for name in ("METADATA", "WHEEL", "RECORD", "entry_points.txt"))),
    "sdist": Layout("src/roslurk", "web/dist", "",
                    ("PKG-INFO", "pyproject.toml", "README.md", "hatch_build.py"), (".gitignore",)),
}
VERSIONED = r"roslurk-[0-9][^/]*"


def _in_layout(name: str, kind: str) -> str | None:
    # The path as the layout writes it, or None for an sdist path outside the root folder.
    if kind == "wheel":
        return re.sub(rf"^{VERSIONED}\.dist-info/", "*.dist-info/", name)
    root = re.match(rf"{VERSIONED}/", name)
    return name[root.end():] if root else None


def problems(names: list[str], kind: str, index_html: str | None) -> list[str]:
    """List what is wrong with an archive's file paths: each required file that is missing, each path not allowed.

    `kind` is `wheel` or `sdist`. `index_html` is the text of the archive's page, or None when it holds none; each
    script and style file it names must be in the archive.
    """
    layout = LAYOUTS[kind]
    required = [
        *layout.metadata,
        *(f"{layout.licences}{name}" for name in LICENCE_FILES),
        *(f"{layout.package}/{name}" for name in MODULES),
        f"{layout.package}/ros_msgs.json.gz",
        *(f"{layout.package}/demo/{name}.json" for name in ("turtlesim", "amr")),
        f"{layout.page}/index.html",
    ]
    patterns = [rf"{re.escape(layout.package)}/[a-z0-9_]+\.py", rf"{re.escape(layout.page)}/assets/[^/]+",
                rf"{re.escape(layout.package)}/demo/samples/[a-z0-9_]+\.cdr"]
    held = {_in_layout(name, kind): name for name in names}
    found = [f"{kind}: missing: {path}" for path in required if path not in held]
    for asset in NAMED_ASSET.findall(index_html or ""):
        if f"{layout.page}/{asset}" not in held:
            found.append(f"{kind}: missing: {layout.page}/{asset}, which index.html names")
    for asset in NEEDED_ASSETS:
        pattern = re.escape(f"{layout.page}/assets/{asset}").replace(r"\*", "[^/]+")
        if not any(path and re.fullmatch(pattern, path) for path in held):
            found.append(f"{kind}: missing: {layout.page}/assets/{asset}")
    for path, name in held.items():
        known = path in required or path in layout.optional
        if path is None or not (known or any(re.fullmatch(pattern, path) for pattern in patterns)):
            found.append(f"{kind}: not allowed: {name}")
    return found


def image_problems(kind: str, metadata: str) -> list[str]:
    """List each image of an archive's package description whose target is no `https://` URL: PyPI loads no other.

    `metadata` is the text of a wheel's `METADATA` or of an sdist's `PKG-INFO`, which ends with the description.
    """
    return [f"{kind}: image without a full URL in the description: {target}"
            for target in IMAGE_TARGET.findall(metadata) if not target.startswith("https://")]


def read_metadata(path: Path) -> str:
    """Read the text of a wheel's `METADATA` or of an sdist's `PKG-INFO`; "" when the archive holds none."""
    if path.suffix == ".whl":
        with zipfile.ZipFile(path) as archive:
            held = [name for name in archive.namelist() if re.fullmatch(rf"{VERSIONED}\.dist-info/METADATA", name)]
            return archive.read(held[0]).decode("utf-8") if held else ""
    with tarfile.open(path) as archive:
        held = [member for member in archive.getmembers() if re.fullmatch(rf"{VERSIONED}/PKG-INFO", member.name)]
        text = archive.extractfile(held[0]) if held else None
        return text.read().decode("utf-8") if text else ""


def read_archive(path: Path) -> tuple[str, list[str], str | None]:
    """Read a wheel or an sdist: its kind, the paths of its files, and the text of its page's `index.html` if any."""
    if path.suffix == ".whl":
        kind = "wheel"
        with zipfile.ZipFile(path) as archive:
            names = [info.filename for info in archive.infolist() if not info.is_dir()]
            index = [name for name in names if _in_layout(name, kind) == f"{LAYOUTS[kind].page}/index.html"]
            text = archive.read(index[0]).decode("utf-8") if index else None
    else:
        kind = "sdist"
        with tarfile.open(path) as archive:
            names = [member.name for member in archive.getmembers() if member.isfile()]
            index = [name for name in names if _in_layout(name, kind) == f"{LAYOUTS[kind].page}/index.html"]
            page = archive.extractfile(index[0]) if index else None
            text = page.read().decode("utf-8") if page else None
    return kind, names, text


def check_dist(folder: Path) -> int:
    """Print what the wheel and the sdist in `folder` hold and each problem; return 1 for a problem, else 0."""
    archives = sorted([*folder.glob("*.whl"), *folder.glob("*.tar.gz")])
    found = []
    if [path.suffix for path in archives] != [".whl", ".gz"]:
        found.append(f"{folder}: expected one wheel and one sdist, found {[path.name for path in archives]}")
    for path in archives:
        kind, names, index_html = read_archive(path)
        print(f"{path.name}: {kind}, {path.stat().st_size} bytes, {len(names)} files")
        for name in sorted(names):
            print(f"  {name}")
        found += problems(names, kind, index_html) + image_problems(kind, read_metadata(path))
    for line in found:
        print(line)
    print(f"check_dist: {len(found)} problem{'' if len(found) == 1 else 's'}")
    return 1 if found else 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: check_dist.py DIR")
    sys.exit(check_dist(Path(sys.argv[1])))
