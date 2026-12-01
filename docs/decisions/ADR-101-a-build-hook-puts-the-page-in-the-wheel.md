# ADR-101: A hatch build hook puts the built page into the wheel as `roslurk/web`, and refuses a build without it

## Status
Proposed: a builder's ruling, open for the owner.

## Date
2026-11-30

## Context
`roslurk serve` reads the page from `web/dist` of the repository, two folders above `server.py`. A wheel built on
2026-11-30 held `src/roslurk/*.py` and `jazzy_msgs.json.gz` only, so `serve` from an installed wheel answered
`Web UI not built. Run: pixi run web-build`.

Three things must hold at once:

1. A wheel carries the built page, and `serve` finds it with no Node and no repository.
2. An sdist builds the same wheel with no Node, so the sdist carries the built page too.
3. The repository workflow stays: `pixi install` makes an editable install before any page exists, then
   `pixi run web-build` writes `web/dist`, then `pixi run roslurk serve` serves it.

`web/dist` is ignored by git, so hatchling leaves it out unless told otherwise.

Measured on 2026-11-30 with hatchling 1.33.0, on a two-file test project: a static
`[tool.hatch.build.targets.wheel.force-include]` of `web/dist` makes the editable build fail with
`Forced include not found` while the page is not built. When the page is built, the editable wheel copies it into
`site-packages`, where it goes stale at the next `web-build`.

Decided by: the builder.

## Decision
- `hatch_build.py`, a custom hatch build hook, runs for the wheel and for the sdist.
  - Standard wheel: it maps `web/dist` to `roslurk/web`.
  - sdist: it maps `web/dist` to `web/dist`, so the wheel build from the unpacked sdist finds the page where the
    repository has it.
  - Editable wheel: it adds nothing.
  - A standard build with no `web/dist/index.html` stops with one line that names `pixi run web-build`.
- `server.py` serves the folder `web` beside itself when it holds `index.html`, and the repository's `web/dist`
  otherwise. An installed wheel has the first; an editable install has only the second.
- Vite keeps writing to `web/dist`. No file of `web/` changes.
- `tools/check_dist.py` reads the built wheel and sdist and fails the build task when a file is missing or a file
  outside the allow-list is inside ([ADR-102](ADR-102-release-build-from-pixi-and-trusted-publishing.md)).

## Alternatives Considered
### Static `force-include` in `pyproject.toml`
No Python file. Rejected on the measurement above: it breaks `pixi install` on a fresh clone.

### Build the page into `src/roslurk/web` and list it under `artifacts`
One place to look, and no hook for the mapping. Rejected: `artifacts` passes silently when the folder is missing, so
a wheel without a page would still build; every doc, the browser tests and the other slices name `web/dist`; and a
built page would sit inside the source tree of the package.

### Run `npm run build` inside the hook
Then `pip install` from a git checkout would work. Rejected: the sdist would need Node, and a build would download
from npm.

### Commit the built page
No build step for the packager. Rejected: 2.3 MB of minified files in git, changed by every page commit.

## Consequences
- `pip install git+https://github.com/mn297/roslurk` fails with the hook's line, because a git checkout holds no
  built page. Installs come from PyPI, or from a clone with pixi.
- The server looks in two places. A stale `src/roslurk/web/index.html` in a checkout would win over `web/dist`;
  nothing writes that folder.
- Cost if wrong: one hook file and one function in `server.py` to replace.
- hatchling adds `hatch_build.py` to every sdist by itself, so the wheel build from an sdist runs the same hook.
- Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md) (R902) and [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md)
  (R903).
