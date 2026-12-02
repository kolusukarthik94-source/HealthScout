# HealthScout 3.0 — hospital operations

Open HealthScout.app from the project folder as before. Sign in and open **Staff Portal**.
The green workspace groups work into Overview, Bed management, Appointments,
Doctors & schedules and Staff access. Sections appear only for the signed-in role.

## Roles and onboarding

A newly approved hospital owner becomes its manager. Additional staff apply using
the existing registration form; the superadministrator verifies identity and selects
receptionist (default), bed operator or manager. A self-registration form cannot grant
privileges. Managers may change/deactivate operators and receptionists in their own
hospital. Only superadministrators can grant/change manager access. A user cannot
change their own permissions. Deactivation revokes sessions immediately and blocks
sign-in; records remain for history. A manager should use this when someone leaves.

| Role | Beds | Patient appointments | Doctors/schedules | Staff access | Full backup/restore |
|---|---|---|---|---|---|
| Citizen | Public reports | Own bookings only | Public roster | No | No |
| Bed operator | Assigned hospital | Own personal bookings only | No | No | No |
| Receptionist | Public reports | Assigned hospital | No | No | No |
| Hospital manager | Assigned hospital | Assigned hospital | Assigned hospital | Operators/receptionists | No |
| Superadministrator | All hospitals | All hospitals | All hospitals | All hospitals | Yes |

## Doctors and appointments

Managers add doctors with qualification, experience, fee, working days, clinic start/end
and 15/20/30/45/60-minute slots. Only complete slots are offered. Existing doctors keep
their previous roster and four legacy times until a manager explicitly replaces it.
The schedule editor leaves replacement unchecked to protect existing schedules.
Disabling preserves old bookings. Changing hours, disabling or adding leave is blocked
when affected future pending/confirmed appointments exist; handle those first.

Patients choose a date and an actually available slot. Leave days, elapsed times,
inactive doctors and reserved slots are excluded. Slot authority is checked again
inside the database write transaction, so concurrent requests cannot take the same
slot. Fee changes detected between validation and insertion require a refresh.

Requests start **pending**, expire after `PENDING_BOOKING_MINUTES` (default 30) if not
confirmed, and then release the slot. Confirmation changes them to **confirmed**;
staff can subsequently complete or cancel them. Expired, completed and cancelled
records cannot be reactivated. Cleanup runs every 30 seconds while the server is
running, and before relevant reads/writes, including after a restart. Existing pending
requests receive a full grace period on the first upgrade. All appointment times use
Asia/Kolkata. An outpatient request does not reserve an inpatient bed.

## Bed lifecycle

For each ward: total = ready + occupied + cleaning + maintenance.

- Admit: ready → occupied.
- Discharge: occupied → cleaning. Discharge does not make a bed immediately usable.
- Cleaning complete: cleaning → ready.
- Maintenance: ready → maintenance; completion returns it to ready.

These are aggregate counters, not patient admission records or individual bed IDs.
Counts cannot become negative or exceed capacity. Actions require a fresh complete
census. A revision check prevents repeat submission or use of a stale action form.
Every action is audited with actor and before/after counts. A delta action deliberately
does **not** renew the full-census freshness timestamp: staff must reconfirm both wards
and equipment regularly. Public reports expire after the configured freshness window,
and pages refresh every 30 seconds. Small hospitals need only a browser and an assigned
staff account; they do not need an existing online database.

Manual complete census updates remain available to correct totals, ready, cleaning,
maintenance and equipment availability. Legacy non-ready counts initially count as
occupied until staff correct the census. Demo data remains visibly labelled as demo.

## Notifications

The bell/Updates link shows unread counts, refreshed every 30 seconds while visible.
Request, confirmation, cancellation, completion and expiry create private in-app
notifications for the booking owner and active assigned managers/receptionists.
Messages are written in the same transaction as the booking change. Demoted staff
lose access to hospital messages. Mark all as read affects only the current account.
No email, SMS or automatic WhatsApp messages are sent. Existing user-initiated sharing
still requires the user to decide to send. Provider setup is described in DEPLOYMENT.md.

## Backup and restore

Superadministrator → Backups & setup → Download full backup. The SQLite snapshot
includes accounts, appointments, hospital data, schedules, audit history and notifications.
Active sessions are excluded. This file contains private data and password hashes and
is **not encrypted**; keep it in an encrypted/private location, not in the submission ZIP.
The directory-only JSON export is still available but is not a full backup.

To restore, choose a full backup produced by this schema version, enter the current
superadmin password and type RESTORE. Restoration checks size (50 MB maximum), integrity,
exact trusted schema, foreign keys and an active superadministrator. Uploaded SQL is
never executed. A consistent recovery snapshot is saved in `data/backups` (or the folder
beside a configured external DB). All data replacement is one transaction, so a failed
restore rolls back. Successful restore signs everyone out. Log in using an account
from the restored backup. The pre-restore recovery copy can be restored the same way.
For a rollback drill, use a separate demo copy; never test destructive restoration on
real patient data. Automated tests perform a full round trip with synthetic records.

## Languages and demonstration

New workspace, booking controls, notifications and backup controls have English,
Telugu and Hindi labels. Existing translated discovery text remains available.
Hospital names, staff-entered content, timestamps and detailed server validation errors
retain their original language. English is the fallback for existing legacy labels.

Suggested three-person demonstration: (1) registration/role controls and beds,
(2) doctor schedule, patient request and receptionist confirmation,
(3) expiry/inbox, backup recovery, analytics and syllabus features.
