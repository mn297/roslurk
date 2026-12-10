"""Write THIRD_PARTY_NOTICES.md: each component a roslurk wheel bundles, with its version, licence, source and text.

Run it as `pixi run notices`, after `pixi run web-install`. The page's components are the entries of
`web/package-lock.json` with no `dev` flag, and their licence files come from `web/node_modules`; then the fonts of
`FONTS`, whose licence texts lie beside them in `web/src/fonts`. The message
packages are the ones whose types `src/roslurk/ros_msgs.json.gz` holds; the database also holds each package's
version, licence names and URLs in each distribution, as `tools/build_msgdb.py` read them from its `package.xml`.
A package it read from its repository at one commit, not from RoboStack, also holds `rights`: the copyright lines of
the repository's `LICENSE`.
The ported code is `src/roslurk/xxh3.py`, whose header holds the original's copyright line and licence text.
The output is the same bytes for the same inputs. It stops on a licence text it cannot name, on a dual licence
with no entry in `CHOSEN`, on a licence name of a `package.xml` it does not know, and on a package whose licence
names differ between two distributions.
"""

import dataclasses
import gzip
import json
import re
import sys
import textwrap
from pathlib import Path

# The licence roslurk distributes a component under, where the component offers two.
CHOSEN = {"elkjs": "EPL-2.0"}
# The SPDX id of each licence name the message packages' package.xml files use. A plain "BSD" names no one text.
ROS_LICENCES = {
    "Apache License 2.0": "Apache-2.0",
    "Apache 2.0": "Apache-2.0",
    "Apache-2.0": "Apache-2.0",
    "BSD-3-Clause": "BSD-3-Clause",
    "BSD 3-Clause License": "BSD-3-Clause",  # the Unitree packages
    "MIT": "MIT",
    "BSD": None,
}
# One phrase that only that licence's text holds, in the form `squash` gives. Order matters: the first hit names it.
# The OFL text also holds the MIT phrase, so OFL-1.1 comes before MIT.
MARKERS = (
    ("EPL-2.0", "eclipsepubliclicensev20"),
    ("Apache-2.0", "apachelicenseversion20january2004"),
    ("BSD-3-Clause", "neitherthenameof"),
    ("BSD-2-Clause", "redistributionsofsourcecodemustretaintheabovecopyrightnotice"),
    ("ISC", "permissiontousecopymodifyandordistributethissoftwareforanypurposewithorwithoutfee"),
    ("OFL-1.1", "silopenfontlicenseversion11"),
    ("MIT", "permissionisherebygrantedfreeofchargetoanypersonobtainingacopy"),
)
# A line of the OFL text starts with its term `Copyright Holder`, which names no holder.
RIGHTS = re.compile(r"\s*(Copyright\b(?! Holder)|\(c\)\s|©)")
TITLE = re.compile(r"[\s#]*(the\s+)?\S+\s+license(\s+\(\S+\))?\s*", re.IGNORECASE)
NO_HOLDER = "copyright the package's authors"
ROS_INDEX = "https://index.ros.org/p/{}/"
# The fonts the page ships: the latin files of these npm packages, copied into web/src/fonts with each font's licence
# text, so they are not in the lock file. Each entry: the package, its version and declared licence, the licence file,
# and the sources an npm component gets: the package's repository and its npm file.
FONTS = (
    ("@fontsource/ibm-plex-sans", "5.3.0", "OFL-1.1", "LICENSE-ibm-plex-sans.txt",
     ("https://github.com/fontsource/font-files",
      "https://registry.npmjs.org/@fontsource/ibm-plex-sans/-/ibm-plex-sans-5.3.0.tgz")),
    ("@fontsource/inter", "5.3.0", "OFL-1.1", "LICENSE-inter.txt",
     ("https://github.com/fontsource/font-files", "https://registry.npmjs.org/@fontsource/inter/-/inter-5.3.0.tgz")),
)
ELK_SOURCE = "https://github.com/eclipse-elk/elk"
# The code roslurk ports from another project: its name, the version ported, its declared licence and its source.
XXHASH = ("xxHash (XXH3-128)", "commit `8ffd354`", "BSD-2-Clause", ("https://github.com/Cyan4973/xxHash",))


@dataclasses.dataclass(frozen=True)
class Component:
    """One bundled package: what its own metadata declares, and what its licence file says."""

    name: str
    version: str
    declared: str  # the licence as the package's own metadata names it
    sources: tuple[str, ...]
    rights: tuple[str, ...] = ()  # the copyright lines of its licence file, as written
    text: str | None = None  # its licence file, or None when the install holds none


