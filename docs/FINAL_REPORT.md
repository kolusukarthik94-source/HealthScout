# Final engineering report

## A. Project summary
HealthScout is a Python educational hospital directory with reported beds, appointment requests, staff management, concurrent HTML parsing and analytics. FastAPI serves the Jinja browser frontend and HTTP API; Tkinter supplies the desktop GUI alternative. SQLite holds relational data, Pandas/NumPy analyze it, and Matplotlib/Seaborn render charts.

## B. Final directory structure
See the actual tree and responsibilities in ARCHITECTURE.md. Server code is in backend/, templates/static files and Tkinter code are in frontend/. main.py and run_desktop.py are launchers. Existing runtime paths remain at the root.

## C. Important file changes
- main.py implementation moved to backend/main.py; the root file remains a compatible launcher.
- config.py, app/ and utils/ moved under backend/; imports, test patch targets and script imports were updated.
- ui/ moved to frontend/; configured template/static paths were updated without changing browser URLs.
- frontend/desktop/api_client.py and app.py add the Tkinter GUI, public HTTP client and worker queue.
- run_desktop.py launches the desktop client. tests/test_desktop.py adds contract/error/concurrency regressions.
- README, SETUP, architecture, API/OpenAPI, syllabus map, validation and team/viva documents describe the actual implementation.
- The original corrected ZIP is retained as a backup. No original source file or fixture was silently discarded.

## D. Bugs fixed and preserved repairs
This revision fixed stale import and monkeypatch targets caused by restructuring, validated desktop server addresses and response schemas, preserved explicit zero bed counts in desktop display, cleared obsolete results on failed refresh, and moved network operations off the Tk thread. The previous repairs remain covered: owner-scoped patient data, hospital-scoped staff writes, revocable sessions, capacity constraints, freshness/source eligibility, atomic slot conflicts, shared booking validation, safe apostrophe handling and private-response caching rules. See REVIEW/HealthScout_Bug_Report.txt for the earlier defect details.

## E. Frontend status
The existing web frontend runs on the backend origin with no compilation step. Browser search and detail navigation were exercised. The desktop API and worker layer pass tests; native Tk display initialization failed in the sandbox, so visual/button acceptance remains for the local desktop.

## F. Backend status
The server started on a loopback port. Real HTTP requests exercised public resources, authentication, appointment creation, protected slips, confirmation, bed-write rejection and export generation. SQLite schema creation, transactions and source/data rules pass automated regressions.

## G. Test results
157 tests passed, with one dependency deprecation warning. Python compileall passed. All 48 pinned packages and their applicable dependencies matched the test environment. The test environment lacks pip; a metadata-based dependency check substituted for pip check. These results represent the historical validation baseline. To verify the current implementation, rerun the documented test commands in SETUP.md.

## H. How to run
Follow SETUP.md. Create a Python 3.12 virtual environment, install requirements.txt and copy .env.example for a new extraction. Run python main.py, then open http://127.0.0.1:8000. In a second terminal run python -m tkinter, then python run_desktop.py. Run python -m pytest tests -q for validation.

## I. Remaining issues and limits
Native Tk GUI acceptance is pending on the demo machine. The project uses sample hospital information/local scraping, simulated notifications, straight-line distance estimates and an illustrative occupancy scenario. It does not book real hospital capacity or provide medical triage. No live hospital feed, provider messaging, full database restore, production deployment or mobile/offline acceptance has been validated. Student/college details and actual contribution records still need completion.

## J. Final assessment
The web/API project is ready for local educational development and a synthetic-data demonstration based on the recorded checks. All syllabus topics have code implementations, with GUI implemented through Tkinter. Complete the local native GUI checklist and three-member rehearsal before submission. The project is not ready for real patient operations or public production use without separate integration, security and operational work.


## Operations release 3.0 (2026-10-26)

Added a responsive hospital workspace, role-specific staff permissions, editable doctor
schedules and leave, date-specific slot availability, pending expiry, private in-app
notifications, aggregate bed lifecycle actions and full backup/restore. See
OPERATIONS_GUIDE.md and DEPLOYMENT.md for application behavior, configuration and verification instructions.
Hosting and email/SMS remain unconnected; no automatic external messages are sent.

## MediMitra voice navigation extension — October 2026

MediMitra adds a medical-themed application guide on the shared web layout. A local,
curated intent module explains hospital discovery, selected-hospital reports,
booking requests, emergency location search and staff onboarding. English, Telugu
and Hindi guidance is available. Browser SpeechRecognition provides STT and
speechSynthesis provides TTS, with explicit microphone controls, cancellation,
error handling and typed fallback. This is rule-based navigation assistance, not
a trained medical model, diagnosis service or source of live hospital data.

The assistant cannot submit or modify records, read private patient fields, or
automatically navigate based on speech. HealthScout saves no recordings or chat
history; browser speech services may process audio or spoken text. Real speech
recognition depends on browser/service support, internet where required and user
permission. Hospital registration and staff login also use the shared responsive
design, while retaining approval and role checks. See `VOICE_ASSISTANT_GUIDE.txt`
for test evidence and a viva demonstration sequence.

MediMitra recognises its name at the start of a question and supports simple
follow-up guidance. A compact animated medical mascot opens the chat. TTS waits
for voices to load and uses actual playback start/end events for status, with
timeouts and cancellation. STT reports listening only after audio capture begins,
and delivers a final transcript even if the browser omits its end event. Automated
speech lifecycle tests pass. A real microphone test in Chrome recognised hospital
search requests, and the user confirmed hearing the spoken reply clearly. The
in-app browser instead returned a speech-service connection error. The live
test also prompted support for “hospitals nearby Vijayawada”, preserving the
city in the map link without implying live bed availability.

The assistant now performs explicit city and one-shot GPS searches against the
read-only public catalogue. Exact cities load results directly; ambiguous names
require a city choice. Hospital cards include distances, directions and sources.
A POST endpoint accepts transient coordinates without placing them in URLs or
saving them. Greeting playback and named female-voice preference are configurable;
spoken result summaries are brief while hospital details remain in cards.

Live GPS was verified in Chrome with nearby hospital results. Female-only voice
selection prefers Google UK English Female with a lighter pitch and gentle pace.
Explicit navigation commands and “show more” operate on current application
context; no record mutations occur through voice.
