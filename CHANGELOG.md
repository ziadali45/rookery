# Changelog

All notable changes to Rookery are recorded here. The format follows
Keep a Changelog, and versions follow Semantic Versioning.

## [Unreleased]

## [1.0.1] - 2026-12-28

### Added

- README configuration, troubleshooting, and development
  sections, and a `CONTRIBUTING.md` stating the gate and the
  layering, transaction, and documentation rules.

## [1.0.0] - 2026-12-28

### Added

- Reporting packs: annual, quarterly, funder, regulator, and
  internal packs with owned sections, sourced and verified headline
  figures, recorded approval decisions, a publication gate that
  refuses until every section is final and every figure verified,
  distribution records, readiness, overdue, timeline, and grouped
  counts. Packs join the compliance calendar, `doctor`, exchange
  groups, and CSV exports.
- Data retention: per-record-class archive, review, and dispose
  policies; legal holds that block archival runs and disposals;
  planned archival runs with age-gated items and checksummed
  outcomes; witnessed disposal with certificate references; grouped
  counts. Holds and stale runs surface in `doctor`; policies and
  disposals export as CSV.
- Integration file drops: channels with format and size limits,
  receipt checks for extension, size, and duplicate checksum,
  file status flow, row-level errors with resolution, channel
  health, and grouped counts. Awaiting files and unresolved errors
  surface in `doctor`.
- Accessibility: communication profiles in standard, large-print
  (16pt minimum), plain-language, audio, and braille formats;
  document requests with fulfilment tracking, overdue queue,
  summary, and grouped counts. Overdue requests surface in
  `doctor`; requests export as CSV.

## [0.20.1] - 2026-12-28

### Fixed

- Grant status transitions read back derived spend totals.

## [0.20.0] - 2026-12-28

### Added

- Habitat and grounds: grounds zones with area by kind/status,
  water quality tests in milli-units with derived pass/fail and
  failing/stale alerts, tree surveys with a latest-survey due
  queue, invasive species control cases with follow-up tracking,
  and camera traps with deployments, battery tracking, captures
  carrying identification confidence, and capture reports. Zone
  timelines and a habitat summary join the compliance calendar,
  `doctor`, exchange groups, and CSV exports.
- Partnerships: partner organisations, memoranda of understanding
  with derived validity, renewal, termination, and an expiry
  queue; referrals in and out with decision dates stamped by
  transitions, flow, stale, and acceptance reports; shared
  protocols versioned by supersession with a review queue.
  Partner timelines and summary join the compliance calendar,
  `doctor`, exchange groups, and CSV exports.

## [0.19.1] - 2026-12-28

### Added

- `--readonly` global flag: opens the database read-only for
  reporting; writes are refused with a typed storage error and a
  missing database is not created.

## [0.19.0] - 2026-12-28

### Added

- Vehicles: fleet register with derived service/MOT/insurance due
  states, append-only service history, exact milli-litre fuel log,
  bookings without overlaps, defect log (unsafe quarantines), and a
  vehicle timeline. A new `driving` qualification gates transports,
  fuel fills, and bookings.
- Equipment: asset register with derived calibration/PAT due states,
  test history (failures quarantine into maintenance), loans with
  derived overdue, relocation with audit, and an asset timeline.
- Safety: risk assessments scored likelihood × severity with owned
  actions and review history, COSHH substances linked to stock, and
  a drills log with per-kind currency.
- Fleet and safety deadlines in the compliance calendar and
  `doctor`; fleet/safety exchange groups and CSV exports.

## [0.18.1] - 2026-12-28

### Fixed

- Command metrics now record duration in milliseconds alongside
  the command name and exit status.

## [0.18.0] - 2026-12-28

### Added

- Permits: types, issuing authority, derived validity, species
  coverage with caps, renewal history and reminders, authority
  inspections, condition checks, expiry/coverage-gap/portfolio
  reports, and a protected-species release gate.
- Research: ethics-gated projects and renewal, samples under live
  approval with append-only chain of custody, milestones,
  publications log, inventory/ageing/holder/workload reports, and
  an anonymised aggregate export.
- Compliance calendar unifying permit, ethics, qualification,
  grant, home-check, work-order, inspection, milestone, and
  obligation deadlines, plus obligations register, summary counts,
  doctor warnings, and exchange groups.

### Changed

