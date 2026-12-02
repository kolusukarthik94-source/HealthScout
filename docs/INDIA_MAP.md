# India Map and hospital discovery

## Using the feature

Open **HealthScout.app**, then choose **India Map** (inside the navigation menu
on smaller screens). Select a state/union territory or All India, enter a city
or town, and choose a 5, 10 or 20 km radius around its centre. If names are
ambiguous, select the matching place and district. Select a result or numbered
map pin to see its location; Directions opens Google Maps.

The included catalogue contains **55,760 public hospital locations** and
**557,976 populated places** across all **28 states and 8 union territories**.
It supports city, town and village names, including alternate names in Indian
scripts when present in GeoNames. Prefix matches are allowed, with exact names
and larger population centres listed first. Up to 20 matching places are offered.
Hospitals are sorted by distance; up to 200 are displayed, with the total shown
when results are truncated. Reduce the radius for fewer results.

Coverage is community maintained and incomplete. An empty result does not prove
there are no hospitals. A radius search does not list every hospital in a state
or district. Campus outlines are converted to approximate centres, which may
not be entrances. Duplicate, outdated or misclassified public listings can occur.
Contact the hospital to confirm its location and services.

The **Sample directory** tab shows existing project hospitals separately. Public
hospital listings have unknown beds and no booking button. They are not imported
into the appointment or staff database. Census expiry and all existing patient
ownership/admin permission checks continue to apply to project records.

## Local data, internet and privacy

`data/india_catalog.sqlite` is a public catalogue opened read-only, independently
of the private runtime `data/healthscout.db`. Keep the catalogue with the project.
No API key or online geocoding/hospital query service is required. City and
hospital searches work without internet while the local server is running.
SQLite indexes support name and geographic bounding-box queries; Haversine
filtering then enforces the selected radius. Each request uses its own connection.

The map background requires internet and loads standard OpenStreetMap tiles.
Leaflet is bundled locally. Tile requests reveal the displayed map area and
normal network metadata to the tile provider, but contain no patient data,
account identifiers or city search query. India Map does not request device GPS.
Directions contacts Google Maps only when clicked. External hospital/source links
open only when selected. Link schemes and phone formats are checked, and names
are rendered as text. Errors are shown separately from zero results.

Tiles use browser HTTP caching, HTTPS, visible attribution and an origin-only
referrer. No bulk tile prefetch or offline tile-download feature is provided.
For public deployment or heavy traffic, arrange an appropriate tile service and
follow its current terms. The app remains an academic prototype, with no live
national bed feed or emergency-dispatch integration.

## Sources, snapshots and licences

- City data: [GeoNames India dump](https://download.geonames.org/export/dump/IN.zip),
  25 October 2026; [schema and licence](https://download.geonames.org/export/dump/readme.txt).
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- Hospital data: © OpenStreetMap contributors, distributed by
  [Healthsites.io](https://healthsites.io/map?country=India), snapshot generated
  25 October 2026 at 03:37 UTC. [Public download](https://healthsites.io/api/public/facilities/shapefile/India/download).
  [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
- The catalogue retains source URLs, snapshot dates, counts and source SHA-256
  checksums in its `metadata` table. The snapshot date is the extract date, not a
  guarantee that each hospital was checked then, and never a bed-report timestamp.
- Source notices, full ODbL licence and Healthsites provenance are in `data/licenses/`.
  Healthsites warns that its export may contain outdated/deleted OSM objects.
- [Government of India state/UT directory](https://www.india.gov.in/directory/web-directory/state-uts).
- [OpenStreetMap copyright](https://www.openstreetmap.org/copyright) and
  [tile policy](https://operations.osmfoundation.org/policies/tiles/).
- [Leaflet 1.9.4](https://leafletjs.com/download.html), BSD-2-Clause; licence is
  included under `frontend/static/vendor/leaflet/LICENSE`.

## Rebuilding the public catalogue

The standard-library script `scripts/build_india_catalog.py` reproducibly filters
GeoNames populated places for India and recognized administrative codes. It
reads hospital-tagged points and campus polygons from the Healthsites shapefile,
keeping public names, coordinates, address, phone and website. It deliberately
omits provider bed/staff counts and all non-hospital facilities.

Download these public files into a separate scratch folder (not the submission):

1. GeoNames `IN.zip` from the link above.
2. `https://download.geonames.org/export/dump/admin2Codes.txt`.
3. Healthsites India ZIP from the public download link above.
4. `https://healthsites.io/api/public/facilities/shapefile/India/detail` as JSON;
   its `time` field identifies the extract generation time. Match it to the ZIP.

Run from the project root, adjusting the input paths and snapshot date:

```sh
python3 scripts/build_india_catalog.py \
  --geonames /path/to/IN.zip --districts /path/to/admin2Codes.txt \
  --healthsites /path/to/India.zip --metadata /path/to/India-detail.json \
  --city-snapshot 2026-10-25 --output data/india_catalog-new.sqlite
```

The script refuses to overwrite an existing file. It checks SQLite integrity and
prints counts and metadata. Check place/state coverage and sample results before
replacing the catalogue. Keep the previous catalogue as a backup, retain source
attribution, and copy the Healthsites ZIP's licence/provenance notices when the
upstream terms change. The private booking database is never a build input.
