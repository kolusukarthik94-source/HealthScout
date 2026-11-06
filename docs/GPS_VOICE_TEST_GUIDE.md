# GPS, emergency search and voice follow-up

## Saved changes

- Both emergency location paths now request a fresh high-accuracy position with a 30-second browser timeout and a 35-second outer deadline. A successful position still starts hospital lookup immediately; the extra time is a maximum, not a forced delay.
- The shared MediMitra/emergency discovery helper stops the location watch even when a provider invokes its callback synchronously.
- Emergency empty results distinguish successful positioning with no reviewed hospitals from a device location failure. The interface suggests expanding the radius up to 50 km or explicitly opting into unreviewed public listings. It does not fabricate hospitals or silently turn off identity review.
- Location failure explains that offline location may be unavailable on this device and keeps city search available.
- Script versions refreshed so open pages load the updated code after reload.

## Verification

41 targeted Python tests passed (emergency entry/location, reviewed nearby search, assistant access). All 14 JavaScript test files passed, including retry/cancellation, success, denied permission, stale callback handling and an added synchronous-provider cleanup regression.

The current Chrome page was observed showing “Location timed out” while its toolbar indicated location permission was allowed. That observation does not establish whether the cause is macOS location service, internet availability or browser provider behaviour. The longer acquisition window is a recovery improvement, not proof of a hardware fix.

Real offline GPS, microphone recognition and audible speech tests were deferred at the user's request. No claim of successful offline speech or real offline positioning is made.

The voice-selection algorithm, voice preference ranking, language settings, pitch, speed and volume were not changed. scout-speech.js was verified byte-for-byte unchanged. Browser speech services still determine whether listening and the selected voice can work offline; no replacement voice or offline speech engine was installed.

## Later real-device test

1. Keep HP USB connected and launch HealthScout normally. Reload the page once to load the update. Use the existing Chrome profile and app URL.
2. Confirm emergency search works with internet first. Allow location for this site if prompted. If it fails, check device Location Services and Chrome's location permission; use city search meanwhile.
3. Open MediMitra and use Read reply to check the existing voice. Tap Talk, allow voice for the chat, and say “Find hospitals near Chennai”. Review the transcript before Send.
4. Temporarily disconnect internet while keeping the local server running. Repeat emergency location and voice checks, then reconnect before reporting the result.
5. Report the exact location message, whether the transcript matched, and whether the same voice was audible. Do not post your precise coordinates.

Location success with zero results can simply mean no identity-reviewed listings within the chosen radius. Increase the range or search a city. Public map listings are optional and unreviewed; all beds remain unknown unless an eligible hospital report exists.

If recognition reports a speech-service connection error, typing remains available. If the chosen voice cannot play offline, keep text replies; switching voices is not done automatically by these changes. Map tiles and external directions still need internet.
