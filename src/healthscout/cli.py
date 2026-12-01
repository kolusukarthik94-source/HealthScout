"""Command-line interface for HealthScout."""

from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime
from pathlib import Path

from .tracker import HealthTracker

DEFAULT_DATA_PATH = Path.home() / ".healthscout.json"


def main(argv: list[str] | None = None) -> int:
    """Main entry point for the healthscout CLI."""
    parser = argparse.ArgumentParser(
        prog="healthscout",
        description="Health monitoring and tracking tool",
    )

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # add command
    add_parser = subparsers.add_parser("add", help="Add a health metric")
    add_parser.add_argument("name", help="Metric name")
    add_parser.add_argument("value", type=float, help="Metric value")
    add_parser.add_argument("unit", help="Unit of measurement")
    add_parser.add_argument("--notes", default="", help="Optional notes")

    # record command
    record_parser = subparsers.add_parser("record", help="Record a health snapshot")
    record_parser.add_argument("date", help="Date (YYYY-MM-DD)")
    record_parser.add_argument("metrics", nargs="+", help="Metric name=value pairs")

    # get command
    get_parser = subparsers.add_parser("get", help="Get latest metric value")
    get_parser.add_argument("metric", help="Metric name")

    # history command
    history_parser = subparsers.add_parser("history", help="Get metric history")
    history_parser.add_argument("metric", help="Metric name")

    args = parser.parse_args(argv)

    data_path = os.environ.get("HEALTHSCOUT_DATA", str(DEFAULT_DATA_PATH))
    tracker = HealthTracker(path=data_path)

    if args.command == "add":
        metric = tracker.add_metric(args.name, args.value, args.unit, args.notes)
        tracker.record(datetime.now(), **{args.name: metric})
        print(f"Added metric: {metric.name} = {metric.value} {metric.unit}")

    elif args.command == "record":
        try:
            date = datetime.strptime(args.date, "%Y-%m-%d")
        except ValueError:
            print("Error: Date must be in YYYY-MM-DD format")
            return 1

        metrics_dict: dict[str, float] = {}
        for pair in args.metrics:
            if "=" not in pair:
                print(f"Error: Invalid metric format: {pair}")
                return 1
            name, value = pair.split("=", 1)
            try:
                metrics_dict[name.strip()] = float(value.strip())
            except ValueError:
                print(f"Error: Invalid value for {name}: {value}")
                return 1

        tracker.record(date, **metrics_dict)
        print(f"Recorded health snapshot for {args.date}")

    elif args.command == "get":
        value = tracker.get_latest(args.metric)
        if value is not None:
            print(f"Latest {args.metric}: {value}")
        else:
            print(f"No data found for metric: {args.metric}")

    elif args.command == "history":
        history = tracker.get_history(args.metric)
        if not history:
            print(f"No history found for metric: {args.metric}")
        else:
            print(f"History for {args.metric}:")
            for date, value in history:
                print(f"  {date.strftime('%Y-%m-%d')}: {value}")

    else:
        parser.print_help()
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
