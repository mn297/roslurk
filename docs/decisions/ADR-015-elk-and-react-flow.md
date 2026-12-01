# ADR-015: ELK.js for layout, React Flow for drawing, TypeScript and Vite

## Status
Accepted

## Date
2026-11-19

## Context
The owner's wish list asks to "find what libraries, technologies out there best for visualization". The page must
draw about 300 nodes and 1000 topics, grouped by namespace, and stay readable and stable.

Research and spike 2 (2026-11-19; details in [../research/discovery.md](../research/discovery.md) and
[../research/spikes.md](../research/spikes.md)):

- ELK.js is the only candidate found with layered layout, ports and nested groups together.
- Runner-up: ELK with Cytoscape.js, if the visible element count passes about 1500.
- Spike 2 measured ELK per-group layout with model order at 265 ms for 300 nodes, with 3.3% of nodes moved more than
  180 px on a one-node add (synthetic graph, elkjs 0.12.1 in a Web Worker, headless Chrome 158). One-pass layout took
  2637 ms and moved 100% of nodes.
- React Flow 12.12.1 held 60 frames per second with 690 elements and 1775 edges, in headless Chrome.
- Under Vite 8, `import workerUrl from 'elkjs/lib/elk-worker.min.js?url'` with `new ELK({ workerUrl })` worked.

Decided by: owner, after spike 2.

## Decision
The frontend uses ELK.js for layout, React Flow for drawing, TypeScript and Vite. Spike 2 confirmed the pair.

- The browser creates ELK with `new ELK({ workerUrl })` from `elkjs/lib/elk-api`, so the layout runs in a Web Worker.
  Tests create ELK from `elkjs/lib/elk.bundled.js`.
- React Flow gets one node per view node with `parentId`, `position`, `width` and `height`, and a custom type per kind.
  Dragging and connecting are off.
- `view.ts`, `topicShape.ts` and `uiState.ts` import no React, no React Flow and no elkjs. `layout.ts` imports elkjs
  types only and receives the ELK instance as an argument.

How ELK is driven is [ADR-016](ADR-016-per-group-layout.md) and [ADR-017](ADR-017-proxy-edges.md).

## Alternatives Considered
### Cytoscape.js
Rejected for the `skeleton` slice. It stays the runner-up, paired with ELK, if the visible element count passes about
1500.

## Consequences
- Cost if wrong: replace `layout.ts` only.
- elkjs runs in Node under vitest, so the layout tests W13 and W14 need no browser (measured at `skeleton` step 5).
- Vite 8.3.8 transforms JSX with oxc: `vite.config.ts` uses `oxc: { jsx: { runtime: 'automatic' } }`, not
  `esbuild: { jsx: 'automatic' }`, which Vite ignored and `tsc` rejected (`skeleton` build ruling).
- Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md).
