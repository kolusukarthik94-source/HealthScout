"""Health metric tracking module."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional


@dataclass
class HealthMetric:
    """Represents a single health metric reading."""

    name: str
    value: float
    unit: str
    timestamp: datetime = field(default_factory=datetime.now)
    notes: str = ""


@dataclass
class HealthRecord:
    """A collection of health metrics for a specific time period."""

    date: datetime
    metrics: Dict[str, HealthMetric] = field(default_factory=dict)


class HealthTracker:
    """Track and manage health metrics over time.

    When ``path`` is provided, records are persisted to that JSON file and
    loaded automatically on startup, so data survives between CLI runs.
    """

    def __init__(self, path: str | Path | None = None) -> None:
        self.records: List[HealthRecord] = []
        self._path = Path(path) if path is not None else None
        self._load()

    def add_metric(self, name: str, value: float, unit: str, notes: str = "") -> HealthMetric:
        """Create a new health metric reading."""
        return HealthMetric(name=name, value=value, unit=unit, notes=notes)

    def record(self, date: datetime, **metrics: float | HealthMetric) -> HealthRecord:
        """Create a health record with multiple metrics and persist it."""
        metric_dict: Dict[str, HealthMetric] = {}
        for name, value in metrics.items():
            if isinstance(value, HealthMetric):
                metric_dict[name] = value
            else:
                metric_dict[name] = HealthMetric(name=name, value=float(value), unit="")
        record = HealthRecord(date=date, metrics=metric_dict)
        self.records.append(record)
        self._save()
        return record

    def get_latest(self, metric_name: str) -> Optional[float]:
        """Get the latest value for a specific metric."""
        for record in reversed(self.records):
            if metric_name in record.metrics:
                return record.metrics[metric_name].value
        return None

    def get_history(self, metric_name: str) -> List[tuple]:
        """Get history of a metric as (date, value) pairs."""
        history: List[tuple] = []
        for record in self.records:
            if metric_name in record.metrics:
                history.append((record.date, record.metrics[metric_name].value))
        return history

    def _load(self) -> None:
        if self._path is None or not self._path.exists():
            return
        try:
            payload = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(
                f"Could not read health data file '{self._path}'. "
                "It may be corrupted, unreadable or not valid JSON."
            ) from exc
        if not isinstance(payload, list):
            raise ValueError(f"Health data file '{self._path}' has an unexpected format.")
        for entry in payload:
            if not isinstance(entry, dict) or "date" not in entry:
                raise ValueError(f"Health data file '{self._path}' contains an invalid record.")
            date = datetime.fromisoformat(entry["date"])
            metrics = {
                name: HealthMetric(
                    name=name,
                    value=data["value"],
                    unit=data.get("unit", ""),
                    timestamp=datetime.fromisoformat(data["timestamp"]),
                    notes=data.get("notes", ""),
                )
                for name, data in entry.get("metrics", {}).items()
            }
            self.records.append(HealthRecord(date=date, metrics=metrics))

    def _save(self) -> None:
        if self._path is None:
            return
        payload = [
            {
                "date": record.date.isoformat(),
                "metrics": {
                    name: {
                        "value": metric.value,
                        "unit": metric.unit,
                        "timestamp": metric.timestamp.isoformat(),
                        "notes": metric.notes,
                    }
                    for name, metric in record.metrics.items()
                },
            }
            for record in self.records
        ]
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
