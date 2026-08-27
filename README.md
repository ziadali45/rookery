# Rookery

Rookery is an operations command-line tool for a wildlife rehabilitation
centre: the place injured, orphaned, and displaced wild animals are
admitted, treated, housed, fed, medicated, assessed, and — when they are
ready — released back where they belong.

## What it tracks today

- **Species profiles** — diet, habitat, size class, protected/solitary
  flags, and the minimum release weight.
- **Enclosures** — habitat, capacity in size-class units, and explicit
  status transitions (available, maintenance, quarantine, closed), with
  an occupancy report.
- **Patients** — admission through stabilising and care to release,
  transfer, or death, with explicit status transitions at every step.
  Housing is rule-checked on every assignment: capacity, habitat match,
  predators never with prey or with a different predator species,
  solitary species housed alone, and quarantined patients only in
  quarantine enclosures.
- **People and qualifications** — staff and volunteers with roles and
  status, and dated credentials (medication, anaesthesia, handling,
  first-aid) that are only valid inside their issue/expiry window.
- **Weight history** — append-only weighings per patient, current weight
  derived from the latest weighing, change from admission and from the
  previous weighing in grams and basis points, and a release-weight
  check (`met` / `not-met` / `unknown`) against the species threshold.
- **Examinations and care plans** — append-only clinical examinations by
  active veterinary staff, and draft/active/completed/cancelled care
  plans with feeding instructions and structured medication items.
  Activating a plan explicitly supersedes the previous active plan, and
  doses are computed exactly from the patient's current weight in
  milli-milligrams; an unknown weight refuses the calculation.
- **Shifts and care rounds** — scheduled shifts with overlap and
  sixteen-hour rules, cancellation with a required reason, and an
  understaffed-coverage report (two keepers, one clinician, one
  coordinator). Feeding and medication tasks are generated explicitly
  and idempotently from the active care plan; completing a medication
  task requires a qualified person and snapshots the dose and weight
  actually used, and overdue rounds are a negative answer, never quiet.
- **Food and medicine stock** — items with a kind, unit, and reorder
  threshold; dated lots with expiry and unit cost; and append-only
  receive/issue/waste/adjust movements. Quantities are exact integer
  milli-units of the item's unit (500 is half a gram, millilitre, or
  tablet). Issues allocate FEFO across unexpired lots and refuse
  outright rather than issuing partially; balances, expiry, low-stock,
  and valuation reports derive from the movement ledger.

- **Release assessments** — a ready-for-release patient is assessed by
  an active vet against a checklist: mobility, independent feeding, and
  predator awareness are judged with evidence, while weight, habitat
  match with the chosen release site, and quarantine are derived from
  records and cannot be asserted. A passed assessment needs sign-off
  by a second, different vet, stays valid fourteen days, and gates the
  `released` transition itself; post-release sightings are append-only.
- **Donations and care costs** — donors (anonymous giving needs no
  donor record), exact-cent donations with optional restricted funds,
  void/refund reversals that never edit the original row, and costs
  attributed to a patient or the centre generally. Reports total
  donations by month and fund, costs by category and patient, and the
  net position, all net of reversals.
- **Grants and budgets** — grant applications with reporting
  deadlines, spend attributed from the cost ledger with overspend,
  category, and period restrictions refused, expiring-grant and
  portfolio reports, and annual category budgets with exact monthly
  phasing, variance, run-rate forecast, and monthly actuals.
- **Foster care** — checked foster carers with home-check validity
  derived from its dates, placements for in-care patients only
  (capacity and one active placement enforced), mandatory return
  reasons, fourteen-day check-ins with a derived overdue list, and
  exact-cent daily allowance reports.
- **Disease control** — condition protocols (isolation days, PPE,
  clearance negatives, outbreak threshold), diagnoses linked to
  examinations, isolation with breach recording and clearance only
  after protocol days plus consecutive negative tests, contact
  tracing from enclosure cohabitation windows, and outbreak
  declarations refused below the confirmed-case threshold.
- **Education** — school visits with a safeguarding ratio (one
  adult per ten children), qualified guides, and a daily visitor
  capacity; talks, feedback scores, and education income reports.
- **Permits and compliance** — legal permits by type and issuing
  authority with validity derived from their window, species
  coverage with individual caps, renewal history, authority
  inspections, and condition checks. Releasing a protected species
  is refused without a valid covering permit. A unified compliance
  calendar merges permit, ethics, qualification, grant, home-check,
  work-order, inspection, milestone, and obligation deadlines.
