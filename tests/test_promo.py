"""Checks of the README's GIFs and of the recorder's scene table; none starts a browser, a node or ffmpeg."""

import re
import socket
from pathlib import Path

import pytest

from tools.demo_systems import systems
from tools.promo import ENCODINGS, MAX_BYTES, SCENES, arguments, busy_domains, media

ROOT = Path(__file__).parent.parent
MEDIA = "docs/media/"  # the README names a GIF by its path in the repository, which GitHub draws in a private one
SET_BYTES = 24_000_000  # the most the GIFs may weigh together


def images(text: str) -> list[tuple[str, str]]:
    """List the (alt text, target) of each Markdown image in `text`."""
    return re.findall(r"!\[([^\]]*)\]\(([^)\s]+)\)", text)


def test_f990_every_readme_gif_is_a_file_of_the_tree_under_the_size_limits():
    text = (ROOT / "README.md").read_text()
    shown = images(text)
    assert shown, "the README shows no image"
    assert [target for _, target in shown if not target.startswith(MEDIA)] == []
    files = [ROOT / "docs" / "media" / target.removeprefix(MEDIA) for _, target in shown]
    assert [path.name for path in files if not path.is_file()] == []
    assert [path.name for path in files if path.read_bytes()[:6] != b"GIF89a"] == []
    assert [path.name for path in files if path.stat().st_size > MAX_BYTES] == []
    assert sum(path.stat().st_size for path in files) <= SET_BYTES
    # An alt text says what the GIF shows, for a reader who sees no image: PyPI offline, or a screen reader.
    assert [target for alt, target in shown if len(alt.split()) < 8] == []
    # A full URL into the public repository draws nothing while that repository is private; the build writes them.
    assert "raw.githubusercontent.com" not in text


def test_f990_each_scene_has_a_gif_in_the_readme_and_the_hero_stands_before_install():
    text = (ROOT / "README.md").read_text()
    names = [target.removeprefix(MEDIA).removesuffix(".gif") for _, target in images(text)]
    assert sorted(names) == sorted(SCENES), "one GIF per scene, each shown once"
    assert sorted(path.stem for path in (ROOT / "docs" / "media").glob("*.gif")) == sorted(SCENES)
    intro = text.split("\n## ", 1)[0]
    assert [target for _, target in images(intro)] == [f"{MEDIA}graph.gif"]
    assert intro.index("![") > intro.index("you see your whole ROS 2 network"), "the hero follows the opening paragraph"


def test_f990_each_scene_names_known_systems_and_has_a_playwright_scene():
    known = systems()
    spec = (ROOT / "web" / "promo" / "scenes.spec.ts").read_text()
    assert re.findall(r"^test\('(\w+)'", spec, re.MULTILINE) == list(SCENES)
    for name, scene in SCENES.items():
        assert set(scene.names) <= set(known), name
        assert scene.on is None or scene.on in scene.names, name
        assert scene.serve or scene.on is None, name
    pixi = (ROOT / "pixi.toml").read_text()
    assert 'promo = "python -m tools.promo"' in pixi and re.search(r"^ffmpeg = ", pixi, re.MULTILINE)


def test_f993_every_gif_is_captured_at_2x_and_at_least_1400_px_wide():
    # Bytes 6 and 7 of a GIF hold its width, low byte first.
    narrow = {path.name: width for path in (ROOT / "docs" / "media").glob("*.gif")
              if (width := int.from_bytes(path.read_bytes()[6:8], "little")) < 1400}
    assert narrow == {}
    assert min(width for _, width in ENCODINGS) >= 1400
    config = (ROOT / "web" / "promo" / "playwright.config.ts").read_text()
    assert "deviceScaleFactor: FRAME.scale" in config and "--force-device-scale-factor=${FRAME.scale}" in config
    assert re.search(r"^font-jetbrains-mono = ", (ROOT / "pixi.toml").read_text(), re.MULTILINE)


def test_f990_a_domain_with_a_bound_participant_port_is_busy():
    domain = 229  # its first participant port is 7410 + 250 * 229 = 64660; no test system runs there
    assert busy_domains([domain]) == []
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as held:
        held.bind(("127.0.0.1", 7410 + 250 * domain))
        assert busy_domains([domain, domain - 1]) == [domain]


def test_f1092_the_dark_set_holds_one_gif_per_scene_under_the_size_limits():
    files = sorted((ROOT / "docs" / "media" / "dark").glob("*"))
    assert [path.name for path in files] == sorted(f"{name}.gif" for name in SCENES)
    assert [path.name for path in files if path.read_bytes()[:6] != b"GIF89a"] == []
    assert [path.name for path in files if path.stat().st_size > MAX_BYTES] == []
    assert sum(path.stat().st_size for path in files) <= SET_BYTES
    # Bytes 6 and 7 of a GIF hold its width, low byte first.
    assert [path.name for path in files if int.from_bytes(path.read_bytes()[6:8], "little") < 1400] == []


def test_f1092_the_recorder_records_the_readmes_light_set_unless_asked_for_dark():
    assert arguments().parse_args([]).theme == "light"
    assert arguments().parse_args(["--theme", "dark"]).theme == "dark"
    with pytest.raises(SystemExit):
        arguments().parse_args(["--theme", "sepia"])
    assert media("light") == (ROOT / "docs" / "media").resolve()
    assert media("dark") == (ROOT / "docs" / "media" / "dark").resolve()
    spec = (ROOT / "web" / "promo" / "scenes.spec.ts").read_text()
    assert "const FRAMING = `legend=false&doctorList=false&table=false&theme=${RUN.theme}`" in spec
    # The doctor scene opens its own address, without FRAMING, so it names the theme itself.
    assert len(re.findall(r"openStage\(page, `\?on=\$\{cell\}[^`]*&theme=\$\{RUN\.theme\}`", spec)) == 1
