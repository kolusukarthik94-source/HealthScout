/* A deliberate click shares coordinates; route results stay in page memory only. */
(function(root, factory) {
    const api = factory();
    if (typeof module === 'object' && module.exports) module.exports = api;
    else root.HealthScoutRouting = api;
})(typeof window !== 'undefined' ? window : this, () => {
    'use strict';
    function attach(container, origin, hospital, document, fetchRoute = fetch) {
        if (![origin?.latitude, origin?.longitude, hospital.latitude, hospital.longitude].every(Number.isFinite)) return;
        const panel = document.createElement('div'); panel.className = 'road-route-panel';
        const button = document.createElement('button'); button.type = 'button'; button.className = 'btn btn-secondary';
        button.textContent = 'Calculate driving route';
        const notice = document.createElement('p'); notice.className = 'care-meta';
        notice.textContent = 'Calculate shares the starting location and hospital pin with FOSSGIS, which logs requests. Internet required. No live traffic.';
        const result = document.createElement('p'); result.setAttribute('role', 'status'); result.setAttribute('aria-live', 'polite');
        const sources = document.createElement('p'); sources.className = 'care-meta';
        for (const [label, href] of [['Routing & privacy', 'https://routing.openstreetmap.de/about.html'], ['© OpenStreetMap contributors', 'https://www.openstreetmap.org/copyright'], ['Fix the map', 'https://www.openstreetmap.org/']]) {
            const a = document.createElement('a'); a.textContent = label; a.href = href; a.target = '_blank'; a.rel = 'noopener noreferrer';
            sources.append(a, document.createTextNode(' · '));
        }
        button.addEventListener('click', async () => {
            if (button.disabled) return;
            button.disabled = true; button.setAttribute('aria-busy', 'true'); result.textContent = 'Calculating road route…';
            const controller = new AbortController(), timer = setTimeout(() => controller.abort(), 16000);
            try {
                const response = await fetchRoute('/api/v1/india/driving-route', {
                    method: 'POST', credentials: 'omit', cache: 'no-store', signal: controller.signal,
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({latitude: origin.latitude, longitude: origin.longitude,
                        destination_latitude: hospital.latitude, destination_longitude: hospital.longitude})
                });
                const data = await response.json();
                if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Driving route unavailable. Retry when online.');
                if (!Number.isFinite(data.distance_km) || data.distance_km < 0 || !Number.isFinite(data.duration_minutes) || data.duration_minutes < 1) throw new Error('Driving route unavailable. Please retry.');
                result.textContent = `${data.distance_km.toFixed(1)} km driving · about ${data.duration_minutes} min. No live traffic. ` +
                    (origin.kind === 'city' ? 'From city centre. ' : 'From your searched location. ') +
                    'Route ends near the hospital pin; confirm the entrance.' +
                    (data.snap_distance_m > 100 ? ` Road connection is up to ${data.snap_distance_m} m from a supplied pin.` : '');
                button.textContent = 'Refresh driving route';
            } catch (error) {
                result.textContent = error.name === 'AbortError' ? 'Route request timed out. Retry when online.' : (error instanceof TypeError ? 'Driving route unavailable. Check internet and retry.' : error.message);
                button.textContent = 'Retry driving route';
            } finally { clearTimeout(timer); button.disabled = false; button.removeAttribute('aria-busy'); }
        });
        panel.append(notice, button, result, sources); container.append(panel);
    }
    return {attach};
});