- **Research** — projects gated on a valid ethics approval,
  samples collected only under live approval with an append-only
  chain of custody, milestones, a publications log, and an
  anonymised aggregate export (counts only; no patient codes,
  names, exact dates, or free text).

- **Intake and transports** — finder reports with reporter contact,
  found location/time, circumstances, and species guess, scored for
  triage by stated weights (bleeding, trapped, dependent young,
  condition, age class). Possible duplicates are warned about, never
  silently merged; a person marks the duplicate. Reports convert
  into linked patient admissions (condition becomes admission cause)
  or close as released-on-site, deceased-on-arrival, or referred,
  each with a reason. Transports assign an active driver with
  overlap conflicts and an assigned → en-route → arrived →
  completed lifecycle; cancelling returns the report to the queue.
- **Analytics** — admissions by species/month/cause/age class,
  outcomes and release/mortality rates, length-of-stay quartiles,
  mortality by species, enclosure utilisation in unit-days, staff
  hours by role, cost per patient-day, donation conversion, and
  intake conversion. Rates are exact basis points; empty
  populations report unknown, never zero. Grouped reports emit
  text, JSON, or CSV.
- **Facility care** — maintenance work orders per enclosure with
  priority, an active assignee, a due date, and an optional linked
  cost; an enclosure cannot return to `available` while critical work
  is open. Checklist inspections derive pass/fail from their items
  (a failed item needs a note and findings), cleaning records require
  a named disinfectant for deep cleans and a quarantine-deep clean in
  quarantine enclosures, and overdue work, per-enclosure load, and
  cleaning-due reports are derived, never stored.
- **Training and volunteer hours** — courses that may grant a dated
  qualification, sessions whose trainer must hold that qualification
  valid on the start date, enrolments with explicit waitlisting and
  promotion in the transaction that frees a seat, and completion that
  requires an explicit present/absent mark for every enrolled learner
  before granting anyone. Volunteer hours log exact minutes with a
  daily cap and derive recognition thresholds.
- **Incidents** — injury, escape, bite, near-miss, and other reports
  with severity and person/patient/enclosure links (an escape must
  name the patient; injury and bite must name who was hurt),
  follow-up actions with an active owner and due date, closure gated
  on every action being done, and an incident-rate report in exact
  basis points.
- **Laboratory** — `lab type-add` / `lab type-list` define measurable
  test types in exact milli-units; `lab range-set` / `lab range-list`
  record optional per-species reference ranges; `lab record` /
  `lab list` keep append-only results with a derived low/normal/high
  flag (unknown where no range is recorded); `lab abnormal` lists
  low/high results awaiting `lab review` vet sign-off.
- **Prevention** — `prevention rule-add` / `prevention rule-list`
  schedule vaccination and deworming intervals per species;
  `prevention administer` records a dose (optionally drawing stock)
  and `prevention list` shows a patient's dose history;
  `prevention due` derives due and overdue doses from that history.
- **Behaviour** — `behaviour record` / `behaviour list` log ethogram
  observations with welfare points per code (`behaviour codes`);
  `behaviour welfare` derives a duration-weighted welfare band.
- **Timeline** — `timeline show` unions examinations, weights, care
  tasks, and incidents chronologically, with kind filter and paging.
- **Nutrition** — `diet plan-add` / `diet plan-list` /
  `diet plan-activate` / `diet plan-deactivate` manage per-species
  diet plans; `diet item-add` / `diet item-list` state grams per
  kilogram of bodyweight exactly; `diet supplement-add` /
  `diet supplement-list` schedule supplements; `diet ration` derives
  the daily ration from the patient's current weight (unknown weight
  refuses); `diet feed-record` / `diet feed-list` log offered and
  eaten amounts and `diet adherence` reports eaten against ration in
  basis points.
- **Enrichment** — `enrichment item-add` / `enrichment item-list`
  catalogue items by kind and habitat; `enrichment rotate` places an
  item in a matching enclosure, `enrichment rotation-list` shows
  rotations, `enrichment remove` ends one; `enrichment session` /
  `enrichment session-list` log engagement 1–5 and
  `enrichment overdue` lists rotations past the item lifespan.
- **Memberships** — `member tier-add` / `member tier-list` price
  tiers in exact cents; `member join` and `member renew` create paid
  periods (early renewal stacks, never shortens) optionally linked
  to a donation receipt; `member periods` lists a member's periods
  and `member status` derives current/expiring/lapsed as of a date.
