# Contributing to HealthScout

Thank you for considering a contribution to HealthScout. This repository contains
the full FastAPI + SQLite HealthScout application, the browser interface, the
Tkinter desktop client, documentation and the test suite.

Please be respectful and follow the [Code of Conduct](.github/CODE_OF_CONDUCT.md).

## Ways to contribute

- Report bugs with the [bug report template](.github/ISSUE_TEMPLATE/bug_report.md).
- Suggest features with the [feature request template](.github/ISSUE_TEMPLATE/feature_request.md).
- Improve documentation, tests, accessibility or the hospital workflows.
- Do not include real patient data, credentials or private keys in issues or commits.

## Development setup

HealthScout is tested with Python **3.12** on Windows, macOS and Linux.

```bash
git clone https://github.com/kolusukarthik94-source/HealthScout.git
cd HealthScout

python3.12 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

python -m pip install --upgrade pip
pip install -r requirements.txt

cp .env.example .env              # Windows: Copy-Item .env.example .env
python main.py
```

Open <http://127.0.0.1:8000>. The default mode is a local demonstration with
synthetic data; see the [README](README.md) for demo accounts and limitations.

## Running the tests

```bash
python -m pytest tests -q
```

The suite creates isolated temporary databases and does not touch your local
`data/` database. If you change frontend behaviour, also run the relevant
Node-based browser checks under `tests/*.cjs` when a Node.js runtime is available.

Quick syntax check for the whole application:

```bash
python -m compileall -q backend frontend scripts main.py run_desktop.py
```

## Code style

Tool configuration lives in [`pyproject.toml`](pyproject.toml). The project uses:

- [black](https://black.readthedocs.io/) for formatting (line length 100)
- [isort](https://pycqa.github.io/isort/) for import ordering
- [flake8](https://flake8.pycqa.org/) for linting
- [mypy](https://mypy-lang.org/) for type checking

These checks are available locally but are not blocking in CI because the
existing codebase predates the formatters. Run them on the files you change:

```bash
black --check --line-length=100 backend scripts main.py run_desktop.py
isort --check-only --profile=black backend scripts main.py run_desktop.py
flake8 --max-line-length=100 --extend-ignore=E203,W503 backend scripts
mypy backend --ignore-missing-imports
```

Optional Git hooks (non-blocking hygiene checks run automatically; formatters
are available under the `manual` stage):

```bash
pip install pre-commit
pre-commit install
pre-commit run --all-files
pre-commit run --hook-stage manual black --all-files
```

## Commit messages

Follow [Conventional Commits](https://www.conventionalcommits.org/):

- `feat:` new feature
- `fix:` bug fix
- `docs:` documentation changes
- `refactor:` code restructuring
- `test:` tests only
- `chore:` maintenance, tooling or CI

Example: `fix: read contact cases json with utf-8 encoding`

## Pull request process

1. Fork the repository and create a branch from `main`
   (`feature/your-feature` or `fix/your-bug`).
2. Keep changes focused and add or update tests.
3. Run the test suite and the syntax check locally.
4. Open a pull request using the PR template and describe how it was tested.
5. Ensure CI is green and respond to review comments.

Maintainers may squash or rebase commits to keep the history readable.
