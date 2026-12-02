# ADR-141: The README's GIFs are light from 0.2.0, with a dark set beside them

## Status
Proposed: the owner's ruling of 2026-12-01, with the builder's ruling on the option, the folders and the light
colours of the caption bar and the terminal. Binds R1092 of [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md).

It replaces one ruling of [ADR-126](ADR-126-readme-gifs-recorded-by-a-script-from-mock-systems.md): "One colour
scheme, dark, for the whole set". It amends one ruling of
[ADR-128](ADR-128-gifs-captured-at-2x-with-jetbrains-mono.md): the caption bar of the light set is light, not "the
page's own dark grey". It replaces section 6 of [../research/polish.md](../research/polish.md), which kept the GIFs
dark.

## Date
2026-12-01

## Context
ADR-126 recorded every GIF in the dark scheme: a lit line, a doctor's bar and a stale card stand out most on the dark
page, and a dark GIF reads on GitHub's light and dark themes alike. Section 6 of the polish note kept them dark: a dark
GIF reads as a framed screenshot on a light page.

The page has since gained a `theme` setting ([ADR-132](ADR-132-theme-setting.md)) and a new look
([ADR-134](ADR-134-one-fixed-look-from-the-look-lab.md)), so the GIFs had to be recorded again. On 2026-12-01 the
owner ruled: the README of version 0.2.0 shows a light set, and a dark set of the same scenes is recorded too, for use
elsewhere.

The recorder set the scheme only through Chrome (`colorScheme: 'dark'`), and its caption bar and terminal page had
fixed dark colours. A light page over a dark caption bar, or a dark terminal among light GIFs, is not a light set.

Decided by: the owner (light in the README, a dark set beside it); the builder (the option, the folders, the colours).

## Decision
- `pixi run -e demo promo` takes `--theme light` or `--theme dark`; `light` is the default.
- A light recording writes `docs/media/SCENE.gif`, the files the README names, so R990, R992 and R993 hold for it
  unchanged. A dark recording writes `docs/media/dark/SCENE.gif`, one per scene, under the same size limits. The
  README does not show the dark set.
- The theme reaches every part of a frame. Each recorded page opens with `theme=light` or `theme=dark` in its URL,
  Chrome gets the same colour scheme, and the caption bar and the terminal page take that theme's colours.
- The light caption bar and terminal take the page's `light` tokens: `--bg` `#f5f5f4` for the ground, `--box-border`
  `#d0d0cd` for the bar's line, `--text` `#1a1a19` for the caption and the terminal's text, `--text-muted` `#63635f`
  for the step count and the terminal's notes. The prompt is `#1a7f37`, 4.7:1 on the ground: the page's
  `--state-live`, `#2da44e`, gives 3.0:1, under the 4.5:1 that text needs.
- The dark colours stay those of ADR-126 and ADR-128.

## Alternatives Considered
### One dark set, as ADR-126 ruled
Rejected by the owner for 0.2.0.

### The light set in a subfolder, the dark set in `docs/media/`
Rejected: the README, F990, F992, F993 and the build's raw URLs all name `docs/media/SCENE.gif`. With the README's set
there, none of them changes.

### Follow Chrome's colour scheme only, as before
Rejected: the page's `theme` setting decides its colours, and `system` only follows the scheme. A URL that names the
theme records the look the GIF is meant to show, whatever the page's default theme becomes.

### Move the dark caption bar to the page's new dark ground
The page's dark `--bg` is now `#0d1011`; the dark bar stays `#14161a`, a shade lighter. Not done: the owner asked for
the light set, and the dark set keeps the bar of ADR-128. It is a change of one value in `web/promo/stage.ts`.

## Consequences
- The repository holds two sets of seven GIFs. Each recording adds its size to the history again.
- Neither set is in a built file: the sdist takes only `src` and `README.md`, and the wheel only the package. PyPI
  shows the light set by its raw URLs (R992).
- A change of the page needs both sets recorded again: `pixi run -e demo promo`, then
  `pixi run -e demo promo --theme dark`.
- Cost if wrong: one option in `tools/promo.py`, one colour table in `web/promo/stage.ts`, and one folder.
