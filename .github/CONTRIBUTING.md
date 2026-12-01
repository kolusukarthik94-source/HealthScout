# Contributing to HealthScout

Thank you for considering contributing to HealthScout! This project is licensed under the MIT License, and we welcome contributions of all kinds.

## Code of Conduct

Please read our [Code of Conduct](.github/CODE_OF_CONDUCT.md) to ensure a welcoming environment for all contributors.

## Getting Started

1. **Fork the repository** on GitHub
2. **Clone your fork** locally: `git clone https://github.com/your-username/health-scout.git`
3. **Create a branch** for your work: `git checkout -b feature/amazing-feature`
4. **Set up the development environment**:
   ```bash
   python -m venv .venv
   source .venv/bin/activate
   pip install -e ".[dev]"
   pip install -r requirements.txt
   ```
5. **Run the test suite**: `pytest -v`
6. **Check code formatting**: `black --check src tests`
7. **Run type checking**: `mypy src --ignore-missing-imports`

## Development Workflow

### Branch Naming
- Feature branches: `feature/description`
- Bug fixes: `bug/description`
- Documentation: `docs/description`

### Commit Messages
Follow [Conventional Commits](https://www.conventionalcommits.org/):
- `feat:` for new features
- `fix:` for bug fixes
- `docs:` for documentation changes
- `refactor:` for code restructuring
- `test:` for adding tests
- `chore:` for maintenance tasks

Example: `git commit -m "feat: add hospital search functionality"`

### Pull Request Process
1. Ensure your branch is up to date: `git fetch upstream` and `git rebase main`
2. Run all tests locally before submitting
3. Fill out the [Pull Request Template](.github/pull_request_template.md)
4. Label your PR appropriately (e.g., `good first issue`, `enhancement`)
5. Address reviewer feedback promptly

## Project Structure

```
health-scout/
├── .github/              # GitHub workflows and settings
│   ├── workflows/        # CI/CD pipelines
│   ├── ISSUE_TEMPLATE/   # Issue templates
│   ├── pull_request_template.md
│   └── CONTRIBUTING.md
├── docs/                 # Documentation
├── scripts/              # Utility scripts
├── src/healthscout/      # Python package
├── tests/                # Test suite (pytest)
├── pyproject.toml        # Packaging and tool configuration
├── requirements.txt      # Project dependencies
├── .gitignore            # Git ignore rules
├── LICENSE               # MIT License
└── README.md             # Project overview
```

## Adding New Features

1. Discuss the feature in an issue first (or start the discussion)
2. Implement the feature with appropriate tests
3. Ensure all existing tests pass
4. Update documentation as needed
5. Submit a Pull Request

## Reporting Issues

Use the [issue templates](.github/ISSUE_TEMPLATE/) to ensure all necessary information is provided. If no template fits, create a new issue with:
- Clear title describing the problem
- Steps to reproduce
- Expected vs actual behavior
- Environment details (OS, Python version, HealthScout version)

## License

By contributing to HealthScout, you agree that your contributions will be licensed under the MIT License.