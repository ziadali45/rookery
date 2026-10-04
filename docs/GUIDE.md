# Operator guide

This guide walks through one admission end to end. Every command below
runs against a fresh database; timestamps carry a UTC offset because
naive timestamps are refused rather than guessed at.

## 1. Create the database

```bash
python -m rookery --db centre.db init
```

The database file is created with `0600` permissions. The `--db` path
is the only required configuration. Optional environment variables
(`ROOKERY_DB`, `ROOKERY_LOG_LEVEL`, `ROOKERY_LOG_FORMAT`) are
documented in `.env.example` and in the README.

## 2. Register the species and an enclosure

```bash
python -m rookery --db centre.db species add --actor ada --name "Red kite" \
    --scientific-name "Milvus milvus" --diet-class carnivore \
    --habitat aviary --size-class large --release-min-weight-g 1200
python -m rookery --db centre.db enclosure add --actor ada \
    --name "North Aviary" --habitat aviary --capacity-units 8
```

Capacity is measured in size-class units (tiny 1, small 2, medium 4,
large 8), so one large kite exactly fills an 8-unit aviary.

## 3. Register people and qualifications

```bash
python -m rookery --db centre.db people add --actor ada --name "Vera Vet" \
    --email vera@example.org --role vet --joined-on 2026-01-05
python -m rookery --db centre.db people qualify vera-vet --actor ada \
    --kind anaesthesia --issued-on 2026-02-01 --expires-on 2027-02-01
python -m rookery --db centre.db people qualifications vera-vet --on 2026-06-01
```

Qualifications are dated credentials. The `--on` date reports validity
for that day; an expired qualification never counts as valid, and a
person who has left cannot be granted new qualifications.

## 4. Admit and weigh a patient

```bash
python -m rookery --db centre.db patient admit --actor ada --code kite-001 \
    --species red-kite --name "Kite patient" --enclosure north-aviary \
    --weight-g 1000 --admitted-at 2026-12-20T09:00:00+00:00
python -m rookery --db centre.db patient weigh kite-001 --actor vera-vet \
    --weight-g 1250 --recorded-at 2026-12-21T10:00:00+00:00
python -m rookery --db centre.db patient weights kite-001
python -m rookery --db centre.db --json patient weights kite-001
```

The admission weight never changes; each weighing is an append-only
record. The weights summary derives the current weight from the latest
weighing, reports change from admission and from the previous weighing
in grams and basis points, and states the release-weight check against
the species threshold as `met`, `not-met`, or `unknown`.

## 5. Examine the patient and plan care

```bash
python -m rookery --db centre.db exam add --actor ada --patient kite-001 \
    --examiner vera-vet --examined-at 2026-12-21T11:00:00+00:00 \
    --findings "Wing droop, alert, eating" --prognosis fair \
    --body-condition 4 --temperature-milli-c 40500
python -m rookery --db centre.db exam list kite-001
python -m rookery --db centre.db care-plan create --actor ada \
    --patient kite-001 --created-by vera-vet \
    --starts-on 2026-12-21 --ends-on 2026-12-28 \
    --feeding "Two mice daily" --medication "Meloxicam:500:24:oral"
python -m rookery --db centre.db care-plan activate 1 --actor ada
python -m rookery --db centre.db care-plan dose 1
```

Only an active vet or vet-nurse may examine. A care plan author must be
an active vet or vet-nurse, or hold a medication qualification valid on
the plan's start date. Medication rates are milli-milligrams per
kilogram (`500` is 0.5 mg/kg); the dose command multiplies the rate by
the patient's current derived weight with exact integer arithmetic and
refuses when that weight is unknown. Activating a plan completes the
previously active plan for the same patient in the same transaction.

## 6. Schedule shifts and run the care round

```bash
python -m rookery --db centre.db shift add --actor ada --person vera-vet \
    --role vet --starts-at 2026-12-22T08:00:00+00:00 \
    --ends-at 2026-12-22T16:00:00+00:00
python -m rookery --db centre.db shift coverage \
    --starts-at 2026-12-22T08:00:00+00:00 \
    --ends-at 2026-12-22T16:00:00+00:00
python -m rookery --db centre.db round generate --actor ada \
    --patient kite-001 --from-date 2026-12-21 --to-date 2026-12-22
python -m rookery --db centre.db round list --patient kite-001
python -m rookery --db centre.db round complete 3 --actor ada --by vera-vet
python -m rookery --db centre.db round overdue --now 2026-12-23T09:00:00+00:00
```

