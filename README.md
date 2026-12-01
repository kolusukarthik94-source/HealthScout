# HealthScout

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python: 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/release/python-3100/)
[![GitHub repo size](https://img.shields.io/github/repo-size/kolusukarthik94-source/health-scout)](https://github.com/kolusukarthik94-source/health-scout)
[![GitHub stars](https://img.shields.io/github/stars/kolusukarthik94-source/health-scout?style=social)](https://github.com/kolusukarthik94-source/health-scout)
[![GitHub forks](https://img.shields.io/github/forks/kolusukarthik94-source/health-scout?style=social)](https://github.com/kolusukarthik94-source/health-scout)
[![CI](https://github.com/kolusukarthik94-source/health-scout/actions/workflows/ci.yml/badge.svg)](https://github.com/kolusukarthik94-source/health-scout/actions/workflows/ci.yml)
[![Code style: black](https://img.shields.io/badge/code%20style-black-black.svg)](https://github.com/psf/black)
[![Type checking: mypy](https://img.shields.io/badge/type%20checking-mypy-blue.svg)](http://mypy-lang.org/)
[Coverage](https://codecov.io/gh/kolusukarthik94-source/health-scout)

A health monitoring and tracking tool for personal wellness and medical data management.

The project follows a local-first approach, ensuring your data stays on your machine.

## Overview

HealthScout is a Python-based tool designed to help individuals track their health metrics, monitor wellness trends, and manage medical information in a structured, privacy-focused way.

## Features

- 📊 **Metric Tracking**: Record and monitor various health metrics
- 📈 **History & Trends**: View historical data and trends over time
- 📅 **Date-based Recording**: Organize health data by date
- 🖥️ **CLI Interface**: Easy-to-use command-line interface
- 🔒 **Privacy-First**: All data stays on your local machine
- 🌐 **Web Interface**: FastAPI-based web application with browser access

## Quick Start

### Installation

```bash
# Clone the repository
git clone https://github.com/kolusukarthik94-source/health-scout.git

# Navigate to the project
cd health-scout

# Install the package (provides the `healthscout` command)
pip install -e .
```

### Basic Usage

```bash
# Add a metric
healthscout add blood_pressure 120 mmHg "Morning reading"

# Record a health snapshot
healthscout record 2024-01-15 blood_pressure=120 heart_rate=75

# Get latest value
healthscout get blood_pressure

# View history
healthscout history blood_pressure
```

### As a Python package

```python
from datetime import datetime

from healthscout import HealthTracker

tracker = HealthTracker(path="my_health_data.json")
tracker.record(datetime.now(), blood_pressure=120, heart_rate=75)
latest = tracker.get_latest("blood_pressure")
```

### Data Storage

By default the CLI stores readings in `~/.healthscout.json`. Set the
`HEALTHSCOUT_DATA` environment variable to use a different file:

```bash
HEALTHSCOUT_DATA=./my_data.json healthscout get heart_rate
```

## Repository Structure

```text
health-scout/
├ .github/              # GitHub workflows and settings
│   ├── workflows/      # CI/CD pipelines
│   ├── ISSUE_TEMPLATE/ # Issue templates
│   ├── pull_request_template.md
│   ├── CONTRIBUTING.md
│   └── CODE_OF_CONDUCT.md
├── docs/               # Documentation
├── scripts/            # Utility scripts
├── src/healthscout/    # Python package
│   ├── __init__.py     # Package initialization
│   ├── __main__.py     # CLI entry point
│   ├── tracker.py      # Core tracking logic + JSON persistence
│   └── cli.py          # Command-line interface
├── tests/              # Test suite (pytest)
├── pyproject.toml      # Packaging and tool configuration
├── requirements.txt    # Project dependencies
├── .gitignore          # Git ignore rules
├── LICENSE             # MIT License
└── README.md           # Project overview
```

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add some amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

Please read the [Contributing Guide](.github/CONTRIBUTING.md) for details, including:
- Code of Conduct
- Branch naming conventions
- Commit message format (Conventional Commits)
- Pull Request process
- Development workflow

## License

This project is licensed under the **MIT License** - see the [LICENSE](LICENSE) file for details.

## Contact

Project Link: [https://github.com/kolusukarthik94-source/health-scout](https://github.com/kolusukarthik94-source/health-scout)