"""Stable future dates for seeded doctors who work on Mondays."""
from datetime import timedelta
from backend.app.services.schedules import local_now

def future_monday():
    day = local_now().date() + timedelta(days=7)
    return (day + timedelta(days=(-day.weekday()) % 7)).isoformat()
