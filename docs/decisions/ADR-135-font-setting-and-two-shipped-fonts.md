# ADR-135: A `font` setting, three font variables, and Inter and IBM Plex Sans shipped with the page

## Status
Proposed: the owner asked for a font setting with a few good fonts and picked its default in the look lab; the
builder ruled on the values and the files. Binds R1051 and R1052 of [../../spec/SPEC-web.md](../../spec/SPEC-web.md),
and amends R904 to R906 of [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md). It does not change
[ADR-128](ADR-128-gifs-captured-at-2x-with-jetbrains-mono.md).

## Date
2026-12-01

## Context
`styles.css` named its font stacks in about 25 rules: `system-ui` for the UI, `ui-monospace` for the cards and names.
Each user saw the fonts of their own machine.

The owner ruled on 2026-12-01: "a setting in the page with a few good fonts; its default is the font the owner picks
in the look lab". In the lab the owner ticked the UI font Inter, the machine's own mono font, `mono everywhere` and
`UI font in the table`. So the owner saw every text in the machine's mono font, and only the table's rows in Inter
([../research/polish.md](../research/polish.md), section 1).

ADR-128 listed "JetBrains Mono in roslurk's own page" as not done, for three reasons: it changes the wheel, the
notices and the text widths the card layout assumes. The card layout sizes text at `CHAR_PX = 6.82` px a character
(`web/src/cardGeometry.ts`); a mono font with another advance needs another value and a new layout key.

Decided by: the owner (a setting, its default); the builder (the four values, the variables, the files).

## Decision
- Three variables name every font of `styles.css`: `--font-mono` for cards, names and code, `--font-ui` for the bar,
  the panels and the table's header, `--font-table` for the table's rows.
- `--font-mono` is always `ui-monospace, 'DejaVu Sans Mono', monospace`. No mono font ships. So the card text keeps
  its width, `CHAR_PX` and the layout key do not change, and the font is outside `VIEW_FIELDS`.
- A setting `font`, kept in the URL as every look choice: `mono` (default, the owner's pick), `inter`, `plex`,
  `system`. It sets the two other variables; the page writes it as `data-font` on `<html>`.
- The page ships the latin files of Inter and IBM Plex Sans at weights 400, 600 and 700: six files, 142 144 bytes.
  They are copied from the npm packages `@fontsource/inter` and `@fontsource/ibm-plex-sans` 5.3.0 into `web/src/fonts/`
  with their licence texts; the packages are not dependencies. Both are under the SIL Open Font License 1.1.
- `tools/build_notices.py` lists both in the page's table with the OFL-1.1 text; `pyproject.toml`'s `license` names
  `OFL-1.1`; `tools/check_dist.py` refuses a wheel or an sdist that lacks one of the six files.

How this stands to ADR-128: of its three reasons, the wheel and the notices are answered here for two sans fonts, at
142 KB and one more licence text. The third, the text widths, does not arise: no mono font ships, so no width
changes. JetBrains Mono in the page stays not done, for that third reason.

## Alternatives Considered
### Pairs of a UI font and a mono font, with JetBrains Mono and IBM Plex Mono
The research note's first shape. Rejected for now: the owner picked the machine's own mono font, and a shipped mono
font needs a `CHAR_PX` per font and the font in the layout key.

### Two free lists, a UI font and a table font
More reach. Rejected: the owner asked for a few fonts, and a pair always fits together.

### Load the fonts from a font service
No bytes in the wheel. Rejected: `serve` runs on robots with no internet, and the page's Content-Security-Policy
allows its own origin only.

### The 500 weight too
The lab shipped it. Rejected: no rule of the page asks for weight 500.

## Consequences
- The wheel grows by the six files, about 142 KB.
- A face loads only when text uses it: under `mono` the browser fetches Inter 400 for the table's rows and nothing of
  IBM Plex Sans.
- The page in the README's GIFs shows Inter in the table, the same on every machine, once the GIFs are recorded again.
- The cards still use the machine's mono font, so their face differs between machines, as before.
- Cost if wrong: one field in `settings.ts`, a block of `styles.css`, six files and one notices entry.
