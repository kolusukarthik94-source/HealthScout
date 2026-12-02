# Hospital registration and staff guide

## Demonstration workflow

1. Open HealthScout.app from the HP drive and start the website.
2. Choose **Hospital registration & staff access** in the footer or on the sign-in page.
3. Create your own account, or sign in to an existing account. Creating an account does not grant staff access.
4. Submit either **Register a new hospital** or **Join an already registered hospital as staff**. Only one pending application is allowed per account.
5. The superadmin signs in and opens **Hospital & Staff Applications** in the staff portal. Check the hospital identity, registration, map location, capacity and applicant’s authority using an independently obtained official contact. Enter a review note and approve or reject. The applicant can see the decision on the registration page.
6. Approved staff sign in through the existing sign-in page. Open the staff portal, enter current available ICU and general beds, choose oxygen and ventilator availability, and save. Enter zero when full. If capacity changed, expand the capacity fields and submit the new totals with the complete report.
7. Leave the public hospital detail page open in another tab. Its bed section updates within 30 seconds without reloading the page. The home summary, filtered directory and emergency results also update; the project directory on India Map refreshes its counts and pins while preserving the map view.

A new hospital appears only after approval and starts with **availability unknown**. Capacity is not a live observation. New hospitals have no invented rating or doctors; appointment booking requires an actual doctor roster. Adding a doctor roster is separate from this registration feature.

## How smaller hospitals participate

A hospital can use paper admission registers and still participate: an authorized receptionist or nurse enters an aggregate bed census using a phone or computer with internet access. The hospital does not need its own online database. Staff must update after admissions, discharges or capacity changes and periodically confirm the counts.

The browser polls HealthScout, not hospital admission records. It cannot detect an unreported change. Reports expire after BED_MAX_AGE_MINUTES (60 by default). When disconnected or a refresh fails, the interface marks current availability unknown rather than claiming zero. Automatic polling resumes when the page returns to the foreground or the connection returns.

The desktop application currently runs on this computer’s loopback address. For staff in different hospitals to use one shared database, HealthScout must be deployed to a shared, secured server with HTTPS and individual accounts. This update does not publish the site or connect external hospital systems. Hospitals that already have digital systems can later integrate an authenticated, authorized data feed; no such live connector is included here.

## Permissions and privacy

- Public users can view hospital details and aggregate counts, not applications or patient records.
- Applications contain private registration and contact details visible only to the applicant and superadmin. An applicant’s account email is not automatically published as a hospital contact.
- Every additional staff account needs its own application and approval. Staff access is limited to the assigned hospital, including its patient appointment requests. Give this role only to appropriate authorized staff.
- Superadmins approve applications and manage the full directory. The database checks permissions again inside approval and staff census transactions.
- Bed updates record before/after counts, the acting user and the update time in bed_update_audit. Hospital application decisions record the reviewer and note.
- Duplicate or repeated approval cannot create multiple hospitals or change an already reviewed decision. Invalid counts roll back without altering the census.
- Existing demonstration hospitals keep the sample-data label, even after manual edits. Use synthetic patient information while DEMO_MODE is enabled.
- Appointment requests do not reserve or decrement inpatient beds. Bed census reporting and outpatient appointment slots are separate workflows.

## Files and validation

The changes add tables through repeatable schema initialization. Existing users, appointments, hospitals and settings are retained. The submission ZIP excludes the working private database, sessions, local configuration, logs and Python installations; the public India map catalogue remains included.

Validation: 227 Python tests passed, including registration, role escalation prevention, approval concurrency, hospital scoping, zero/full counts, capacity validation, expiry, privacy and migration checks. Browser checks verify the application form, assigned-hospital controls and automatic public refresh using a separate demonstration database.
