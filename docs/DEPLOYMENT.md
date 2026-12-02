# Shared demo preparation

The project is ready to configure for a host, but no hosting service, domain, email
provider or SMS account has been connected. The existing USB application stays local.
Docker files are provided; a container build has not been verified on this Mac unless
explicitly recorded in the latest validation notes.

## Classroom Docker setup

1. Install Docker from its official distribution on the chosen host.
2. Copy `.env.deploy.example` to `.env.deploy`. Set a unique secret of at least
   32 random characters, generated for example with `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
3. Run `docker compose --env-file .env.deploy up --build -d` from the project folder.
4. Open http://127.0.0.1:8000. The container is bound to the host's loopback interface
   initially. Named volumes preserve records and logs across container replacement.
5. Run `docker compose --env-file .env.deploy down` to stop. Do not add `--volumes`
   unless intentionally deleting the stored installation.

Use one application process/worker with SQLite: transaction locks, restoration and
background expiry are designed for a single host. Use persistent storage; an ephemeral
hosting filesystem loses registrations and bookings. Back up through the UI before
upgrades. The nationwide public catalogue is copied into the image separately from
private data; accounts, local settings, logs and patient databases are not copied.

## Sharing access later

Use HTTPS through the host's reverse proxy; set PUBLIC_BASE_URL to that exact HTTPS
origin and COOKIE_SECURE=true. Restrict the demo to your group/class, keep DEMO_MODE=true
and enter synthetic data only. Do not expose known demonstration credentials on an
unrestricted public website. The reverse proxy must forward the correct Host and
scheme so same-origin form checks work. Trust proxy headers only from the actual
proxy's IP, never arbitrary clients. /health is a minimal health endpoint without data.

For an installation intended to hold real records, use DEMO_MODE=false with a separate
empty database, a random SECRET_KEY and secure cookies. Create the first administrator
using scripts/create_admin.py inside the running container, with credentials entered
interactively. Existing demo databases and known demo credentials are rejected. Real
hospital onboarding, operational processes and independent security/privacy review
remain necessary before real-world use. This student app is not a deployed hospital
information system.

## Email/SMS integration seam

In-app notifications are the current delivery channel. `services/inbox.py` records
booking events transactionally. A future provider worker can consume those durable
events with separate delivery records keyed by notification, recipient and channel;
retry failures with an idempotency key and record provider acknowledgements. Do not
mark delivery sent merely because a request was queued. Obtain verified recipient
contacts and channel preferences before activating it. Store credentials outside source
control, keep patient details out of logs, and use a minimal message linking to the
sign-in-protected booking page. No provider credentials, automatic outbound worker or
external delivery claims are included in this version.