Shifts may not overlap for the same person or exceed sixteen hours, and
only active people can be scheduled. Coverage requires two keepers, one
clinician (vet or vet-nurse), and one coordinator in the window; the
example above is understaffed, so `shift coverage` exits `1` and names
the missing roles. Round generation is idempotent — re-running the same
range creates nothing twice. Medication tasks can only be completed by
an active vet, vet-nurse, or a person holding a medication qualification
valid on the task's due date, and completion snapshots the dose and
weight used. Overdue pending tasks exit `1`: unfinished care is a
negative answer, never a quiet success.

## 7. Move the patient through care

```bash
python -m rookery --db centre.db patient transition kite-001 \
    --actor ada --to stabilising
python -m rookery --db centre.db enclosure occupancy
python -m rookery --db centre.db patient list
```

Transitions are explicit: a patient cannot skip stabilising, and can
only be released from `ready-for-release`. Terminal transitions
(released, deceased, transferred) close the record and vacate the
enclosure in the same transaction.

## 8. Keep food and medicine stock

```bash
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
python -m rookery --db centre.db stock expiry --as-of 2026-12-21
python -m rookery --db centre.db stock low --as-of 2026-12-21
python -m rookery --db centre.db stock value --as-of 2026-12-21
```

Quantities are integer milli-units of the item's unit, so `500` is half
a millilitre above. Issues allocate FEFO — soonest expiry first — across
unexpired lots, and refuse outright when unexpired stock is short;
nothing is ever issued partially in silence. Waste and balance
adjustments need a reason. The expiry and low-stock reports exit `1`
when they find something and `0` when all is well. Valuation is exact
cents, rounded half-up per lot, split usable versus expired.

## 9. Assess, sign off, and release

```bash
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
python -m rookery --db centre.db release list kite-001
```

Only a ready-for-release patient can be assessed, and only by an active
vet. Mobility, feeding, and predator awareness are judged with
evidence (a `fail` without evidence is refused); weight against the
species minimum, habitat match with the site, and quarantine are
derived from records and cannot be asserted. Any `fail` fails the
assessment and `release assess` exits `1`. A passed assessment needs
sign-off by a second, different vet and stays valid fourteen days;
the `released` transition itself refuses without a current passed,
signed-off assessment. Later sightings are recorded with
`release sighting add` and listed with `release sighting list`.

## 10. Donations and care costs

```bash
python -m rookery --db centre.db donor add --actor ada --name "Moor Trust"
python -m rookery --db centre.db donate add --actor ada --receipt rcpt-001 \
    --amount 250.00 --method transfer --on 2026-12-20 \
    --donor moor-trust --fund aviary
python -m rookery --db centre.db donate add --actor ada --receipt rcpt-002 \
    --amount 5.00 --method cash --on 2026-12-20
python -m rookery --db centre.db cost add --actor ada --category medicine \
    --amount 12.50 --on 2026-12-21 --patient kite-001
python -m rookery --db centre.db donate report --by month
python -m rookery --db centre.db donate report --by fund
python -m rookery --db centre.db cost report --by category
python -m rookery --db centre.db cost report --by patient
python -m rookery --db centre.db cost report --by net
```

Amounts are decimal strings parsed exactly to cents; a fractional cent
is refused, never rounded. Omitting `--donor` records an anonymous
donation. `--fund` restricts a donation to a named fund. Voiding or
refunding (`donate void RECEIPT --kind void|refund --amount ... --reason
... --on ...`) appends a reversal and never edits the original row, so
every report total is net of reversals. Costs may name a patient or
stay general; the net report is donations net of reversals minus costs
over the same period.

## 11. Health, audit, backup, and data exchange

```bash
python -m rookery --db centre.db doctor
python -m rookery --db centre.db audit list --entity patient --limit 20
python -m rookery --db centre.db audit export --output audit.jsonl
python -m rookery --db centre.db backup centre-backup.db
python -m rookery --db restored.db restore centre-backup.db
python -m rookery --db centre.db export --output centre-bundle.json
python -m rookery --db centre.db export --csv donations
python -m rookery --db new-centre.db import centre-bundle.json --actor ada --dry-run
```

