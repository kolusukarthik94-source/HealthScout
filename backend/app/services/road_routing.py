"""On-demand public road routing; never persist locations or provider responses."""
import math
import threading
import time
import requests
from fastapi import HTTPException

_lock = threading.Lock()
_last_request = float('-inf')


def driving_route(latitude, longitude, destination_latitude, destination_longitude):
    global _last_request
    # The shared public provider permits at most one request per second.
    with _lock:
        now = time.monotonic()
        if now - _last_request < 1.1:
            raise HTTPException(429, 'Please wait a moment before calculating another route.')
        _last_request = now
    coords = f'{longitude:.6f},{latitude:.6f};{destination_longitude:.6f},{destination_latitude:.6f}'
    try:
        response = requests.get(
            'https://routing.openstreetmap.de/routed-car/route/v1/driving/' + coords,
            params={'overview': 'false', 'steps': 'false', 'radiuses': '1000;1000'},
            headers={'User-Agent': 'HealthScout/1.0 (student hospital directory; on-demand routing)'},
            timeout=(4, 10), allow_redirects=False)
        if response.status_code != 200:
            raise ValueError('Unavailable')
        data = response.json()
        if data.get('code') != 'Ok' or not data.get('routes'):
            raise ValueError('No route')
        route = data['routes'][0]
        distance, duration = route['distance'], route['duration']
        points = data['waypoints']
        numbers = [distance, duration] + [point['distance'] for point in points]
        if len(points) != 2 or any(type(n) not in (float, int) or not math.isfinite(n) or n < 0 for n in numbers):
            raise ValueError('Invalid route')
        return {'distance_km': round(distance / 1000, 2), 'duration_minutes': max(1, math.ceil(duration / 60)),
                'snap_distance_m': round(max(point['distance'] for point in points)),
                'provider': 'FOSSGIS OSRM / OpenStreetMap', 'live_traffic': False}
    except (requests.RequestException, ValueError, KeyError, IndexError, TypeError):
        # Do not expose provider URLs (which contain coordinates) in errors or logs.
        raise HTTPException(503, 'Driving route unavailable. Check internet and retry; no travel time has been estimated.') from None
