# Agent rules for roslurk

Read [START-HERE.md](START-HERE.md) first: where the project is and which file to read for what.
Read [CONSTRAINTS.md](CONSTRAINTS.md) before writing code. Do not weaken it to make a change pass.

- Work is cut into slices with stable names (`skeleton`, `find-and-look`, `clickable-graph`, ...). The order lives
  only in [tasks/plan.md](tasks/plan.md). Never number slices.

- The specs are in [spec/](spec/capability-map.md), one per module. Update the spec before you change behaviour.
- The next tasks are in [tasks/todo.md](tasks/todo.md). Check a box only when its verification passed.
- Docs in progress live in `tasks/` and `docs/research/`. Finished tasks and finished research notes live in
  `tasks/archive/` and `docs/research/archive/`. A `.ignore` file in each folder hides its archive from ripgrep. To
  search one, pass the path: `rg PATTERN tasks/archive/`. When a slice's last builder task is done, move its task
  blocks with no open box to `tasks/archive/SLICE.md`, and fix the paths that point to them. To archive a research
  note, `git mv` it to `docs/research/archive/` and fix its paths the same way.
- A new decision gets a new ADR in [docs/decisions/](docs/decisions/README.md). Never edit an accepted ADR's decision;
  supersede it.
- Test names cite their spec id (`test_f150_...`). Never reuse or renumber an id.
