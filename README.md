# Rookery

Rookery is an operations command-line tool for a wildlife rehabilitation
centre: the place injured, orphaned, and displaced wild animals are
admitted, treated, housed, fed, medicated, assessed, and — when they are
ready — released back where they belong.

It tracks species profiles and their care requirements, individual
patients and their weight and treatment history, enclosures and who may
share them, feeding and medication rounds, staff and volunteer shifts,
release assessments and sites, food and medicine batches with expiry
dates, and the donations and care costs that keep the centre running.
Cross-entity rules are enforced in the domain layer: a predator is never
housed with prey, a quarantined patient never shares an enclosure, a
medication dose is computed from current body weight, and a patient is
not released until a veterinarian has signed off and its release criteria
are met. Every mutation is audited with a named actor.

Rookery keeps one local SQLite database, speaks both human-readable text
and JSON, and fails loudly on invalid input instead of silently
correcting it.

## Quick start

```bash
python -m rookery --db centre.db init
python -m rookery --db centre.db species add --actor ada --name "Red kite" \
    --scientific-name "Milvus milvus" --diet-class carnivore \
    --habitat aviary --size-class large
python -m rookery --db centre.db species list
```

Every mutation requires `--actor`, the name recorded in the audit trail.
Actor is attribution, not authentication; see `docs/SECURITY.md`.

## Exit codes

- `0` — the command answered successfully.
- `1` — a negative or partial answer (for example, a lookup that found nothing).
- `2` — unusable input or environment.

Money is always USD cents as integers. Amounts given on the command line
are parsed exactly; fractional cents are refused.

## Documentation

- `docs/ARCHITECTURE.md` — layering, storage, and transaction rules.
- `docs/SECURITY.md` — actor attribution, file permissions, and egress.
- `CHANGELOG.md` — released changes.

## Licence

MIT. Copyright Ziad Ali.
