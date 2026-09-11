# Architecture

Rookery is layered so that business rules have exactly one home:

1. **Declarations** — choice tuples and state-machine tables declared
   beside the entity they govern (for example `DIET_CLASSES` in
   `species.py`).
2. **Store** — `store.py` owns the SQLite connection, append-only
   migrations, transaction boundaries, and the audit log. Nothing else
   opens the database.
3. **Domain** — one module per entity (`species.py`, `enclosures.py`,
   `patients.py`, `housing.py`, `people.py`, `weights.py`, and the care
   and finance modules as they land). Domain functions
   validate input, enforce cross-entity rules, write inside one
   `BEGIN IMMEDIATE` transaction, and audit every mutation with the
   caller's actor name.
4. **CLI** — `cli.py` parses arguments, calls one domain function, and
   renders the result through `render.py`. No rules live in the CLI.

## Storage rules

- One SQLite file per centre, created with `0600` permissions.
- Migrations are append-only, contiguity-checked, and applied atomically.
  A broken sequence refuses to open instead of guessing.
- Values are always bound parameters. IN-lists are bound as one JSON
  parameter read through `json_each`. Identifiers (such as sort columns)
  pass through a closed allowlist that raises a typed error otherwise.
- Check-then-write rules re-read state inside the write transaction, so
  two processes cannot both pass a capacity check against stale data.
- Nested transaction calls join the outer transaction; there is one
  commit boundary per multi-row write.

## Errors and exit codes

Every deliberate failure is a typed error with a stable code
(`invalid_input`, `not_found`, `conflict`, `invalid_transition`,
`not_permitted`, `storage_error`, `partial_answer`). The CLI maps them
to exit codes: `0` answered, `1` negative or partial answer, `2`
unusable input or environment. Invalid input is refused loudly; values
are never silently clamped, defaulted, or skipped.

## Configuration and logging

Configuration resolves once at the CLI boundary (`config.py`): flags
over `ROOKERY_*` environment over defaults, injected into the rest
of the program; the domain never reads the environment. Structured
logging (`observability.py`) writes text or JSON to stderr; every
audited mutation and every command failure is logged with actor,
action, entity, or error code, and never with record contents.
Operations commands (`doctor`, `audit`, `backup`, `restore`,
`export`, `import`) inspect or move the database file itself;
doctor and restore deliberately run without opening a `Store`, so a
missing or damaged file is reported rather than created or migrated.

## Money

Money is USD cents as integers everywhere. Command-line amounts are
parsed with `Decimal` and fractional cents are refused. Grant spend
is never stored as a total: it is derived by summing the cost rows
linked in `grant_costs`, so remaining cannot drift from the ledger,
and the overspend check re-reads that derived total inside the write
transaction. Budgets are annual per category; monthly phasing and
run-rate forecasts are stated integer formulas, not stored rows.

## Derived validity

Permit validity, ethics validity, qualification validity, and
home-check state are all derived from stored date windows on every
read, never stored as flags that could drift. The compliance
calendar (`compliance_calendar.py`) unions deadline sources as
module-constant SQL fragments with bound parameters; days remaining
and overdue are derived in the query. The protected-species release
gate re-checks permit coverage inside the release transaction.
Vehicle service/MOT/insurance, equipment calibration/PAT, risk and
COSHH review, drill currency, and driver-licence states follow the
same rule through one shared `due_state` derivation; an unsafe
vehicle defect or a failed equipment test changes status inside the
same transaction that records it, so the register cannot claim an
asset is available while its history says otherwise.

Habitat and partnership state follow the same rule. A water test's
verdict is derived from its milli-unit readings in SQL, and a wet
zone's alert state comes from its latest test, with untested zones
reported stale rather than clear. Tree-survey due dates count only
the latest survey per zone. A camera trap's deployment date moves
with its status in one transition, and captures refuse a trap that
is not deployed or a timestamp before deployment. MOU validity is
derived from its date window and termination; referral decision
dates are stamped by the status transition; agreeing a shared
protocol supersedes the previous current version of the same title
inside the same transaction, so exactly one version is live.

Reporting, retention, file drops, and accessibility keep the same
discipline. A pack's readiness is derived from its sections and
figures on every read, and publication re-checks the gate inside
the transaction rather than trusting a stored flag; figures freeze
once the pack is approved. Retention holds are checked inside the
transaction that plans a run or records a disposal, and an archival
item's age gate compares its recorded date with the policy's
retention window at insert time. A dropped file is validated
against its channel's format and size limit and deduplicated by
checksum before it is stored. Access profiles enforce the
large-print minimum font size in the domain and in the schema, and
a request's fulfilled date exists exactly when its status says so,
enforced by a check constraint.
