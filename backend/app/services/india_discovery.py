"""User-triggered India hospital discovery. Public locations never become bed reports."""
import math
import re
import unicodedata
from urllib.parse import urlsplit

from contextlib import contextmanager
from pathlib import Path
import sqlite3


# Current administrative names; source: india.gov.in/directory/web-directory/state-uts
STATES = (
    "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Goa",
    "Gujarat", "Haryana", "Himachal Pradesh", "Jharkhand", "Karnataka", "Kerala",
    "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya", "Mizoram", "Nagaland",
    "Odisha", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana", "Tripura",
    "Uttar Pradesh", "Uttarakhand", "West Bengal",
)
UNION_TERRITORIES = (
    "Andaman and Nicobar Islands", "Chandigarh", "Dadra and Nagar Haveli and Daman and Diu",
    "Delhi", "Jammu and Kashmir", "Ladakh", "Lakshadweep", "Puducherry",
)


def normalized(value):
    return "".join(c for c in unicodedata.normalize("NFKD", str(value)).casefold() if c.isalnum())


_STATE_NAMES = {normalized(name): name for name in STATES + UNION_TERRITORIES}
_STATE_NAMES.update({
    "nct": "Delhi", "nctofdelhi": "Delhi", "nationalcapitalterritoryofdelhi": "Delhi",
    "andamannicobar": "Andaman and Nicobar Islands", "andamanandnicobar": "Andaman and Nicobar Islands",
    "dadraandnagarhaveli": "Dadra and Nagar Haveli and Daman and Diu",
    "damananddiu": "Dadra and Nagar Haveli and Daman and Diu",
    "jammukashmir": "Jammu and Kashmir", "orissa": "Odisha", "pondicherry": "Puducherry",
    "uttaranchal": "Uttarakhand",
})


def canonical_state(value):
    return _STATE_NAMES.get(normalized(value))


class DiscoveryError(Exception):
    def __init__(self, message, status_code=503):
        super().__init__(message)
        self.status_code = status_code


def clean_text(value, limit=200):
    return " ".join(str(value or "").split())[:limit]


def usable_public_name(value):
    """Reject nameless entries and obvious misclassified offices; not identity verification."""
    name = clean_text(value).casefold()
    if name in {'', 'unnamed hospital', 'unnamed clinic', 'unknown hospital', 'hospital', 'clinic', 'unknown', 'n/a'}:
        return False
    if 'police' in name and re.search(r'\b(office|station|headquarters)\b', name) and not re.search(r'\b(hospital|clinic|medical)\b', name):
        return False
    return True


def safe_website(value):
    value = clean_text(value, 500)
    try:
        parsed = urlsplit(value)
        return value if parsed.scheme in {"https", "http"} and parsed.hostname and not parsed.username and not parsed.password else None
    except ValueError:
        return None


def safe_phone(value):
    value = clean_text(value, 40).split(";")[0]
    if not re.fullmatch(r"\+?[\d ()-]{6,30}", value):
        return None
    digits = re.sub(r"\D", "", value)
    return ("+" if value.startswith("+") else "") + digits if 6 <= len(digits) <= 15 else None


def distance_km(lat1, lon1, lat2, lon2):
    a1, a2 = math.radians(lat1), math.radians(lat2)
    delta_a, delta_l = a2 - a1, math.radians(lon2 - lon1)
    a = math.sin(delta_a / 2) ** 2 + math.cos(a1) * math.cos(a2) * math.sin(delta_l / 2) ** 2
    return 6371 * 2 * math.asin(min(1, math.sqrt(max(0, a))))