- **Events** — `event add` / `event list` schedule open days with a
  seat capacity; `event book` confirms while seats fit and otherwise
  waitlists the whole party; `event bookings` lists bookings,
  `event cancel` promotes the waitlist in order, and
  `event check-in` records attendance for confirmed bookings.
- **Vehicles, equipment, and safety** — a fleet register with derived
  service/MOT/insurance due states, append-only service history, a fuel
  log in exact milli-litres and cents, bookings without overlaps, and
  a driving-qualification gate on transports, fuel, and bookings. The
  equipment register derives calibration/PAT due states, quarantines
  failed tests into maintenance, and loans assets out with derived
  overdue. Risk assessments score likelihood × severity with owned
  actions and review history, COSHH substances link to stock items,
  and safety drills derive per-kind currency. Fleet and safety
  deadlines join the compliance calendar and `doctor` warnings.
- **Habitat and grounds** — grounds zones (woodland, wetland, meadow,
  pond, orchard, aviary grounds) with area in square metres; water
  quality tests in exact milli-units with a derived pass/fail verdict
  (pH 6.5–8.5, dissolved oxygen at least 5 mg/L, ammonia at most
  0.5 mg/L) and failing/stale alerts where an untested wet zone is
  never a silent clear; tree surveys with a latest-survey due queue;
  invasive species control cases with follow-up dates and open area
  by zone; camera traps deployed per zone with battery tracking,
  captures carrying an explicit identification confidence, and
  low-battery and capture-summary reports. Zone timelines union
  water, tree, invasive, and capture events, and habitat deadlines
  join the compliance calendar and `doctor` warnings.
- **Partnerships** — partner organisations (rescue centres, vets,
  universities, councils, charities, landowners, suppliers) with
  pause/end states; memoranda of understanding whose validity is
  derived from their dates, with renewal, early termination, and an
  expiry queue; referrals in and out naming a patient or species,
  moving pending → accepted/declined → completed with decision dates
  stamped by the transition, plus flow and stale-pending reports;
  shared protocols versioned so agreeing a new version supersedes
  the previous current one, with a review queue. Partner timelines
  union MOUs, referrals, and protocols; MOU and protocol deadlines
  join the compliance calendar and `doctor` warnings.
- **Operations** — structured text/JSON logging on stderr, a `doctor`
  health check (integrity, foreign keys, permissions, schema,
  overdue tasks, expiring qualifications and stock), audit-trail
  listing and JSON-lines export, online backup with a SHA-256
  sidecar and verified atomic restore, and versioned JSON
  export/import bundles (all-or-nothing into an empty database,
  with `--dry-run` validation) plus CSV reports.

Every mutation is audited with a named actor, in the same transaction
as the change.

Rookery keeps one local SQLite database, speaks both human-readable text
and JSON, and fails loudly on invalid input instead of silently
correcting it.

## Install

Requires Python 3.10 or newer. From a checkout:

```bash
python -m pip install .
rookery --db centre.db init
```

For development, install the dev extras and run the gate:

```bash
python -m pip install -e ".[dev]"
python -m pytest
ruff check src tests
ruff format --check src tests
mypy
```

## Quick start

