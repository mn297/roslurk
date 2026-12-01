# ADR-118: roslurk installs on Python 3.12 and 3.13 only, with `cyclonedds` 11.1

## Status
Proposed: a builder's ruling, open for the owner.

## Date
2026-11-30

## Context
`pyproject.toml` asked for Python 3.12 or newer and `cyclonedds>=11.1,<12`. The release audit of 2026-11-30 found two
gaps:

- PyPI has `cyclonedds` 11.1.0 wheels for CPython 3.10 to 3.13 only. On Python 3.14, the system Python of Ubuntu
  26.04, pip builds `cyclonedds` from source and stops with a C build error, because the Cyclone DDS C library is
  missing. The auditor installed and ran the roslurk wheel on Python 3.13.
- `dds_readers.py` patches a struct layout of `cyclonedds` that was checked on 11.1.0 only. A later 11.x may move it.

Decided by: the builder, on the audit's findings.

## Decision
- `requires-python = ">=3.12,<3.14"`, with the classifiers for 3.12 and 3.13.
- `cyclonedds>=11.1,<11.2` in `pyproject.toml` and in `pixi.toml`.
- The README's Install section says "Python 3.12 or 3.13", and tells a user of Python 3.14 to run roslurk on a 3.13:
  `uvx --python 3.13 roslurk scan`, which fetches one, or `pipx install --python python3.13 roslurk` with one
  installed.

## Alternatives Considered
### Keep `>=3.12`
pip on Python 3.14 would then pick roslurk and fail inside `cyclonedds`'s build, with an error that names CMake and
not roslurk.

### Build and ship our own `cyclonedds` wheel for 3.14
A second package to maintain, and a C library to build per platform.

## Consequences
- Cost if wrong: a 3.14 user who has the Cyclone DDS C library could have built `cyclonedds` and run roslurk; now pip
  refuses roslurk. Raise the cap when `cyclonedds` ships a 3.14 wheel and the struct check passes on it.
- A new `cyclonedds` 11.x needs a check of `dds_readers.py` and one line in two files.
- Binds [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md) (R971).
