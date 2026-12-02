/* One-tap emergency discovery. Only public location listings; never inferred beds. */
(function (root, factory) {
    const api = factory();
    if (typeof module === 'object' && module.exports) module.exports = api;
    else api.mount(root, document);
})(typeof window !== 'undefined' ? window : this, () => {
    'use strict';
    function mount(window, document) {
        const $ = id => document.getElementById(id);
        if (!$('emergency-live-search')) return;
        const status = $('emergencyLiveStatus'), retry = $('emergencyLiveRetry');
        const radius = $('emergencyLiveRadius'), cancel = $('emergencyLiveCancel');
        const verified = $('emergencyVerifiedOnly');
        const results = $('emergencyLiveResults'), cards = $('emergencyLiveCards');
        const more = $('emergencyLiveMore');
        let rows = [], shown = 0, busy = false;
        function idle() {
            busy = false; retry.disabled = false; radius.disabled = false;
            if (verified) verified.disabled = false;
            retry.removeAttribute('aria-busy'); cancel.hidden = true;
            retry.textContent = 'Refresh my location';
        }
        function clear() { rows = []; shown = 0; cards.replaceChildren(); results.hidden = true; more.hidden = true; }
        function fail(message) {
            idle(); clear(); retry.textContent = 'Try my location again';
            status.textContent = message;
        }
        if (!window.ScoutDiscovery) { fail('Location search could not load. Refresh this page or search a city.'); return; }
        function node(tag, text, className) {
            const el = document.createElement(tag); el.textContent = text;
            if (className) el.className = className;
            return el;
        }
        function link(label, href, primary = false) {
            const a = node('a', label, 'btn ' + (primary ? 'btn-primary' : 'btn-secondary'));
            a.href = href;
            if (href.startsWith('https:')) { a.target = '_blank'; a.rel = 'noopener noreferrer'; }
            return a;
        }
        function showMore() {
            const start = shown; shown = Math.min(shown + 6, rows.length);
            for (const row of rows.slice(start, shown)) {
                const card = node('article', '', 'triage-card');
                const heading = node('div', '', 'emergency-card-heading');
                const identity = node('div', '');
                identity.append(node('span', row.identity_reviewed ? (row.directory_source ? 'Official-source hospital' : 'Identity-reviewed hospital') : 'Public listing · identity not reviewed', 'care-pill'), node('h3', row.name || 'Hospital'), node('p', row.address || 'Address not listed'));
                const distance = node('div', '', 'emergency-distance');
                distance.append(node('strong', row.distance_km.toFixed(1) + ' km'), node('span', 'Straight-line distance'));
                heading.append(identity, distance);
                const actions = node('div', '', 'triage-actions');
                if (/^\+?\d{6,15}$/.test(row.phone || '')) actions.append(link('Call hospital', 'tel:' + row.phone, true));
                if (Number.isFinite(row.latitude) && Number.isFinite(row.longitude) && Math.abs(row.latitude) <= 90 && Math.abs(row.longitude) <= 180) {
                    actions.append(link('Driving route & time ↗', 'https://www.google.com/maps/dir/?' + new URLSearchParams({api: 1, travelmode: 'driving', destination: `${row.latitude},${row.longitude}`})));
                }
                if (/^\/hospitals\/[1-9][0-9]*$/.test(row.detail_url || '')) actions.append(link('View hospital', row.detail_url));
                if (row.specialties?.length) card.append(node('p', 'Listed services: '+row.specialties.join(', ')));
                if (/^(node|way|relation)\/[1-9][0-9]*$/.test(row.id)) actions.append(link('Source ↗', 'https://www.openstreetmap.org/' + row.id));
                if(row.directory_source?.source_url?.startsWith('https://'))actions.append(link('Official source ↗',row.directory_source.source_url));
                card.append(heading, node('p', 'Call to confirm beds and emergency services.', 'emergency-report-state'), actions);
                cards.append(card);
            }
            more.hidden = shown >= rows.length;
        }
        const discovery = window.ScoutDiscovery.create({
            geolocation: window.navigator.geolocation, secure: window.isSecureContext,
            fetchJSON: async (path, options) => {
                const response = await window.fetch(path, {credentials: 'omit', cache: 'no-store', ...options});
                const data = await response.json();
                if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Hospital search failed. Please retry.');
                if (!Array.isArray(data.hospitals)) throw new Error('Hospital listings are unavailable. Please retry.');
                return data;
            },
            onStatus: state => {
                status.textContent = state === 'locating' ? 'Getting your location… Allow location when asked.' : 'Location found. Finding nearby hospitals…';
            },
            onError: fail,
            onResults: (data, origin) => {
                idle();
                rows = data.hospitals.filter(row => Number.isFinite(row.distance_km) && row.distance_km >= 0).sort((a, b) => Number(Boolean(b.identity_reviewed))-Number(Boolean(a.identity_reviewed)) || a.distance_km-b.distance_km);
                status.textContent = 'Using your live location' + (Number.isFinite(origin.accuracy) && origin.accuracy >= 0 ? ` · Accuracy about ${Math.round(origin.accuracy)} m${origin.accuracy > 1000 ? ' (approximate)' : ''}` : '') + '.';
                $('emergencyLiveCount').textContent = `${rows.length} listings within ${radius.value} km straight-line radius`;
                $('emergencyLiveEmpty').hidden = rows.length > 0;
                if (!rows.length) $('emergencyLiveEmpty').textContent = (data.verified_only !== false ? 'Your location worked, but this directory has no identity-reviewed hospitals within ' : 'Your location worked, but the saved public catalogue has no hospitals within ') + radius.value + ' km. ' + (Number(radius.value) < 50 ? 'Increase the range up to 50 km. ' : 'Try searching a nearby city. ') + (data.verified_only !== false ? 'You can choose to include unreviewed public map listings; their identity and services are not verified.' : 'This catalogue does not cover every hospital.');
                $('emergencyLiveSource').textContent = (data.source_note || 'OpenStreetMap / Healthsites') + ' · Public catalogue snapshot: ' + String(data.snapshot_date || 'unknown').slice(0, 10) + '. Locations only.' + (data.truncated ? ' Showing the nearest 200 listings.' : '');
                results.hidden = false; showMore();
                $('emergencyLiveHeading').focus({preventScroll: true});
                results.scrollIntoView({block: 'start', behavior: 'auto'});
            }
        });
        function locate() {
            if (busy) return;
            clear(); busy = true; retry.disabled = true; radius.disabled = true;
            if (verified) verified.disabled = true;
            retry.setAttribute('aria-busy', 'true'); retry.textContent = 'Locating…'; cancel.hidden = false;
            discovery.locate(Number(radius.value), verified ? verified.checked : true);
        }
        retry.addEventListener('click', locate);
        $('emergencyLiveSearch')?.addEventListener('click', locate);
        radius.addEventListener('change', locate);
        verified?.addEventListener('change', locate);
        more.addEventListener('click', showMore);
        cancel.addEventListener('click', () => { discovery.cancel(); fail('Search cancelled. Retry or search a city.'); });
        window.addEventListener('pagehide', () => { discovery.cancel(); idle(); clear(); });
        window.addEventListener('pageshow', event => { if (event.persisted) fail('Refresh your location to search nearby again.'); });
        // This mode is reached by the explicit emergency button; ordinary sign-in loads never request GPS.
        locate();
    }
    return {mount};
});
