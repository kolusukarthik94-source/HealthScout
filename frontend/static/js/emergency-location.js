/* Explicit one-tap location search. Never substitute a district and label it GPS. */
(function () {
    'use strict';
    let requestId = 0, pending = false, deadline;
    const status = () => document.getElementById('geoStatus');
    const button = () => document.getElementById('emergencyGpsButton');
    function idle() {
        pending = false; clearTimeout(deadline);
        const control = button();
        if (control) { control.disabled = false; control.removeAttribute('aria-busy'); control.textContent = 'Use my location'; }
    }
    function message(text) { const output = status(); if (output) output.textContent = text; }
    function failure(code) {
        const reasons = {
            1: 'Location access is blocked. Allow Location for this website and enable Location Services for your browser in device settings, then retry.',
            2: 'Your device could not determine its location. Check Location Services and your connection, then retry or choose a district.',
            3: 'Location is taking too long. Retry or choose a district below.'
        };
        message((reasons[code] || 'Location is unavailable in this browser. Retry or choose a district.') +
            ' Current results still use ' + (status()?.dataset.origin || 'the approximate district reference point') + '.');
        idle();
    }
    window.detectEmergencyLocation = function () {
        if (pending) return;
        if (window.isSecureContext === false) {
            message('Location needs a secure connection. Open this app on localhost on this computer, or use HTTPS on another device. You can choose a district below.');
            return;
        }
        if (!navigator.geolocation) { failure(0); return; }
        const form = document.getElementById('emergencyFilterForm');
        if (!form) return;
        const id = ++requestId;
        pending = true;
        const control = button();
        if (control) { control.disabled = true; control.setAttribute('aria-busy', 'true'); control.textContent = 'Locating…'; }
        message('Getting your location… Allow the browser’s location request. Distances and rough travel times will calculate automatically.');
        // Browser timeouts may exclude time spent waiting for permission. Keep the UI recoverable.
        deadline = setTimeout(() => { if (id === requestId && pending) { requestId++; failure(3); } }, 35000);
        try {
            navigator.geolocation.getCurrentPosition(position => {
                if (id !== requestId || !pending) return;
                const {latitude:lat, longitude:lon, accuracy} = position.coords || {};
                if (!Number.isFinite(lat) || !Number.isFinite(lon) || Math.abs(lat)>90 || Math.abs(lon)>180) { failure(2); return; }
                const query = new URLSearchParams(new FormData(form));
                query.set('lat', lat.toFixed(6)); query.set('lon', lon.toFixed(6));
                query.delete('accuracy');
                if (Number.isFinite(accuracy) && accuracy >= 0 && accuracy <= 10000000) query.set('accuracy', Math.round(accuracy));
                clearTimeout(deadline);
                message('Location received. Calculating nearby hospitals, distances and rough travel times now…');
                // Navigate in the success callback: no extra Search click or 30-second polling wait.
                window.location.assign('/emergency?' + query.toString() + '#emergency-results');
            }, error => { if (id === requestId && pending) failure(error.code); },
            {enableHighAccuracy: true, timeout: 30000, maximumAge: 0});
        } catch (_) { if (id === requestId) failure(0); }
    };
    window.addEventListener('pageshow', () => { requestId++; idle(); });
})();