```bash
python -m rookery --db centre.db init
python -m rookery --db centre.db species add --actor ada --name "Red kite" \
    --scientific-name "Milvus milvus" --diet-class carnivore \
    --habitat aviary --size-class large --release-min-weight-g 1200
python -m rookery --db centre.db enclosure add --actor ada \
    --name "North Aviary" --habitat aviary --capacity-units 8
python -m rookery --db centre.db people add --actor ada --name "Vera Vet" \
    --email vera@example.org --role vet --joined-on 2026-01-05
python -m rookery --db centre.db intake report intake-001 --actor ada \
    --found-location "Riverside path" \
    --found-at 2026-12-20T08:30:00+00:00 --condition injured \
    --species red-kite --species-guess "red kite" --bleeding
python -m rookery --db centre.db intake queue
python -m rookery --db centre.db transport assign trip-001 --actor ada \
    --intake intake-001 --person vera-vet \
    --pickup-at 2026-12-20T08:45:00+00:00 --vehicle "van 2"
python -m rookery --db centre.db patient admit --actor ada --code kite-001 \
    --species red-kite --name "Kite patient" --enclosure north-aviary \
    --weight-g 1000 --admitted-at 2026-12-20T09:00:00+00:00
python -m rookery --db centre.db patient weigh kite-001 --actor vera-vet \
    --weight-g 1250 --recorded-at 2026-12-21T10:00:00+00:00
python -m rookery --db centre.db patient weights kite-001
python -m rookery --db centre.db exam add --actor ada --patient kite-001 \
    --examiner vera-vet --examined-at 2026-12-21T11:00:00+00:00 \
    --findings "Wing droop, alert, eating" --prognosis fair \
    --body-condition 4 --temperature-milli-c 40500
python -m rookery --db centre.db lab type-add --actor ada \
    --name Glucose --unit mmol/L
python -m rookery --db centre.db lab range-set --actor ada \
    --test-type glucose --species red-kite \
    --low-milli 8000 --high-milli 16000
python -m rookery --db centre.db lab record --actor ada \
    --patient kite-001 --test-type glucose --value-milli 20000 \
    --sampled-at 2026-12-21T12:00:00+00:00 --recorded-by vera-vet
python -m rookery --db centre.db lab abnormal
python -m rookery --db centre.db lab review 1 --actor ada --reviewer vera-vet
python -m rookery --db centre.db prevention rule-add --actor ada \
    --species red-kite --kind deworming --product Fenbendazole \
    --interval-days 90 --grace-days 7
python -m rookery --db centre.db prevention administer --actor ada \
    --patient kite-001 --kind deworming --product Fenbendazole \
    --on 2026-12-21 --by vera-vet --rule-id 1
python -m rookery --db centre.db prevention due --as-of 2027-04-01
python -m rookery --db centre.db behaviour record --actor ada \
    --patient kite-001 --observer vera-vet \
    --observed-at 2026-12-21T13:00:00+00:00 \
    --duration-minutes 30 --code feeding
python -m rookery --db centre.db behaviour welfare kite-001
python -m rookery --db centre.db timeline show kite-001
python -m rookery --db centre.db care-plan create --actor ada \
    --patient kite-001 --created-by vera-vet \
    --starts-on 2026-12-21 --ends-on 2026-12-28 \
    --feeding "Two mice daily" --medication "Meloxicam:500:24:oral"
python -m rookery --db centre.db care-plan activate 1 --actor ada
python -m rookery --db centre.db care-plan dose 1
python -m rookery --db centre.db shift add --actor ada --person vera-vet \
    --role vet --starts-at 2026-12-22T08:00:00+00:00 \
    --ends-at 2026-12-22T16:00:00+00:00
python -m rookery --db centre.db round generate --actor ada \
    --patient kite-001 --from-date 2026-12-21 --to-date 2026-12-22
python -m rookery --db centre.db round list --patient kite-001
python -m rookery --db centre.db round complete 3 --actor ada --by vera-vet
python -m rookery --db centre.db stock item add --actor ada \
    --name Meloxicam --kind medicine --unit millilitre \
    --reorder-threshold-milli 2000
python -m rookery --db centre.db stock batch receive --actor ada \
    --item meloxicam --lot-code lot-a --quantity-milli 10000 \
    --received-on 2026-12-01 --expiry-on 2027-06-01 --unit-cost-cents 250
python -m rookery --db centre.db stock issue --actor ada \
    --item meloxicam --quantity-milli 500 --on 2026-12-21 \
    --patient kite-001 --reason "daily dose"
python -m rookery --db centre.db stock balance --as-of 2026-12-21
python -m rookery --db centre.db stock value --as-of 2026-12-21
python -m rookery --db centre.db patient transition kite-001 \
    --actor ada --to stabilising
python -m rookery --db centre.db patient transition kite-001 \
    --actor ada --to in-care
python -m rookery --db centre.db patient transition kite-001 \
    --actor ada --to ready-for-release
python -m rookery --db centre.db people add --actor ada --name "Victor Vet" \
    --email victor@example.org --role vet --joined-on 2026-01-05
python -m rookery --db centre.db release site add --actor ada \
    --name "High Aviary" --habitat aviary
python -m rookery --db centre.db release assess --actor ada \
    --patient kite-001 --assessor vera-vet --assessed-on 2026-12-27 \
    --site high-aviary \
    --criterion "mobility=pass:strong flight" \
    --criterion "feeding=pass" \
    --criterion "predator-awareness=na"
python -m rookery --db centre.db release sign 1 --actor ada --signer victor-vet
python -m rookery --db centre.db patient transition kite-001 \
    --actor ada --to released
python -m rookery --db centre.db donor add --actor ada --name "Moor Trust"
python -m rookery --db centre.db donate add --actor ada --receipt rcpt-001 \
    --amount 250.00 --method transfer --on 2026-12-20 \
    --donor moor-trust --fund aviary
python -m rookery --db centre.db cost add --actor ada --category medicine \
    --amount 12.50 --on 2026-12-21 --patient kite-001
python -m rookery --db centre.db donate report --by fund
python -m rookery --db centre.db cost report --by net
python -m rookery --db centre.db enclosure occupancy
python -m rookery --db centre.db patient list
python -m rookery --db centre.db report admissions --by cause
python -m rookery --db centre.db report release-rate
python -m rookery --db centre.db report stay
python -m rookery --db centre.db report intake --csv
python -m rookery --db centre.db maintenance create wo-001 --actor ada \
    --enclosure north-aviary --title "Repair mesh panel" \
    --priority critical --due 2026-12-30 --assignee vera-vet
python -m rookery --db centre.db maintenance overdue --on 2026-12-31
python -m rookery --db centre.db maintenance move wo-001 --actor ada --to done
python -m rookery --db centre.db inspect record insp-001 --actor ada \
    --enclosure north-aviary --inspector vera-vet --on 2026-12-27 \
    --item mesh=pass --item locks=pass --item water=pass
python -m rookery --db centre.db clean record --actor ada \
    --enclosure north-aviary --by vera-vet --on 2026-12-27 --kind routine
python -m rookery --db centre.db clean due --on 2026-12-31 --interval-days 2
python -m rookery --db centre.db course create --actor ada \
    --title "Raptor handling" --qualification handling-raptors \
    --validity-days 365
python -m rookery --db centre.db people qualify vera-vet --actor ada \
    --kind handling-raptors \
    --issued-on 2026-01-10 --expires-on 2027-01-10
python -m rookery --db centre.db session schedule sess-001 --actor ada \
    --course raptor-handling --trainer vera-vet \
    --starts-at 2026-12-20T09:00:00+00:00 \
    --ends-at 2026-12-20T12:00:00+00:00 --capacity 6
python -m rookery --db centre.db enrol add sess-001 --actor ada \
    --person victor-vet
python -m rookery --db centre.db session complete sess-001 --actor ada \
    --present victor-vet
python -m rookery --db centre.db volunteer log --actor ada \
    --person victor-vet --on 2026-12-27 --minutes 180 \
    --activity "Aviary cleaning"
python -m rookery --db centre.db volunteer recognition
python -m rookery --db centre.db incident report inc-001 --actor ada \
    --kind near-miss --severity low \
    --occurred-at 2026-12-27T10:00:00+00:00 --reported-by vera-vet \
    --description "Gate latch stiff" --enclosure north-aviary
python -m rookery --db centre.db incident action inc-001 --actor ada \
    --title "Replace latch" --owner vera-vet --due 2026-12-30
python -m rookery --db centre.db incident finish-action 1 --actor ada \
    --to done
python -m rookery --db centre.db incident close inc-001 --actor ada \
    --note "Latch replaced and checked"
python -m rookery --db centre.db incident rates
python -m rookery --db centre.db doctor
python -m rookery --db centre.db audit list --limit 5
python -m rookery --db centre.db backup centre-backup.db
python -m rookery --db centre.db export --output centre-bundle.json
python -m rookery --db centre.db export --csv patients
```

