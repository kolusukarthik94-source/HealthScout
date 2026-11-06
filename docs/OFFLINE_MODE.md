# HealthScout offline mode

## Start here

1. Start HealthScout normally from the HP drive.
2. Open it in Chrome using your usual address. Wait for **Offline directory ready** at the top of the page. This downloads only the public directory and its small interface.
3. Click that link to search the saved directory. If the HealthScout server later becomes unreachable, reopening the same app address displays this directory automatically.
4. Use the same browser/profile and the same address and port. A different browser, private window or address needs its own first download. HTTPS or localhost is required for the service worker.
5. Use **Check connection**, then **Return to app**, when the server is available again.

## What you can do

- Search 83 existing official-source listings by hospital, city, area and state/union territory. This is a limited directory, not every hospital in India and not a quality ranking.
- Read saved addresses, public phone numbers, official source references and their original checking dates. Visiting an external source website still needs internet. Phone links need a calling-capable device/service.
- Use **Use my live location** to calculate straight-line distances to saved hospitals within 2–50 km. Device location may require connectivity or permission; city search remains available if it fails. These are approximate campus distances, not road distances or travel times. Coordinates remain in page memory and are not sent or stored by this page.
- Type “Find hospitals near Chennai” into MediMitra's offline text guide. It filters the saved directory. Other questions receive reviewed app-use guidance. This page does not use cloud AI, microphone access or saved chat. The normal app's speech voices are unchanged.

## Internet loss and server loss are different

If the Python server is still running on this Mac, its local sign-in, appointments and staff database operations can work without internet. They affect this installation's database only. They do not automatically update another hospital's system or another copy of HealthScout.

If this browser cannot reach the HealthScout server, the public offline directory works after the initial download. It cannot sign in, request/confirm appointments, update beds or show current reports. It queues no submissions and never displays an offline booking as confirmed. Return to the connected app to perform those actions.

Bed counts always say **Unknown** in the offline directory. Saved hospital identity details are not evidence of current availability. The displayed checking date is carried from the reviewed source register; downloading the pack does not verify the hospital again.

## Data and privacy

The service worker has a fixed allowlist of public HTML, fonts, scripts, styles and the hospital directory JSON. It does not cache private pages, API responses, account data, patient records, bookings, bed reports or writes. Failed private-page navigation opens the public directory instead of a saved private page. Existing private responses retain their no-store headers.

Use **What works offline? → Remove saved offline directory** to remove HealthScout's public offline cache. Reopening the connected app prepares it again. Browsers can also remove caches when site data is cleared or storage is under pressure. Keep the HP drive connected to start the local server; already cached public pages do not depend on that drive remaining connected.

## Implementation and maintenance

- `scripts/build_offline_directory.py` derives `frontend/static/data/offline-hospitals.json` from `data/official_hospitals.json`, using an explicit public-field allowlist. Run it again after reviewing and updating the source register; do not insert demo hospitals or live availability into this pack.
- `frontend/static/service-worker.js` caches the public assets, removes older HealthScout caches and provides navigation fallback. Bump its cache version when changing the offline asset set/schema. Update all assets together.
- `offline-directory.js` handles validated search, 2–50 km radius checks and Haversine distances. `offline-page.js` renders text safely and handles ephemeral location/text interactions. `offline-status.js` registers the worker and probes `/health`; a network indicator alone is never treated as booking success.
- The offline UI uses the existing crimson palette, local Manrope/DM Sans fonts, hover effects and reduced-motion support.

## Validation

Automated checks cover directory provenance, public-field limits, search, distance/radius boundaries, worker cache allowlisting, ignored POST/API requests, server-failure fallback and offline entry links. Existing appointment, staff permissions, bed update, GPS and MediMitra checks remain in the test suite.

A browser test opened the directory, stopped an isolated test server, reloaded successfully from cache, searched Chennai via MediMitra and verified honest booking guidance. State filters, empty results, source links and compact/desktop layout were checked. Offline distance calculations were tested with known coordinates; this was not a live GPS or microphone test.