- Shared CLI flag builders (as-of, status target, within-days,
  optional on-date), table-driven doctor checks and research
  report verbs, and shared permit select fragments.

## [0.17.0] - 2026-12-28

### Added

- Disease control: condition protocols, diagnoses, isolation with
  clearance by consecutive negative tests, contact tracing from
  housing stays, outbreak declarations at protocol thresholds,
  notifiable-case and clearance-pending reports, and doctor warnings.
- Education: school visits with safeguarding ratio, qualified
  guides and daily capacity, talks, feedback scores, fee-receipt
  linking, and education income and workload reports.

### Changed

- Shared status-filtered and key-based record fetching across
  domain modules, replacing repeated query shapes.

## [0.16.0] - 2026-12-28

### Added

- Foster care: carers with derived home-check validity, placements
  for in-care patients with capacity and one-active-placement rules,
  mandatory return reasons, fourteen-day check-ins with derived
  overdue list, exact-cent daily allowance, capacity and
  expiring-home-check reports, doctor warning, and clinical
  export/import coverage.

### Changed

- Generic allowlisted slug-entity record layer now backs tiers, lab
  test types, donors, enrichment and stock items, diet plans,
  release sites, events, grants, courses, enclosures, members, and
  foster carers; generic CLI slug/list registration and test builder
  defaults remove repeated code.
- Ruff security (`S`) rules enabled; allowlisted SQL annotated at
  each site, test assertions exempted by declared per-file ignore.

## [0.15.0] - 2026-12-28

### Added

- Grants: applications with applied/awarded/declined/closed
  lifecycle, reporting deadlines with overdue and due-soon reports,
  spend attributed from the cost ledger with overspend, restricted
  category, and period rules refused in transaction, expiring and
  portfolio reports, and spend by category.
- Budgets: annual category budgets in exact cents, monthly phasing
  with exact remainder distribution, variance in basis points,
  run-rate forecast, monthly actuals, whole-year total, and
  unbudgeted-spend report.
- Doctor check for overspent grants; grants and budgets included in
  finance export/import.

### Changed

- Shared slug status-transition helper and record-listing helper,
  removing repeated transition and list code across domains.

## [0.14.0] - 2026-12-28

### Added

- Nutrition: per-species diet plans with exact grams-per-kilogram
  items and supplements, daily ration from current weight, feeding
  records, and adherence in basis points.
- Enrichment: catalogue, enclosure rotations with derived expiry,
  engagement sessions, and an overdue-rotation report.
- Memberships: exact-cent tiers, joining and stacking renewals with
  optional donation-receipt link, derived member status.
- Events: capacity bookings with whole-party waitlist, cancellation
  promotion in order, and confirmed-only check-in.

### Changed

- Shared slug-record creation helper and table-driven CLI
  registration/dispatch, removing repeated create and dispatch code.

## [0.13.1] - 2026-12-28

### Changed

- Shared CLI list rendering in the finance and stock command areas,
  removing repeated emit blocks.

## [0.13.0] - 2026-12-28

### Added

- Laboratory: test types in exact milli-units, optional per-species
  reference ranges, append-only results with a derived
  low/normal/high/unknown flag, an abnormal list, and one-time
  veterinary review sign-off.
- Prevention: vaccination and deworming schedule rules per species,
  append-only administrations that may draw stock FEFO in the same
  transaction, and a derived due/overdue list.
- Behaviour: ethogram observations with welfare points and a
  duration-weighted welfare summary.
- Patient timeline unioning examinations, weights, care tasks, and
  incidents with kind filter and pagination.

### Changed

- Schema version 33 (laboratory, prevention, and behaviour tables);
  export/import groups cover the new tables.
- Shared range validation, not-before-admission rule, and CLI list
  rendering.

## [0.12.0] - 2026-12-28

### Added

- Facility care: enclosure maintenance work orders with priority,
  active assignee, due date, and one-time cost linking; an enclosure
  cannot return to available with open critical work. Checklist
  inspections with derived pass/fail, cleaning records with the
  disinfectant and quarantine deep-clean rules, and overdue,
  per-enclosure summary, and cleaning-due reports.
- Training: courses with optional dated qualification grants,
  sessions requiring a trainer qualified on the start date,
  enrolments with waitlist promotion, completion granting only
  explicitly present learners, and volunteer hours with recognition
  thresholds.
