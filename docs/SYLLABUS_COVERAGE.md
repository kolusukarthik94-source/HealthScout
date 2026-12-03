# Syllabus coverage and demonstration map

All 12 syllabus categories have concrete implementations. GUI is satisfied through Tkinter; this is not a Django project. The automated suite covers the desktop API/worker layer, but the native window could not be verified in the sandbox. Check it on the demonstration machine using SETUP.md.

## 1. Control statements

- Code: `backend/app/services/schedules.py` (`def available_weekdays`).
- Implementation: if/elif/else, for and while validate day lists and wrap weekday ranges.
- Viva/demo: Reject an unsupported day or an elapsed appointment slot.

## 2. Lists, tuples, dictionaries and sets

- Code: `backend/app/services/schedules.py` (`TIME_SLOTS =`).
- Implementation: TIME_SLOTS is a dictionary; the weekday names form a tuple; available_weekdays returns a set. Hospital query results and scrape targets are lists.
- Viva/demo: Explain ordered weekday names, unique days and key-based slot lookup.

## 3. Functions and modules

- Code: `backend/app/services/booking_service.py` (`def create_booking`).
- Implementation: Shared booking functions serve both HTML forms and JSON routes. Separate modules isolate access, parsing, analysis and persistence.
- Viva/demo: Trace both booking entry points to the same validation function.

## 4. Object-oriented programming

- Code: `backend/app/models/entities.py:42` (`class BedStatus`).
- Implementation: Pydantic model inheritance, Enum roles and encapsulated services. HealthScoutDesktop inherits ttk.Frame and HealthScoutClient encapsulates HTTP.
- Viva/demo: Explain BedStatus validation and the distinction between an instance and a class.

## 5. File handling and exceptions

- Code: `backend/app/services/scraper.py:47` (`def fetch_source_html`).
- Implementation: A with-open block reads UTF-8 fixture HTML. ScrapingError/DatabaseError wrap failures. Context-managed transactions roll back and close connections.
- Viva/demo: Read a sample page, then show a missing-file test and a failed transaction test.

## 6. Regular expressions

- Code: `backend/utils/regex_patterns.py:11` (`class RegExCleaner`).
- Implementation: Compiled patterns parse bed counts, fees and contacts. Booking normalization uses fullmatch to validate a whole phone number.
- Viva/demo: Contrast an explicit zero bed count with an unrecognized value (None).

## 7. Multithreading

- Code: `backend/app/services/scraper.py:158` (`def run_concurrent_scraping`).
- Implementation: ThreadPoolExecutor and as_completed run independent source fetches. Desktop workers put results on a Queue for main-thread widget updates.
- Viva/demo: Run test_concurrent_scraping and test_background_tasks_return_values_and_exceptions.

## 8. SQL database operations

- Code: `backend/app/models/database.py:30` (`class DatabaseManager`).
- Implementation: SQLite CREATE/SELECT/INSERT/UPDATE, joins, foreign keys, parameter binding, transactions, uniqueness and capacity triggers.
- Viva/demo: Create a synthetic booking, confirm it, then reject a conflicting slot.

## 9. NumPy and Pandas

- Code: `backend/app/services/analyzer.py:15` (`class AnalyticsEngine`).
- Implementation: read_sql_query, fillna, groupby, agg and pivot_table process stored reports. NumPy computes vectorized distances and occupancy percentages.
- Viva/demo: Compare district totals with individual hospital rows and explain the zero-capacity branch.

## 10. Matplotlib and Seaborn

- Code: `backend/app/services/visualizer.py:35` (`class VisualizerEngine`).
- Implementation: Matplotlib figures, pie/line plots and Seaborn heatmap/barplot render four PNG charts. A lock serializes shared plotting state.
- Viva/demo: Open /analytics and identify each library’s role in a heatmap.

## 11. GUI or Django

- Code: `frontend/desktop/app.py:8` (`class HealthScoutDesktop`).
- Implementation: A Tkinter desktop GUI uses frames, widgets, events, table rows and after polling. FastAPI remains the web backend; Django is not used.
- Viva/demo: Start python main.py, then python run_desktop.py. Native window needs local display verification.

## 12. Web scraping

- Code: `backend/app/services/scraper.py:79` (`def parse_hospital_data`).
- Implementation: BeautifulSoup extracts HTML text and regex normalizes it. Local fixture targets make the demo repeatable; HTTP fetching supports configured targets.
- Viva/demo: Superadmin triggers three local HTML imports and reviews success/partial/failure outcomes.

## Evidence and academic responsibility

See the validation logs in REVIEW/ for checks actually executed. See TEAM_AND_VIVA.md for a proposed three-member allocation and a record to complete after each member contributes. This document maps code coverage; it does not certify attendance, contribution or the faculty’s grading decision.

## Operations extension (3.0)

The new workspace provides additional examples: dictionaries/sets/functions in
`schedules.py`, role enums and model validation, SQL transactions and audit tables
in `hospital_operations.py`, file validation and recovery in `backup_service.py`,
and a periodic expiry worker using asyncio.to_thread. The original Tkinter GUI,
NumPy/Pandas analytics, Matplotlib/Seaborn charts and scraping demonstrations remain.
