# Contributing to HealthScout

Thank you for considering contributing to HealthScout! This project is designed to be a privacy-focused, open-source health tracking tool. Here are some ways you can help:

## Ways to Contribute

### Reporting Bugs
- Use the [issue tracker](https://github.com/kolusukarthik94-source/health-scout/issues) to report bugs
- Include a clear title and description
- Steps to reproduce the bug
- Your environment (Python version, OS, etc.)

### Suggesting Features
- Open an issue to discuss your idea
- Explain the use case and benefits
- Consider privacy and security implications

### Code Contributions
1. Fork the repository
2. Create a branch from `main`: `git checkout -b feature/your-feature`
3. Make your changes
4. Run the existing tests to ensure nothing is broken
5. Submit a Pull Request

### Documentation
- Improve the README
- Add examples
- Write tutorials
- Fix typos and formatting

## Development Setup

```bash
# Clone and set up
git clone https://github.com/kolusukarthik94-source/health-scout.git
cd health-scout

# Install dependencies
pip install -r requirements.txt

# Install the package in development mode
pip install -e src/healthscout

# Run the CLI
healthscout --help
```

## Code Style

This project uses:
- [black](https://black.readthedocs.io/) for code formatting
- [mypy](http://mypy-lang.org/) for type checking
- [flake8](https://flake8.io/) for linting

Run the linters:
```bash
black .
mypy .
flake8 .
```

## Pull Request Process

1. Ensure your branch is up to date with `main`
2. Run all checks locally
3. Submit a Pull Request with a clear description
4. Address any feedback from maintainers
5. Once approved, your changes will be merged