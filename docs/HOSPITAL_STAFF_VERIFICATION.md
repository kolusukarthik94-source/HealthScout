# Hospital and staff verification — 5 November 2026

## What is implemented

- Hospital applicants still submit an application; coordinates are entered by the reviewer.
- Approval now requires an official registry HTTPS URL (.gov.in / .nic.in), hospital registration number, recorded management-authorization evidence, and reviewer confirmation. The superadmin checks the hospital name, address and registration against the actual official record. Merely being listed in HFR (possibly self-declared) is not sufficient.
- Existing hospitals need the same evidence at **Staff access → Hospital verification & staff list** before roster enrollment opens. Existing directory records and existing staff permissions are preserved; directory identity flags do not bypass this new verification gate.
- This is a manual official-source review workflow. It does not query a government API, authenticate an uploaded document, or independently prove employment. API verification needs authorized registry access and documented provider integration. Do not claim automated government verification in the presentation.
- First managers must be authorized via evidence reviewed by the platform superadmin. A person cannot upload their own trusted roster to establish their initial authority. Use official authorization records or independently authenticated institutional correspondence as evidence; a self-written assertion is not sufficient.
- A verified hospital manager or superadmin uploads a private UTF-8 CSV, at most 100 KB/500 rows, in exactly this column order:

    employee_id,full_name,email,role
    EMP001,Example Staff,person@hospital.example,receptionist
    EMP002,Another Staff,another@hospital.example,bed_operator

  These are illustrative addresses only. Use the staff member's real work email for actual enrollment. Employee IDs accept letters, numbers, hyphens and underscores. Duplicate email/employee IDs are rejected atomically. CSV imports cannot grant manager or superadmin roles. Manager appointments remain with superadmins.
- Staff create their own citizen account, open `/staff-verification`, and enter hospital, employee ID and the email on the roster. The roster (not the applicant) determines the destination email, role and hospital. Name alone never grants access.
- SMTP sends a six-digit code. Codes are HMAC protected in the database, expire after ten minutes, allow five attempts, and work once. Resends invalidate the previous code; at least 60 seconds between requests, at most five requests per hour per applicant/roster entry. Failed delivery invalidates the unsent code.
- Successful verification changes only the scoped staff role and signs out old sessions. Staff sign in again using their existing password. OTP verification is not password recovery.
- Revocation disables roster enrollment and removes ordinary roster staff access, invalidates OTPs and signs out sessions. An account independently promoted to manager is not demoted by revoking its old ordinary-staff roster entry; superadmins control manager access.
- The old manual staff application route cannot bypass roster/OTP verification. Reject any pending legacy staff request before the person uses the new flow.
- Imports, evidence changes, claims and revocations are recorded in the private operations audit.

## Email setup

No email configuration was present in the checked project configuration files. Add real values to the project-root `.env` (do not commit or share this file):

    SMTP_HOST=your.provider.smtp.host
    SMTP_PORT=587
    SMTP_USERNAME=your.provider.username
    SMTP_PASSWORD=your.provider.app-password
    SMTP_FROM=your-approved-sender@example.com
    SMTP_SSL=false

Port 587 requires STARTTLS. For implicit TLS on port 465, set SMTP_PORT=465 and SMTP_SSL=true. Certificates are validated. Both modes require SMTP authentication. Use a stable, unique SECRET_KEY as described in `.env.example`; changing it invalidates sessions and pending codes.

Restart the USB app after changing Python code or email settings. Without SMTP configuration, enrollment fails closed and the screen explains why. There is no console-code bypass, fake production mail delivery, or OTP shown on the page.

Real-inbox delivery must be checked after configuring an approved sender. Do not use another person's email for testing without permission.

## Platform administrator

If all superadmins were deleted during the earlier account reset, use the existing local operator tool `scripts/create_admin.py --help` to create a platform administrator. It prompts for a password. Ordinary staff must not be promoted automatically simply to unlock verification screens. The previously requested Charan Karthik test account remains a receptionist.

## Validation

Automated tests use disposable databases. They exercise approvals with and without evidence, upload validation and isolation, role escalation prevention, OTP expiry/retries/replay/concurrency, revocation, unavailable SMTP, cross-origin writes, and real SMTP client delivery to a local TLS test mail server. Browser tests use an isolated database and a local mail capture fixture, never the real accounts or real recipients. External registry authenticity and real email delivery are not asserted by these tests.

## Final check results

- Full automated suite: **491 passed**, one dependency deprecation warning.
- Real SMTP client successfully delivered a message to a disposable local TLS mail sink. External inbox delivery is not configured or tested.
- Browser: official-source evidence form, CSV import, staff OTP request/confirmation, scoped bed-operator login and blocked verification management all checked with disposable records.
- Working USB database: migration applied twice successfully; integrity check OK and no foreign-key violations. Existing accounts, 96 hospitals, 19 doctors, bed records and appointments preserved. No test verification records or roster rows inserted.
- No active superadmin exists in the working database after the earlier account reset. A platform administrator must be created using the existing operator tool before real hospital verification is possible.
- Restart the running USB app to load the new Python routes.