Every mutation requires `--actor`, the name recorded in the audit trail.
Actor is attribution, not authentication; see `docs/SECURITY.md`.
Add `--json` before the command for machine-readable output.

## Concepts

- **Slugs and codes** identify records (`red-kite`, `north-aviary`,
  `kite-001`, `vera-vet`) and never change after creation.
- **Capacity units** measure enclosure space: tiny 1, small 2, medium 4,
  large 8, by species size class.
- **State machines are explicit.** Patients, enclosures, and people move
  only along declared transitions; terminal patient states close the
  record.
- **Timestamps carry offsets** and are stored in UTC. Dates are
  `YYYY-MM-DD`. Money is USD cents as integers; fractional cents are
  refused.
- **Nothing is silently repaired.** Invalid input, missing references,
  and rule conflicts fail with a typed error and a stable code.

## Command reference

Global options: `--db PATH` (env `ROOKERY_DB`, default `rookery.db`),
`--json`, `--readonly` (open read-only; writes refused),
`--log-level DEBUG|INFO|WARNING|ERROR` (env
`ROOKERY_LOG_LEVEL`), `--log-format text|json` (env
`ROOKERY_LOG_FORMAT`), `--version`. Flags win over environment over
defaults; see `.env.example`. Logs go to stderr so stdout stays the
answer.

