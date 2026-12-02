# ADR-132: A theme setting forces one of four palettes; `system` follows the browser

## Status
Proposed: the owner's ask and the owner's palettes, with the builder's ruling on the CSS mechanism. Amends R42 of
[../../spec/SPEC-web.md](../../spec/SPEC-web.md): the browser's preferred scheme picks the colours only under the
default theme, and the light and dark values change.

## Date
2026-12-01

## Context
The page's colours followed the operating system only: light tokens on `:root`, dark tokens under
`@media (prefers-color-scheme: dark)`. A user could not pick dark on a light desktop. Native controls and scroll bars
stayed light in the dark scheme, as the page set no `color-scheme`.

The owner asked on 2026-12-01 for a theme switch in the top bar, then picked the themes and their palettes the same
day: `light`, `dark`, `sepia` (a warm light theme) and `sequoia` (a warm dark theme), with new values for the light
and dark grounds, text, borders and accent.

Decided by: the owner (the themes, the palettes, the button); the builder (the CSS mechanism).

## Decision
- A setting `theme`, values `system` (default), `light`, `dark`, `sepia`, `sequoia`, kept in the URL as every look
  choice ([ADR-044](ADR-044-settings-frames-and-views.md)).
- The page sets `data-theme` on `<html>`. Each colour token holds `light-dark(LIGHT, DARK)`; `:root` sets
  `color-scheme: light dark`. `light` and `sepia` set `color-scheme: light`, `dark` and `sequoia` set `dark`, and
  `sepia` and `sequoia` give ten tokens their own values. Each value lives in one place.
- The ten process colours, the three state colours and the three doctor colours keep their light values under
  `light` and `sepia` and their dark values under `dark` and `sequoia`. The `dataviz` validator passes the ten on
  each of the four grounds.
- The status bar holds a list of the five values, drawn as one `◐` button: a click opens the list and one pick sets
  the theme (R1093). The first form was a button that stepped to the next value; the owner ruled it out on
  2026-12-01, because reaching a theme took up to four clicks.

## Alternatives Considered
### Copy the dark block under `[data-theme='dark']`
Two copies of every dark value: a colour changed in one copy drifts from the other. Rejected.

### Keep the theme out of the URL, in browser storage
It would hold across addresses with no URL key. Rejected: every other look choice lives in the URL, and a shared
link then opens in the sender's theme.

## Consequences
- `light-dark()` needs Chrome 123, Firefox 120 or Safari 17.5. An older browser drops each token and draws with its
  default colours.
- The README's GIFs show the old dark palette until they are recorded again.
- On `sepia`, six of the ten process colours stay under 3:1 contrast with the ground; every card names its process in
  text, so colour is never the only cue.
- Cost if wrong: one block of `styles.css`, one field in `settings.ts` and one button.
- Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md) (R1048).
