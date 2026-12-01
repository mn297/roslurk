# ADR-119: The public repository gets one commit per release, made by `tools/publish_snapshot.py`

## Status
Proposed: a builder's ruling, open for the owner. The owner chose the two repositories on 2026-11-30.

## Date
2026-11-30

## Context
The history of the working repository holds a home path, the build machine's host name, old screenshots with its
interface names and the builders' branches. Task 189 ruled that the public release goes to a repository that never
held that history, because GitHub keeps the refs of each pull request and a forced push does not remove them.

The owner then made two repositories: `mn297/roslurk-dev`, private, with every branch, and a new, empty
`mn297/roslurk`. The first push to `mn297/roslurk`, and every later one, needs the same steps in the same order, and a
slip (`git push --all`, a personal address in the commit) cannot be taken back once the repository is public.

Decided by: the builder, on the owner's question "we have a script that push and sanitize?".

## Decision
- `tools/publish_snapshot.py REMOTE` makes one commit from the tree of HEAD, with the message `roslurk X.Y.Z`. Its
  parent is the `main` that REMOTE already has; the first commit has no parent. The public history is then one commit
  per release.
- Before it makes the commit it stops, and pushes nothing, when a tracked file holds this machine's home directory or
  host name or a mail address outside a short allow-list, when the checkout has uncommitted changes, or when the
  author or committer address is not a GitHub noreply address. A problem line names the file and the line, not the
  text found.
- `--push` sends the commit to `refs/heads/main` of REMOTE. `--tag` also sends it to `refs/tags/vX.Y.Z`, which starts
  `publish.yml`. The push names each ref.
- `--fresh` gives the commit no parent and replaces REMOTE's `main` with it. It is for the time before the first
  release, when the tree still changes and the repository shall open with one commit. The script refuses it when
  REMOTE holds a tag: a released history is never replaced.
- The commit holds the whole tracked tree, `tasks/` and `START-HERE.md` included.

## Alternatives Considered
### Leave `tasks/` and `START-HERE.md` out of the public tree
They are a builder's log and quote the owner. But the README, `AGENTS.md`, six specs, eleven ADRs and five research
notes link into them in about 50 places, and each link would then point at nothing. The owner can still rule this way; the script then needs a list
of paths to leave out, and the links need a new target.

### Rewrite the history and push it
`git filter-repo` can remove a path or a string from every commit, but the commit messages, the ADRs and the task
files cite commit ids, which all change, and one missed string is public for good.

### Push the working repository's `main` as it is
The simplest, and what a repository without the history above would do. Task 189 rules it out: the history is then
public with the tree.

## Consequences
- The working repository stays the place for branches, pull requests and the full history. The public repository
  takes no pull request merge: a merge there would not be in the working repository, and the next release would then
  be a commit whose parent holds changes its tree lacks. A public pull request is applied in the working repository.
- The script's checks read this machine's home directory and host name at run time, so they hold for the machine
  that runs them only.
- A tree that changes between two pushes of one version leaves two commits with the same message there, unless the
  second push is `--fresh`. A replaced commit holds a checked tree, so nothing leaks if GitHub still serves it by
  its id for a while.