| Command | Purpose |
|---|---|
| `init` | Create or migrate the centre database |
| `species add` / `list` / `show` / `archive` | Species profiles |
| `enclosure add` / `list` / `show` / `status` / `occupancy` | Enclosures and occupancy |
| `patient admit` / `list` / `show` / `transition` | Patient lifecycle |
| `patient house` / `move` / `unhouse` / `quarantine` | Housing assignment |
| `patient weigh` / `weights` | Record a weighing; weight history and summary |
| `people add` / `list` / `show` / `status` | Staff and volunteers |
| `people qualify` / `qualifications` | Dated qualifications and validity |
| `exam add` / `list` | Append-only clinical examinations |
| `care-plan create` / `list` / `show` | Care plans with medication items |
| `care-plan activate` / `complete` / `cancel` / `dose` | Plan lifecycle and exact doses |
| `shift add` / `list` / `cancel` / `coverage` | Shifts and understaffed-cover report |
| `round generate` / `list` / `overdue` | Care tasks from the active plan |
| `round complete` / `skip` | Finish a task, or skip it with a reason |
| `stock item add` / `list` | Food, medicine, and consumable items |
| `stock batch receive` / `list` | Dated lots, soonest expiry first |
| `stock issue` / `waste` / `adjust` / `movements` | FEFO issue and the movement ledger |
| `stock balance` / `expiry` / `low` / `value` | Stock reports as of a date |
| `release site add` / `list` / `retire` | Release sites with exact coordinates |
| `release assess` / `sign` / `list` | Checklist assessment and second-vet sign-off |
| `release sighting add` / `list` | Post-release sightings |
| `donor add` / `list` | Donor records |
| `donate add` / `list` / `void` / `report` | Donations, reversals, totals by month/fund |
| `cost add` / `list` / `report` | Care costs, totals, and net position (`--by net`) |
| `grant add` / `list` / `show` / `status` | Grants with derived spend and remaining |
| `grant deadline` / `deadlines` / `submit` / `overdue` / `due-soon` | Grant deadlines |
| `grant link-cost` / `unlink-cost` / `spend` / `spend-by-category` / `report` / `expiring` / `portfolio` | Grants |
| `budget set` / `show` / `list` / `phasing` / `variance` / `forecast` / `total` / `monthly` / `unbudgeted` | Budgets |
| `foster carer-add` / `carer-list` / `carer-show` / `home-check` / `carer-status` | Foster carers and home checks |
| `foster place` / `placements` / `end` | Foster placements and return reasons |
| `foster checkin` / `checkins` / `overdue` | Fourteen-day foster check-ins |
| `foster allowance` / `capacity` / `expiring` | Foster allowance and capacity reports |
| `disease condition-add` / `condition-list` / `condition-show` | Condition protocols |
| `disease diagnose` / `diagnoses` / `diagnosis-status` | Diagnoses and transitions |
| `disease isolate` / `isolations` / `isolation-breach` / `isolation-complete` | Isolation |
| `disease clearance` / `clearance-tests` / `contacts` | Clearance tests, contact tracing |
| `disease outbreak-check` / `outbreak-declare` / `outbreaks` / `outbreak-close` | Outbreaks |
| `disease cases` / `pressure` / `notifiable` / `clearance-pending` | Disease reports |
| `education visit-book` / `visits` / `visit-status` / `visit-fee` / `upcoming` | School visits |
| `education talk-schedule` / `talks` / `talk-status` | Talks |
| `education feedback` / `feedback-list` / `feedback-summary` | Feedback scores |
| `education monthly` / `guides` / `income` / `guides-available` | Education reports |
| `permit add` / `list` / `show` / `status` | Permits with derived validity |
| `permit cover` / `uncover` / `coverage` | Species coverage and caps |
| `permit renew` / `renewals` / `inspect` / `inspections` | Renewals and inspections |
| `permit condition-check` / `condition-checks` | Condition evidence checks |
| `permit expiring` / `expired` / `gaps` / `portfolio` / `by-authority` | Permit reports |
| `permit overdue-inspections` / `renewal-reminders` / `unmet-conditions` | Permit queues |
| `research project-add` / `project-list` / `project-show` / `project-status` | Research projects |
| `research ethics-renew` / `ethics-expiring` / `ethics-expired` | Ethics approvals |
| `research sample-collect` / `sample-list` / `sample-status` | Research samples |
| `research custody-add` / `custody-list` | Sample chain of custody |
| `research milestone-add` / `milestone-list` / `milestone-complete` | Project milestones |
| `research publication-add` / `publication-list` / `publication-status` | Publications log |
| `research sample-inventory` / `sample-ageing` / `sample-holders` / `export-anonymised` | Sample reports; anonymised export |
| `research project-summary` / `publication-summary` / `lead-workload` | Research summaries |
| `compliance calendar` / `summary` | Unified deadlines, `--overdue-only` supported |
| `compliance obligation-add` / `obligation-list` / `obligation-close` / `obligation-overdue` | Compliance obligations |
| `vehicle add` / `list` / `show` / `move` | Fleet register, derived due states |
| `vehicle service` / `services` / `fuel` / `fuel-list` | Service history and exact fuel log |
| `vehicle book` / `bookings` / `booking-cancel` / `drivers` | Bookings; licence expiry |
| `vehicle due` / `costs` | Due queue; service + fuel spend |
| `vehicle defect` / `defects` / `defect-fix` / `timeline` | Defect log; vehicle history |
| `equipment add` / `list` / `show` / `move` / `relocate` | Asset register |
| `equipment test` / `tests` / `due` / `summary` / `timeline` | Calibration/PAT; due queue; history |
| `equipment checkout` / `return` / `loans` / `overdue-loans` | Asset loans |
| `safety risk-add` / `risk-list` / `risk-show` / `risk-move` | Risk assessments |
| `safety risk-review` / `risk-reviews` / `risk-due` / `risk-timeline` | Reviews, queue, history |
| `safety risk-action-add` / `risk-actions` / `risk-action-done` | Owned risk actions |
| `safety coshh-add` / `coshh-list` / `coshh-show` / `coshh-withdraw` / `coshh-due` / `coshh-timeline` | COSHH register |
| `safety drill-add` / `drill-list` / `drill-currency` / `summary` | Safety drills; headline summary |
| `doctor` | Read-only health checks; exit 1 findings, 2 unusable |
| `audit list` / `show` / `export` | Audit trail filters; JSON-lines export |
| `backup PATH` / `restore PATH` | Online snapshot + SHA-256 sidecar; verified restore |
| `export [--group G] [--csv KIND]` | Versioned JSON bundle or flat CSV report |
| `import PATH [--dry-run]` | All-or-nothing bundle import into an empty database |
| `intake report` / `list` / `queue` / `show` / `triage` | Finder reports and triage queue |
| `intake duplicates` / `duplicate` / `close` / `admit` | Duplicate warnings, outcomes, conversion |
| `transport assign` / `list` / `show` / `move` | Driver assignment and lifecycle |
| `report admissions` / `outcomes` / `release-rate` | Admission and outcome analytics |
| `report stay` / `mortality` / `utilisation` | Stay quartiles, mortality, unit-days |
| `report staff-hours` / `cost-per-day` | Staff hours; cost per patient-day |
| `report donation-conversion` / `intake` / `intake-conversion` | Conversion analytics |
| `maintenance create` / `list` / `show` / `move` | Work orders and their lifecycle |
| `maintenance assign` / `link-cost` / `overdue` / `summary` | Assignees, cost links, load reports |
| `inspect record` / `list` / `items` | Checklist inspections, derived pass/fail |
| `clean record` / `list` / `due` | Cleaning records and cleaning-due report |
| `course create` / `list` | Training courses, optional qualification grant |
| `session schedule` / `list` / `show` / `cancel` / `complete` | Sessions, attendance, grants |
| `enrol add` / `cancel` / `list` | Enrolments and waitlist promotion |
| `volunteer log` / `recognition` | Volunteer minutes and recognition thresholds |
| `incident report` / `list` / `show` / `close` | Incident reports and gated closure |
| `incident action` / `actions` / `finish-action` / `rates` | Follow-up actions; rate report |
| `habitat zone-add` / `zone-list` / `zone-show` / `zone-status` | Grounds zones |
| `habitat water-record` / `water-list` / `water-alerts` | Water tests; failing/stale alerts |
| `habitat tree-record` / `tree-list` / `tree-due` | Tree surveys and due queue |
| `habitat invasive-record` / `invasive-list` / `invasive-status` | Invasive control cases |
| `habitat invasive-overdue` / `invasive-load` | Follow-up queue; open area by zone |
| `habitat timeline` / `summary` / `zone-area` / `water-counts` / `zone-load` / `tree-conditions` | Habitat reports |
| `traps deploy` / `list` / `show` / `status` / `battery` / `low-battery` | Camera traps |
| `traps capture-record` / `capture-list` / `capture-summary` / `captures-by-zone` | Captures |
| `partners add` / `list` / `show` / `status` | Partner organisations |
| `partners mou-add` / `mou-list` / `mou-renew` / `mou-terminate` / `mou-expiring` | MOUs and expiry queue |
| `partners referral-add` / `referral-list` / `referral-status` | Referrals in and out |
| `partners referral-flow` / `referral-stale` / `referral-acceptance` | Referral reports |
| `partners protocol-add` / `protocol-list` / `protocol-withdraw` / `protocol-review` | Shared protocols |
| `partners timeline` / `summary` / `by-kind` / `load` | Partner history; counts; workload |
| `reporting pack-add` / `pack-list` / `pack-show` / `pack-status` | Reporting packs |
| `reporting section-add` / `section-list` / `section-advance` | Owned pack sections |
| `reporting figure-add` / `figure-list` / `figure-verify` | Sourced headline figures |
| `reporting pack-decide` / `approval-list` / `pack-publish` | Approval and publication gate |
| `reporting distribute` / `distribution-list` | Published pack distribution |
| `reporting readiness` / `overdue` / `summary` / `timeline` / `by-kind` / `section-load` / `figures` | Reporting reports |
| `retention policy-add` / `policy-list` / `policy-show` / `policy-retire` | Retention policies |
| `retention hold-place` / `hold-release` / `hold-list` | Legal holds |
| `retention run-plan` / `run-status` / `run-list` | Archival runs |
| `retention item-add` / `item-outcome` / `item-list` | Archival items |
| `retention dispose` / `disposal-list` / `summary` / `by-class` / `runs` | Witnessed disposal; counts |
| `drops channel-add` / `channel-list` / `channel-show` / `channel-status` | Drop channels |
| `drops receive` / `file-status` / `file-list` | Received files |
| `drops error-add` / `error-resolve` / `error-list` | Row errors |
| `drops health` / `summary` / `by-kind` / `files` | Channel health; counts |
| `access profile-add` / `profile-list` / `profile-show` / `profile-status` | Access profiles |
| `access request-add` / `request-status` / `request-list` / `summary` / `by-format` / `requests` / `overdue` | Document requests; counts |

