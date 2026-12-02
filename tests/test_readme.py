import argparse
import re
from pathlib import Path

from roslurk.cli import build_parser

README = Path(__file__).parent.parent / "README.md"


def test_f150_readme_names_every_command():
    text = README.read_text()
    (commands,) = [a for a in build_parser()._actions if isinstance(a, argparse._SubParsersAction)]
    missing = [name for name in commands.choices if f"roslurk {name}" not in text]
    assert not missing, missing
    for form in ("--on 77", "77:lo", "dds:77:lo"):
        assert form in text, form
    for code in ("0", "1", "2"):
        assert re.search(rf"^\| *`?{code}`? *\|", text, re.MULTILINE), f"no table row for exit code {code}"


def test_f994_readme_opens_the_browser_page_right_after_the_install_line():
    text = README.read_text()
    install = text.split("\n## Install\n", 1)[1].split("\n## ", 1)[0]
    before, launch = install.split("\n### Open it in a browser\n", 1)
    assert "pip install roslurk\n" in before and "\n### " not in before
    launch = launch.split("\n### ", 1)[0]
    for words in ("roslurk serve\n", "http://127.0.0.1:8767", "uvx roslurk serve", "serve --on ", "ssh -L 8767:127.0.0.1:8767"):
        assert words in launch, words
    assert "[Open it in a browser](#open-it-in-a-browser)" in text
    # GitHub draws a block of output like a block of commands, so a sentence must part the two.
    assert "```text" not in launch
    assert not re.findall(r"```sh\n(?:(?!```).*\n)*```\n\s*```text\n.*", text)


def test_f725_readme_shows_the_trace_commands():
    text = README.read_text()
    for command in ("graph", "path", "diff", "watch", "wait"):
        assert re.search(rf"^### .*\n(?:(?!^### ).*\n)*?.*roslurk {command}\b", text, re.MULTILINE), command
    assert "--mermaid" in text
    assert re.search(r"^\| 1, `diff` \|", text, re.MULTILINE), "no diff row in the exit-code table"
    words = " ".join(text.split())
    assert "is when roslurk saw the change" in words
    assert "up to 20 s late" in words


def test_f1008_readme_says_which_distributions_were_measured():
    text = README.read_text()
    section = text.split("\n## Supported ROS 2 distributions\n", 1)[1].split("\n## ", 1)[0]
    rows = [line for line in section.splitlines() if line.startswith("| ")]
    for distro in ("Humble", "Iron", "Jazzy", "Kilted", "Lyrical", "Rolling"):
        vendors = {vendor for line in rows if line.startswith(f"| {distro} ")
                   for vendor in ("Fast DDS", "Cyclone DDS") if f"| {vendor} " in line}
        assert vendors == {"Fast DDS", "Cyclone DDS"}, distro
    assert re.search(r"\b20\d\d-\d\d-\d\d\b", section), "no date of the measurement"
    for words in ("rmw_zenoh", "Connext", "Discovery Server", "ROS_LOCALHOST_ONLY", "ROS_AUTOMATIC_DISCOVERY_RANGE",
                  "pixi run test-distro"):
        assert words in section, words
    # A paragraph that names the localhost variable of Iron and later also names Humble's.
    for paragraph in text.split("\n\n"):
        if "ROS_AUTOMATIC_DISCOVERY_RANGE" in paragraph and "```" not in paragraph:
            assert "ROS_LOCALHOST_ONLY" in paragraph, paragraph[:80]


def test_f1037_readme_and_changelog_say_how_the_scan_reports_and_what_its_quick_look_sends():
    text = README.read_text()
    scan = " ".join(text.split("\n## What the scan sends, and what it cannot hear\n", 1)[1].split("\n## ", 1)[0].split())
    for words in ("physical interface", "ROS_DOMAIN_ID", "--passive", "subscribes to no topic"):
        assert words in scan, words
    serve = " ".join(text.split("\n## Look at the graph in a browser\n", 1)[1].split("\n## ", 1)[0].split())
    for words in ("while the scan runs", "Rows from a scan"):
        assert words in serve, words
    assert "roslurk scan --json --stream" in text
    changelog = (README.parent / "CHANGELOG.md").read_text()
    entry = " ".join(changelog.split("\n## 0.1.0 (2026-12-01)\n", 1)[1].split("\n## ", 1)[0].split())
    for words in ("--stream", "physical interface", "while the scan runs"):
        assert words in entry, words
    security = " ".join((README.parent / "SECURITY.md").read_text().split())
    for words in ("physical interface", "scan --passive"):
        assert words in security, words


def test_f1076_readme_says_how_to_open_the_demos_and_gives_a_command_that_needs_no_robot():
    text = README.read_text()
    for row in ("`demo        mock turtlesim, not a live system`", "`demo-amr    mock AMR, not a live system`"):
        assert row in text, row
    assert "`roslurk --on demo`" in text


def test_f1090_readme_opens_with_four_badges_that_are_no_images_of_the_tree():
    text = README.read_text()
    head, _, rest = text.partition("</p>")
    assert head.startswith("# roslurk\n\n<p>\n"), "the badge line stands directly under the title"
    badges = re.findall(r'<a href="([^"]+)"><img src="([^"]+)" alt="([^"]+)"></a>', head)
    assert [alt for _, _, alt in badges] == ["PyPI version", "Python versions", "License: Apache-2.0", "CI status"]
    assert [src for _, src, _ in badges if not src.startswith("https://img.shields.io/")] == []
    links = ("https://pypi.org/project/roslurk/", "https://github.com/mn297/roslurk/")
    assert [href for href, _, _ in badges if not href.startswith(links)] == []
    assert "<img" not in rest, "every other image is a Markdown image, which F990 checks"
    assert "![" not in head, "a badge is no Markdown image: the build would aim it at a file of the tree"
