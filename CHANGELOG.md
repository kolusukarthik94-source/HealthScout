# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Enhanced CI workflow with dependency caching, test coverage reports, a syntax
  and static-check job, a scheduled run and a non-blocking dependency security audit.
- Tag-based release workflow that runs the test suite before creating a GitHub Release.
- Issue templates for bug reports and feature requests, plus a pull request template.
- Contributor Covenant 2.1 Code of Conduct and a complete contribution guide.
- Dependabot configuration for Python dependencies and GitHub Actions.
- Changelog and pre-commit configuration for local code-quality checks.

### Changed
- README now links to the contribution guide, Code of Conduct and changelog.
- `.gitignore` now covers the full secret and credential pattern set from the
  application security checklist, while still allowing documented example files.

### Fixed
- Contact-validation tests now read the fixture JSON as UTF-8 so the suite
  collects correctly on Windows and non-UTF-8 default locales.

## [1.0.0] - 2026-11-02

### Added
- Initial HealthScout App release: FastAPI + SQLite backend, browser interface,
  Tkinter desktop client, hospital discovery and beds, appointment requests,
  staff operations, India Map search, offline support and the MediMitra guide.
- Isolated pytest suite covering access control, bookings, bed reporting,
  validation, scrapers, migrations and rendered-page behaviour.
- Docker deployment example, API and architecture documentation, design notes and
  demonstration screenshots.
