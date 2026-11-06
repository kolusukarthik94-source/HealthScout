"""
Unit Tests for Haversine Geolocation and Emergency Triage Engine
Validates great-circle distance computations, NumPy vectorization, and triage ranking.
"""

import pytest
import numpy as np
from backend.app.services.haversine import HaversineEngine, emergency_triage
from backend.app.models.entities import Hospital


def test_haversine_single_distance():
    # Hyderabad (17.3850, 78.4867) to Secunderabad (17.4399, 78.4983) is approximately 6-8 km
    dist = HaversineEngine.calculate_distance(17.3850, 78.4867, 17.4399, 78.4983)
    assert 5.0 < dist < 9.0

    # Distance to identical point is 0
    zero_dist = HaversineEngine.calculate_distance(17.3850, 78.4867, 17.3850, 78.4867)
    assert zero_dist == 0.0


def test_haversine_vectorized_numpy():
    h1 = Hospital(
        name="Hosp 1", code="H1", address="Addr", district="Hyderabad",
        latitude=17.4156, longitude=78.4123, phone="123", emergency_phone="123"
    )
    h2 = Hospital(
        name="H2", code="H2", address="Addr", district="Guntur",
        latitude=16.3067, longitude=80.4365, phone="123", emergency_phone="123"
    )

    distances = HaversineEngine.calculate_distances_vectorized(17.3850, 78.4867, [h1, h2])
    assert isinstance(distances, np.ndarray)
    assert len(distances) == 2
    # Hyderabad hospital must be significantly closer than Guntur hospital
    assert distances[0] < distances[1]


def test_eta_estimation():
    # 35 km at 35 km/h = 1 hour + 3 mins = 63 minutes
    eta = HaversineEngine.estimate_eta_minutes(35.0)
    assert eta == 63
    # Minimum clamp is 5 minutes
    assert HaversineEngine.estimate_eta_minutes(0.5) >= 5


def test_emergency_triage_flow():
    # Run triage with Hyderabad coordinates
    results = emergency_triage(user_lat=17.3850, user_lon=78.4867, max_results=3)
    assert len(results) > 0
    # First result should have open ICU beds and shortest distance
    assert results[0].available_icu_beds > 0
    assert results[0].distance_km >= 0
    assert "tel:" in results[0].direct_call_url
    assert "google.com/maps" in results[0].google_maps_url


def test_out_of_bounds_coordinates_fallback():
    """Verify that extreme or invalid coordinates do not crash triage and fallback safely."""
    # Out-of-bounds latitude > 90 and longitude < -180
    results = emergency_triage(user_lat=999.0, user_lon=-999.0, max_results=3)
    assert len(results) > 0
    assert results[0].available_icu_beds > 0

