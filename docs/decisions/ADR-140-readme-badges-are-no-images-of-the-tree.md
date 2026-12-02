# ADR-140: The README's badges are `<img>` tags, not images of the tree

## Status
Proposed: the owner asked for the badge line; the form is the builder's ruling, open for the owner. Adds to
[ADR-127](ADR-127-readme-images-by-path-full-urls-in-the-package.md), which stays as it is for every Markdown image.

## Date
2026-12-01

## Context
The owner wants a line of badges under the README's title, as ruff has. A badge is an image that another site draws.
ADR-127 and R992 say the README names each image by its path in the repository, and F990 reads every Markdown image as
a GIF under `docs/media/`. F907 lets a link into the repository name only a file or a folder of the tree.

Decided by: the builder.

## Decision
- The README holds four badges in one `<p>` under its title: the PyPI version, the Python versions, the licence and the
  state of CI (R1090).
- Each badge is an `<a>` around an `<img>` from `img.shields.io`. No badge is a Markdown image, so the rules for
  Markdown images, their tests and the build's rewrite stay as they are.
- The licence badge is the fixed text `Apache-2.0`. PyPI's licence field is the expression of `pyproject.toml` with
  the licences of the bundled parts, which is too long for a badge and is not the licence of roslurk's own code.
- The CI badge links to `.github/workflows/ci.yml`, a file of the tree, not to the Actions page.

## Alternatives Considered
- **Markdown images, as ruff writes them.** F990 and the build's rewrite would need a rule for which images are
  badges. Two forms of image in one file are simpler than one form with an exception.
- **GitHub's own workflow badge and a link to the Actions page.** Both are URLs into the repository that name no file,
  so F907 would need an exception.

## Consequences
- A badge draws only while its site answers: the package on PyPI and the public repository must exist. Not checked
  from the build.
- The fixed licence text must change by hand if roslurk's own licence changes.
- Cost if wrong: six lines of the README and one test.
