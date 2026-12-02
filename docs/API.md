# API contract

The browser and Tkinter client use the same FastAPI process. Prefix: `/api/v1`. Interactive schemas: `/docs`; complete generated contract: [openapi.json](openapi.json). Cookies carry sessions; no bearer-token API is implemented.

| Method and endpoint | Inputs | Response | Access |
| --- | --- | --- | --- |
| `GET /api/v1/emergency` | lat, lon, district, limit, oxygen_only, ventilator_only | JSON | Public |
| `GET /api/v1/hospitals` | district, specialty, only_icu, q | Hospital array with doctors and bed status | Public |
| `GET /api/v1/hospitals/{hospital_id}` | hospital_id (required) | Hospital object | Public |
| `POST /api/v1/hospitals/{hospital_id}/beds` | hospital_id (required) JSON: BedUpdateRequest | JSON | Assigned hospital staff or superadmin |
| `GET /api/v1/analytics/kpis` | None | JSON | Public |
| `GET /api/v1/analytics/districts` | None | JSON | Public |
| `GET /api/v1/analytics/specialties` | None | JSON | Public |
| `POST /api/v1/scrape/trigger` | None | JSON | Superadmin |
| `GET /api/v1/scrape/logs` | limit | JSON | Superadmin |
| `POST /api/v1/appointments` |  JSON: AppointmentCreateRequest | Appointment object (pending) | Signed-in citizen/staff (owner taken from session) |
| `GET /api/v1/export/appointments/csv` | None | CSV, XLSX or PDF download according to endpoint | Staff, restricted to hospital scope |
| `GET /api/v1/export/csv` | None | CSV, XLSX or PDF download according to endpoint | Public |
| `GET /api/v1/export/excel` | None | CSV, XLSX or PDF download according to endpoint | Public |
| `GET /api/v1/export/pdf` | None | CSV, XLSX or PDF download according to endpoint | Public |
| `GET /api/v1/appointments/latest` | None | active=false, or flat active booking object | Signed-in owner |

## Request bodies

`AppointmentCreateRequest`: hospital_id, doctor_id, patient_name, patient_phone, appointment_date (YYYY-MM-DD), time_slot, reason; patient_email is optional. The server supplies user_id and the fee. Supported slot labels are 10:00 AM - 11:00 AM, 12:00 PM - 01:00 PM, 03:00 PM - 04:00 PM and 06:00 PM - 07:00 PM. Dates/slots must be future and match the doctor’s roster.

`BedUpdateRequest`: any of available_icu_beds, available_general_beds, total_icu_beds, total_general_beds, oxygen_available, ventilator_available. Counts must be integers at least zero, with available <= total. At least one value is required. Complete census updates refresh report time; partial updates retain it.

A hospital bed_status includes counts, equipment booleans, last_updated, data_source, is_fresh and is_usable. Clients should use is_usable before presenting counts as current. Public aggregate endpoints describe stored reports and can include stale observations.

## Authentication and browser form routes

| Route | Behavior |
| --- | --- |
| `GET/POST /login` | Render sign-in / submit username and password as form data. Success sets HttpOnly cookie and redirects 303. |
| `GET/POST /register` | Citizen registration form; no self-service staff role grant. |
| `POST /logout` | Revoke server session and clear cookie. |
| `GET /my-bookings` | Owner-scoped booking page. Optional phone filter only narrows owner records. |
| `POST /appointments` | Same validation as JSON booking, using form fields. |
| `GET /appointments/{id}/slip` | Owner or authorized staff can view. |
| `POST /appointments/{id}/cancel` | Authorized owner/staff cancellation with state validation. |
| `GET /admin` | Staff dashboard, scoped to assignment. |
| `POST /admin/update-beds` | Staff census update form. |
| `POST /admin/appointments/{id}/status` | Staff confirmation, completion or cancellation, subject to allowed transitions. |
| `POST /admin/trigger-scrape` | Superadmin local-demo/source dispatch. |
| `GET /settings`, `GET /settings/backup-json` | Superadmin settings and directory-only JSON export. |

## Errors and integration

API authentication failures return 401; insufficient role/scope returns 403. Missing resources return 404, invalid fields or booking values return 422, and disallowed state transitions return 409. Protected HTML navigation may redirect to sign-in instead of returning JSON 401. Pydantic validation errors have structured detail arrays; application errors generally use a detail string.

Cross-origin browser writes are rejected. Dynamic responses use Cache-Control: no-store. Use the same host/protocol in the browser and deployment configuration. There is no permissive CORS configuration or second frontend port to synchronize.

The desktop client performs only public directory GETs. Account credentials and protected write flows stay in the web session.


## Hospital onboarding (HTML routes)

- `GET /hospital-registration`: public entry point; signed-in applicants see only their own applications.
- `POST /hospital-registration`: citizen session required; submits a hospital or staff-access application without changing permissions.
- `GET /admin/registrations`: superadmin-only application review.
- `POST /admin/registrations/{id}/review`: superadmin-only approval/rejection with review note; approval also requires explicit identity/authority verification.
- Existing `POST /login` serves citizens and approved hospital staff. The server selects the destination from the stored role.
- Existing bed write routes add an aggregate census audit record; the acting user is obtained from the authenticated session, never from a supplied user ID.

Public browser refresh performs uncached anonymous GET requests to existing public page routes. Only marked availability sections are updated. Hospital-detail polling excludes private booking-confirmation query parameters. Patient pages and staff forms are not polled or replaced.


## Public directory search

`GET /routine?q=Cardiology%20Hyderabad` and `GET /api/v1/hospitals?q=Cardiology%20Hyderabad`
search public hospital name, code, address, district, state, doctor name and specialty.
Each whitespace-separated word must match a public field on the hospital/doctor
join. ASCII matching is case-insensitive, queries are limited to 100 characters,
and SQL LIKE wildcards (`%`, `_`, `\`) are treated literally. Existing district,
specialty and recent-open-ICU filters continue to apply. No patient, user or
application tables participate in the search query.

HTML results also show up to five matching cities from the local public catalogue.
City links use `GET /map?city=Chennai&state=Tamil+Nadu`; the map prefills its controls
and performs the same validated city/hospital lookup as a manual map search.
A missing public catalogue does not disable registered-hospital search.

## Operations additions

- `GET /api/v1/doctors/{id}/slots?date=YYYY-MM-DD`: public available slot labels,
  date and timezone only; reserved patient information is never returned.
- `GET /api/v1/notifications`: signed-in user's scoped notifications and unread count.
- `POST /notifications/read`: mark the current user's notifications read.
- `/admin/workspace?hospital_id={id}&tab=overview|beds|appointments|doctors|team`:
  hospital- and role-scoped dashboard. POST actions `/admin/workspace/doctors`,
  `/leave`, `/beds`, `/team` use form validation and transactional permission checks.
- Bed updates accept optional `cleaning_icu_beds`, `cleaning_general_beds`,
  `maintenance_icu_beds`, `maintenance_general_beds`; categories must fit capacity.
- `GET /settings/backup-database`: superadmin-only full SQLite snapshot (no sessions).
- `POST /settings/restore-database`: multipart full backup, current password and
  confirmation=`RESTORE`; exact schema/integrity checks, recovery copy, atomic replace.
- Appointment status now includes `expired`, with an optional `expires_at` epoch time.

Bed operators may update assigned hospital beds but may not read/export patient lists.
Receptionists may manage assigned hospital appointments but may not update beds.
Managers control both plus doctors and limited staff management. Superadmins control
hospital approval, manager access, full backups and restoration.