`doctor` never modifies the file: it reports integrity, foreign
keys, permissions, schema age, overdue tasks, and qualifications or
stock expiring within `--within-days` (default 30). Exit `1` means
findings to act on; exit `2` means the database is missing, damaged,
or newer than this build. `backup` takes a consistent online
snapshot plus a SHA-256 sidecar; `restore` verifies the checksum,
integrity, and schema before atomically replacing the target, and
refuses to overwrite without `--force`. Export bundles are
versioned JSON by entity group (`--group reference|people|clinical|
stock|finance|audit|all`); import is all-or-nothing into an empty
database so identities and audit history are never silently merged.
Configuration comes from flags over `ROOKERY_DB`,
`ROOKERY_LOG_LEVEL`, and `ROOKERY_LOG_FORMAT` environment variables
over defaults (see `.env.example`); logs go to stderr in text or
JSON, and mutation logs carry actor, action, and entity.

## 12. Intake, transports, and analytics

```bash
python -m rookery --db centre.db intake report intake-002 --actor ada \
    --found-location "Riverside path" \
    --found-at 2026-12-20T08:30:00+00:00 --condition injured \
    --species red-kite --species-guess "red kite" --bleeding \
    --reporter-name "Jo Finder" --reporter-contact jo@example.org
python -m rookery --db centre.db intake queue
python -m rookery --db centre.db intake duplicates intake-002
python -m rookery --db centre.db transport assign trip-002 --actor ada \
    --intake intake-002 --person vera-vet \
    --pickup-at 2026-12-20T09:15:00+00:00 --vehicle "van 2"
python -m rookery --db centre.db transport move trip-002 \
    --to en-route --actor ada
python -m rookery --db centre.db report admissions --by species
python -m rookery --db centre.db report outcomes
python -m rookery --db centre.db report mortality
python -m rookery --db centre.db report staff-hours
python -m rookery --db centre.db report cost-per-day
python -m rookery --db centre.db report donation-conversion
python -m rookery --db centre.db report intake-conversion
```

Triage priority is a stated score: bleeding 40, trapped 30,
dependent young 20, condition up to 25, juvenile 10, capped at 100;
the queue is most urgent first. `intake duplicates` only warns —
same species or guess, same normalised location, found within the
window — and `intake duplicate CODE --of OTHER` records the human
decision. `intake admit` converts a report into a linked patient
(the condition becomes the admission cause); `intake close` records
released-on-site, deceased-on-arrival, or referred with a reason.
A driver cannot hold overlapping transports, must hold a current
`driving` qualification on the pickup day, and cancelling one
returns its report to the queue. Report rates are basis points
(10000 = 100%); an empty population reports `None`, never a silent
zero. Grouped reports accept `--csv`; every report accepts an
inclusive `--from`/`--to` period (`utilisation` requires both).

## Facility, training, and incidents

The building and the people get the same treatment as the patients:
explicit records, derived reports, no silent repair.

```bash
python -m rookery --db centre.db maintenance create wo-001 --actor ada \
    --enclosure north-aviary --title "Repair mesh panel" \
    --priority critical --due 2026-12-30 --assignee vera-vet
python -m rookery --db centre.db maintenance overdue --on 2026-12-31
python -m rookery --db centre.db maintenance summary --on 2026-12-31
python -m rookery --db centre.db inspect record insp-001 --actor ada \
    --enclosure north-aviary --inspector vera-vet --on 2026-12-27 \
    --item mesh=pass --item locks=pass --item water=pass
python -m rookery --db centre.db clean record --actor ada \
    --enclosure north-aviary --by vera-vet --on 2026-12-27 --kind routine
python -m rookery --db centre.db clean due --on 2026-12-31 --interval-days 2
python -m rookery --db centre.db course create --actor ada \
    --title "Raptor handling" --qualification handling-raptors \
    --validity-days 365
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
```

Work orders move `open` → `in-progress` → `done`, or are cancelled
with a reason; an enclosure cannot return to `available` while
critical work on it is open, and a cost can be linked to an order
exactly once. An inspection's result is derived from its checklist
items: any failed item fails the inspection and needs a note plus
findings, and an all-`na` checklist is refused. Deep cleans name
their disinfectant, and a quarantine enclosure only counts a
quarantine-deep clean. `clean due` lists enclosures past the
interval, including never-cleaned ones with unknown age.

