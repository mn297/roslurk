# ADR-128: The README's GIFs are captured at 2x and drawn 1600 px wide; their captions and terminal use JetBrains Mono

## Status
Proposed (builder's ruling, on the owner's request). It adds to
[ADR-126](ADR-126-readme-gifs-recorded-by-a-script-from-mock-systems.md) and replaces none of its rulings. Amended by
[ADR-141](ADR-141-light-readme-gifs-and-a-dark-set.md): the caption bar of the light set takes the page's light ground;
the dark set keeps the bar below.

## Date
2026-12-01

## Context
The owner found the GIFs low in resolution and the caption font off, and named https://rerun.io/sdk as a reference.

- **Resolution.** Chrome captured 1200 x 750 px and ffmpeg scaled the frames down to 960 x 600. The page's 12 px text
  was then 9.6 px high in the GIF, and GitHub stretched that on a high-density screen.
- **Font.** The captions asked for `system-ui` at weight 600. On the recording machine that is Noto Sans, so the look
  depended on the machine.
- **The reference.** Read on 2026-12-01: rerun.io's stylesheet ships one font, JetBrains Mono, for code and small
  headings. Its sans stack names only the visitor's own fonts; on the recording machine that is Noto Sans too. Its
  large headings use weights 450 and 500.

## Decision
- **Chrome captures at 2 device px per CSS px, 2400 x 1500 px.** This needs `deviceScaleFactor: 2` and Chrome's
  `--force-device-scale-factor=2`. Measured: with the first alone the screencast still sends 1200 x 750 px.
- **The GIFs are 1600 px wide** at the first of 12, 10 and 8 frames per second that gives at most 4 MB, then 1400 px.
- **The caption, the step count and the terminal page use JetBrains Mono** (weights 400 and 500), from conda-forge's
  `font-jetbrains-mono` in the `demo` environment. The recorder hands the page the font's bytes, under the family name
  `promo-mono`, which no style of roslurk's page names. A recording stops when the fonts are not loaded.
- **The caption is left-aligned at 25 px, weight 500,** on a bar of the page's own dark grey with a 1 px line.

## Alternatives Considered
### The sans stack of rerun.io
Rejected: on the recording machine it gives the face the captions already had.

### IBM Plex Sans, or Geist
Both are on conda-forge. A second font next to the terminal's; Geist is close to the face of many generated pages.
IBM Plex Sans is the one to take if the owner wants a proportional caption.

### JetBrains Mono in roslurk's own page
Not done: it changes the product, its wheel, its notices and the text widths the card layout assumes.

### Animated WebP
Smaller, with full colour. Not done: R990 and its test say GIF, and the 256 colours hold (0.03 % of one frame's pixels
were off by more than 24 of 255).

## Consequences
- The set of GIFs is larger; the limits of R990 (4 MB each, 24 MB together) hold.
- The recorder reads the font from the `demo` environment, so it needs no font on the machine.
- roslurk's page in the GIFs still shows the recording machine's own fonts.
