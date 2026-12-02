"""Tests for the HealthScout tracker and CLI."""

from datetime import datetime

import pytest

from healthscout.cli import main
from healthscout.tracker import HealthTracker


def test_add_metric() -> None:
    tracker = HealthTracker()
    metric = tracker.add_metric("heart_rate", 72, "bpm")
    assert metric.name == "heart_rate"
    assert metric.value == 72
    assert metric.unit == "bpm"
    assert metric.notes == ""


def test_record_and_get_latest() -> None:
    tracker = HealthTracker()
    tracker.record(datetime(2024, 1, 1), heart_rate=70)
    tracker.record(datetime(2024, 1, 2), heart_rate=75)
    assert tracker.get_latest("heart_rate") == 75


def test_get_latest_missing_metric() -> None:
    tracker = HealthTracker()
    assert tracker.get_latest("blood_pressure") is None


def test_history() -> None:
    tracker = HealthTracker()
    tracker.record(datetime(2024, 1, 1), heart_rate=70)
    tracker.record(datetime(2024, 1, 2), heart_rate=75)
    history = tracker.get_history("heart_rate")
    assert history == [(datetime(2024, 1, 1), 70), (datetime(2024, 1, 2), 75)]


def test_history_missing_metric() -> None:
    tracker = HealthTracker()
    assert tracker.get_history("blood_pressure") == []


def test_persistence(tmp_path) -> None:
    path = tmp_path / "data.json"
    tracker = HealthTracker(path=path)
    tracker.record(datetime(2024, 1, 1), heart_rate=70)

    reloaded = HealthTracker(path=path)
    assert reloaded.get_latest("heart_rate") == 70


def test_load_corrupt_json_raises(tmp_path) -> None:
    path = tmp_path / "data.json"
    path.write_text("{not valid json", encoding="utf-8")
    with pytest.raises(ValueError):
        HealthTracker(path=path)


def test_load_wrong_shape_raises(tmp_path) -> None:
    path = tmp_path / "data.json"
    path.write_text('{"date": "2024-01-01"}', encoding="utf-8")
    with pytest.raises(ValueError):
        HealthTracker(path=path)


def test_cli_add_and_get(monkeypatch, tmp_path, capsys) -> None:
    monkeypatch.setenv("HEALTHSCOUT_DATA", str(tmp_path / "data.json"))
    assert main(["add", "heart_rate", "72", "bpm"]) == 0
    assert "Added metric" in capsys.readouterr().out

    assert main(["get", "heart_rate"]) == 0
    assert "Latest heart_rate: 72.0" in capsys.readouterr().out


def test_cli_get_missing(monkeypatch, tmp_path, capsys) -> None:
    monkeypatch.setenv("HEALTHSCOUT_DATA", str(tmp_path / "data.json"))
    assert main(["get", "blood_pressure"]) == 0
    assert "No data found" in capsys.readouterr().out


def test_cli_record_invalid_date(monkeypatch, tmp_path, capsys) -> None:
    monkeypatch.setenv("HEALTHSCOUT_DATA", str(tmp_path / "data.json"))
    assert main(["record", "not-a-date", "heart_rate=70"]) == 1
    assert "YYYY-MM-DD" in capsys.readouterr().out


def test_cli_record_invalid_metric(monkeypatch, tmp_path, capsys) -> None:
    monkeypatch.setenv("HEALTHSCOUT_DATA", str(tmp_path / "data.json"))
    assert main(["record", "2024-01-01", "heart_rate"]) == 1
    assert "Invalid metric format" in capsys.readouterr().out


def test_cli_record_and_history(monkeypatch, tmp_path, capsys) -> None:
    monkeypatch.setenv("HEALTHSCOUT_DATA", str(tmp_path / "data.json"))
    assert main(["record", "2024-01-01", "heart_rate=70"]) == 0
    assert main(["record", "2024-01-02", "heart_rate=75"]) == 0
    capsys.readouterr()

    assert main(["history", "heart_rate"]) == 0
    out = capsys.readouterr().out
    assert "2024-01-01: 70.0" in out
    assert "2024-01-02: 75.0" in out