A granting course's trainer must hold the course qualification valid
on the session start date. Enrolment waitlists explicitly when a
session is full, and cancelling a seat promotes the longest-waiting
learner in the same transaction. Completing a session requires an
explicit `--present`/`--absent` mark for every enrolled learner;
present learners receive the dated qualification, absent ones do
not, and nobody is granted twice. Volunteer minutes are exact, with
a sixteen-hour daily cap, and recognition thresholds derive from
the logged total.

Incidents link the people, patient, and enclosure involved; an
escape must name the patient, and an injury or bite must name who
was hurt. Follow-up actions carry an active owner and a due date,
and an incident cannot close while any action is open. Rates are
exact basis points of the incidents in the period.

## Clinical depth: laboratory, prevention, behaviour, timeline

Laboratory values are exact milli-units. A reference range is
optional per species; without one a result's flag is `unknown`,
never an invented normal. Abnormal results wait for vet sign-off:

```bash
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
```

Prevention rules state the interval and grace days per species.
Due dates derive from the last dose (or admission for a first dose),
and a dose may draw stock in the same transaction:

```bash
python -m rookery --db centre.db prevention rule-add --actor ada \
    --species red-kite --kind deworming --product Fenbendazole \
    --interval-days 90 --grace-days 7
python -m rookery --db centre.db prevention administer --actor ada \
    --patient kite-001 --kind deworming --product Fenbendazole \
    --on 2026-12-21 --by vera-vet --rule-id 1
python -m rookery --db centre.db prevention due --as-of 2027-04-01
```

Behaviour observations use a fixed ethogram (`behaviour codes`);
the welfare band is duration-weighted. The timeline unions
examinations, weights, care tasks, and incidents:

```bash
python -m rookery --db centre.db behaviour record --actor ada \
    --patient kite-001 --observer vera-vet \
    --observed-at 2026-12-21T13:00:00+00:00 \
    --duration-minutes 30 --code feeding
python -m rookery --db centre.db behaviour welfare kite-001
python -m rookery --db centre.db timeline show kite-001 --limit 20
```

Diet plans state grams per kilogram of bodyweight; the daily ration
derives from the patient's current weight, and adherence compares
eaten against that ration:

```bash
python -m rookery --db centre.db diet plan-add --actor ada \
    --species red-kite --name "Kite recovery"
python -m rookery --db centre.db diet item-add --actor ada \
    --plan kite-recovery --food Mouse --grams-per-kg-milli 80000
python -m rookery --db centre.db diet ration kite-001 --plan kite-recovery
python -m rookery --db centre.db diet feed-record --actor ada \
    --patient kite-001 --food Mouse --by vera-vet --on 2026-12-21 \
    --offered-milli-g 100000 --eaten-milli-g 90000 --plan kite-recovery
python -m rookery --db centre.db diet adherence kite-001 \
    --plan kite-recovery --from 2026-12-21 --to 2026-12-21
```

Enrichment items rotate through matching enclosures; sessions log
engagement and overdue rotations surface past the item lifespan:

```bash
python -m rookery --db centre.db enrichment item-add --actor ada \
    --name "Puzzle feeder" --kind foraging --habitat aviary --lifespan-days 7
python -m rookery --db centre.db enrichment rotate --actor ada \
    --enclosure north-aviary --item puzzle-feeder --on 2026-12-21
python -m rookery --db centre.db enrichment session 1 --actor ada \
    --observer vera-vet --on 2026-12-21 --engagement 4
python -m rookery --db centre.db enrichment overdue --on 2026-12-30
```

Memberships price tiers in exact cents; renewals stack. Events
confirm bookings while seats fit and waitlist the rest:

```bash
python -m rookery --db centre.db member tier-add --actor ada \
    --name Friend --price-cents 3000 --duration-days 365
python -m rookery --db centre.db member join --actor ada \
    --name "Mina Member" --email mina@example.org --tier friend \
    --starts-on 2026-12-21
python -m rookery --db centre.db member status --as-of 2026-12-21
python -m rookery --db centre.db event add --actor ada \
    --title "Open Day" --starts-at 2027-01-10T10:00:00Z --capacity 30
python -m rookery --db centre.db event book --actor ada \
    --event open-day --name "Mina Guest" --email mina@example.org --seats 2
python -m rookery --db centre.db event check-in 1 --actor ada
```

## Grants and budgets

A grant starts as an application. Only an awarded grant can carry
spend, and spend links existing cost rows: overspend, a cost outside
the grant period, or a cost in the wrong restricted category is
refused. Remaining is always derived from the linked costs.

