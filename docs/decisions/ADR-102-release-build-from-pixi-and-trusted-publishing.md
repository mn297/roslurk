# ADR-102: One pixi task builds the release files; a version tag publishes them to PyPI with trusted publishing

## Status
Proposed: a builder's ruling, open for the owner. No workflow has run yet.

## Date
2026-11-30

## Context
A release needs the page built, an sdist, a wheel built from that sdist, and a check that both hold what they should.
The project sets up every environment with pixi. A packager who runs the steps by hand can skip one: the wheel of
2026-11-30 had no page, and the first sdist took every untracked file of the checkout, 6.3 MB.

PyPI accepts an upload from a GitHub Actions job that proves its identity with a short-lived OIDC token ("trusted
publishing"). The repository then stores no PyPI token.

Decided by: the builder. The task brief named trusted publishing.

## Decision
- A pixi environment `release` adds `python-build` and `twine` to the default environment. hatchling is in the
  default environment, because a fast test imports the build hook.
- `pixi run -e release build` runs, in this order: empty `dist/`; `web-build`; `python -m build --no-isolation`,
  which writes the sdist and then builds the wheel from the unpacked sdist; `tools/check_dist.py dist`;
  `twine check --strict`. A failing step fails the task.
- `tools/check_dist.py` fails when the wheel or the sdist lacks `index.html`, an asset that `index.html` names, the
  `elkjs` worker file or one of the three licence files, and when either holds a path outside its allow-list.
- `.github/workflows/ci.yml` runs on each push and pull request: the fast tests, the web unit tests, the web build
  and the build task.
- `.github/workflows/publish.yml` runs on a tag `v*`: it checks that the tag equals `v` plus the version of
  `pyproject.toml`, runs the same build task, and uploads `dist/` with `pypa/gh-action-pypi-publish` in a job that
  holds `id-token: write` and the environment `pypi`. No secret is stored.

## Alternatives Considered
### An isolated build (`python -m build` with no flag)
`build` then makes its own virtual environment and downloads hatchling from PyPI at each build. Rejected: the tools
would not come from pixi, and their versions would not be in `pixi.lock`.

### `hatch build` or `uv build`
Each is one more tool with its own environment rules. `python -m build` is the reference front end and is on
conda-forge.

### An API token in the repository secrets
Works without the PyPI-side setup. Rejected: a long-lived secret that can leak; trusted publishing needs none.

### Publish from the owner's machine with `twine upload`
No workflow. Rejected as the default: the files would come from one machine's state. It stays possible:
`pixi run -e release build` gives the same files there.

## Consequences
- Before the first tag, the owner adds a trusted publisher on PyPI for the project `roslurk`: owner `mn297`,
  repository `roslurk`, workflow `publish.yml`, environment `pypi`; and creates that environment in the repository
  settings. Until then the publish job fails at the upload (Task 191).
- The workflows are written and not run: the repository is private and this work was done on a branch. The action
  versions were read from each action's tag list on 2026-11-30. The first green run is an open box (Task 186).
- The slow tests and the browser tests do not run in CI: the first needs ROS nodes and multicast, the second a
  Chrome install. They stay local.
- Cost if wrong: two workflow files and one task line.
- Binds [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md) (R904, R908, R909).
