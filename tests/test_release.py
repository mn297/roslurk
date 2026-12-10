import argparse
import asyncio
import gzip
import hashlib
import io
import json
import os
import re
import subprocess
import tarfile
import tomllib
import zipfile
from importlib import metadata
from pathlib import Path

import pytest
from aiohttp.test_utils import TestClient, TestServer

from hatch_build import RAW, PageHook, PageMissing, ReadmeHook, absolute_images, page_files
from roslurk.cli import build_parser, main
from roslurk.server import DEFAULT_WEB_DIR, default_web_dir, make_app
from tests.helpers import ManualObserver
from tools.build_notices import (
    FONTS, Component, body, font_components, licence_of_text, notices, npm_components, ported_components,
    ros_components, versions_text,
)
from tools.check_dist import check_dist, image_problems, problems, read_archive, read_metadata
from tools.publish_snapshot import identity_problems, publish, tree_problems

ROOT = Path(__file__).parent.parent
PROJECT = tomllib.loads((ROOT / "pyproject.toml").read_text())
APACHE_SHA256 = "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30"
MIT_TEXT = """Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction."""


def test_f901_version_prints_the_installed_version(capsys, monkeypatch):
    with pytest.raises(SystemExit) as stop:
        main(["--version"])
    out, err = capsys.readouterr()
    assert stop.value.code == 0
    assert (out, err) == (f"roslurk {metadata.version('roslurk')}\n", "")
    assert metadata.version("roslurk") == PROJECT["project"]["version"]

    def no_distribution(name):
        raise metadata.PackageNotFoundError(name)

    monkeypatch.setattr(metadata, "version", no_distribution)
    with pytest.raises(SystemExit) as stop:
        main(["--version"])
    assert stop.value.code == 0
    assert capsys.readouterr() == ("roslurk unknown\n", "")


def test_f902_serve_finds_the_packaged_page_before_the_checkouts(tmp_path):
    package = tmp_path / "site-packages" / "roslurk"
    (package / "web").mkdir(parents=True)
    assert default_web_dir(package) == tmp_path / "web" / "dist"
    (package / "web" / "index.html").write_text("<p>packaged</p>")
    assert default_web_dir(package) == package / "web"
    assert DEFAULT_WEB_DIR == ROOT / "web" / "dist"

    async def get_index() -> str:
        async with TestClient(TestServer(make_app(ManualObserver(), default_web_dir(package)))) as client:
            return await (await client.get("/")).text()

    assert asyncio.run(get_index()) == "<p>packaged</p>"


def test_f903_the_build_hook_maps_the_page_or_refuses(tmp_path):
    page = tmp_path / "web" / "dist"
    page.mkdir(parents=True)
    for target in ("wheel", "sdist"):
        with pytest.raises(PageMissing, match="pixi run web-build"):
            page_files(tmp_path, target, "standard")
    assert page_files(tmp_path, "wheel", "editable") == {}
    (page / "index.html").write_text("<p>built</p>")
    assert page_files(tmp_path, "wheel", "standard") == {str(page): "roslurk/web"}
    assert page_files(tmp_path, "sdist", "standard") == {str(page): "web/dist"}
    assert page_files(tmp_path, "wheel", "editable") == {}

    build_data = {"force_include": {"/elsewhere": "kept"}}
    PageHook(str(tmp_path), {}, None, None, str(tmp_path), "wheel").initialize("standard", build_data)
    assert build_data["force_include"] == {"/elsewhere": "kept", str(page): "roslurk/web"}
    assert "custom" in PROJECT["tool"]["hatch"]["build"]["hooks"]


def test_f905_licence_files_and_fields():
    assert hashlib.sha256((ROOT / "LICENSE").read_bytes()).hexdigest() == APACHE_SHA256
    project = PROJECT["project"]
    assert project["license"] == "Apache-2.0 AND BSD-2-Clause AND BSD-3-Clause AND EPL-2.0 AND ISC AND MIT AND OFL-1.1"
    assert project["license-files"] == ["LICENSE", "NOTICE", "THIRD_PARTY_NOTICES.md"]
    assert all((ROOT / name).is_file() for name in project["license-files"])
    assert not [c for c in project["classifiers"] if c.startswith("License ::")]
    assert PROJECT["build-system"]["requires"] == ["hatchling>=1.27"]


