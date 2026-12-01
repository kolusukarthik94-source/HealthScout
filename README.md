# HealthScout

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python: 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/release/python-3100/)
[![GitHub repo size](https://img.shields.io/github/repo-size/kolusukarthik94-source/health-scout)](https://github.com/kolusukarthik94-source/health-scout)
[![GitHub stars](https://img.shields.io/github/stars/kolusukarthik94-source/health-scout?style=social)](https://github.com/kolusukarthik94-source/health-scout)
[![GitHub forks](https://img.shields.io/github/forks/kolusukarthik94-source/health-scout?style=social)](https://github.com/kolusukarthik94-source/health-scout)

A health monitoring and tracking tool for personal wellness and medical data management.

## Overview

HealthScout is a Python-based tool designed to help individuals track their health metrics, monitor wellness trends, and manage medical information in a structured, privacy-focused way. The project follows a local-first approach, ensuring your data stays on your machine.

## Features

- 📊 **Metric Tracking**: Record and monitor various health metrics
- 📈 **History & Trends**: View historical data and trends over time
- 📅 **Date-based Recording**: Organize health data by date
- 🖥️ **CLI Interface**: Easy-to-use command-line interface
- 🔒 **Privacy-First**: All data stays on your local machine

## Quick Start

### Installation

```bash
# Clone the repository
git clone https://github.com/kolusukarthik94-source/health-scout.git

# Navigate to the project
cd health-scout

# Install dependencies
pip install -r requirements.txt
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
from healthscout import HealthTracker

tracker = HealthTracker()
tracker.add_metric("blood_pressure", 120, "mmHg")
tracker.record(datetime.now(), blood_pressure=120, heart_rate=75)
latest = tracker.get_latest("blood_pressure")
```

## Repository Structure

```
health-scout/
├── .github/              # GitHub workflows and settings
│   └── workflows/        # CI/CD pipelines
├── docs/                 # Documentation
├── scripts/              # Utility scripts
├── src/healthscout/      # Python package
│   ├── __init__.py       # Package initialization
│   ├── __main__.py       # CLI entry point
│   ├── tracker.py        # Core tracking logic
│   ├── cli.py            # Command-line interface
│   └── _version.py       # Version string
├── requirements.txt      # Project dependencies
├── .gitignore            # Git ignore rules
├── LICENSE               # MIT License
└── README.md             # Project overview
```

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add some amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

Please read the [Contributing Guide](CONTRIBUTING.md) for details.

## License

This project is licensed under the **MIT License** - see the [LICENSE](LICENSE) file for details.

## Contact

Project Link: [https://github.com/kolusukarthik94-source/health-scout](https://github.com/kolusukarthik94-source/health-scout)

## Acknowledgments

- Inspired by the need for privacy-focused health tracking tools
- Built with Python and the open-source community in mind