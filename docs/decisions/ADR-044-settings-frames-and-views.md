# ADR-044: Every look choice is a setting kept in the URL; frames by process, namespace or none; a full and a condensed view

## Status
Accepted. Amends [ADR-018](ADR-018-readability-in-first-browser-slices.md): the default look of a selection is a
highlight, not a fade. Amended by [ADR-051](ADR-051-park-styles-b-and-c.md): styles B and C are parked.

## Date
2026-11-21

## Context
The owner could not choose between four bundled drawings: "i cant decide between the A B C D its too hard, like i need
a big checklist of all features so i can tick each one and see". A prototype then gave one tick per feature, redrawn
on the live system. The owner's ruling on the result: "keep all those settings/checkboxes as feature of the app,
basically they become UI settings, add more as needed", with a list of defaults.

Three more rulings of the same day:

- On the window: "we just scroll zoom lol simple, just default open sensible coverage/zoom".
- On a selection: "its hiding the other too strong ... better if we highlight that bright/obviously and keep others
  same visibility instead to avoid losing global map in owner's actual brain".
- On the marks: "need a legend for everything too, like rn for example QOS terms not legended".

On the live system all 24 nodes sit in the root namespace, so namespace groups do nothing. Its 9 OS processes are the
real groups: `rviz2` holds 8 nodes, `move_group` 6, `ros2_control_node` 5.

Decided by: the owner.

## Decision
- Every look choice is one field of a `Settings` object with a default. The page reads the fields from the URL query
  and writes back the ones that differ from the default. The list and the defaults are in
  [../../spec/SPEC-web.md](../../spec/SPEC-web.md) (Settings).
- A *frame* is a box around cards. `frameBy` is `process` (default), `namespace` or `none`. A process frame is drawn
  only around two or more cards.
- `view` is `full` (default: one card per ROS node) or `condensed` (one box per OS process, with one line per pair of
  processes that lists its topics). A click on a frame's toggle folds that one frame to its condensed box.
- `colourBy` is `process` (default), `namespace`, `package` (the message package) or `none`.
- A selected or hovered topic, card or line is lit. With `focus` = `highlight` (default) nothing else changes. With
  `focus` = `fade` the rest fades, as R38 does today.
- The page has a legend that explains every mark the current view draws.
- The page opens at readable text: the whole graph if its text stays at 10 px or more, else 10 px text from the top
  left. Nothing folds by itself to fit the window.

## Alternatives Considered
- **One fixed look.** Rejected by the owner: the tick-list is the product.
- **Fold the largest frames until the graph fits the window.** Offered, not chosen: "we just scroll zoom".
- **Frames by namespace only (today).** Does nothing on a system that keeps every node in the root namespace.
- **Fade as the only focus look (R38).** The owner loses the map of the rest.

## Consequences
- 25 settings. Each needs a test, and no setting may change the meaning of another. The spec keeps them as plain
  flags of the view model for that reason.
- Styles B and C of [ADR-043](ADR-043-port-cards.md) are each a second way to draw and lay out linked topics, not a
  flag. They are built last.
- Frames by process help only where one process hosts several nodes. A system with one node per process gets no
  frame from the default and reads flat; `frameBy=namespace` is the answer there.
- A URL is a saved look: the owner can bookmark one per robot.
- R36 opens a snapshot of over 30 nodes folded. The owner's default view is full. Which rule holds above 30 nodes is
  open ([../../spec/SPEC-web.md](../../spec/SPEC-web.md) Q5).

Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md) (R201, R206, R207, R209, R214 to R219).