```bash
python -m rookery --db centre.db grant add --actor ada \
    --funder "River Trust" --title "Aviary Roof" --amount 5000.00 \
    --starts-on 2026-01-01 --ends-on 2026-12-31 --category facilities
python -m rookery --db centre.db grant status river-trust-aviary-roof \
    --actor ada --to awarded
python -m rookery --db centre.db grant deadline river-trust-aviary-roof \
    --actor ada --label Interim --due-on 2026-06-30
python -m rookery --db centre.db grant overdue --as-of 2026-07-10
python -m rookery --db centre.db grant submit river-trust-aviary-roof \
    --actor ada --label Interim --on 2026-07-10
python -m rookery --db centre.db grant report --by funder
python -m rookery --db centre.db grant expiring --as-of 2026-12-01
```

Budgets are annual, per cost category, in exact cents. Monthly
phasing splits the year into twelve shares differing by at most one
cent; variance and the run-rate forecast compare the budget with
recorded costs.

```bash
python -m rookery --db centre.db budget set --actor ada --year 2026 \
    --category food --amount 1200.00
python -m rookery --db centre.db budget phasing --year 2026 --category food
python -m rookery --db centre.db budget variance --year 2026
python -m rookery --db centre.db budget forecast --year 2026 --as-of 2026-12-01
python -m rookery --db centre.db budget monthly --year 2026 --category food
python -m rookery --db centre.db budget total --year 2026
```

## Foster care

Long-term patients who no longer need the centre every day can live
with a foster carer. Only an in-care patient is placed, the carer
must be active with a home check valid on the start date, and
capacity counts active placements. Check-ins fall due every
fourteen days; overdue is derived, and the daily allowance accrues
in exact cents over inclusive days.

```bash
python -m rookery --db centre.db foster carer-add --actor ada \
    --name "Mina Hart" --capacity 2
python -m rookery --db centre.db foster home-check mina-hart \
    --actor ada --outcome passed --checked-on 2026-12-01 \
    --expires-on 2027-06-01
python -m rookery --db centre.db foster place --actor ada \
    --patient kite-001 --carer mina-hart --starts-on 2026-12-28 \
    --allowance 4.50
python -m rookery --db centre.db foster overdue --as-of 2027-01-13
python -m rookery --db centre.db foster checkin 1 --actor ada \
    --on 2027-01-13 --notes settled
python -m rookery --db centre.db foster allowance --as-of 2026-12-30
python -m rookery --db centre.db foster capacity --as-of 2026-12-30
python -m rookery --db centre.db foster end 1 --actor ada \
    --outcome returned --reason returned --on 2027-02-01
```

## Disease control and education

A condition protocol states isolation days, PPE level, consecutive
negative tests required for clearance, and the confirmed-case
outbreak threshold. Isolation completes only when both the protocol
period and the negative count pass; contacts are traced from
enclosure cohabitation windows, and backfilled stays start at
admission, so traced contacts are candidates for review.

```bash
python -m rookery --db centre.db disease condition-add --actor ada \
    --name "Avian influenza" --category viral --isolation-days 14 \
    --ppe-level full --notifiable
python -m rookery --db centre.db disease diagnose --actor ada \
    --patient kite-001 --condition avian-influenza \
    --on 2026-12-28 --by vera-vet --status confirmed
python -m rookery --db centre.db disease isolate 1 --actor ada \
    --on 2026-12-28
python -m rookery --db centre.db disease notifiable
```

School visits need one accompanying adult per ten children, a guide
qualified on the visit date, and room under the daily capacity.

```bash
python -m rookery --db centre.db people qualify gina-guide \
    --actor ada --kind education-guide \
    --issued-on 2026-02-01 --expires-on 2027-02-01
python -m rookery --db centre.db education visit-book --actor ada \
    --school "Riverside Primary" --on 2027-01-15 \
    --guide gina-guide --children 30 --adults 3 --fee-cents 15000
python -m rookery --db centre.db education upcoming --as-of 2027-01-10
```

## Permits, research, and the compliance calendar

Permit validity is derived from the issued/expires window and the
stored status. Covering a protected species matters: releasing one
is refused unless an active release or keeping permit covers the
species on the release day.