def squash(text: str) -> str:
    """Fold a text to its lower-case letters and digits, so spacing, quotes and case cannot tell two texts apart."""
    return re.sub(r"[^a-z0-9]", "", text.lower())


def body(text: str) -> str:
    """Return a licence file's text without its copyright lines and without a title line such as `MIT License`."""
    lines = [line for line in text.strip().splitlines() if not RIGHTS.match(line)]
    while lines and (not lines[0].strip() or TITLE.fullmatch(lines[0])):
        lines.pop(0)
    return "\n".join(line.rstrip() for line in lines).strip()


def licence_of_text(text: str) -> str | None:
    """Name the licence a text is, as an SPDX id, by one phrase that only that licence holds; None for another text."""
    squashed = squash(text)
    return next((spdx for spdx, marker in MARKERS if marker in squashed), None)


def repository_url(repository: object) -> str | None:
    """Turn the `repository` of a package.json into an https URL; None when the package names none."""
    url = repository.get("url") if isinstance(repository, dict) else repository
    if not isinstance(url, str) or not url:
        return None
    url = url.removeprefix("git+").removeprefix("github:").removesuffix(".git")
    return url if "://" in url else f"https://github.com/{url}"


def npm_components(web: Path) -> list[Component]:
    """Read each package the page is built from: the lock file's entries with no `dev` flag, and their licence files."""
    lock = json.loads((web / "package-lock.json").read_text(encoding="utf-8"))
    found = []
    for key, entry in sorted(lock["packages"].items()):
        if not key or entry.get("dev"):
            continue
        name = key.rpartition("node_modules/")[2]
        files = sorted(p for p in (web / key).iterdir() if p.name.upper().startswith(("LICENSE", "LICENCE")))
        if not files:
            sys.exit(f"{web / key}: no licence file; run `pixi run web-install`, or name the text another way")
        text = files[0].read_text(encoding="utf-8")
        package = json.loads((web / key / "package.json").read_text(encoding="utf-8"))
        sources = [url for url in (repository_url(package.get("repository")), entry.get("resolved")) if url]
        rights = tuple(line.strip() for line in text.splitlines() if RIGHTS.match(line))
        found.append(Component(name, entry["version"], entry["license"], tuple(sources), rights, text))
    return found


def font_components(folder: Path) -> list[Component]:
    """Read each font of `FONTS` as a page component, with the copyright lines of its licence text in `folder`."""
    found = []
    for name, version, declared, licence_file, sources in FONTS:
        text = (folder / licence_file).read_text(encoding="utf-8")
        rights = tuple(line.strip() for line in text.splitlines() if RIGHTS.match(line))
        found.append(Component(name, version, declared, sources, rights, text))
    return found


def ported_components(module: Path) -> list[Component]:
    """Read the ported xxHash's copyright and licence text from the comment block at the head of `xxh3.py`."""
    lines = [line.removeprefix("#").removeprefix(" ") for line in module.read_text(encoding="utf-8").splitlines()
             if line.startswith("#")]
    text = "\n".join(lines[:next(i for i, line in enumerate(lines) if line.startswith("You can contact"))])
    rights = tuple(line.strip() for line in text.splitlines() if RIGHTS.match(line))
    return [Component(*XXHASH, rights=rights, text=text)]


def versions_text(versions: dict[str, str]) -> str:
    """Write a package's version per distribution, oldest first, as `4.9.2 (Humble); 5.3.8 (Jazzy, Kilted)`."""
    held: dict[str, list[str]] = {}
    for distro, version in versions.items():
        held.setdefault(version, []).append(distro.capitalize())
    return "; ".join(f"{version} ({', '.join(distros)})" for version, distros in held.items())


