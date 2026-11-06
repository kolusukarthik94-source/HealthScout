# HealthScout offline test report — 28 October 2026

## Test method and limits

A separate copy of the source and public hospital catalogues was tested. No working patient database, credentials or .env file was copied. Tests used isolated synthetic patient/staff records. The Mac's Wi-Fi was not switched off.

- Python regression suite: 435 passed, 1 warning. An autouse test fixture blocked external socket connections and external DNS while permitting loopback. The first run had two sandbox-denied local-port tests; both passed after loopback networking was allowed.
- All 14 JavaScript test files passed after fixes, including offline worker cache boundaries, directory search, speech/consent lifecycle simulations, location calculations, reports, private refresh and new local-server recovery checks.
- Browser test server: external Python connections/DNS rejected; test-only Content Security Policy blocked external assets and fetches. These restrictions were not installed in the production app.
- Real browser: signed in with an isolated demo account, opened My Bookings and saw current auto-refresh status; searched Chennai in India Map and obtained five reviewed listings while external tiles were blocked.
- Real browser with the test server stopped: reloaded the already-cached offline directory; MediMitra's offline text guide found five Chennai listings; all bed counts remained Unknown.
- The update-status bar's lavender background was visually checked in light mode. Dark/warning variants are included but not separately visually verified in this run.

## What works

| Feature | No internet, local server running | Local server also stopped |
|---|---|---|
| Local fonts, CSS, animation assets | Served locally | Only the prepared offline page/assets; normal app pages are not cached |
| Login, registration, sessions and permissions | Covered by isolated API tests | Unavailable; no cached private pages |
| Patient booking, slot conflict checks, staff confirmation/cancellation | Covered by isolated workflow tests | Unavailable; writes are not queued |
| Staff bed updates and report freshness | Covered by isolated workflow tests; local database only | Unknown; never reuse stale counts as current |
| Reports, exports and charts | Local data/server tests pass | Unavailable |
| India city/hospital search | Local public catalogue; Chennai browser search passed | Limited to 83 saved official-source listings across 57 cities if prepared |
| Map pins and distance calculations | Local calculations work; background tiles need internet | Saved-directory distance filtering needs coordinates supplied by the device |
| External directions, source websites and new downloads | Require internet | Require internet |
| MediMitra typed guide | Scripted local guide and local search APIs | Offline text guide and saved-directory search passed |
| Voice recognition/STT | Provider/browser dependent; NOT verified offline with real audio | Offline directory intentionally has no microphone |
| Voice output/TTS | Installed voices may work; actual playback NOT verified offline | Offline directory intentionally text-only |
| GPS | Real offline fix NOT verified; simulated success/error/timeout and 2–50 km checks pass | Same device limitation; city search works without GPS |

Local bookings/bed changes affect this HealthScout database only. This is not automatic synchronisation with hospital systems or other computers. API tests used synthetic staff reports, not evidence of real hospital availability.

## Fixes installed

1. Public availability, reports, booking-slot UI and private refresh now respond to the existing healthscout:connection health-probe event. A browser offline notification still clears/marks stale data immediately, but a successful local-server check can restore freshly fetched data without waiting for internet to return.
2. Service-worker storage/registration failures now return not-ready instead of breaking readiness checks and preventing local-server probing.
3. Service-worker cache version incremented so the corrected offline connection helper is refreshed.
4. Shared template asset versions refreshed.
5. The “checks every 15 seconds” status box now has lavender styling; dark mode has a darker variant and warnings remain amber. It is a status box, not a checkbox; refresh timing is unchanged.

Private API responses, accounts, appointment pages, POST requests and GPS coordinates remain excluded from the public offline cache. No write queue or automatic replay was added.

## Use it offline

1. Open HealthScout from its usual launcher with the HP drive connected.
2. Open the Offline directory link once and wait for “Offline pack saved in this browser.” Keep the same browser profile, hostname and port.
3. With no internet but a running local server, use the normal application.
4. If the server stops, use the saved offline directory for public listings and typed guidance. Bed availability remains Unknown.
5. Reload an open HealthScout page once after this update to load the revised scripts.

Offline cache can be removed by the browser or user. A first visit cannot work without the local server having served the offline pack previously. Real GPS, microphone recognition, audible TTS, external telephone calls, multi-device synchronisation and every browser/OS were not tested. Do not present the automated speech tests as real microphone verification.