def test_f906_notices_name_every_bundled_component():
    text = (ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
    lock = json.loads((ROOT / "web" / "package-lock.json").read_text())
    production = {key.rpartition("node_modules/")[2]: entry["version"]
                  for key, entry in lock["packages"].items() if key and not entry.get("dev")}
    assert not [name for name, version in production.items() if f"| `{name}` | {version} |" not in text]
    assert [name for name, *_ in FONTS] == ["@fontsource/ibm-plex-sans", "@fontsource/inter"]
    assert not [name for name, version, *_ in FONTS if f"| `{name}` | {version} | OFL-1.1 | OFL-1.1 |" not in text]
    fonts = font_components(ROOT / "web" / "src" / "fonts")
    assert [c.rights[0][:25] for c in fonts] == ["Copyright 2019 IBM Corp. ", "Copyright 2016 The Inter "]

    database = json.loads(gzip.decompress((ROOT / "src" / "roslurk" / "ros_msgs.json.gz").read_bytes()))
    packages = sorted({ros_type.split("/")[0] for ros_type in database["types"]})
    assert packages == sorted(database["packages"])
    for name in packages:
        row = next(line for line in text.splitlines() if line.startswith(f"| `{name}` | "))
        for distro, facts in database["packages"][name].items():
            # Each distribution's version stands in the row, before that distribution's name.
            assert re.search(rf"\b{re.escape(facts['version'])} \([^)]*\b{distro.capitalize()}\b", row), (name, distro)
    assert versions_text({"humble": "1.0", "jazzy": "2.0", "kilted": "2.0"}) == "1.0 (Humble); 2.0 (Jazzy, Kilted)"
    count = f"{len(packages)} ROS 2 message packages"
    assert count in text and count in (ROOT / "NOTICE").read_text() and count in (ROOT / "README.md").read_text()

    words = " ".join(text.split())
    assert "roslurk distributes it under EPL-2.0" in words
    assert "https://github.com/kieler/elkjs (tag `0.12.1`)" in words and "https://github.com/eclipse-elk/elk" in words

    texts = {}
    for section in text.split("\n## Licence texts\n", 1)[1].split("\n### ")[1:]:
        heading, rest = section.split("\n", 1)
        texts[heading] = rest.split("```text\n", 1)[1].rsplit("\n```", 1)[0]
    assert sorted(texts) == ["Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "EPL-2.0", "ISC", "MIT", "OFL-1.1"]
    # The ported XXH3-128 hash: its row, and its text as the module's header holds it.
    assert ("| xxHash (XXH3-128) | commit `8ffd354` | BSD-2-Clause | BSD-2-Clause | "
            "`Copyright (C) 2012-2023 Yann Collet` | https://github.com/Cyan4973/xxHash |") in text
    (xxhash,) = ported_components(ROOT / "src" / "roslurk" / "xxh3.py")
    assert body(xxhash.text) == texts["BSD-2-Clause"] and "xxHash" in (ROOT / "NOTICE").read_text()
    # The OFL's lines that start with its term `Copyright Holder` stay in the text; they name no holder.
    assert "Copyright Holder(s) and the Author(s)" in texts["OFL-1.1"] and len(fonts[0].rights) == 1
    assert {heading: licence_of_text(body) for heading, body in texts.items()} == {h: h for h in texts}
    assert set(PROJECT["project"]["license"].split(" AND ")) == set(texts)
    assert texts["Apache-2.0"] == (ROOT / "LICENSE").read_text().strip("\n")
    assert licence_of_text("Do what you like with this software.") is None


def test_f906_the_generator_reads_a_lock_file_and_package_xml_files(tmp_path):
    web = tmp_path / "web"
    lock = {"packages": {
        "": {"name": "page"},
        "node_modules/a": {"version": "1.0.0", "license": "MIT", "resolved": "https://registry.example/a-1.0.0.tgz"},
        "node_modules/@s/c": {"version": "2.1.0", "license": "ISC"},
        "node_modules/tool": {"version": "9.0.0", "license": "MIT", "dev": True},
    }}
    for key, licence_file, licence_text, repository in (
        ("a", "LICENSE", f"MIT License\n\nCopyright (c) 2020 A Person\n\n{MIT_TEXT}\n", "owner/a"),
        ("@s/c", "LICENSE.md", "Copyright 2021 C Authors\n" + MIT_TEXT.replace('"', "'"),
         {"url": "git+https://h/s/c.git"}),
    ):
        folder = web / "node_modules" / key
        folder.mkdir(parents=True)
        (folder / licence_file).write_text(licence_text)
        (folder / "package.json").write_text(json.dumps({"repository": repository}))
    (web / "package-lock.json").write_text(json.dumps(lock))
    npm = npm_components(web)
    assert [(c.name, c.version, c.declared, c.sources, c.rights) for c in npm] == [
        ("@s/c", "2.1.0", "ISC", ("https://h/s/c",), ("Copyright 2021 C Authors",)),
        ("a", "1.0.0", "MIT", ("https://github.com/owner/a", "https://registry.example/a-1.0.0.tgz"),
         ("Copyright (c) 2020 A Person",)),
    ]

    database = tmp_path / "msgs.json.gz"
    types = {"p_msgs/msg/X": [], "p_msgs/msg/Y": [], "q_msgs/msg/Z": []}

    def write_database(old_p_msgs_licence: str) -> None:
        packages = {
            "p_msgs": {"humble": {"version": "1.2.0", "licences": [old_p_msgs_licence], "urls": {}},
                       "jazzy": {"version": "1.2.3", "licences": ["BSD"], "urls": {"repository": "https://h/p.git"}}},
            "q_msgs": {"jazzy": {"version": "0.1.0", "licences": ["Apache License 2.0"], "urls": {}}},
        }
        body = {"distros": ["humble", "jazzy"], "packages": packages, "types": types}
        database.write_bytes(gzip.compress(json.dumps(body).encode()))

    write_database("BSD")
    ros = ros_components(database)
    assert ros == [
        Component("p_msgs", "1.2.0 (Humble); 1.2.3 (Jazzy)", "BSD", ("https://h/p", "https://index.ros.org/p/p_msgs/")),
        Component("q_msgs", "0.1.0 (Jazzy)", "Apache License 2.0", ("https://index.ros.org/p/q_msgs/",)),
    ]

    apache = "Apache License\nVersion 2.0, January 2004\n"
    text = notices(npm, ros, apache)
    assert "| `@s/c` | 2.1.0 | ISC | MIT | `Copyright 2021 C Authors` | https://h/s/c |" in text
    row = ("| `p_msgs` | 1.2.0 (Humble); 1.2.3 (Jazzy) | BSD | copyright the package's authors | "
           "https://h/p ; https://index.ros.org/p/p_msgs/ |")
    assert row in text
    assert text.count("```text") == 2 and text.count("```text\nPermission is hereby granted") == 1
    assert "Message packages that declare this licence: `q_msgs`." in text
    assert notices(npm, ros, apache) == text

    write_database("MIT")
    with pytest.raises(SystemExit, match="p_msgs: its licence differs between distributions"):
        ros_components(database)
    with pytest.raises(SystemExit, match="x: its licence file is no text that MARKERS names"):
        notices([Component("x", "1", "Custom", (), (), "Do what you like.")], [], apache)
    with pytest.raises(SystemExit, match="x: offered under MIT OR ISC"):
        notices([Component("x", "1", "MIT OR ISC", (), (), MIT_TEXT)], [], apache)


UNITREE_RIGHTS = 'Copyright (c) 2016-2024 HangZhou YuShu TECHNOLOGY CO.,LTD. ("Unitree Robotics")'
UNITREE_TREE = "https://github.com/unitreerobotics/unitree_ros2/tree/668d1ec5a05d1c38d3306bdca7d59f2ba3581a88"


def test_f1258_the_notices_name_the_unitree_packages_with_their_commit_and_copyright(tmp_path):
    text = (ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
    for name in ("unitree_api", "unitree_go", "unitree_hg"):
        assert (f"| `{name}` | 668d1ec (Humble, Jazzy, Kilted, Lyrical) | BSD-3-Clause | `{UNITREE_RIGHTS}` | "
                f"{UNITREE_TREE} |") in text, name
    assert "Message packages that declare this licence: " in text and "`unitree_go`" in text.split("### BSD-3-Clause")[1]

    # The package.xml licence name reads as its SPDX id; a package with copyright lines gets no ROS index link.
    facts = {"version": "668d1ec", "licences": ["BSD 3-Clause License"], "urls": {"repository": UNITREE_TREE},
             "rights": [UNITREE_RIGHTS]}
    database = tmp_path / "msgs.json.gz"
    database.write_bytes(gzip.compress(json.dumps({
        "distros": ["humble", "jazzy"], "packages": {"unitree_go": {"humble": facts, "jazzy": facts}},
        "types": {"unitree_go/msg/BmsCmd": []}}).encode()))
    assert ros_components(database) == [Component(
        "unitree_go", "668d1ec (Humble, Jazzy)", "BSD-3-Clause", (UNITREE_TREE,), (UNITREE_RIGHTS,))]


INDEX_HTML = ('<script type="module" crossorigin src="/assets/index-abc.js"></script>\n'
              '<link rel="stylesheet" crossorigin href="/assets/index-abc.css">')
FONT_FILES = tuple(f"assets/{family}-latin-{weight}-normal-a1_B.woff2"
                   for family in ("inter", "ibm-plex-sans") for weight in (400, 600, 700))
PAGE_FILES = ("index.html", "assets/index-abc.js", "assets/index-abc.css", "assets/elk-worker.min-xyz.js", *FONT_FILES)
LICENCE_FILES = ("LICENSE", "NOTICE", "THIRD_PARTY_NOTICES.md")
PACKAGE_FILES = ("__init__.py", "cli.py", "server.py", "ros_msgs.json.gz", "demo/turtlesim.json", "demo/amr.json",
                 "demo/samples/amr_scan.cdr")
GOOD = {
    "wheel": [
        *(f"roslurk/{name}" for name in PACKAGE_FILES),
        *(f"roslurk/web/{name}" for name in PAGE_FILES),
        *(f"roslurk-0.1.0.dist-info/{name}" for name in ("METADATA", "WHEEL", "RECORD", "entry_points.txt")),
        *(f"roslurk-0.1.0.dist-info/licenses/{name}" for name in LICENCE_FILES),
    ],
    "sdist": [
        *(f"roslurk-0.1.0/{name}" for name in ("PKG-INFO", "pyproject.toml", "README.md", "hatch_build.py")),
        *(f"roslurk-0.1.0/{name}" for name in (".gitignore", *LICENCE_FILES)),
        *(f"roslurk-0.1.0/src/roslurk/{name}" for name in PACKAGE_FILES),
        *(f"roslurk-0.1.0/web/dist/{name}" for name in PAGE_FILES),
    ],
}
# For each kind: the archive's root folder, then how `problems` writes the package, the page and the licence folder.
PLACES = {"wheel": ("", "roslurk", "roslurk/web", "*.dist-info/licenses/"),
          "sdist": ("roslurk-0.1.0/", "src/roslurk", "web/dist", "")}


@pytest.mark.parametrize("kind", ["wheel", "sdist"])
def test_f904_check_dist_names_each_missing_and_each_stray_file(kind):
    good = GOOD[kind]
    root, package, page, licences = PLACES[kind]
    assert problems(good, kind, INDEX_HTML) == []
    assert problems([*good, f"{root}{page}/assets/index-abc.js.map"], kind, INDEX_HTML) == []

    for gone, text in (
        ("/index.html", f"{page}/index.html"),
        ("/index-abc.css", f"{page}/assets/index-abc.css, which index.html names"),
        ("/elk-worker.min-xyz.js", f"{page}/assets/elk-worker.min-*.js"),
        ("/inter-latin-600-normal-a1_B.woff2", f"{page}/assets/inter-latin-600-normal-*.woff2"),
        ("/NOTICE", f"{licences}NOTICE"),
        ("/ros_msgs.json.gz", f"{package}/ros_msgs.json.gz"),
        ("/server.py", f"{package}/server.py"),
    ):
        rest = [name for name in good if not name.endswith(gone)]
        assert len(rest) == len(good) - 1
        assert problems(rest, kind, None if gone == "/index.html" else INDEX_HTML) == [f"{kind}: missing: {text}"]

    for stray in ("tests/test_cli.py", "dds.json", "web/node_modules/react/index.js", "src/roslurk/web/index.html",
                  f"{page}/assets/deep/x.js", "docs/shots/networks/systems-dark.png", ".claude/settings.json"):
        assert problems([*good, root + stray], kind, INDEX_HTML) == [f"{kind}: not allowed: {root}{stray}"]
    assert problems([*GOOD["sdist"], "elsewhere/x.py"], "sdist", INDEX_HTML) == ["sdist: not allowed: elsewhere/x.py"]


@pytest.mark.parametrize("kind", ["wheel", "sdist"])
def test_f1075_check_dist_wants_both_demo_robots_and_allows_only_their_samples(kind):
    good = GOOD[kind]
    root, package, _, _ = PLACES[kind]
    for name in ("turtlesim", "amr"):
        rest = [path for path in good if not path.endswith(f"/demo/{name}.json")]
        assert problems(rest, kind, INDEX_HTML) == [f"{kind}: missing: {package}/demo/{name}.json"]
    assert problems([*good, f"{root}{package}/demo/samples/turtlesim_turtle1_pose.cdr"], kind, INDEX_HTML) == []
    for stray in ("demo/notes.txt", "demo/samples/deep/x.cdr"):
        assert problems([*good, f"{root}{package}/{stray}"], kind, INDEX_HTML) == [
            f"{kind}: not allowed: {root}{package}/{stray}"]


def test_f904_check_dist_reads_a_wheel_and_an_sdist(tmp_path, capsys):
    wheel = tmp_path / "roslurk-0.1.0-py3-none-any.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        for name in GOOD["wheel"]:
            archive.writestr(name, INDEX_HTML if name.endswith("index.html") else "x")
    sdist = tmp_path / "roslurk-0.1.0.tar.gz"
    with tarfile.open(sdist, "w:gz") as archive:
        for name in [*GOOD["sdist"], "roslurk-0.1.0/dds.json"]:
            data = (INDEX_HTML if name.endswith("index.html") else "x").encode()
            member = tarfile.TarInfo(name)
            member.size = len(data)
            archive.addfile(member, io.BytesIO(data))
    assert read_archive(wheel) == ("wheel", GOOD["wheel"], INDEX_HTML)
    assert check_dist(tmp_path) == 1
    out = capsys.readouterr().out
    assert "sdist: not allowed: roslurk-0.1.0/dds.json" in out and "check_dist: 1 problem\n" in out and out.isascii()
    wheel.unlink()
    assert check_dist(tmp_path) == 1
    assert "expected one wheel and one sdist" in capsys.readouterr().out


def _git(repo, *args):
    done = subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True)
    return done.stdout.strip()


def _commit(repo, version, text):
    (repo / "pyproject.toml").write_text(f'[project]\nversion = "{version}"\n')
    (repo / "notes.txt").write_text(text)
    _git(repo, "add", ".")
    _git(repo, "-c", "commit.gpgsign=false", "commit", "--quiet", "-m", "work")


def test_f987_publish_snapshot_sends_one_commit_per_release_and_refuses_a_leak(tmp_path, monkeypatch, capsys):
    for role in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{role}_NAME", "someone")
        monkeypatch.setenv(f"GIT_{role}_EMAIL", "someone@users.noreply.github.com")
    public, repo = tmp_path / "public.git", tmp_path / "dev"
    subprocess.run(["git", "init", "--quiet", "--bare", str(public)], check=True)
    subprocess.run(["git", "init", "--quiet", "-b", "main", str(repo)], check=True)
    _commit(repo, "1.2.3", "first")
    _commit(repo, "1.2.3", "second")

    assert publish(repo, str(public), push=False, tag=False) == 0
    assert _git(public, "for-each-ref") == ""
    assert publish(repo, str(public), push=True, tag=True) == 0
    assert _git(public, "for-each-ref", "--format=%(refname)").split() == ["refs/heads/main", "refs/tags/v1.2.3"]
    assert _git(public, "log", "--format=%s|%ae|%ce", "main").splitlines() == [
        "roslurk 1.2.3|someone@users.noreply.github.com|someone@users.noreply.github.com"
    ]
    assert _git(public, "rev-parse", "main^{tree}") == _git(repo, "rev-parse", "HEAD^{tree}")

    assert publish(repo, str(public), push=True, tag=False) == 0  # the same tree again adds no commit
    assert _git(public, "rev-list", "--count", "main") == "1"
    _commit(repo, "1.2.4", "third")
    assert publish(repo, str(public), push=True, tag=False) == 0
    assert _git(public, "log", "--format=%s", "main").splitlines() == ["roslurk 1.2.4", "roslurk 1.2.3"]
    capsys.readouterr()

    foreign = "someone@" + "mail.test"  # in two parts, so that this file itself holds no foreign address
    _commit(repo, "1.2.5", f"fine\nran in {Path.home()}/ws\nwrite to {foreign}\n")
    assert publish(repo, str(public), push=True, tag=False) == 1
    out = capsys.readouterr().out
    assert "home directory in notes.txt:2\n" in out and "mail address in notes.txt:3\n" in out
    assert "2 problems, nothing pushed\n" in out and str(Path.home()) not in out and foreign not in out
    assert _git(public, "rev-list", "--count", "main") == "2"

    _commit(repo, "1.2.5", "fourth")
    assert publish(repo, str(public), push=False, tag=False, fresh=True) == 1  # the tag v1.2.3 names a release
    assert "holds a release tag" in capsys.readouterr().out
    _git(public, "tag", "-d", "v1.2.3")
    assert publish(repo, str(public), push=False, tag=False, fresh=True) == 0
    assert _git(public, "log", "--format=%s", "main").splitlines() == ["roslurk 1.2.5"]
    assert _git(public, "rev-parse", "main^{tree}") == _git(repo, "rev-parse", "HEAD^{tree}")
    capsys.readouterr()

    (repo / "notes.txt").write_text("not committed")
    assert publish(repo, str(public), push=True, tag=False) == 1
    assert "the checkout has uncommitted changes\n" in capsys.readouterr().out

    # A plain host name, such as the Mac that macOS names a Mac, is no leak; any other host name is.
    _commit(repo, "1.2.6", "runs on macOS\nbuilt on robot-pc\n")
    assert tree_problems(repo, "/nowhere", "Mac") == []
    assert tree_problems(repo, "/nowhere", "robot-pc") == ["host name in notes.txt:2"]
    monkeypatch.setenv("GIT_AUTHOR_EMAIL", foreign)
    assert identity_problems(repo) == ["the author address of a new commit is not a GitHub noreply address"]


def test_f907_readme_opens_with_install_and_holds_no_relative_link():
    text = (ROOT / "README.md").read_text()
    assert re.findall(r"^## (.+)$", text, re.MULTILINE)[0] == "Install"
    install = text.split("\n## Install\n", 1)[1].split("\n## ", 1)[0]
    for words in ("pip install roslurk", "pipx run roslurk", "uvx roslurk", "Python 3.12", "Linux", "aarch64",
                  "### From source", "pixi install"):
        assert words in install, words

    pictures = re.findall(r"!\[[^\]]*\]\(([^)\s]+)\)", text)
    assert [target for target in pictures if not (ROOT / target).is_file()] == [], "an image names a file by its path"
    targets = re.findall(r"(?<!!)\[[^\]]*\]\(([^)\s]+)\)", text) + re.findall(r'(?:src|href)="([^"]+)"', text)
    assert len(targets) > 10
    assert not [target for target in targets if not target.startswith(("https://", "http://", "#"))]
    repo = "https://github.com/mn297/roslurk/"
    files = [target.removeprefix(repo).split("/", 2) for target in targets if target.startswith(repo)]
    for view, _branch, path in files:
        there = ROOT / path.split("#")[0]
        assert (view, there.is_dir()) in (("blob", False), ("tree", True)) and there.exists(), path

    assert not [target for target in targets if "START-HERE" in target]
    assert f"{repo}blob/main/CONTRIBUTING.md" in targets
    words = " ".join(text.split())
    assert "roslurk is not affiliated with or endorsed by Open Robotics. ROS is a trademark of Open Robotics." in words
    assert text.rstrip().endswith("ROS is a trademark of Open Robotics.")
    assert f"{repo}blob/main/LICENSE" in targets and f"{repo}blob/main/THIRD_PARTY_NOTICES.md" in targets


def test_f992_the_package_description_gets_each_readme_image_as_a_full_url(tmp_path):
    text = "![a b](docs/media/graph.gif)\n[link](docs/x.md) ![c](./docs/media/cli.gif) ![d](https://example.org/e.gif)"
    assert absolute_images(text) == (f"![a b]({RAW}docs/media/graph.gif)\n"
                                     f"[link](docs/x.md) ![c]({RAW}docs/media/cli.gif) ![d](https://example.org/e.gif)")
    assert RAW == "https://raw.githubusercontent.com/mn297/roslurk/main/"

    readme = (ROOT / "README.md").read_text()
    shown = re.findall(r"!\[[^\]]*\]\(([^)\s]+)\)", absolute_images(readme))
    assert len(shown) == 7 and all(target.startswith(f"{RAW}docs/media/") for target in shown)

    (tmp_path / "README.md").write_text(text)
    fields: dict = {}
    ReadmeHook(str(tmp_path), {}).update(fields)
    assert fields == {"readme": {"content-type": "text/markdown", "text": absolute_images(text)}}
    assert PROJECT["project"]["dynamic"] == ["readme"] and "readme" not in PROJECT["project"]
    assert "custom" in PROJECT["tool"]["hatch"]["metadata"]["hooks"]
    # hatchling puts no readme into an sdist when a hook sets it, and a wheel built from the sdist reads the file.
    assert "README.md" in PROJECT["tool"]["hatch"]["build"]["targets"]["sdist"]["only-include"]

    assert image_problems("sdist", absolute_images(text)) == []
    assert image_problems("wheel", text) == [
        "wheel: image without a full URL in the description: docs/media/graph.gif",
        "wheel: image without a full URL in the description: ./docs/media/cli.gif",
    ]
    wheel = tmp_path / "roslurk-0.1.0-py3-none-any.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr("roslurk-0.1.0.dist-info/METADATA", "Name: roslurk\n\n" + text)
    sdist = tmp_path / "roslurk-0.1.0.tar.gz"
    with tarfile.open(sdist, "w:gz") as archive:
        data = ("Name: roslurk\n\n" + absolute_images(text)).encode()
        member = tarfile.TarInfo("roslurk-0.1.0/PKG-INFO")
        member.size = len(data)
        archive.addfile(member, io.BytesIO(data))
    assert len(image_problems("wheel", read_metadata(wheel))) == 2
    assert image_problems("sdist", read_metadata(sdist)) == []


def test_f909_workflows_build_with_pixi_and_store_no_token():
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text()
    publish = (ROOT / ".github" / "workflows" / "publish.yml").read_text()
    for command in ("pixi run test", "pixi run web-install", "pixi run web-test", "pixi run web-build",
                    "pixi run -e release build"):
        assert command in ci, command
    assert "pixi run -e release build" in publish
    assert re.search(r"^  push:\n    tags: \[\"v\*\"\]$", publish, re.MULTILINE)
    assert "id-token: write" in publish and "pypa/gh-action-pypi-publish@" in publish
    assert 'version = \\"${GITHUB_REF_NAME#v}\\"' in publish
    for text in (ci, publish):
        assert "prefix-dev/setup-pixi@" in text and "locked: true" in text
        assert "secrets." not in text and "password" not in text and "token:" not in text.replace("id-token:", "")


def test_f988_each_time_budget_takes_the_scale_and_both_workflows_set_it():
    for name in ("ci.yml", "publish.yml"):
        text = (ROOT / ".github" / "workflows" / name).read_text()
        assert re.search(r'run: pixi run test\n        env:\n(?:          #.*\n)*          ROSLURK_BUDGET_SCALE: "3"\n', text)
    budgets = [match for path in sorted((ROOT / "tests").glob("test_*.py"))
               for match in re.finditer(r"^def (test_c\d+\w*)\(([^)]*)\):", path.read_text(), re.MULTILINE)]
    assert len(budgets) >= 9
    assert [match.group(1) for match in budgets if "budget_scale" not in match.group(2)] == []


RELEASE_FILES = (
    "README.md", "CHANGELOG.md", "SECURITY.md", "CONTRIBUTING.md", "LICENSE", "NOTICE", "pyproject.toml", "pixi.toml",
    "hatch_build.py", "tools/build_notices.py", "tools/check_dist.py", ".github/workflows/ci.yml",
    ".github/workflows/publish.yml",
)
ADDRESS = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[A-Za-z]{2,}")


def test_f910_public_files_name_every_command_and_no_address():
    version = PROJECT["project"]["version"]
    changelog = (ROOT / "CHANGELOG.md").read_text()
    assert re.search(r"^## (\S+)", changelog, re.MULTILINE).group(1) == version
    (commands,) = [a for a in build_parser()._actions if isinstance(a, argparse._SubParsersAction)]
    assert not [name for name in commands.choices if f"`roslurk {name}" not in changelog]

    security = (ROOT / "SECURITY.md").read_text()
    assert "private vulnerability reporting" in security
    assert "https://github.com/mn297/roslurk/security/advisories/new" in security
    contributing = (ROOT / "CONTRIBUTING.md").read_text()
    assert "(CONSTRAINTS.md)" in contributing and "(spec/capability-map.md)" in contributing
    assert "START-HERE" not in contributing  # the builders' status log is no reader's first stop

    assert ADDRESS.findall("a.b+c@mail.example.org, setup-pixi@v0.9.6, checkout@v7") == ["a.b+c@mail.example.org"]
    found = {address for name in RELEASE_FILES for address in ADDRESS.findall((ROOT / name).read_text())}
    assert found == {"mn297@users.noreply.github.com"}



def test_f972_a_fast_test_runs_with_no_variable_of_a_ros_shell():
    from tests.helpers import ROS_SHELL

    assert [name for name in ROS_SHELL if name in os.environ] == []


def test_f971_python_3_12_or_3_13_and_cyclonedds_11_1():
    project = PROJECT["project"]
    assert project["requires-python"] == ">=3.12,<3.14"
    python = "Programming Language :: Python :: 3."
    versions = [c.rsplit(" :: ", 1)[1] for c in project["classifiers"] if c.startswith(python)]
    assert versions == ["3.12", "3.13"]
    assert "cyclonedds>=11.1,<11.2" in project["dependencies"] and "eclipse-zenoh>=1.10,<2" in project["dependencies"]
    pixi = tomllib.loads((ROOT / "pixi.toml").read_text())
    assert pixi["pypi-dependencies"]["cyclonedds"] == ">=11.1,<11.2"
    assert pixi["pypi-dependencies"]["eclipse-zenoh"] == ">=1.10,<2"
    install = (ROOT / "README.md").read_text().split("\n## Install\n", 1)[1].split("\n## ", 1)[0]
    words = " ".join(install.split())
    for text in ("Python 3.12 or 3.13", "uvx --python 3.13 roslurk", "pipx install --python python3.13 roslurk",
                 "Python 3.14"):
        assert text in words, text


def test_f1129_eclipse_zenoh_is_a_dependency_and_notice_and_readme_say_so():
    assert "eclipse-zenoh>=1.10,<2" in PROJECT["project"]["dependencies"]
    pixi = tomllib.loads((ROOT / "pixi.toml").read_text())
    assert pixi["pypi-dependencies"]["eclipse-zenoh"] == ">=1.10,<2"
    readme = (ROOT / "README.md").read_text()
    install = readme.split("\n## Install\n", 1)[1].split("\n## ", 1)[0]
    for name, text in (("NOTICE", (ROOT / "NOTICE").read_text()), ("install", install)):
        words = " ".join(text.split())
        for phrase in ("three packages", "eclipse-zenoh", "EPL-2.0 or Apache-2.0"):
            assert phrase in words, (name, phrase)
    words = " ".join(readme.split())
    for phrase in ("--on zenoh:", "`zenoh:80`", "Zenoh routers on other hosts or ports"):
        assert phrase in words, phrase


def test_f985_security_and_readme_say_what_a_snapshot_discloses():
    security = " ".join((ROOT / "SECURITY.md").read_text().split())
    for words in ("host name", "executable", "dump", "--record", "share"):
        assert words in security, words
    readme = (ROOT / "README.md").read_text()
    after = " ".join(readme.split("Save a snapshot and read it later:", 1)[1].split("\n### ", 1)[0].split())
    for words in ("host name", "executable", "--record"):
        assert words in after, words


def test_f986_the_first_changelog_entry_describes_the_release_as_it_is():
    changelog = (ROOT / "CHANGELOG.md").read_text()
    first = re.search(r"^## (.+)$", changelog, re.MULTILINE).group(1)
    assert re.fullmatch(re.escape(PROJECT["project"]["version"]) + r" \(\d{4}-\d\d-\d\d\)", first), first
    entry = " ".join(changelog.split("\n## 0.1.0 (2026-12-01)\n", 1)[1].split("\n## ", 1)[0].split())
    for words in ("no longer", "not released yet"):
        assert words not in entry.lower(), words
    for words in ("timeline", "--history", "--record", "--from FILE", "executable", "Humble", "Iron", "Jazzy", "Kilted",
                  "Lyrical", "Rolling"):
        assert words in entry, words
