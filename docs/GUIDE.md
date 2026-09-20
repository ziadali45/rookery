# Operator guide

This guide walks through one admission end to end. Every command below
runs against a fresh database; timestamps carry a UTC offset because
naive timestamps are refused rather than guessed at.

## 1. Create the database

```bash
python -m rookery --db centre.db init
```

The database file is created with `0600` permissions. There is no
configuration file and no environment variable to set: the `--db` path
is the whole configuration, which is why this project ships no
`.env.example`.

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

## 5. Move the patient through care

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

## Reading the output

Text output is for people; add `--json` before the command for scripts.
Exit codes are stable: `0` answered, `1` a negative or partial answer
(such as an empty list or a missing record), `2` unusable input or
environment. Errors go to stderr with a stable code, for example
`error [not_found]: no such patient: ghost`.
