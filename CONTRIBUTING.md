# Contributing

Rookery is a single-file-database CLI with no runtime dependencies.
Keep it that way: new behaviour belongs in the standard library
unless there is a measured reason otherwise.

## Setup

```bash
uv sync --locked --extra dev
uv run rookery --db centre.db init
```

## The gate

Every change must pass, in order:

```bash
uv run ruff format --check src tests
uv run ruff check src tests
uv run mypy
uv run pytest --cov=rookery --cov-fail-under=97
```

## Rules that matter

- One slice per commit, with its tests in the same commit. The
  tree is green before every commit.
- Layering: declarations, then the SQLite store, then domain
  modules, then a thin CLI. Modules stay under roughly 300 lines.
- Schema changes are append-only migrations; never edit a shipped
  migration. Every table is declared in `schema_tables.py`.
- Multi-row writes are one transaction (`BEGIN IMMEDIATE`) and
  re-read their guards inside the lock. SQL is parameterised;
  identifiers come from allowlists only.
- Invalid input fails with a typed error and a stable code.
  Nothing is silently clamped, defaulted, or skipped.
- Every mutation is audited with a non-blank actor. Actor is
  attribution, not authentication; see `docs/SECURITY.md`.
- Money is USD cents as integers. Dates are `YYYY-MM-DD`;
  timestamps carry offsets and are stored in UTC.
- Documentation must not lie: README and guide examples are run
  against a fresh database, and a test pins the command reference
  to the real parser.

## Commits

Conventional-commit prefixes (`feat:`, `fix:`, `docs:`,
`refactor:`, `test:`, `chore:`). Branches merge with `--no-ff`;
releases are semver tags with a `CHANGELOG.md` entry.
