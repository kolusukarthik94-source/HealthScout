# 🏥 HealthScout — Python academic project

[![CI](https://github.com/kolusukarthik94-source/HealthScout/actions/workflows/ci.yml/badge.svg)](https://github.com/kolusukarthik94-source/HealthScout/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)](https://www.python.org/downloads/release/python-3120/)

HealthScout demonstrates hospital discovery, reported bed availability, appointment requests and reporting with FastAPI, SQLite and a browser interface. This version fixes patient-record access, staff permissions and bed-data handling, plus the booking and interface defects documented in the [repair report](REVIEW/HealthScout_Bug_Report.txt).

**The default mode is a local demonstration.** Hospital records, doctors, fees and counts are samples. Use synthetic patient details only. No booking reserves a place in a real hospital, and no SMS or WhatsApp provider sends notifications.

Opening the project now shows sign-in when you have no active session. Choose **Patient / Visitor** to sign in and reach the home page, or **Admin / Staff** for the approved staff workspace. The interface now uses chromium-red gradients and silver accents, with hover, click and entrance effects that respect reduced-motion preferences. See [where the displayed information comes from](docs/DYNAMIC_WORKFLOW_GUIDE.txt).

Name, email and phone fields now have consistent form and server checks. Emergency location searches calculate and open distance/time results as soon as the browser supplies coordinates. Contact rules live in `backend/utils/contact_validation.py`; permissions and estimate limitations are in the [GPS and voice test guide](docs/GPS_VOICE_TEST_GUIDE.md).

## 📸 Screenshots

Captured from the local demonstration with synthetic data.

| | |
| --- | --- |
| **Home**<br>![HealthScout home](docs/screenshots/02-home.png) | **Doctors & bed reports**<br>![Doctors and hospital directory](docs/screenshots/03-doctors-and-beds.png) |
| **Hospital details and booking**<br>![Hospital details and booking](docs/screenshots/04-hospital-details.png) | **India Map search**<br>![India Map search near Hyderabad](docs/screenshots/05-india-map.png) |
| **Emergency nearby search**<br>![Emergency nearby hospital search](docs/screenshots/06-emergency.png) | **My bookings**<br>![My bookings and pending request](docs/screenshots/07-my-bookings.png) |
| **Live hospital reports**<br>![Live hospital reports](docs/screenshots/08-live-reports.png) | **Staff workspace**<br>![Hospital staff workspace](docs/screenshots/10-staff-workspace.png) |
| **Patient / visitor sign-in**<br>![Patient and visitor sign-in](docs/screenshots/01-sign-in.png) | **MediMitra guide**<br>![MediMitra voice and text guide](docs/screenshots/09-medimitra.png) |

## 🗺️ India Map and nationwide search

Open **India Map** from the home page or navigation. Select any of India's 28
states or 8 union territories (or All India), enter a city/town, and search within
5, 10 or 20 km of its centre. If names match multiple places, choose the correct
city. Pins and result cards stay linked; each result offers a source link and
directions. The existing project directory is available as a separate map view.

Public hospital locations are bundled from Healthsites.io / OpenStreetMap, and
cities, towns and villages from GeoNames. Searches run against a separate public
SQLite catalogue on this computer; no paid API key is needed. Map tiles and
external directions need internet. Coverage varies and is not a complete or live
national hospital register. **Public locations have unknown bed counts and cannot
be booked through the sample appointment system.** Each search shows the dataset
snapshot date. Real nationwide bed availability requires participating hospitals
or another verified reporting feed.

India Map does not send city queries, patient records or device GPS to a geocoding
service. It loads only the viewed map tiles from OpenStreetMap. Read
`docs/INDIA_MAP.md` for sources, licences and catalogue rebuild instructions.

## 🚀 Start the local demo

Tested with Python **3.12.14**; `requirements.txt` pins the tested dependency versions. Install Python 3.12 and open a terminal in the extracted folder containing `main.py`.

macOS / Linux:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
python main.py
```

Windows PowerShell, without requiring activation:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe main.py
```

Open [HealthScout](http://127.0.0.1:8000), or [API documentation](http://127.0.0.1:8000/docs). Stop the server with Ctrl+C. The archive excludes runtime databases, logs, environments and caches. On first start, demo mode creates `data/healthscout.db` and seeds sample records; logs are created under `logs/`.

| Demo role | Username | Password |
| --- | --- | --- |
| Administrator | `admin` | `admin123` |
| Citizen | `patient1` | `citizen123` |

These accounts are shared demonstration accounts, not private accounts for real patients. Register separate synthetic citizen accounts when demonstrating ownership checks. New registrations require a password of at least 12 characters.

## ✅ Try the corrected workflow

1. Browse **Doctors & Beds**, then select a hospital to view its report. Reports also require hospital selection before showing counts or charts. Sample counts are hidden unless explicitly enabled for a demonstration; old or missing reports show unknown availability.
2. Sign in as a citizen, choose a doctor, and request a future supported slot on that doctor's available weekday.
3. The request starts **pending**. **My Bookings** shows only records owned by the signed-in account. A phone filter only narrows those records.
4. Sign in as staff to confirm or cancel a pending request, then complete or cancel a confirmed request. Terminal statuses cannot be changed.
5. Open the appointment record to print it or deliberately prepare a WhatsApp message. Sharing a protected link does not give its recipient access; an authorized account is still required.

Only one pending/confirmed appointment is permitted per doctor, date and slot. Legacy slots start at 10:00, 12:00, 15:00 and 18:00 in `APP_TIMEZONE`; managers can publish custom schedules. The server checks dates, start times, weekday schedules and doctor-hospital membership. The fee is saved at booking time.

## 🔐 Access and data rules

| Area | Access |
| --- | --- |
| Hospital directory and aggregate reports | Public |
| Booking, private slips, cancellation and latest booking | Signed-in owner, or authorized staff where applicable |
| Bed updates and hospital appointment management | Assigned hospital staff; superadministrators across hospitals |
| Patient CSV export | Staff, restricted to their permitted hospital scope |
| Scraper dispatch, scrape logs, settings and directory export | Superadministrator |

Bed updates enforce `0 <= available <= total`. Explicit zero counts are saved; unrecognized scrape values do not become zero. Partial count updates retain the previous report timestamp until both count types are reported. Emergency search requires recent, positive ICU availability and every selected equipment requirement; it returns no matches rather than discarding filters. Unknown sources are excluded in every mode; sample sources are allowed only in demo mode.

## ⚠️ What is simulated or limited

- The default scraper imports **three local sample pages**. No live hospital feed is configured. Public hospital detail reports refresh every 30 seconds, and the selected hospital’s Reports page refreshes every 15 seconds; staff still enter the observations. Sample imports are disabled outside demo mode.
- Reports show recorded data for the selected hospital only. History needs at least two saved updates; the old fixed-rate forecast has been removed from the Reports screen. Legacy scenario helpers remain solely as illustrative academic examples.
- Notifications are simulated. WhatsApp buttons prepare a message for the user to send; they do not send automatically. Set `PUBLIC_BASE_URL` to a reachable origin before sharing links between devices.
- QR codes contain informational booking details and status. They are not cryptographic proof of a real hospital appointment; status can change after printing.
- Offline support caches only public static assets and a neutral offline shell. Private records and current availability require a connection.
- Distance is straight-line Haversine distance. Travel-time estimates do not incorporate roads, traffic or ambulance dispatch.
- The directory JSON export excludes accounts, appointments and logs. It is **not a complete backup**, and there is no restore command.

## ⚙️ Configuration

Copy `.env.example` to `.env` and edit it; keep `.env` private.

| Setting | Default / purpose |
| --- | --- |
| `DEMO_MODE` | `true`; enables sample seeding and sample imports |
| `DB_FILENAME` | `healthscout.db`, under `data/` |
| `APP_TIMEZONE` | `Asia/Kolkata`; booking date/time validation |
| `BED_MAX_AGE_MINUTES` | `60`; emergency-report freshness cutoff |
| `PUBLIC_BASE_URL` | `http://127.0.0.1:8000`; link origin, local to this device |
| `SECRET_KEY` | Empty in demo: generated per process; restarting signs users out |
| `COOKIE_SECURE` | `false` in the demo example; use `true` with HTTPS |

For a non-demo configuration, use a **new empty database**, set `DEMO_MODE=false`, set a unique random `SECRET_KEY` of at least 32 characters, set `COOKIE_SECURE=true`, and configure `PUBLIC_BASE_URL` to your HTTPS origin. Generate a secret with `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Do not use the built-in development server as a public deployment setup. Non-demo startup refuses a database containing sample records or known demo credentials. Switching the flag does not convert a demonstration database into an operational one.

No sample data/accounts are created in a new non-demo database. Create an administrator with the interactive command below; its password is entered privately, not passed on the command line:

```bash
python scripts/create_admin.py --username owner --email owner@example.com --full-name "Site Owner" --role superadmin
```

For assigned staff, use `--role hospital_admin --hospital-id 1` with an existing hospital ID. Real operation additionally needs verified hospital data provisioning, live integrations, HTTPS hosting and operational review; these configuration switches do not supply them.

## 🧪 Run tests

```bash
python -m pytest tests/ -q
```

On Windows without activation, use `.\.venv\Scripts\python.exe -m pytest tests/ -q`. Fixtures create temporary databases before application imports and restore baseline data between tests. Coverage includes ownership, roles, session revocation, input validation, slot conflicts, bed constraints/freshness, zero scrapes, parsers and rendered-page regressions.

See [architecture](docs/ARCHITECTURE.md) for module boundaries and [repair notes](REVIEW/HealthScout_Bug_Report.txt) before reusing an older database.

## 🖥️ Desktop GUI and syllabus coverage

The existing web application is retained, with a Tkinter desktop client added for the syllabus’s **GUI or Django** alternative. This project uses GUI through Tkinter and does not use Django.

Start the backend with `python main.py`. In another desktop terminal with the same environment, run `python -m tkinter` to check Tk, then `python run_desktop.py`. The GUI browses the public hospital API, filters district/name/usable ICU, and opens protected appointment requests in the browser. For a different port use `python run_desktop.py --server http://127.0.0.1:8765`. Tkinter comes from the Python/OS installation, not pip.

The web frontend is served by FastAPI. No npm install or frontend build is needed. Source is under `backend/` and `frontend/`; `data/`, `.env` and `logs/` remain at the root.

- [Full setup and troubleshooting](SETUP.md)
- [All 12 syllabus categories with code anchors](docs/SYLLABUS_COVERAGE.md)
- [Architecture and actual directory structure](docs/ARCHITECTURE.md)
- [API contract](docs/API.md)
- [Team participation, demonstration and viva guide](docs/TEAM_AND_VIVA.md)
- [Executed verification and limitations](docs/FINAL_REPORT.md)
- [Final engineering audit, sections A–J](docs/FINAL_REPORT.md)

There is no separate production build artifact for this Python/Jinja application. `python -m compileall -q backend frontend main.py run_desktop.py scripts` checks Python syntax, and `python -m pytest tests -q` runs regressions. Formatting, import-order, lint and type-check settings live in `pyproject.toml`, with optional pre-commit hooks in `.pre-commit-config.yaml`. Production readiness requires the additional operational work described above.


## 🏥 Hospital registration and staff reporting

Open **Hospital registration & staff access** in the footer or on the sign-in page.
Create a personal account, then register a hospital or request access to an existing
hospital. A superadmin reviews the application before staff permissions are granted.
Approved staff use the same sign-in page and can update only their assigned hospital.
See [the hospital and staff guide](docs/HOSPITAL_STAFF_GUIDE.md) for the full demonstration.

Hospital reports, directory results,
hospital bed details, emergency results and the project directory on India Map
refresh every 30 seconds while the page is visible. Staff and booking forms are not
reloaded. The nationwide public map remains a location directory without bed feeds.


## 🔎 Search HealthScout

Use the main **Search HealthScout** bar on Home. Search a registered
hospital name or code, doctor name, specialty, district, city/address or state.
Words can be combined, for example **Cardiology Hyderabad** or **Apollo Hyderabad**.
Results use the existing Doctors & Beds directory, with its district, specialty,
ICU availability and sorting controls. Automatic bed refresh keeps the entered
search and filters intact.

For a city such as **Chennai**, matching city links open India Map with the city
and state selected and start its public-location search. These nationwide listings
still have unknown bed availability until a hospital participates and reports.
Search never includes private patient records, account emails or applications.

## 📊 Hospital operations workspace (3.0)

Staff Portal now includes bed lifecycle actions, separate bed-operator/receptionist/
manager access, editable doctor schedules and leave, available appointment slots,
30-minute pending-request expiry, private in-app notifications, and full database
backup/restore for superadministrators. The chromium-red responsive UI includes English,
Telugu and Hindi controls for these workflows. Open **HealthScout.app** as before.

See [Operations guide](docs/OPERATIONS_GUIDE.md) for the demonstration workflow and
[Deployment preparation](docs/DEPLOYMENT.md) for the optional Docker setup. Hosting
and email/SMS are not connected; all current notifications stay inside the app.

## 🎨 Home and workspace design

Home and the admin/staff portal share the sign-in page's bundled Manrope and
DM Sans fonts, chromium-red accents, gentle entrance motion, hover feedback and
visible keyboard focus. Home has one main search, four shortcuts and compact help.
The staff workspace emphasizes the selected hospital, report source and daily
actions. Bed reports remain dependent on hospital selection and staff reporting.
Motion respects the device's reduced-motion setting. See
[design verification](docs/DESIGN_VISUAL_CHECKS.txt) for checks and limitations.

Hospital details, the consultation form, My Bookings, the appointment pass and
Reports now share the same design. See [design verification](docs/DESIGN_VISUAL_CHECKS.txt)
for the preserved workflows, dynamic-data behavior and browser checks.

India Map and Emergency now use the same fonts, chromium-red styling and motion.
Map search, selected pins, location controls and contact cards are simplified for
desktop and mobile. See [design verification](docs/DESIGN_VISUAL_CHECKS.txt).

## 🎙️ MediMitra voice guide and hospital access

Choose **MediMitra** for page guidance, typed questions, speech-to-text input and
text-to-speech replies. The app guide covers hospital search, bookings, reports,
emergency search and hospital/staff onboarding in English, Telugu and Hindi.
Ask “MediMitra, how do I book an appointment?” by typing or tapping **Talk**.
Short replies can be read aloud; **Listen** replays them and **Stop audio** stops
playback. Its smiling medical mascot uses gentle, reduced-motion-aware effects.
It uses reviewed local guidance, not a medical or general-purpose AI model.
Browser voice support, microphone permission and suitable language voices are
required; typing remains available. Live microphone recognition and audible
replies were verified in Chrome on this Mac; the in-app browser returned a
speech-service connection error. No chat history is saved by HealthScout.

Hospital registration and staff sign-in now share the same fonts, colours and
interaction styles. See [MediMitra usage and verification](docs/VOICE_ASSISTANT_GUIDE.txt)
for the demonstration flow, privacy behavior and browser limitations.

MediMitra now greets you, prefers a female voice and returns hospital cards for
requests such as “find me some hospitals nearby Chennai”. **Use my live location**
is available on Home and in chat. Locations come from the bundled public
catalogue; current beds are not inferred from those listings.

MediMitra uses one gentle female default, preferring Google UK English Female
in Chrome. The voice picker is removed. This is not Apple Siri’s voice. “Show more hospitals” expands current results, and explicit
“Open reports” / “Open my bookings” commands open the requested page. Live GPS
was verified in Chrome; coordinates are not stored.

## 🤝 Contributing

Contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for setup, test and pull-request steps, [CODE_OF_CONDUCT.md](.github/CODE_OF_CONDUCT.md) for community expectations, and [CHANGELOG.md](CHANGELOG.md) for recent changes. CI runs the test suite, a syntax check and a dependency security audit on every push and pull request to `main`.

## 📄 License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.