class IndiaDiscovery:
    """Search a separate public SQLite catalogue; never touch the booking database.

    The catalogue is opened read-only per operation, so concurrent requests do
    not share connections. City names and hospital queries stay on this machine.
    """
    def __init__(self, catalog_path=None):
        self.catalog_path = Path(catalog_path) if catalog_path else Path(__file__).resolve().parents[3] / 'data' / 'india_catalog.sqlite'

    @contextmanager
    def connection(self):
        connection = None
        try:
            connection = sqlite3.connect(self.catalog_path.resolve().as_uri() + '?mode=ro', uri=True, timeout=5)
            connection.row_factory = sqlite3.Row
            yield connection
        except sqlite3.Error as exc:
            raise DiscoveryError('The public India catalogue could not be loaded. Keep data/india_catalog.sqlite with the project.') from exc
        finally:
            if connection is not None:
                connection.close()

    def catalog_info(self):
        with self.connection() as connection:
            return dict(connection.execute('SELECT key,value FROM metadata').fetchall())

    def search_places(self, city, state='all'):
        city = clean_text(city, 101)
        valid_character = lambda c: unicodedata.category(c)[0] in {'L', 'M'} or c.isdecimal() or c.isspace() or c in "-.'’"
        if not 2 <= len(city) <= 100 or not any(c.isalpha() for c in city) or not all(valid_character(c) for c in city):
            raise DiscoveryError('Enter a city or town name using letters, spaces, apostrophes or hyphens.', 422)
        selected = None if state == 'all' else canonical_state(state)
        if state != 'all' and not selected:
            raise DiscoveryError('Choose a valid Indian state or union territory.', 422)
        key = ' '.join(unicodedata.normalize('NFKC', city).casefold().split())
        # A range on the indexed name column supports prefix lookup in any script.
        sql = """SELECT p.id,p.name,p.state,p.district,p.latitude,p.longitude,
                    MAX(CASE WHEN n.name=? THEN 1 ELSE 0 END) AS exact_match
                 FROM place_names n JOIN places p ON p.id=n.place_id
                 WHERE n.name>=? AND n.name<?"""
        parameters = [key, key, key + chr(0x10FFFF)]
        if selected:
            sql += ' AND p.state=?'
            parameters.append(selected)
        sql += ' GROUP BY p.id ORDER BY exact_match DESC,p.population DESC,p.name,p.id LIMIT 20'
        with self.connection() as connection:
            rows = connection.execute(sql, parameters).fetchall()
        return [{field: row[field] for field in ('id','name','state','district','latitude','longitude')} for row in rows]

    def hospitals_near(self, place_id, radius_km=10):
        if isinstance(radius_km, bool) or not isinstance(radius_km, int) or not 2 <= radius_km <= 50:
            raise DiscoveryError('Choose a whole-number radius from 2 to 50 km.', 422)
        with self.connection() as connection:
            found = connection.execute('SELECT id,name,state,district,latitude,longitude FROM places WHERE id=?', (place_id,)).fetchone()
            if found is None:
                raise DiscoveryError('Please search for your city again before loading hospitals.', 409)
            place = dict(found)
        return self.hospitals_near_coordinates(place['latitude'], place['longitude'], radius_km, place)

    def hospitals_near_coordinates(self, lat, lon, radius_km=10, place=None):
        """One-shot device location lookup against the read-only public catalogue."""
        if isinstance(radius_km, bool) or not isinstance(radius_km, int) or not 2 <= radius_km <= 50:
            raise DiscoveryError('Choose a whole-number radius from 2 to 50 km.', 422)
        if not (math.isfinite(lat) and math.isfinite(lon) and 6 <= lat <= 38 and 68 <= lon <= 98):
            raise DiscoveryError('These coordinates are outside the India catalogue. Search an Indian city instead.', 422)
        place = place or {'name': 'your location', 'latitude': lat, 'longitude': lon}
        with self.connection() as connection:
            latitude_range = radius_km / 110.0
            longitude_range = radius_km / (110.0 * math.cos(math.radians(lat)))
            candidates = connection.execute(
                'SELECT * FROM hospitals WHERE latitude BETWEEN ? AND ? AND longitude BETWEEN ? AND ?',
                (lat-latitude_range,lat+latitude_range,lon-longitude_range,lon+longitude_range)).fetchall()
            metadata = dict(connection.execute('SELECT key,value FROM metadata').fetchall())
        hospitals = []
        seen_locations = set()
        for row in sorted(candidates, key=lambda row: row["id"]):
            hlat, hlon = row['latitude'], row['longitude']
            if not usable_public_name(row['name']):
                continue
            if not (math.isfinite(hlat) and math.isfinite(hlon)) or not re.fullmatch(r'(node|way|relation)/[1-9][0-9]*', row['id']):
                continue
            distance = distance_km(lat,lon,hlat,hlon)
            if distance > radius_km:
                continue
            identity = (clean_text(row['name']).casefold(), hlat, hlon)
            if identity in seen_locations:
                continue
            seen_locations.add(identity)
            hospitals.append({
                'id':row['id'], 'name':clean_text(row['name']), 'latitude':hlat, 'longitude':hlon,
                'distance_km':round(distance,2), 'address':clean_text(row['address'],500),
                'phone':safe_phone(row['phone']), 'website':safe_website(row['website']),
                'source':'OpenStreetMap via Healthsites', 'source_url':f"https://www.openstreetmap.org/{row['id']}",
                'available_icu_beds':None, 'available_general_beds':None, 'booking_available':False,
            })
        hospitals.sort(key=lambda row:(row['distance_km'],row['name'].casefold(),row['id']))
        return {'place':place, 'radius_km':radius_km, 'hospitals':hospitals[:200],
                'truncated':len(hospitals)>200, 'total_matches':len(hospitals),
                'snapshot_date':metadata.get('hospital_snapshot','Unknown'),
                'attribution':'© OpenStreetMap contributors via Healthsites.io (ODbL); city locations: GeoNames (CC BY 4.0).'}


india_discovery = IndiaDiscovery()
