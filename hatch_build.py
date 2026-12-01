"""Put the built page into each roslurk wheel and sdist, and give the package the README with full image URLs.

hatchling loads this file for every build of the project. Vite writes the page to `web/dist`, which git
ignores, so no build takes it unless this hook names it. A wheel carries the page beside `server.py`, where
`roslurk serve` looks first. An sdist carries it at its checkout path, so a wheel built from the unpacked
sdist finds it with no Node. An editable build gets nothing: it serves the checkout's own `web/dist`, and
it must work before the page is built. A standard build that finds no page stops.

The README names each image by its path in the repository, which GitHub draws in a private repository too. PyPI
loads an image only from a full URL, so the package's description gets the README with each such path as the URL of
that file on the public `main` branch.
"""

import re
from pathlib import Path
from typing import Any

from hatchling.builders.hooks.plugin.interface import BuildHookInterface
from hatchling.metadata.plugin.interface import MetadataHookInterface

PAGE = "web/dist"
PACKAGED_PAGE = "roslurk/web"
README = "README.md"
RAW = "https://raw.githubusercontent.com/mn297/roslurk/main/"  # serves a file of the public main branch as bytes
IMAGE = re.compile(r"(!\[[^\]]*\]\()([^)\s]+)(\))")  # a Markdown image: `![alt](`, the target, `)`


class PageMissing(Exception):
    """A standard build that found no built page, with the command that builds one."""


def page_files(root: Path, target: str, version: str) -> dict[str, str]:
    """Map the built page's folder under `root` to its path inside a wheel or an sdist.

    `target` is `wheel` or `sdist`. `version` is hatchling's word for the kind of build: `standard` or
    `editable`. An editable build maps nothing. A standard build with no `index.html` raises `PageMissing`.
    """
    if version == "editable":
        return {}
    page = root / PAGE
    if not (page / "index.html").is_file():
        raise PageMissing(f"{page / 'index.html'} is missing; build the page first: pixi run web-build")
    return {str(page): PACKAGED_PAGE if target == "wheel" else PAGE}


class PageHook(BuildHookInterface):
    """Add the built page to each standard wheel and sdist that hatchling builds."""

    def initialize(self, version: str, build_data: dict[str, Any]) -> None:
        # hatchling copies a `force_include` folder whole, files that git ignores included.
        build_data["force_include"].update(page_files(Path(self.root), self.target_name, version))


def absolute_images(text: str) -> str:
    """Return Markdown `text` with each image whose target is a path of the repository aimed at that file's raw URL.

    A target that is a URL already stays as it is.
    """

    def full(match: re.Match[str]) -> str:
        opening, target, closing = match.groups()
        return match.group(0) if "://" in target else f"{opening}{RAW}{target.removeprefix('./')}{closing}"

    return IMAGE.sub(full, text)


class ReadmeHook(MetadataHookInterface):
    """Set the package's description to the README with each image as a full URL, which PyPI can load."""

    def update(self, metadata: dict[str, Any]) -> None:
        text = (Path(self.root) / README).read_text(encoding="utf-8")
        metadata["readme"] = {"content-type": "text/markdown", "text": absolute_images(text)}