def ros_components(database: Path) -> list[Component]:
    """Read each message package of the database: its version per distribution, its licence names and its URLs.

    The URLs are the newest distribution's. The licence names must be the same in every distribution. A package read
    from its repository (one with `rights`) gives its licence as an SPDX id, its copyright lines, and its repository
    URL alone: the ROS index does not list it.
    """
    data = json.loads(gzip.decompress(database.read_bytes()))
    found = []
    for name in sorted({ros_type.split("/")[0] for ros_type in data["types"]}):
        held = data["packages"][name]
        facts = {distro: held[distro] for distro in data["distros"] if distro in held}
        licences = {distro: " and ".join(each["licences"]) for distro, each in facts.items()}
        if len(set(licences.values())) != 1:
            sys.exit(f"{name}: its licence differs between distributions: {licences}")
        declared = list(facts.values())[-1]["licences"]
        unknown = [d for d in declared if d not in ROS_LICENCES]
        if unknown or not declared:
            sys.exit(f"{name}: licence {unknown or 'missing'} is not in ROS_LICENCES")
        newest = list(facts.values())[-1]
        urls = newest["urls"]
        own = [urls[kind].removesuffix(".git") for kind in ("repository", "website") if kind in urls][:1]
        versions = versions_text({distro: each["version"] for distro, each in facts.items()})
        rights = tuple(newest.get("rights", ()))
        if rights:
            found.append(Component(name, versions, " and ".join(ROS_LICENCES[d] for d in declared), tuple(own), rights))
        else:
            found.append(Component(name, versions, " and ".join(declared), (*own, ROS_INDEX.format(name))))
    return found


def _cell(text: str) -> str:
    return text.replace("|", "\\|")


def _rights(component: Component) -> str:
    return "; ".join(f"`{line}`" for line in component.rights) or NO_HOLDER


def _names(names: list[str]) -> str:
    return ", ".join(f"`{name}`" for name in names)


def _wrap(sentence: str) -> list[str]:
    return textwrap.wrap(sentence, 110, break_long_words=False, break_on_hyphens=False)


def _texts(npm: list[Component], apache_text: str) -> dict[str, tuple[str, list[Component]]]:
    # Each distinct text, keyed by a heading: the licence's SPDX id, with a number from the second wording on.
    groups: dict[str, tuple[str, str, list[Component]]] = {}
    for component in npm:
        assert component.text is not None
        spdx = licence_of_text(component.text)
        if spdx is None:
            sys.exit(f"{component.name}: its licence file is no text that MARKERS names")
        key = squash(body(component.text))
        groups.setdefault(key, (spdx, body(component.text), []))[2].append(component)
    texts: dict[str, tuple[str, list[Component]]] = {}
    for spdx, text, members in sorted(groups.values(), key=lambda group: (group[0], group[2][0].name)):
        wordings = sum(1 for heading in texts if heading.split(",")[0] == spdx)
        texts[spdx if not wordings else f"{spdx}, wording {wordings + 1}"] = (text, members)
    texts.setdefault("Apache-2.0", (apache_text.strip("\n"), []))
    return dict(sorted(texts.items()))


