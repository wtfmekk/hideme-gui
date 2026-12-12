# Changelog

This project follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). The development milestones below describe work toward the first public alpha. They carry no public release dates.


## [Unreleased] — 0.1.0-alpha.1

Arch package `hideme-gui-dev 0.1.0a1-1`. See the [release notes](RELEASE_NOTES.md) for testing limits.

### Added

- Offline simulation, read-only preflight and an opt-in live controller with tray controls, session statistics and same-boot recovery.
- Prominent testing limitations on the live dashboard, preflight window, tray menu and README.

- GPL-3.0-only licensing for the frontend, with the full licence in the source tree, Python distribution and Arch package.
- Installation and removal instructions, a feature matrix, privacy and security guidance, and a same-boot recovery guide.
- A pre-release checklist covering local checks, desktop behaviour and controlled network testing.

### Changed

- Separated the offline simulator, read-only preflight and experimental live controller in the quick start.

### Fixed

- The successful preflight summary now explains that the check did not start a connection. The live controller remains available separately.

### Security

- Documented authorization boundaries, local diagnostic limits and the risks of deliberate tunnel interruption. External leak validation remains open.

## Development history

### 0.0.10.dev1 through 0.0.10.dev3

- Strengthened unexpected-loss handling and preflight checks. Preserved a recovery warning until explicit cleanup succeeds.
- Extended installation checks and coordinated token renewal with live operations.
- Refined local crash reporting and handling of dismissed or unavailable authorization.

### 0.0.9 development series

- Added tray state, show and hide controls, authorized disconnect on quit, server-aware connection actions and desktop notifications.
- Added persistent preferences, optional login launch, server memory and configurable window behaviour.

### 0.0.8 development series

- Refined the dashboard, connection progress and session display. Added expandable details and a copyable diagnostic preview.

### 0.0.7.dev1

- Improved progress, cancellation and continuity across authorization requests. Restricted experimental guarded switching to explicit lab use.

### 0.0.7.dev0

- Added passive transfer rates, elapsed time, session totals and a requested-location label. Refined the dashboard for pre-alpha testing.

### 0.0.6.dev6

- Added same-boot recovery records and targeted cleanup for confirmed sessions, including conditional restoration of resolver contents.

### 0.0.6.dev5

- Added `hideme-gui-leak-check` for local route and resolver inspection and `hideme-gui-live test-hold` for controlled interruption testing.

### 0.0.6.dev4

- Added passive observation and resolver fingerprint checks to verify restoration after disconnect.

### 0.0.6.dev0 through 0.0.6.dev3

- Expanded simulated scenarios and optional logging, then introduced authorized preflight and a dedicated live backend.

### Early development through 0.0.5

- Built the offline mock GUI, packaged read-only status integration and added separate existing-token checks and renewal.