- Incidents: typed incident reports with person/patient/enclosure
  links, follow-up actions with owner and due date, closure gated
  on completed actions, and an incident-rate report.
- Bandit security lint in CI; production asserts replaced with
  explicit checks and allowlisted SQL suppressions justified inline.

### Changed

- Schema version 30 (work orders, inspections, cleaning, courses,
  sessions, enrolments, attendance, volunteer hours, incidents, and
  incident actions); export/import groups cover the new tables.
- Shared record fetch/list helpers and an enrolments module split
  out of training.

## [0.11.1] - 2026-12-28

### Added

- Command outcome metrics: every CLI run ends with one structured
  `rookery.metrics` log record carrying the command and exit status
  for operators to aggregate in their log pipeline.

### Changed

- Amount, date, and notes CLI arguments share one registration
  helper across finance and stock commands.

## [0.11.0] - 2026-12-28

### Added

- Finder intake reports with reporter contact, found location/time,
  circumstances, species guess or known species, and a stated
  triage priority score; a most-urgent-first queue, possible-
  duplicate warnings with explicit duplicate marking, gated
  non-admission outcomes, and conversion into linked patient
  admissions that carry the condition as admission cause.
- Transports assigning an active driver to an open report with
  overlap conflicts, an assigned/en-route/arrived/completed
  lifecycle, and cancellation returning the report to the queue.
- Admission cause on patients, recorded at admission or conversion.
- Analytics reports with exact basis-point rates and inclusive
  periods: admissions by species/month/cause/age class, outcomes,
  release and mortality rates, length-of-stay quartiles, mortality
  by species, enclosure utilisation in unit-days, staff hours by
  role, cost per patient-day, donation conversion, intake volume
  and conversion, and transport completion. Grouped reports emit
  text, JSON, or CSV; empty populations report unknown rates.
- Doctor checks for transporting reports without an active
  transport, admitted reports without a patient, active transports
  for closed reports, and intake reports open over seven days.
- CSV exports for intake reports and transports.

### Changed

- Patient reference checks split into their own module; grouped
  analytics share one record shape; report period and basis-point
  helpers shared with finance reports.

## [0.10.0] - 2026-12-28

### Added

- Environment configuration (`ROOKERY_DB`, `ROOKERY_LOG_LEVEL`,
  `ROOKERY_LOG_FORMAT`) with flag-over-environment-over-default
  precedence, documented in `.env.example`; invalid values refused.
- Structured text/JSON logging on stderr; mutations and command
  failures logged with actor, action, entity, or error code.
- `doctor` read-only health checks: existence, permissions,
  integrity, foreign keys, schema age, negative stock,
  over-reversed donations, pending tasks for closed patients,
  overdue tasks, and expiring qualifications/stock.
- `audit list`/`show`/`export` with entity, actor, action, and date
  filters and JSON-lines export.
- `backup` online snapshot with SHA-256 sidecar and `restore` with
  checksum, integrity, and schema verification and atomic replace.
- Versioned JSON export/import bundles by entity group, dry-run
  validation, all-or-nothing import into an empty database, and
  CSV exports for patients, donations, and costs.

### Changed

- Databases with a schema newer than the build are refused, and an
  existing loose database file is tightened to `0600` on open.
- Migrations, care-plan/care-task reads, and test helpers split by
  domain so no module exceeds the size cap; migration SQL is
  byte-identical. Shared insert/slug/parser helpers cut repeated
  blocks from 59 to 46.

## [0.9.0] - 2026-12-28

### Added

- Release sites with habitat, optional exact microdegree coordinates,
  suitability notes, and retirement instead of deletion.
- Release assessments for ready-for-release patients by an active vet:
  mobility, feeding, and predator awareness judged with evidence;
  weight, habitat, and quarantine derived from records. A passed
  assessment needs second-vet sign-off, stays valid fourteen days, and
  gates the `released` transition in the same transaction.
- Append-only post-release sightings with condition and optional site.
- Donors, exact-cent donations (anonymous or named, optional
  restricted fund, unique receipt code), and void/refund reversals
  that never edit the original row.
- Care costs by category, attributed to a patient or general, with
  donation totals by month/fund, cost totals by category/patient, and
  a net position report, all net of reversals with grouped SQL.
- CLI commands for release sites, assessments, sign-off, sightings,
  donors, donations, costs, and finance reports.