def notices(npm: list[Component], ros: list[Component], apache_text: str, ported: list[Component] = ()) -> str:
    """Build the notices file: the component tables, a paragraph on each dual licence, and each text once."""
    texts = _texts([*npm, *ported], apache_text)
    heading_of = {member.name: heading for heading, (_, members) in texts.items() for member in members}
    out = [
        "# Third-party notices",
        "",
        "roslurk is licensed under the Apache License 2.0; see `LICENSE`. A roslurk wheel and source archive also hold",
        "the work of other projects, each under its own licence. This file names every one of them.",
        "`tools/build_notices.py` writes it: do not edit it by hand.",
        "",
        "## The page (`roslurk/web`)",
        "",
        "The page that `roslurk serve` shows is built from the npm packages below, minified into the files of",
        "`roslurk/web/assets/`. They are the packages of `web/package-lock.json` that are not development tools,",
        "then the two fonts the page ships: the latin files of two `@fontsource` packages, copied into",
        "`web/src/fonts/`.",
        "The Licence column is what the package declares. The Text column names the section below that holds the",
        "text of the package's own licence file. The copyright lines are those of that file, as written.",
        "",
        "| Component | Version | Licence | Text | Copyright | Source |",
        "|---|---|---|---|---|---|",
    ]
    for c in npm:
        out.append(f"| `{c.name}` | {c.version} | {_cell(c.declared)} | {heading_of[c.name]} | {_cell(_rights(c))} "
                   f"| {' ; '.join(c.sources)} |")
    for c in npm:
        if " OR " not in c.declared:
            continue
        if c.name not in CHOSEN:
            sys.exit(f"{c.name}: offered under {c.declared}; write the choice into CHOSEN")
        out += [
            "",
            f"### {c.name}",
            "",
            f"`{c.name}` {c.version} is offered under `{c.declared}`. roslurk distributes it under {CHOSEN[c.name]};",
            "the text is below.",
        ]
        if c.name == "elkjs":
            out += [
                "It is the layout engine of the page, the Eclipse Layout Kernel compiled to JavaScript. roslurk does",
                "not modify it: the file `roslurk/web/assets/elk-worker.min-*.js` is a byte copy of the package's",
                "`lib/elk-worker.min.js`, and the package's small `lib/elk-api.js` is inside the page's main script.",
                f"Its source code is at {c.sources[0]} (tag `{c.version}`), which builds it from",
                f"the Java sources at {ELK_SOURCE} .",
            ]
    out += [
        "",
        "## The message database (`roslurk/ros_msgs.json.gz`)",
        "",
        f"The database holds the definitions of {len(ros)} ROS 2 message packages, as RoboStack packages them for ROS 2",
        "Humble, Jazzy, Kilted and Lyrical: each `.msg` file whole, and each `.srv` and `.action` file cut into its parts",
        "at its `---` lines, with no other change. The Version column gives a package's version in each",
        "distribution that has it. The installs they were read from hold no licence file for them and name no",
        "copyright holder. So the Licence column is what each `package.xml` declares, the same in every distribution,",
        "and the copyright of each package is with its authors.",
        "A plain `BSD` names no one text: the package's source holds its licence file. Under Licence texts, the",
        "Apache-2.0, BSD-3-Clause and MIT texts are the general ones; a package's own file may word them differently.",
    ]
    pinned = [c.name for c in ros if c.rights]
    if pinned:
        out += _wrap(f"RoboStack does not package {_names(pinned)}: they come from their repository at one commit, the "
                     "same texts in every distribution, and the Version column gives that commit. Their row gives the "
                     "SPDX id of the licence their `package.xml` names and the copyright line of the repository's "
                     "`LICENSE`.")
    out += [
        "",
        "| Package | Version | Licence, as `package.xml` declares it | Copyright | Source |",
        "|---|---|---|---|---|",
    ]
    for c in ros:
        out.append(f"| `{c.name}` | {c.version} | {_cell(c.declared)} | {_cell(_rights(c))} "
                   f"| {' ; '.join(c.sources)} |")
    if ported:
        out += [
            "",
            "## Ported code (`roslurk/xxh3.py`)",
            "",
            "`roslurk/xxh3.py` is a Python port of the portable XXH3-128 hash of the project below, which names the",
            "writer of each rmw_zenoh sample. The module's header holds the original's copyright line and licence text.",
            "",
            "| Component | Version | Licence | Text | Copyright | Source |",
            "|---|---|---|---|---|---|",
        ]
        for c in ported:
            out.append(f"| {c.name} | {c.version} | {c.declared} | {heading_of[c.name]} | {_cell(_rights(c))} "
                       f"| {' ; '.join(c.sources)} |")
    out += ["", "## Licence texts"]
    for heading, (text, members) in texts.items():
        spdx = heading.split(",")[0]
        out += ["", f"### {heading}", ""]
        if members:
            alike = " Their files differ at most in a title line, case, spacing and punctuation." * (len(members) > 1)
            out += [*_wrap(f"The licence file of {_names([m.name for m in members])}, with the copyright lines left "
                           f"out; the table above gives them.{alike}"), ""]
        declaring = [c.name for c in ros if spdx in {ROS_LICENCES[d] for d in c.declared.split(" and ")}]
        if declaring and "wording" not in heading:
            out += [*_wrap(f"Message packages that declare this licence: {_names(declaring)}."), ""]
        if spdx == "Apache-2.0" and not members:
            out += ["The same text as `LICENSE`.", ""]
        out += ["```text", text, "```"]
    return "\n".join(out) + "\n"


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("usage: build_notices.py OUT.md")
    root = Path(__file__).resolve().parent.parent
    npm = npm_components(root / "web")
    fonts = font_components(root / "web" / "src" / "fonts")
    ros = ros_components(root / "src" / "roslurk" / "ros_msgs.json.gz")
    ported = ported_components(root / "src" / "roslurk" / "xxh3.py")
    text = notices(npm + fonts, ros, (root / "LICENSE").read_text(encoding="utf-8"), ported)
    out = Path(sys.argv[1])
    out.write_text(text, encoding="utf-8")
    print(f"{out}: {len(npm)} npm packages, {len(fonts)} fonts, {len(ros)} message packages, "
          f"{text.count('```text')} licence texts, {len(text.encode('utf-8'))} bytes")


if __name__ == "__main__":
    main()
