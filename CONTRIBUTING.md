# Contributing to HealthScout

Thank you for considering contributing to HealthScout! This project is a
privacy-focused, open-source health tracking tool. Contributions of all kinds
are welcome: bug reports, feature ideas, documentation and code.

Please be respectful and follow our [Code of Conduct](.github/CODE_OF_CONDUCT.md).

## Ways to Contribute

### Reporting Bugs
- Use the [issue tracker](https://github.com/kolusukarthik94-source/HealthScout/issues) and the bug report template
- Include a clear title, steps to reproduce, and your environment (OS, Python version)

### Suggesting Features
- Open an issue with the feature request template
- Explain the use case and benefits
- Consider privacy and security implications

### Code Contributions
1. Fork the repository
2. Create a branch from `main`: `git checkout -b feature/your-feature`
3. Make your changes with tests
4. Run the checks below
5. Open a Pull Request using the PR template

## Development Setup

```bash
# Clone and enter the project
git clone https://github.com/kolusukarthik94-source/HealthScout.git
cd HealthScout

# Create a virtual environment
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate

# Install the package with development tools
pip install -e ".[dev]"

# Optional: install git hooks
pip install pre-commit
pre-commit install
```

## Code Style

This project uses:
- [black](https://black.readthedocs.io/) for formatting (line length 100)
- [isort](https://pycqa.github.io/isort/) for import ordering
- [flake8](https://flake8.pycqa.org/) for linting
- [mypy](http://mypy-lang.org/) for type checking

Run the checks locally:

```bash
black --check --line-length=100 src tests
isort --check-only --profile=black src tests
flake8 --max-line-length=100 --extend-ignore=E203,W503 src tests
mypy src --ignore-missing-imports
pytest -v
```

## Commit Messages

Follow [Conventional Commits](https://www.conventionalcommits.org/):

- `feat:` new feature
- `fix:` bug fix
- `docs:` documentation changes
- `refactor:` code restructuring
- `test:` tests only
- `chore:` maintenance, tooling or CI

Example: `feat: add weekly trend summary command`

## Pull Request Process

1. Ensure your branch is up to date with `main`
2. Run all checks locally
3. Submit a PR with a clear description using the template
4. Address feedback from maintainers
5. Once approved and CI passes, your changes will be merged

## Security and Privacy

- Never commit real patient data, credentials, `.env` files or API keys.
- Use synthetic data for tests and demonstrations.
- Report security issues privately to the maintainers instead of opening a public issue.

## License

By contributing, you agree that your contributions will be licensed under the
MIT License.