```bash
python -m rookery --db centre.db permit add --actor ada \
    --name "Keeping permit 2026" --type keeping \
    --authority "Wildlife Agency" \
    --issued-on 2026-01-01 --expires-on 2027-01-01
python -m rookery --db centre.db permit cover keeping-permit-2026 \
    --actor ada --species red-kite --max-individuals 5
python -m rookery --db centre.db permit expiring --as-of 2026-12-01
python -m rookery --db centre.db compliance calendar --as-of 2026-12-01
```

Research projects activate only while their ethics approval is
valid, and samples collect only under a live approval. Every sample
hand-off is a custody event; the anonymised export contains
aggregated counts only — no patient codes, names, exact dates, or
free text.

```bash
python -m rookery --db centre.db research project-add --actor ada \
    --name "Kite diet study" --lead vera-vet \
    --ethics-body "University Ethics Board" \
    --ethics-approved-on 2026-01-01 --ethics-expires-on 2027-01-01 \
    --starts-on 2026-02-01
python -m rookery --db centre.db research project-status \
    kite-diet-study --actor ada --to active --on 2026-02-01
python -m rookery --db centre.db research sample-collect --actor ada \
    --project kite-diet-study --sample-type blood \
    --collected-on 2026-03-01 --collected-by vera-vet \
    --quantity-milli 2500 --unit ml
python -m rookery --db centre.db research custody-list 1
python -m rookery --db centre.db research export-anonymised \
    --as-of 2026-06-01
```

## Vehicles, equipment, and safety

A driver needs a current `driving` qualification: transports, fuel
fills, and vehicle bookings all refuse an unlicensed driver on the
day. Service, MOT, and insurance due dates are stored facts; whether
a vehicle is overdue is derived on the day you ask.

```bash
python -m rookery --db centre.db people qualify kim-keeper --actor ada \
    --kind driving --issued-on 2025-06-01 --expires-on 2028-06-01
python -m rookery --db centre.db vehicle add --actor ada \
    --name "Rescue Van" --registration "AB12 CDE" --kind van \
    --acquired-on 2025-01-10 --service-due-on 2026-06-01 \
    --mot-due-on 2026-07-01 --insurance-due-on 2026-08-01 \
    --odometer-km 42000
python -m rookery --db centre.db vehicle fuel rescue-van --actor ada \
    --person kim-keeper --on 2026-05-01 --milli-litres 40500 \
    --cost-cents 6075 --odometer-km 42500
python -m rookery --db centre.db vehicle due --as-of 2026-06-02
python -m rookery --db centre.db vehicle costs
```

Equipment derives calibration and PAT due states the same way. A
failed test moves the asset to maintenance in the same transaction,
and an overdue asset cannot be loaned out.

```bash
python -m rookery --db centre.db equipment add --actor ada \
    --name "Incubator One" --category medical --acquired-on 2025-03-01 \
    --location clinic --calibration-due-on 2026-06-01 \
    --test-due-on 2026-09-01
python -m rookery --db centre.db equipment checkout incubator-one \
    --actor ada --person kim-keeper --on 2026-05-01 --due-on 2026-05-08
python -m rookery --db centre.db equipment overdue-loans --as-of 2026-05-09
```

Risk assessments score likelihood × severity and carry owned
actions; COSHH substances link to the stock item they describe;
drills derive currency per kind from the latest drill date. Fleet
and safety deadlines also appear in `compliance calendar`.

```bash
python -m rookery --db centre.db safety risk-add --actor ada \
    --title "Raptor Handling" --area aviary --assessor kim-keeper \
    --assessed-on 2026-01-15 --review-due-on 2026-07-15 \
    --likelihood 3 --severity 4
python -m rookery --db centre.db safety drill-add --actor ada \
    --code drill-001 --kind fire --outcome pass --on 2026-05-01 \
    --lead kim-keeper --participants 12 --duration-minutes 18
python -m rookery --db centre.db safety drill-currency --as-of 2026-06-01
```

## Habitat and grounds

Zones are the land the centre manages. Water tests are recorded in
milli-units (pH 7200 means 7.2) and the verdict is derived: pH
6.5–8.5, dissolved oxygen at least 5 mg/L, ammonia at most
0.5 mg/L. A pond or wetland with no recent test reports as stale,
never as clear.

