"""
HealthScout Haversine Geolocation & Emergency Triage Engine
Fulfills syllabus requirement for NumPy mathematical operations and Control Statements.
Computes great-circle distances over the Earth's surface and ranks emergency facilities.
"""

import math
from typing import List, Optional, Tuple
import numpy as np

from backend.config import config
from backend.utils.logger import logger
from backend.utils.exceptions import GeolocationError
from backend.app.models.database import db
from backend.app.services.public_directory import public_hospitals
from backend.app.models.entities import Hospital, TriageResult


class HaversineEngine:
    """Vectorized mathematical engine for geospatial distance calculations."""

    EARTH_RADIUS_KM: float = 6371.0
    AVERAGE_AMBULANCE_SPEED_KMPH: float = 35.0  # Conservative urban traffic speed

    @classmethod
    def calculate_distance(
        cls,
        lat1: float,
        lon1: float,
        lat2: float,
        lon2: float,
    ) -> float:
        """
        Compute distance (km) between two geographic coordinates using the standard Haversine formula.
        d = 2 * r * asin(sqrt(sin^2(dlat/2) + cos(lat1)*cos(lat2)*sin^2(dlon/2)))
        """
        phi1 = math.radians(lat1)
        phi2 = math.radians(lat2)
        delta_phi = math.radians(lat2 - lat1)
        delta_lambda = math.radians(lon2 - lon1)

        a = (
            math.sin(delta_phi / 2.0) ** 2
            + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
        )
        a = min(1.0, max(0.0, a))
        c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
        return round(cls.EARTH_RADIUS_KM * c, 2)

    @classmethod
    def calculate_distances_vectorized(
        cls,
        user_lat: float,
        user_lon: float,
        hospitals: List[Hospital],
    ) -> np.ndarray:
        """
        NumPy Vectorized Haversine implementation for calculating distances
        across hundreds of hospitals in a single vectorized CPU cycle.
        """
        if not hospitals:
            return np.array([])

        hosp_lats = np.array([h.latitude for h in hospitals], dtype=np.float64)
        hosp_lons = np.array([h.longitude for h in hospitals], dtype=np.float64)

        u_lat_rad = np.radians(user_lat)
        u_lon_rad = np.radians(user_lon)
        h_lat_rad = np.radians(hosp_lats)
        h_lon_rad = np.radians(hosp_lons)

        dlat = h_lat_rad - u_lat_rad
        dlon = h_lon_rad - u_lon_rad

        a = (
            np.sin(dlat / 2.0) ** 2
            + np.cos(u_lat_rad) * np.cos(h_lat_rad) * np.sin(dlon / 2.0) ** 2
        )
        a = np.clip(a, 0.0, 1.0)
        c = 2.0 * np.arctan2(np.sqrt(a), np.sqrt(1.0 - a))
        distances = cls.EARTH_RADIUS_KM * c
        return np.round(distances, 2)

    @classmethod
    def estimate_eta_minutes(cls, distance_km: float) -> int:
        """Estimate arrival time in minutes based on traffic speed + 3 mins dispatch buffer."""
        travel_time_hours = distance_km / cls.AVERAGE_AMBULANCE_SPEED_KMPH
        minutes = int(round(travel_time_hours * 60)) + 3
        return max(5, minutes)


def location_origin(user_lat=None, user_lon=None, district_fallback=None):
    # District default coordinates for offline / permission-denied fallback
    DISTRICT_CENTERS = {
        "hyderabad": (17.3850, 78.4867),
        "secunderabad": (17.4399, 78.4983),
        "vijayawada": (16.5062, 80.6480),
        "guntur": (16.3067, 80.4365),
        "visakhapatnam": (17.6868, 83.2185),
    }

    # Coordinate sanity check
    coords_valid = False
    if user_lat is not None and user_lon is not None:
        try:
            if not math.isnan(user_lat) and not math.isnan(user_lon) and -90.0 <= user_lat <= 90.0 and -180.0 <= user_lon <= 180.0:
                coords_valid = True
        except (TypeError, ValueError):
            coords_valid = False

    if not coords_valid:
        key = (district_fallback or config.DEFAULT_DISTRICT).strip().casefold()
        coords = ((config.DEFAULT_LATITUDE, config.DEFAULT_LONGITUDE)
                  if district_fallback is None else DISTRICT_CENTERS.get(key))
        if coords is None:
            hospitals = [h for h in public_hospitals() if h.district.strip().casefold() == key
                         and math.isfinite(h.latitude) and math.isfinite(h.longitude)
                         and -90 <= h.latitude <= 90 and -180 <= h.longitude <= 180]
            if not hospitals:
                raise GeolocationError('Location is unavailable for the selected district. Use your device location or choose a listed district.')
            # The UI labels this as an approximate reference, not the user's location.
            coords = (sum(h.latitude for h in hospitals) / len(hospitals),
                      sum(h.longitude for h in hospitals) / len(hospitals))
        user_lat, user_lon = coords
        logger.info("Using district fallback coordinates for '%s': (%s, %s)", key, user_lat, user_lon)
    else:
        logger.info("Using GPS coordinates for SOS triage.")

    return user_lat, user_lon