### Changed

- The active-staff rule and release checklist criteria each live in
  one shared module instead of per-domain copies.

## [0.8.0] - 2026-12-28

### Added

- Food and medicine stock: items (kind, unit, reorder threshold),
  dated lots with expiry, supplier, and unit cost, and append-only
  receive/issue/waste/adjust movements in exact integer milli-units.
- FEFO issue allocation across unexpired lots with explicit
  insufficient-stock refusal (never a silent partial issue), optional
  patient attribution, and reasoned waste/adjustments that can never
  drive a balance negative.
- Stock reports derived from the movement ledger with grouped SQL:
  balance split usable/expired, expiry within N days, low stock
  against reorder thresholds, and valuation in exact cents rounded
  half-up per lot.
- CLI commands for stock items, batches, movements, and reports.

### Changed

- Shared record rendering, row-to-record conversion, and the
  `DictRecord` base replace per-module copies across the CLI and
  domain layers.
- Schema migrations moved from the store module into their own
  `rookery.migrations` module; the store keeps connection,
  transaction, and audit policy.

## [0.7.0] - 2026-12-28

### Added

- Shifts for active people with role-on-shift, overlap conflicts
  re-read inside the write transaction, a sixteen-hour limit,
  cancellation with a required audited reason, and an understaffed
  coverage report (two keepers, one clinician, one coordinator).
- Care rounds: feeding and medication tasks generated explicitly and
  idempotently from the active care plan, pending/done/skipped states
  with derived overdue, completion restricted to qualified people for
  medication with dose and weight snapshots, and skipping with a
  required reason.
- CLI commands for shifts, coverage, and rounds.

### Changed

- The open-patient rule shared by examinations, weights, and care plans
  now lives in one place in the patients module.

## [0.6.0] - 2026-12-28

### Added

- Append-only examinations by active veterinary staff, with prognosis,
  body condition, hydration, and exact milli-degree temperature.
- Care plans (draft/active/completed/cancelled) with feeding
  instructions and structured medication items; activating a plan
  supersedes the previous active plan in the same transaction, and
  doses are computed exactly from the patient's current weight.
- CLI commands for examinations and care plans, including dose output.

### Fixed

- Empty `species list` now exits 1 like every other list command, and
  enclosure/patient show text separates its detail lines.

## [0.5.0] - 2026-12-28

### Added

- People (staff and volunteers) with roles, explicit status transitions,
  and dated qualifications whose validity is derived from issue/expiry
  dates; expired credentials and people who have left never count as
  qualified.
- Append-only patient weight history with current/previous derivation,
  change from admission and from the previous weighing in grams and
  basis points, and a release-weight check against the species threshold.
- CLI commands for people, qualifications, weighing, and weight history.
- Operator guide (`docs/GUIDE.md`) and an expanded README with install,
  concepts, and a command reference matching the parser.

## [0.4.0] - 2026-12-28

### Added

- Housing rules enforced inside the write transaction on admission,
  house, and move: capacity units, habitat match, predator/prey and
  different-predator separation, solitary species housed alone, and
  quarantine matching, with a patient quarantine flag and CLI commands
  to house, move, unhouse, and flag or clear quarantine.
- Enclosure occupancy report (occupied/free units and patient codes)
  from one grouped query, in the domain layer and the CLI.
- Shared CLI test helpers and fixtures, replacing repeated argument
  lists across the CLI test files.

### Changed

- Terminal patient transitions vacate the patient's enclosure in the
  same transaction, and enclosure status changes are refused while
  occupants would be stranded by the new status.

## [0.3.0] - 2026-12-28

### Added

- Patients with an explicit admission state machine (admitted,
  stabilising, in-care, ready-for-release, released, deceased,
  transferred), species and enclosure references checked on admission,
  and CLI commands to admit, list, show, and transition patients.
- CLI command areas split into per-area modules (`cli_species`,
  `cli_enclosures`, `cli_patients`) behind the same top-level parser.

## [0.2.0] - 2026-12-28

### Added

- Enclosures with habitat, capacity in size-class units, explicit status
  transitions (available, maintenance, quarantine, closed), and a
  species-fit check, in the domain layer and the CLI.

## [0.1.0] - 2026-12-28

### Added

- Project scaffold: packaging, lint, type-check, and test configuration.