```bash
python -m rookery --db centre.db habitat zone-add --actor ada \
    --name "North Pond" --kind pond --area-sqm 2400
python -m rookery --db centre.db habitat water-record --actor ada \
    --zone north-pond --by vera-vet --on 2026-06-01 \
    --ph-milli 7200 --oxygen-milli 8100 --ammonia-milli 120 \
    --temperature-milli-c 14500
python -m rookery --db centre.db habitat water-alerts --as-of 2026-06-15
python -m rookery --db centre.db habitat invasive-record --actor ada \
    --zone north-pond --species "Himalayan balsam" --method pulling \
    --on 2026-06-01 --follow-up-on 2026-07-01 --area-sqm 300
python -m rookery --db centre.db traps deploy --actor ada \
    --name "Pond Cam One" --zone north-pond --on 2026-06-01 \
    --battery-percent 90
python -m rookery --db centre.db traps capture-record --actor ada \
    --trap pond-cam-one --captured-at 2026-06-20T03:15:00+00:00 \
    --species red-kite --count 2 --confidence probable
python -m rookery --db centre.db habitat timeline north-pond
python -m rookery --db centre.db habitat summary --as-of 2026-06-21
```

Tree surveys, invasive follow-ups, and low trap batteries also
surface in `compliance calendar` and `doctor`.

## Partnerships

Partner organisations carry the agreements around them. An MOU's
validity is derived from its dates; referrals move pending →
accepted/declined → completed; agreeing a new protocol version
supersedes the previous current one.

```bash
python -m rookery --db centre.db partners add --actor ada \
    --name "Riverside Rescue" --kind rescue-centre \
    --contact-email sam@riverside.example.org
python -m rookery --db centre.db partners mou-add --actor ada \
    --partner riverside-rescue --title "Overflow housing agreement" \
    --starts-on 2026-01-01 --ends-on 2026-12-31
python -m rookery --db centre.db partners referral-add --actor ada \
    --partner riverside-rescue --direction out \
    --reason "Specialist flight assessment" --on 2026-06-01 \
    --species red-kite
python -m rookery --db centre.db partners referral-status 1 \
    --actor ada --to accepted --on 2026-06-03
python -m rookery --db centre.db partners protocol-add --actor ada \
    --partner riverside-rescue --title "Transfer handling protocol" \
    --agreed-on 2026-01-15 --review-due-on 2027-01-15
python -m rookery --db centre.db partners mou-expiring --as-of 2026-12-01
python -m rookery --db centre.db partners timeline riverside-rescue
python -m rookery --db centre.db partners summary --as-of 2026-06-21
```

Expired MOUs, stale referrals, and overdue protocol reviews also
surface in `compliance calendar` and `doctor`.

## Reporting, retention, file drops, and accessibility

A reporting pack cannot publish until every section is final and
every figure verified. Retention runs and disposals refuse while a
legal hold is active. Dropped files are checked for format, size,
and duplicate checksum at receipt. Access profiles record the
format a person needs; large print means at least 16pt.

```bash
python -m rookery --db centre.db reporting pack-add --actor ada \
    --name "Annual Report 2026" --kind annual \
    --period-start 2026-01-01 --period-end 2026-12-31 --due-on 2027-03-31
python -m rookery --db centre.db reporting section-add --actor ada \
    --pack annual-report-2026 --title Outcomes --owner bea --position 1
python -m rookery --db centre.db reporting figure-add --actor ada \
    --pack annual-report-2026 --label released --value 128 \
    --unit count --source register
python -m rookery --db centre.db reporting readiness
python -m rookery --db centre.db retention policy-add --actor ada \
    --name "Clinical archive" --record-class clinical \
    --action archive --retain-days 2555
python -m rookery --db centre.db retention summary
python -m rookery --db centre.db drops channel-add --actor ada \
    --name "Lab inbox" --kind lab-results --format csv --max-bytes 1048576
python -m rookery --db centre.db drops receive --actor ada \
    --channel lab-inbox --filename results.csv --byte-size 90 \
    --checksum a1 --on 2027-01-05
python -m rookery --db centre.db drops summary
python -m rookery --db centre.db access profile-add --actor ada \
    --name "Sam Rivers" --format large-print --contact post --font-points 18
python -m rookery --db centre.db access request-add --actor ada \
    --profile sam-rivers --document "Annual report" \
    --on 2027-03-01 --due-on 2027-03-15
python -m rookery --db centre.db access summary --as-of 2027-03-01
```

## Reading the output

Text output is for people; add `--json` before the command for scripts.
Exit codes are stable: `0` answered, `1` a negative or partial answer
(such as an empty list or a missing record), `2` unusable input or
environment. Errors go to stderr with a stable code, for example
`error [not_found]: no such patient: ghost`.