def emergency_triage(
    user_lat: Optional[float] = None,
    user_lon: Optional[float] = None,
    district_fallback: Optional[str] = None,
    max_results: int = 3,
    oxygen_only: bool = False,
    ventilator_only: bool = False,
) -> List[TriageResult]:
    """
    Core Emergency SOS Triage:
    1. Uses GPS coordinates if provided; otherwise uses a district reference point.
    2. Filters active hospitals with ICU beds > 0, and optional oxygen/ventilator criteria.
    3. Runs vectorized Haversine sorting.
    4. Formats 1-tap call and Google Maps directions links.
    """
    user_lat, user_lon = location_origin(user_lat, user_lon, district_fallback)

    # Fetch all hospitals from DB
    all_hospitals = public_hospitals()
    if not all_hospitals:
        logger.warning("No hospitals found in database during triage.")
        return []

    # Equipment, positive capacity and recent observations are mandatory. An
    # empty match must remain empty, rather than silently dropping requirements.
    candidate_hospitals = []
    for hospital in all_hospitals:
        bed = hospital.bed_status
        if not bed or not bed.is_usable or bed.available_icu_beds <= 0:
            continue
        if not config.DEMO_MODE and bed.data_source not in {"staff", "scrape"}:
            continue
        if oxygen_only and not bed.oxygen_available:
            continue
        if ventilator_only and not bed.ventilator_available:
            continue
        candidate_hospitals.append(hospital)

    if not candidate_hospitals:
        logger.info("No recent ICU availability meets the requested equipment criteria.")
        return []

    # Vectorized distance computation via NumPy
    distances = HaversineEngine.calculate_distances_vectorized(user_lat, user_lon, candidate_hospitals)

    # Sort candidates by distance
    sorted_indices = np.argsort(distances)

    results: List[TriageResult] = []
    for idx in sorted_indices[:max_results]:
        hosp = candidate_hospitals[idx]
        dist = float(distances[idx])
        eta = HaversineEngine.estimate_eta_minutes(dist)
        avail_icu = hosp.bed_status.available_icu_beds if hosp.bed_status else 0

        # Construct safe phone URL (strips non-digits except '+')
        clean_phone = "".join(c for c in hosp.emergency_phone if c.isdigit() or c == "+")
        direct_call_url = f"tel:{clean_phone}"

        # Construct Google Maps navigation URL
        google_maps_url = (
            f"https://www.google.com/maps/dir/?api=1"
            f"&origin={user_lat},{user_lon}"
            f"&destination={hosp.latitude},{hosp.longitude}"
        )

        results.append(
            TriageResult(
                hospital=hosp,
                distance_km=dist,
                eta_minutes=eta,
                has_icu=avail_icu > 0,
                available_icu_beds=avail_icu,
                direct_call_url=direct_call_url,
                google_maps_url=google_maps_url,
            )
        )

    logger.info("Triage returned %d emergency candidate facilities.", len(results))
    return results


def nearby_hospital_contacts(user_lat=None, user_lon=None, district_fallback=None, limit=4):
    """Distance-only fallback; never imply that a missing match has ICU capacity."""
    user_lat, user_lon = location_origin(user_lat, user_lon, district_fallback)
    hospitals = [h for h in public_hospitals() if math.isfinite(h.latitude) and
                 math.isfinite(h.longitude) and -90 <= h.latitude <= 90 and -180 <= h.longitude <= 180]
    distances = HaversineEngine.calculate_distances_vectorized(user_lat, user_lon, hospitals)
    contacts = []
    for index in np.argsort(distances)[:limit]:
        hospital = hospitals[index]
        distance = float(distances[index])
        phone = hospital.emergency_phone or hospital.phone
        clean_phone = ''.join(c for c in (phone or '') if c.isascii() and (c.isdigit() or c == '+'))
        bed = hospital.bed_status
        usable = bed and bed.is_usable and (config.DEMO_MODE or bed.data_source in {'staff', 'scrape'})
        status = ('Latest report: no open ICU beds.' if usable and bed.available_icu_beds <= 0 else
                  'Latest report does not meet your equipment requirements.' if usable else
                  'Bed availability unconfirmed — report missing or out of date.')
        contacts.append(dict(hospital=hospital,distance_km=distance,
            eta_minutes=HaversineEngine.estimate_eta_minutes(distance),phone=phone,
            direct_call_url='tel:'+clean_phone if clean_phone else None,status=status,
            google_maps_url=f'https://www.google.com/maps/dir/?api=1&origin={user_lat},{user_lon}&destination={hospital.latitude},{hospital.longitude}'))
    return contacts
