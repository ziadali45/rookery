# Security

## Actor attribution, not authentication

Every mutation requires `--actor`, and the name is written to the audit
log inside the same transaction as the change. The actor is
**attribution**: it records who the operator says they are. Rookery does
not authenticate actors, and anyone with shell access to the database
file can write any actor name. Protect the host account accordingly;
the audit trail is for accountability inside a trusted team, not a
defence against a hostile operator.

Segregation-of-duties rules (for example, a release sign-off must come
from a different person than the assessment) are enforced on actor
names as recorded, with the same caveat.

## Data at rest

- The database file is created `0600`. Backups inherit the same
  restriction and must be stored with the same care: the database holds
  donor, staff, and volunteer details.
- No credentials are stored in the database. Secrets, if a future
  integration needs them, come from the environment only and are never
  written to the audit log.

## Egress

Rookery makes no network calls. Import and export are local files the
operator names explicitly.

## Input handling

- SQL values are always bound parameters; `LIKE` patterns escape
  wildcards.
- Money is parsed exactly; fractional cents are refused.
- Unknown fields in import files are refused, not ignored.
