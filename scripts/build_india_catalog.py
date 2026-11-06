"""Build the public, read-only India catalogue from downloaded open datasets.

Inputs: GeoNames IN.zip, admin2Codes.txt, Healthsites India shapefile ZIP and
its public detail metadata JSON. Nothing in the private booking DB is read.
All parsing uses the Python standard library. See docs/INDIA_MAP.md for sources.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import sqlite3
import struct
import unicodedata
import zipfile


# GeoNames' published IN administrative codes, verified 26 October 2026.
STATE_CODES = {
    '28':'West Bengal','36':'Uttar Pradesh','26':'Tripura','40':'Telangana',
    '25':'Tamil Nadu','29':'Sikkim','24':'Rajasthan','23':'Punjab',
    '22':'Puducherry','21':'Odisha','20':'Nagaland','31':'Mizoram',
    '18':'Meghalaya','17':'Manipur','16':'Maharashtra','35':'Madhya Pradesh',
    '14':'Lakshadweep','13':'Kerala','19':'Karnataka','12':'Jammu and Kashmir',
    '11':'Himachal Pradesh','10':'Haryana','09':'Gujarat','33':'Goa',
    '07':'Delhi','05':'Chandigarh','34':'Bihar','03':'Assam',
    '30':'Arunachal Pradesh','02':'Andhra Pradesh','01':'Andaman and Nicobar Islands',
    '37':'Chhattisgarh','38':'Jharkhand','39':'Uttarakhand','41':'Ladakh',
    '52':'Dadra and Nagar Haveli and Daman and Diu',
}


def name_key(value):
    return ' '.join(unicodedata.normalize('NFKC', value).casefold().split())


def dbf_records(stream):
    header = stream.read(32)
    count = struct.unpack('<I', header[4:8])[0]
    header_size, row_size = struct.unpack('<HH', header[8:12])
    fields = []
    for _ in range((header_size - 33) // 32):
        descriptor = stream.read(32)
        fields.append((descriptor[:11].split(b'\0')[0].decode('ascii'), descriptor[16]))
    stream.read(header_size - 32 - 32 * len(fields))
    for _ in range(count):
        raw = stream.read(row_size)
        if len(raw) != row_size:
            raise ValueError('Truncated DBF record')
        if raw[:1] == b'*':
            yield None
            continue
        row, offset = {}, 1
        for name, length in fields:
            row[name] = raw[offset:offset + length].decode('utf-8', errors='replace').strip(' \0')
            offset += length
        yield row


def shapefile_points(stream):
    header = stream.read(100)
    if len(header) != 100 or struct.unpack('>I', header[:4])[0] != 9994:
        raise ValueError('Invalid shapefile header')
    while True:
        record = stream.read(8)
        if not record:
            return
        _, size = struct.unpack('>II', record)
        raw = stream.read(size * 2)
        if len(raw) != size * 2:
            raise ValueError('Truncated shape record')
        shape_type = struct.unpack('<I', raw[:4])[0]
        if shape_type in (1, 11, 21):  # Point, PointZ, PointM
            yield struct.unpack('<dd', raw[4:20])
        elif shape_type in (5, 15, 25):  # Polygon campus outlines: approximate centre
            xmin, ymin, xmax, ymax = struct.unpack('<dddd', raw[4:36])
            part_count, point_count = struct.unpack('<II', raw[36:44])
            parts = list(struct.unpack(f'<{part_count}I', raw[44:44+4*part_count])) + [point_count]
            start = 44 + 4 * part_count
            points = [struct.unpack('<dd', raw[start+i*16:start+(i+1)*16]) for i in range(point_count)]
            area = weighted_x = weighted_y = 0.0
            for part in range(part_count):
                ring = points[parts[part]:parts[part+1]]
                for first, second in zip(ring, ring[1:] + ring[:1]):
                    cross = first[0]*second[1] - second[0]*first[1]
                    area += cross
                    weighted_x += (first[0]+second[0])*cross
                    weighted_y += (first[1]+second[1])*cross
            centre = (weighted_x/(3*area), weighted_y/(3*area)) if abs(area)>1e-14 else ((xmin+xmax)/2,(ymin+ymax)/2)
            yield centre
        elif shape_type == 0:
            yield None
        else:
            raise ValueError(f'Unsupported healthsite geometry type {shape_type}')


def build_catalog(geonames, districts_file, healthsites, source_metadata, destination, city_snapshot="2026-10-25"):
    if destination.exists():
        raise FileExistsError('Move the old catalogue aside before rebuilding.')
    destination.parent.mkdir(parents=True, exist_ok=True)
    districts = {}
    for line in districts_file.read_text(encoding='utf-8').splitlines():
        cells = line.split('\t')
        if len(cells) >= 2 and cells[0].startswith('IN.'):
            districts[cells[0]] = cells[1]
    metadata = json.loads(source_metadata.read_text())
    snapshot = datetime.fromtimestamp(metadata['time'], timezone.utc).isoformat()
    connection = sqlite3.connect(destination)
    try:
        connection.executescript('''
            PRAGMA journal_mode=OFF;
            CREATE TABLE metadata(key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE places(id INTEGER PRIMARY KEY,name TEXT NOT NULL,state TEXT NOT NULL,
                district TEXT NOT NULL,latitude REAL NOT NULL,longitude REAL NOT NULL,population INTEGER NOT NULL);
            CREATE TABLE place_names(name TEXT NOT NULL,place_id INTEGER NOT NULL,PRIMARY KEY(name,place_id)) WITHOUT ROWID;
            CREATE TABLE hospitals(id TEXT PRIMARY KEY,name TEXT NOT NULL,latitude REAL NOT NULL,
                longitude REAL NOT NULL,address TEXT NOT NULL,phone TEXT,website TEXT,source_url TEXT NOT NULL);
        ''')
        batch, aliases = [], []
        with zipfile.ZipFile(geonames) as archive:
            for line in io.TextIOWrapper(archive.open('IN.txt'), encoding='utf-8'):
                row = line.rstrip('\n').split('\t')
                if len(row) < 19 or row[6] != 'P' or not row[7].startswith('PPL') or row[8] != 'IN' or row[10] not in STATE_CODES:
                    continue
                lat, lon = float(row[4]), float(row[5])
                if not (6 <= lat <= 38 and 68 <= lon <= 98):
                    continue
                identifier = int(row[0])
                batch.append((identifier, row[1], STATE_CODES[row[10]], districts.get(f'IN.{row[10]}.{row[11]}', ''), lat, lon, int(row[14] or 0)))
                names = {name_key(name) for name in [row[1], row[2], *row[3].split(',')] if 2 <= len(name) <= 100}
                aliases.extend((name, identifier) for name in names)
                if len(batch) >= 5000:
                    connection.executemany('INSERT INTO places VALUES (?,?,?,?,?,?,?)', batch)
                    connection.executemany('INSERT OR IGNORE INTO place_names VALUES (?,?)', aliases)
                    batch, aliases = [], []
            connection.executemany('INSERT INTO places VALUES (?,?,?,?,?,?,?)', batch)
            connection.executemany('INSERT OR IGNORE INTO place_names VALUES (?,?)', aliases)
        print('Populated places indexed:', connection.execute('SELECT count(*) FROM places').fetchone()[0], flush=True)
        hospital_rows = []
        with zipfile.ZipFile(healthsites) as archive:
            for name in archive.namelist():
                if not name.endswith('.dbf'):
                    continue
                stem = name[:-4]
                kind = 'node' if stem.endswith('-node') else 'way' if stem.endswith('-way') else None
                if not kind:
                    raise ValueError(f'Unexpected healthsites shapefile: {name}')
                with archive.open(name) as attributes, archive.open(stem + '.shp') as geometry:
                    for row, point in zip(dbf_records(attributes), shapefile_points(geometry), strict=True):
                        if not row or not point or not (row.get('amenity') == 'hospital' or row.get('healthcare') == 'hospital'):
                            continue
                        lon, lat = point
                        if not (6 <= lat <= 38 and 68 <= lon <= 98) or not row.get('osm_id', '').isdigit():
                            continue
                        identifier = f'{kind}/{row["osm_id"]}'
                        address = ', '.join(row[k] for k in ['addr_house','addr_stree','addr_city','addr_postc'] if row.get(k))
                        hospital_rows.append((identifier, row.get('name') or 'Unnamed hospital', lat, lon,
                            address, row.get('contact_nu'), row.get('url'), f'https://www.openstreetmap.org/{identifier}'))
        connection.executemany('INSERT OR IGNORE INTO hospitals VALUES (?,?,?,?,?,?,?,?)', hospital_rows)
        connection.executescript('CREATE INDEX place_state ON places(state); CREATE INDEX hospital_latitude ON hospitals(latitude);')
        info = {
            'hospital_source':'Healthsites.io / OpenStreetMap', 'hospital_snapshot':snapshot,
            'hospital_license':'ODbL 1.0', 'city_source':'GeoNames', 'city_license':'CC BY 4.0',
            'city_snapshot':city_snapshot, 'built_at':datetime.now(timezone.utc).isoformat(),
            'healthsites_url':'https://healthsites.io/api/public/facilities/shapefile/India/download',
            'geonames_url':'https://download.geonames.org/export/dump/IN.zip',
            'hospital_count':str(connection.execute('SELECT count(*) FROM hospitals').fetchone()[0]),
            'place_count':str(connection.execute('SELECT count(*) FROM places').fetchone()[0]),
        }
        for label, path in [('healthsites_sha256',healthsites),('geonames_sha256',geonames)]:
            with path.open('rb') as stream:
                info[label] = hashlib.file_digest(stream, 'sha256').hexdigest()
        connection.executemany('INSERT INTO metadata VALUES (?,?)', info.items())
        connection.commit()
        connection.execute('ANALYZE')
        assert connection.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
        print(json.dumps(info, indent=2), flush=True)
    finally:
        connection.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--geonames', required=True, type=Path)
    parser.add_argument('--districts', required=True, type=Path)
    parser.add_argument('--healthsites', required=True, type=Path)
    parser.add_argument('--metadata', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--city-snapshot', required=True, help='GeoNames snapshot date, YYYY-MM-DD')
    args = parser.parse_args()
    build_catalog(args.geonames, args.districts, args.healthsites, args.metadata, args.output, args.city_snapshot)