Run any command with `--help` for its exact flags.

## Exit codes

- `0` — the command answered successfully.
- `1` — a negative or partial answer (for example, a lookup that found nothing).
- `2` — unusable input or environment.

## Configuration

Flags win over environment over defaults. `ROOKERY_DB` sets the
database path, `ROOKERY_LOG_LEVEL` the log level, and
`ROOKERY_LOG_FORMAT` selects `text` or `json` logs on stderr.
`.env.example` lists every variable with its default. There are no
runtime dependencies beyond the Python standard library, and the
tool makes no network calls: one SQLite file is the whole state.

## Troubleshooting

- `error [not_found]` — the slug or id does not exist; list the
  group first (`species list`, `patient list`) to see real slugs.
- `error [conflict]` — a uniqueness or state rule refused the
  write, for example a duplicate checksum or an illegal status
  transition. Nothing was written; fix the input and retry.
- `error [storage]` with `--readonly` — the database was opened
  read-only and the command tried to write. Drop the flag.
- A missing database is created by `init`; `--readonly` never
  creates one. Run `doctor` to check schema version, integrity,
  overdue work, and stale operational queues in one report.
- Backups are checksum-verified: `backup` writes a sidecar digest
  and `restore` refuses a file whose digest does not match.

## Development

The gate is format, lint, strict types, and the full test suite
with a coverage floor, all from the locked dependency set:

```bash
uv sync --locked --extra dev
uv run ruff format --check src tests
uv run ruff check src tests
uv run mypy
uv run pytest --cov=rookery --cov-fail-under=97
```

Modules stay small and layered: declarations, then the SQLite
store, then domain modules, then a thin CLI. Every mutation is
audited with its actor, every multi-row write is one transaction,
and schema changes are append-only migrations. See
`docs/ARCHITECTURE.md` for the rules and `CONTRIBUTING.md` for the
workflow.

## Documentation

- `docs/GUIDE.md` — operator walkthrough with verified examples.
- `docs/ARCHITECTURE.md` — layering, storage, and transaction rules.
- `docs/SECURITY.md` — actor attribution, file permissions, and egress.
- `CHANGELOG.md` — released changes.

## Licence

MIT. Copyright Ziad Ali.
