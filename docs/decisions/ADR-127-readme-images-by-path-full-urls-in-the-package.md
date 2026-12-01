# ADR-127: The README names its images by path; the build gives the package full URLs

## Status
Proposed: a builder's ruling, open for the owner. It replaces one ruling of
[ADR-126](ADR-126-readme-gifs-recorded-by-a-script-from-mock-systems.md): "The README links each GIF by an absolute
URL".

## Date
2026-12-01

## Context
ADR-126 linked each GIF as `https://raw.githubusercontent.com/mn297/roslurk/main/docs/media/SCENE.gif`, since PyPI
renders the same README and resolves no relative path.

Both repositories are private until the owner is convinced, and the README is what should convince. GitHub serves a
raw URL of a private repository only with a login token, so every image was broken, on the public repository and on
the development repository alike. The owner opened the README and saw no GIF.

GitHub draws an image that the README names by a path of its own repository, private or public. PyPI draws only a
full URL.

Decided by: the builder, on the owner's report.

## Decision
- The README names each image by its path in the repository, `docs/media/SCENE.gif`. It holds no
  `raw.githubusercontent.com` URL.
- `hatch_build.py` holds a metadata hook. It sets the package's description to the README with each image path
  replaced by `https://raw.githubusercontent.com/mn297/roslurk/main/PATH`. `pyproject.toml` declares the readme as
  dynamic, and names `README.md` for the sdist, which hatchling then no longer adds by itself.
- `tools/check_dist.py` reports each image of a built archive's description that has no `https://` URL, so a build
  that lost the hook fails.
- Links stay as they were: full `https://github.com/mn297/roslurk/blob/main/PATH` URLs.

## Alternatives Considered
### Keep the full URLs and look at the README in a local preview
No change to the build. Rejected: the owner judges the README on GitHub, and so does every reader of the development
repository, which stays private.

### Full URLs into the development repository
Rejected: it stays private, so PyPI and the public README would show nothing.

### The plugin `hatch-fancy-pypi-readme`
It does the same substitution from `pyproject.toml`. Rejected: one more build dependency for one regular expression,
and hatchling loads `hatch_build.py` for every build already.

### Pin the URLs to the release's tag in place of `main`
The page of an old release on PyPI would keep its own GIFs. Not done: every other link of the README names `main`.
It is one line to change when a release renames or drops a GIF.

## Consequences
- The GIFs draw on GitHub in both repositories while they are private, and in a local Markdown preview.
- On PyPI they draw only when `mn297/roslurk` is public and its `main` holds the files. A page uploaded before that
  shows broken images.
- The README in the repository and the description in the package differ by those seven URLs.
- A wheel built from the sdist needs `README.md` in the sdist, so the sdist's allow-list names it.
- Not seen yet: the README as GitHub draws it, and the page on PyPI.
