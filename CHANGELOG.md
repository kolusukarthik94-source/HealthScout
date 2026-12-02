# HealthScout Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Advanced GitHub workflows: CI (tests, lint, type check, security audit) and tag-based releases
- Issue templates (bug report, feature request) and pull request template
- Code of Conduct (Contributor Covenant 2.1)
- Pre-commit hooks for formatting, import order, linting and typing
- Dependabot configuration for pip and GitHub Actions
- `CHANGELOG.md` and expanded contribution guide

### Changed
- Corrected repository URLs and project metadata
- Consolidated the contribution guide into a single root `CONTRIBUTING.md`
- Core package declared as standard-library only (`dependencies = []`)
- Expanded `.gitignore` to protect secrets, local health data, logs and databases

### Fixed
- Made `pyproject.toml` valid TOML (PEP 621 optional dependencies and project URLs)
- Fixed invalid `.pre-commit-config.yaml` structure
- Hardened `HealthTracker` against corrupted or malformed data files

## [0.1.0] - 2024-01-01
### Added
- Initial release: metric tracking, JSON persistence and CLI
