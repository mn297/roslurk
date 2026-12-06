"""Hand the tree of HEAD to a public repository as one commit that carries none of this repository's history.

Run it as `python -I tools/publish_snapshot.py REMOTE`, from a clean checkout of the commit to release. It checks the
tree, makes the commit and prints its id. `--push` sends that commit to `main` of REMOTE. `--tag` also sends it to
the tag `vX.Y.Z`, with the version of `pyproject.toml`, and that tag starts the upload to PyPI. The commit's parent is
the `main` that REMOTE already has, so each release adds one commit there; the first commit has no parent.
`--fresh` gives the commit no parent and replaces REMOTE's `main` with it, so a repository that has no release yet
stays at one commit while the tree still changes. It refuses a REMOTE that holds a tag.

It exits 1 with one line per problem, and pushes nothing, when a tracked file holds this machine's home directory or
host name or a mail address outside `ALLOWED_MAIL`, when the checkout has uncommitted changes, or when the commit's
author or committer is not a GitHub noreply address. A problem line names the file and the line, never the text
found, so a log of a failed run leaks nothing.
"""

import argparse
import re
import socket
import subprocess
import sys
import tomllib
from pathlib import Path

NOREPLY = "@users.noreply.github.com"
# The domains a mail address in a public file may have: GitHub's noreply addresses and the reserved example names.
ALLOWED_MAIL = ("users.noreply.github.com", "github.com", "example.org", "example.com")
DOTTED = tuple("." + domain for domain in ALLOWED_MAIL)
MAIL = r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}"
# A host with one of these names says nothing about the machine, and the word is in many files. `mac` is the name
# macOS gives a Mac; as a text it is in every "macOS" and "machine".
PLAIN_HOSTS = ("", "localhost", "ubuntu", "debian", "fedora", "mac")


def git(repo: Path, *args: str, check: bool = True) -> str:
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    if check and done.returncode != 0:
        raise SystemExit(f"publish_snapshot: git {args[0]} failed: {done.stderr.strip()}")
    return done.stdout.strip()


def grep(repo: Path, *pattern: str) -> list[str]:
    """List `path:line:text` for each line of a text file in the tree of HEAD that matches the pattern."""
    out = git(repo, "grep", "-nI", *pattern, "HEAD", "--", check=False)  # git grep exits 1 when nothing matches
    return [line.removeprefix("HEAD:") for line in out.splitlines()]


def place(match: str) -> str:
    return ":".join(match.split(":", 2)[:2])


def tree_problems(repo: Path, home: str, host: str) -> list[str]:
    """Name each line of the tree of HEAD that holds the home directory, the host name or a foreign mail address."""
    found = [f"home directory in {place(match)}" for match in grep(repo, "-F", "-e", home)]
    if host.lower() not in PLAIN_HOSTS:
        found += [f"host name in {place(match)}" for match in grep(repo, "-iF", "-e", host)]
    for match in grep(repo, "-E", "-e", MAIL):
        domains = {address.group(0).rsplit("@", 1)[1].lower() for address in re.finditer(MAIL, match.split(":", 2)[2])}
        if any(domain not in ALLOWED_MAIL and not domain.endswith(DOTTED) for domain in domains):
            found.append(f"mail address in {place(match)}")
    return found


def identity_problems(repo: Path) -> list[str]:
    found = []
    for role in ("AUTHOR", "COMMITTER"):
        ident = git(repo, "var", f"GIT_{role}_IDENT")  # "Name <address> seconds zone"
        if not ident.rsplit(">", 1)[0].endswith(NOREPLY):
            found.append(f"the {role.lower()} address of a new commit is not a GitHub noreply address")
    return found


def snapshot_commit(repo: Path, remote: str, version: str, fresh: bool = False) -> tuple[str, bool]:
    """Return the id of the commit to push and whether it is new; REMOTE's own `main` when its tree is HEAD's.

    The new commit's parent is REMOTE's `main`; it has none when REMOTE has no `main` or `fresh` is true.
    """
    tree = git(repo, "rev-parse", "HEAD^{tree}")
    parent = git(repo, "ls-remote", remote, "refs/heads/main").split("\t")[0]
    if parent:
        git(repo, "fetch", "--quiet", remote, "refs/heads/main")
        if git(repo, "rev-parse", f"{parent}^{{tree}}") == tree:
            return parent, False
    parents = ["-p", parent] if parent and not fresh else []
    return git(repo, "commit-tree", tree, *parents, "-m", f"roslurk {version}"), True


def publish(repo: Path, remote: str, push: bool, tag: bool, fresh: bool = False) -> int:
    found = tree_problems(repo, str(Path.home()), socket.gethostname()) + identity_problems(repo)
    if fresh and git(repo, "ls-remote", "--tags", remote):
        found.append(f"{remote} holds a release tag, and --fresh would replace the history that the tag names")
    if git(repo, "status", "--porcelain", "--untracked-files=no"):
        found.append("the checkout has uncommitted changes")
    for line in found:
        print(f"publish_snapshot: {line}")
    if found:
        print(f"publish_snapshot: {len(found)} problem{'s' if len(found) != 1 else ''}, nothing pushed")
        return 1
    version = tomllib.loads(git(repo, "show", "HEAD:pyproject.toml"))["project"]["version"]
    commit, new = snapshot_commit(repo, remote, version, fresh)
    files = len(git(repo, "ls-tree", "-r", "--name-only", commit).splitlines())
    print(f"publish_snapshot: commit {commit[:12]}, {files} files, {'new' if new else 'already main of ' + remote}")
    refs = [f"{'+' if fresh else ''}{commit}:refs/heads/main"] if push or tag or fresh else []
    refs += [f"{commit}:refs/tags/v{version}"] if tag else []
    if not refs:
        print("publish_snapshot: nothing pushed; pass --push to send it")
        return 0
    git(repo, "push", remote, *refs)  # names each ref: --all or --mirror would send this repository's branches
    for ref in refs:
        print(f"publish_snapshot: {'replaced' if ref.startswith('+') else 'pushed'} {ref.split(':')[1]} on {remote}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Push the tree of HEAD to a public repository as one commit.")
    parser.add_argument("remote", help="the public repository: a remote's name or a URL")
    parser.add_argument("--push", action="store_true", help="send the commit to main of the remote")
    parser.add_argument("--tag", action="store_true", help="also send it to the tag vX.Y.Z, which starts the upload")
    parser.add_argument("--fresh", action="store_true",
                        help="replace main of the remote with a commit that has no parent; only before the first tag")
    args = parser.parse_args(argv)
    repo = Path(git(Path.cwd(), "rev-parse", "--show-toplevel"))
    return publish(repo, args.remote, args.push, args.tag, args.fresh)


if __name__ == "__main__":
    sys.exit(main())
