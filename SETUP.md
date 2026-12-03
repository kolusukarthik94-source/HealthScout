# 🚀 Setup and classroom demonstration

## 🧰 Prerequisites

Python 3.12, a desktop display for Tkinter, and an internet connection for the initial pip install. The demo thereafter uses local HTML fixtures. The source contains no runtime patient database or private environment file.

## 🐧 macOS / Linux

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
python main.py
```
Open http://127.0.0.1:8000. Only copy the environment example on a new extraction; preserve an existing .env.

## 🪟 Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe main.py
```
Use the venv executable for the commands below as well. No PowerShell execution-policy change is required.

## 🖥️ Desktop client (second terminal)

Activate the same environment, then run:
```bash
python -m tkinter
python run_desktop.py
```
The first command checks the installed Tk/display. Close its sample window before opening HealthScout. The backend must remain running. For a changed backend port, pass `--server http://127.0.0.1:8765`. The desktop client stores no account credentials or patient records. Booking opens the normal browser sign-in workflow.

## 🗄️ Database and demo accounts

Default DEMO_MODE=true initializes a sample SQLite database at data/healthscout.db. The demonstration accounts are admin/admin123 and patient1/citizen123. Use only synthetic data and create separate synthetic citizen accounts to show ownership isolation. These are intentionally published demo credentials. Non-demo mode refuses sample data and known demo passwords; see README for separate configuration and admin provisioning. Do not reset an existing database to refresh a demo. Staff can update the complete census through the admin screen.

## ✅ Validation

```bash
python -m pytest tests -q
python -m compileall -q backend frontend main.py run_desktop.py scripts
python -m pip check
```
Tests use isolated temporary databases. There is no Node build, configured linter or static type checker.

## 🛠️ Troubleshooting

- Connection error in the GUI: start the backend and match its host/port in the Server field.
- No Tk window: run `python -m tkinter` in a real desktop terminal. Install the Tk component supplied by your Python/OS distributor if absent. A headless server does not provide a native desktop. The authoring sandbox’s macOS/Tk display error prevented native window verification here.
- Unknown bed counts/no ICU matches: inspect report age and source. The default freshness cutoff is 60 minutes; stale reports deliberately do not qualify.
- Booking rejected: choose a future supported slot on the selected doctor’s listed weekday. Existing pending/confirmed bookings occupy that slot.
- Sign-in lost after restart: demo mode generates a new process secret unless configured.
- Port in use: choose an unused PORT in .env and use the same URL in the GUI.
- Installation errors: use Python 3.12 and the supplied pins, not an arbitrary newer interpreter.

## 🧪 Five-minute local GUI acceptance check

1. Start both launchers and confirm the directory loads.
2. Search Rainbow, then clear the search and select a district.
3. Enable usable ICU filtering and verify each row has a positive usable ICU count.
4. Select a hospital and open its doctors/booking page.
5. Stop the backend and refresh: the GUI should report the connection failure and clear old results.
6. Restart the backend, reconnect and close the GUI cleanly.
Record the actual machine, date and outcome in docs/TEAM_AND_VIVA.md.

## 🗺️ India-wide map and public catalogue

After opening HealthScout, choose **India Map** from the navigation menu.
Keep `data/india_catalog.sqlite` with the project: city and hospital searches
use this public file locally. Map tiles and directions need internet. No API
key is required. Public listings do not supply live beds or appointments.
See `docs/INDIA_MAP.md` for sources, snapshot dates and rebuilding instructions.
