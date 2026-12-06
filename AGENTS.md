# Agent rules for roslurk

Read [START-HERE.md](START-HERE.md) first: where the project is and which file to read for what.
Read [CONSTRAINTS.md](CONSTRAINTS.md) before writing code. Do not weaken it to make a change pass.

- Work is cut into slices with stable names (`skeleton`, `find-and-look`, `clickable-graph`, ...). The order lives
  only in [tasks/plan.md](tasks/plan.md). Never number slices.
- The specs are in [spec/](spec/capability-map.md), one per module. Update the spec before you change behaviour.
- The next tasks are in [tasks/todo.md](tasks/todo.md). Check a box only when its verification passed.
- Docs state the current state only. Git keeps the history, so do not write it into a doc:
  - No dates, "built, passing" status columns or provenance ("ruled on", "since slice X") in a spec. The tests are
    the status.
  - When a task block has no open box, delete it. Do not archive it.
  - When a rule changes, edit it in place. A dropped requirement or test leaves its id in the spec's
    `Retired ids (never reuse)` line.
  - A research note lives only until its result is in a spec or in [DECISIONS.md](DECISIONS.md). Then delete it.
- A decision is one line in [DECISIONS.md](DECISIONS.md): the rule and why. When a decision changes, edit its line.
  A new decision takes the next free `ADR-NNN` id. A builder's ruling goes in the spec text, not in DECISIONS.md.
- The state before this rule is the git tag `docs-history`: `git show docs-history:PATH`.
- Test names cite their spec id (`test_f150_...`). Never reuse or renumber an id.
