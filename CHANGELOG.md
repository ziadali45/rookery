# Changelog

All notable changes to Rookery are recorded here. The format follows
Keep a Changelog, and versions follow Semantic Versioning.

## [Unreleased]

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
