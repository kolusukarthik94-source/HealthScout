"""Health metric tracking module."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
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
    """Track and manage health metrics over time."""
    
    def __init__(self) -> None:
        self.records: List[HealthRecord] = []
    
    def add_metric(self, name: str, value: float, unit: str, notes: str = "") -> HealthMetric:
        """Add a new health metric reading."""
        metric = HealthMetric(name=name, value=value, unit=unit, notes=notes)
        return metric
    
    def record(self, date: datetime, **metrics: float) -> HealthRecord:
        """Create a health record with multiple metrics."""
        metric_dict: Dict[str, HealthMetric] = {}
        for name, value in metrics.items():
            metric_dict[name] = HealthMetric(name=name, value=value, unit="")
        record = HealthRecord(date=date, metrics=metric_dict)
        self.records.append(record)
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