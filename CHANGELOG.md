# Changelog

All notable changes to Rookery are recorded here. The format follows
Keep a Changelog, and versions follow Semantic Versioning.

## [Unreleased]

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
