# HealthScout architecture

## Request flow

Browser forms and the JSON API enter `backend/main.py` and `backend/app/api/routes.py`. Protected routes use `backend/app/services/access.py` to verify the session and enforce account ownership, staff roles and assigned hospital scope. Public directory and aggregate reports do not expose appointment records.

`auth_service.py` verifies passwords, persists/revokes sessions and reads current account permissions from the database. `backend/utils/security.py` uses scrypt password hashes and signed, versioned session tokens with unpredictable identifiers. The server stores token digests. Cookie settings and cross-origin browser-write checks apply to session-based requests.

Both appointment entry points call `booking_service.py` for shared normalization and validation. The database transaction then reserves the slot and snapshots the consultation fee. Status changes follow pending → confirmed/cancelled, then confirmed → completed/cancelled. Completed and cancelled records are terminal.

## Storage and services

| Module | Responsibility |
| --- | --- |
| `backend/app/models/database.py` | SQLite transactions, foreign keys, migrations, session storage, capacity/slot guards and scoped queries |
| `backend/app/models/entities.py` | Typed entities, capacity validation, source eligibility and report freshness |
| `backend/app/services/haversine.py` | Equipment/freshness filtering and vectorized distance ranking |
| `backend/app/services/scraper.py` | Concurrent source extraction, explicit source labeling and audit records |
| `backend/utils/regex_patterns.py` | Optional bed-count parsing, complete monetary tokens and contact normalization |
| `backend/app/services/analyzer.py` | Stored-data aggregations and illustrative occupancy scenario |
| `backend/app/services/visualizer.py` | Server-rendered chart images |
| `backend/app/services/export_service.py` | Hospital reports, staff-scoped appointment CSV and informational QR generation |
| `backend/app/services/notification_service.py` | Explicit simulations and manually used sharing links |

Hospitals have bed status and doctors; appointments reference a hospital, doctor and owner. Each appointment snapshots its fee. Users can have an assigned hospital; sessions reference a current user. Scrape logs record extraction outcomes. Capacity and active-slot guards exist in the database as well as application checks.

## Browser boundary

Jinja templates escape text. Booking controls read HTML data attributes rather than interpolate names into JavaScript. Patient bookings are fetched from the authorized server session without localStorage persistence. Dynamic responses use no-store caching. The root-scoped service worker caches only an allowlist of static files and a public offline page; it never caches patient records or availability pages.

## Educational scope

The project demonstrates Python modules, classes, enums, exceptions, regular expressions, concurrent I/O, relational SQL, NumPy geometry, Pandas grouping, charting and web forms. Sample scraping, notification simulation and the fixed-rate scenario are labeled demonstrations. Live integrations and a trained forecasting system are outside the implemented scope.

## Frontend and launchers

`frontend/templates/` contains Jinja HTML and `frontend/static/` holds CSS, JavaScript and offline assets. FastAPI serves both from one origin; no Node build step or separate web frontend server is needed. `main.py` is a compatibility launcher for `backend.main:app`.

`frontend/desktop/app.py` implements Tkinter frames, controls, a Treeview hospital directory and event handling. `api_client.py` uses HTTP GET to `/api/v1/hospitals` with query parameters. A ThreadPoolExecutor does network I/O and places results on a Queue. `after()` polls that queue on the Tk main thread; workers never touch widgets. Protected bookings open in the browser, where the existing session and server permissions apply.

## Schema and existing data

Schema creation and additive compatibility migrations remain in `DatabaseManager._init_database` in `backend/app/models/database.py`. This is the single schema authority, not a separate migration framework. The move keeps `data/`, `.env` and `logs/` relative to the project root. No existing user database was deleted or reset.

## Directory structure

```text
HealthScout-corrected/
  main.py                 # backend compatibility launcher
  run_desktop.py          # Tkinter launcher
  backend/
    config.py             # root-relative configuration
    main.py               # HTML routes, session cookies, middleware
    app/api/routes.py     # JSON routes and request schemas
    app/models/           # domain models and SQLite schema/queries
    app/services/         # shared application logic
    utils/                # security, logging, regex, exceptions
  frontend/
    templates/            # Jinja web pages
    static/               # CSS, JS and public offline shell
    desktop/              # Tkinter UI, HTTP client and worker queue
  data/mock_portals/      # three synthetic HTML source fixtures
  scripts/create_admin.py
  tests/
  docs/
  requirements.txt
  .env.example
  SETUP.md
  README.md
```
