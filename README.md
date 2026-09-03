# Rookery

Rookery is an operations command-line tool for a wildlife rehabilitation
centre: the place injured, orphaned, and displaced wild animals are
admitted, treated, housed, fed, medicated, assessed, and — when they are
ready — released back where they belong.

Today it tracks species profiles and their care requirements, the
enclosures patients are housed in, and the patients themselves from
admission through stabilising and care to release, transfer, or death —
with explicit status transitions at every step. Housing is rule-checked
on every assignment: capacity in size-class units, habitat match,
predators never with prey or with a different predator species, solitary
species housed alone, and quarantined patients only in quarantine
enclosures. The wider centre workflow — feeding and medication rounds,
shifts, release assessments, stock batches, and donations and care
costs — is being built area by area on the same foundations. Every
mutation is audited with a named actor.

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
python -m rookery --db centre.db enclosure add --actor ada \
    --name "North Aviary" --habitat aviary --capacity-units 8
python -m rookery --db centre.db enclosure list
python -m rookery --db centre.db patient admit --actor ada --code kite-001 \
    --species red-kite --name "Kite patient" --enclosure north-aviary \
    --weight-g 1100
python -m rookery --db centre.db patient transition kite-001 \
    --actor ada --to stabilising
python -m rookery --db centre.db enclosure occupancy
python -m rookery --db centre.db patient list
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
