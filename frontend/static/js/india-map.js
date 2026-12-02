/* Local public catalogue search: no patient data, GPS or automatic provider polling. */
(() => {
    'use strict';
    const initial = JSON.parse(document.getElementById('india-directory-data').textContent);
    const form = document.getElementById('india-search');
    const searchButton = document.getElementById('india-search-button');
    const status = document.getElementById('india-status');
    const results = document.getElementById('india-results');
    const count = document.getElementById('india-count');
    const choices = document.getElementById('place-choices');
    const areaTitle = document.getElementById('map-area-title');
    const mapNote = document.getElementById('map-network-status');
    const onlineButton = document.getElementById('online-mode');
    const directoryButton = document.getElementById('directory-mode');
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
    let map = null, pins = null, searchCircle = null;
    let currentRows = [], markers = [], mode = 'online';
    let generation = 0, controller = null;

    if (window.L) {
        map = L.map('india-map', {scrollWheelZoom: false, zoomAnimation: !reducedMotion.matches, fadeAnimation: !reducedMotion.matches}).setView([22.5, 80], 4);
        map.attributionControl.setPrefix(false);
        pins = L.layerGroup().addTo(map);
        L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
            maxZoom: 19, updateWhenIdle: true, keepBuffer: 1, referrerPolicy: 'origin',
            attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        }).on('tileerror', () => { mapNote.hidden = false; }).addTo(map);
    } else {
        mapNote.textContent = 'Map controls could not load. You can still search the list and use location links.';
        mapNote.hidden = false;
    }

    function element(tag, text, className) {
        const node = document.createElement(tag);
        if (text !== undefined) node.textContent = text;
        if (className) node.className = className;
        return node;
    }

    function say(message, error = false) {
        status.textContent = message;
        status.classList.toggle('is-error', error);
    }

    function clearResults(message = 'Search for a city or town to see hospital locations.') {
        currentRows = [];
        markers = [];
        if (pins) pins.clearLayers();
        if (searchCircle && map) map.removeLayer(searchCircle);
        searchCircle = null;
        results.replaceChildren(element('p', message, 'india-empty'));
        count.textContent = '0';
    }

    function cancelPending() {
        generation += 1;
        if (controller) controller.abort();
        controller = new AbortController();
        searchButton.disabled = false;
        searchButton.textContent = 'Search hospitals';
        return generation;
    }

    function setMode(next) {
        mode = next;
        const online = next === 'online';
        onlineButton.setAttribute('aria-pressed', String(online));
        directoryButton.setAttribute('aria-pressed', String(!online));
        onlineButton.className = `btn ${online ? 'btn-primary' : 'btn-secondary'}`;
        directoryButton.className = `btn ${online ? 'btn-secondary' : 'btn-primary'}`;
        form.hidden = !online;
        choices.hidden = true;
    }

    function externalLink(label, value) {
        let url;
        try { url = new URL(value); } catch (_) { return null; }
        if (!['http:', 'https:'].includes(url.protocol) || url.username || url.password) return null;
        const anchor = element('a', label);
        anchor.href = url.href;
        anchor.target = '_blank';
        anchor.rel = 'noopener noreferrer';
        return anchor;
    }

    function directionsLink(row) {
        const url = new URL('https://www.google.com/maps/dir/');
        url.searchParams.set('api', '1');
        url.searchParams.set('destination', `${row.latitude},${row.longitude}`);
        return externalLink('Directions ↗', url.href);
    }

    function bedLabel(row) {
        if (row.identity_reviewed) return 'Identity reviewed · select hospital for reported beds and services. Clinical quality is not independently assessed.';
        if (mode === 'online') return 'Beds: unknown · Booking not available here';
        return 'Select View project details for this hospital’s bed report.';
    }

    function selectRow(index, fromMarker = false) {
        const card = document.getElementById(`india-result-${index}`);
        results.querySelectorAll('.india-result').forEach(item => {
            item.classList.toggle('is-selected', item === card);
            item.querySelector('.india-result-title button').setAttribute('aria-pressed', String(item === card));
        });
        if (card && fromMarker) card.scrollIntoView({behavior: reducedMotion.matches ? 'auto' : 'smooth', block: 'nearest'});
        if (map && markers[index] && !fromMarker) {
            // Settle selection before opening the popup, including during an initial fit.
            map.setView(markers[index].getLatLng(), Math.max(map.getZoom(), 14), {animate: false});
            markers[index].openPopup();
            if (window.innerWidth < 760) document.getElementById('india-map').scrollIntoView({behavior: reducedMotion.matches ? 'auto' : 'smooth', block: 'center'});
        }
    }

    function fitResults() {
        if (!map) return;
        if (currentRows.length) {
            map.fitBounds(currentRows.map(row => [row.latitude, row.longitude]), {padding: [35, 35], maxZoom: 14, animate: false});
        } else if (searchCircle) {
            map.fitBounds(searchCircle.getBounds(), {padding: [15, 15], animate: false});
        } else {
            map.setView([22.5, 80], 4);
        }
    }

    function renderRows(rows, fit = true) {
        clearResults('No listings found in this search. Try another city or radius; map coverage may be incomplete.');
        currentRows = rows;
        count.textContent = String(rows.length);
        if (rows.length) results.replaceChildren();
        rows.forEach((row, index) => {
            const card = element('article', undefined, 'india-result');
            card.id = `india-result-${index}`;
            const heading = element('div', undefined, 'india-result-title');
            const title = element('button', row.name);
            title.type = 'button';
            title.setAttribute('aria-pressed', 'false');
            title.setAttribute('aria-label', `Show ${row.name} on map`);
            title.addEventListener('click', () => selectRow(index));
            heading.append(element('span', String(index + 1), 'india-number'), title);
            card.append(heading);
            card.append(element('p', row.address || `${row.district || ''} ${row.state || ''}`.trim() || 'Street address not listed'));
            card.append(element('p', mode === 'online' ? `${row.distance_km} km straight-line from selected city centre · ${row.source}` : `${row.district}, ${row.state} · ${row.source}`));
            card.append(element('p', bedLabel(row), 'india-bed-label'));
            if (mode === 'directory' && row.bed_updated) card.append(element('p', `Last bed report: ${row.bed_updated}`, 'india-bed-time'));
            const actions = element('div', undefined, 'india-result-links');
            const pinButton = element('button', 'Show pin');
            pinButton.type = 'button';
            pinButton.addEventListener('click', () => selectRow(index));
            actions.append(pinButton, directionsLink(row));
            if (/^\/hospitals\/[1-9][0-9]*$/.test(row.detail_url || '') && row.identity_reviewed && mode === 'online') { const detail=element('a','View hospital');detail.href=row.detail_url;actions.append(detail); }
            if (row.directory_source) {
                const official=externalLink('Official source ↗',row.directory_source.source_url);
                if(official)actions.append(official);
                card.append(element('p',`Source checked: ${row.directory_source.source_checked_at} · Approximate campus map location`,'india-bed-time'));
            }
            if (mode === 'online') {
                if (row.phone && /^\+?\d{6,15}$/.test(row.phone)) {
                    const call = element('a', `Call ${row.phone}`);
                    call.href = `tel:${row.phone}`;
                    actions.append(call);
                }
                const source = !row.directory_source && externalLink('Source ↗', row.source_url);
                const website = row.website && externalLink('Website ↗', row.website);
                if (source || website) {
                    const more = element('details', undefined, 'india-result-source');
                    more.append(element('summary', 'Source & website'));
                    const links = element('div');
                    if (source) links.append(source);
                    if (website) links.append(website);
                    more.append(links); actions.append(more);
                }
            } else {
                const detail = element('a', 'View project details');
                detail.href = row.detail_url;
                actions.append(detail);
            }
            card.append(actions);
            results.append(card);
            if (map) {
                // Only the numeric row index enters icon markup; provider text is DOM text.
                const icon = L.divIcon({className: `india-pin ${mode === 'directory' ? 'sample' : ''}`,
                    html: `<span>${index + 1}</span>`, iconSize: [30, 30], iconAnchor: [15, 15]});
                const marker = L.marker([row.latitude, row.longitude], {icon, title: row.name, keyboard: true}).addTo(pins);
                const popup = element('div', undefined, 'india-popup');
                popup.append(element('strong', row.name), element('p', bedLabel(row)), directionsLink(row));
                marker.bindPopup(popup);
                marker.on('click', () => selectRow(index, true));
                markers.push(marker);
            }
        });
        if (fit) fitResults();
    }

    async function getJSON(path, signal) {
        const response = await fetch(path, {signal, credentials: 'same-origin', headers: {'Accept': 'application/json'}});
        const payload = await response.json();
        if (!response.ok) throw new Error(typeof payload.detail === 'string' ? payload.detail : 'Search could not be completed. Check the city and try again.');
        return payload;
    }

    async function loadHospitals(place, radius, token) {
        choices.hidden = true;
        searchButton.disabled = true;
        searchButton.textContent = 'Finding hospitals…';
        areaTitle.textContent = `${place.name}, ${place.state}`;
        say(`Looking for hospitals within ${radius} km of ${place.name}…`);
        try {
            const query = new URLSearchParams({place_id: place.id, radius_km: radius, verified_only:document.getElementById('india-verified').checked});
            const payload = await getJSON(`/api/v1/india/hospitals?${query}`, controller.signal);
            if (token !== generation) return;
            renderRows(payload.hospitals);
            if (map) {
                searchCircle = L.circle([place.latitude, place.longitude], {radius: radius * 1000, color: '#b91c38', fillOpacity: 0.025, weight: 1, dashArray: '5 6'}).addTo(map);
                if (!payload.hospitals.length) fitResults();
            }
            const when = new Date(payload.snapshot_date).toLocaleDateString();
            const summary = payload.hospitals.length ? `${payload.hospitals.length} ${payload.verified_only ? 'identity-reviewed hospitals' : 'hospital locations'} near ${place.name}.` : `No matching hospitals returned within ${radius} km of ${place.name}. ${radius < 50 ? 'Try a larger radius or another city.' : 'Try another city.'} Unreviewed public locations are available only when you uncheck the identity filter.`;
            const source=payload.verified_only?'Identity review is not a clinical-quality rating. Select a hospital for reported services.':`Public data snapshot: ${when}. Unreviewed listings do not confirm beds or quality.`;
            say(`${summary} ${source}${payload.truncated ? ` Showing the first 200 of ${payload.total_matches} matches.` : ''}`);
        } catch (error) {
            if (error.name === 'AbortError' || token !== generation) return;
            clearResults('The public directory could not be loaded. You can still switch to the project directory.');
            say(error.message || 'Search failed. Please try again.', true);
        } finally {
            if (token === generation) { searchButton.disabled = false; searchButton.textContent = 'Search hospitals'; }
        }
    }

    form.addEventListener('submit', async event => {
        event.preventDefault();
        const token = cancelPending();
        setMode('online');
        clearResults('Finding your city…');
        areaTitle.textContent = 'India';
        const city = document.getElementById('india-city').value.trim();
        const state = document.getElementById('india-state').value;
        const radius = Number(document.getElementById('india-radius').value);
        searchButton.disabled = true;
        searchButton.textContent = 'Finding city…';
        say(`Searching for ${city}${state === 'all' ? ', India' : `, ${state}`}…`);
        try {
            const query = new URLSearchParams({city, state});
            const payload = await getJSON(`/api/v1/india/places?${query}`, controller.signal);
            if (token !== generation) return;
            if (payload.places.length === 1) {
                await loadHospitals(payload.places[0], radius, token);
            } else if (payload.places.length > 1) {
                clearResults('Choose a matching city above to see its hospitals.');
                choices.replaceChildren(element('p', 'More than one place matches. Choose your city:'));
                payload.places.forEach(place => {
                    const button = element('button', [place.name, place.district, place.state].filter(Boolean).join(', '), 'btn btn-secondary');
                    button.type = 'button';
                    button.addEventListener('click', () => loadHospitals(place, radius, token));
                    choices.append(button);
                });
                choices.hidden = false;
                say('Choose the matching city above to load its hospitals.');
            } else {
                clearResults('No matching Indian city was found. Check the spelling or choose All India.');
                say('No matching city found. Try an alternative spelling or another state.', true);
            }
        } catch (error) {
            if (error.name === 'AbortError' || token !== generation) return;
            clearResults('City search is unavailable. You can still switch to the project directory.');
            say(error.message || 'Could not search. Please try again.', true);
        } finally {
            if (token === generation) { searchButton.disabled = false; searchButton.textContent = 'Search hospitals'; }
        }
    });

    for (const id of ['india-radius','india-verified']) {
        document.getElementById(id).addEventListener('change', () => {
            cancelPending(); choices.hidden=true;
            clearResults('Filters changed. Select Search hospitals to update the results.');
            say('Search again to apply your chosen radius and identity filter.');
        });
    }

    function refreshDirectoryLabels() {
        if (mode !== 'directory') return;
        currentRows.forEach((row, index) => {
            const label = document.querySelector(`#india-result-${index} .india-bed-label`);
            if (label) label.textContent = bedLabel(row);
            const time = document.querySelector(`#india-result-${index} .india-bed-time`);
            if (time) time.textContent = `Last bed report: ${row.bed_updated}`;
            const popup = markers[index]?.getPopup()?.getContent();
            if (popup instanceof HTMLElement) popup.querySelector('p').textContent = bedLabel(row);
        });
    }
    document.addEventListener('healthscout:availability', event => {
        if (event.detail === null) {
            initial.hospitals = initial.hospitals.map(row => ({...row, available_icu_beds: null, available_general_beds: null}));
            if (mode === 'directory') {
                currentRows = currentRows.map(row => ({...row, available_icu_beds: null, available_general_beds: null}));
                refreshDirectoryLabels();
                say('Availability refresh failed. Current counts are unknown; retrying automatically.', true);
            }
            return;
        }
        initial.hospitals = event.detail;
        directoryButton.textContent = `${initial.demo_mode ? 'Sample' : 'Reviewed'} directory (${initial.hospitals.length})`;
        if (mode !== 'directory') return;
        const selectedIndex = currentRows.findIndex((_, index) => document.getElementById(`india-result-${index}`)?.classList.contains('is-selected'));
        const selectedId = currentRows[selectedIndex]?.id;
        const scroll = results.scrollTop;
        const sameLocations = currentRows.length === initial.hospitals.length && currentRows.every((row, index) => {
            const next = initial.hospitals[index];
            return row.id === next.id && row.latitude === next.latitude && row.longitude === next.longitude;
        });
        if (sameLocations) {
            currentRows = initial.hospitals;
            refreshDirectoryLabels();
        } else {
            renderRows(initial.hospitals, false);
        }
        const newIndex = currentRows.findIndex(row => row.id === selectedId);
        if (newIndex >= 0) {
            const selected=document.getElementById(`india-result-${newIndex}`);
            selected.classList.add('is-selected');
            selected.querySelector('.india-result-title button').setAttribute('aria-pressed','true');
        }
        results.scrollTop = scroll;
        say('Bed reports refresh every 30 seconds. Check report times and confirm with the hospital.');
    });
    setInterval(refreshDirectoryLabels, 1000);

    function showDirectory() {
        cancelPending();
        setMode('directory');
        areaTitle.textContent = initial.demo_mode ? 'Sample project directory' : 'HealthScout directory';
        renderRows(initial.hospitals);
        say(`${initial.hospitals.length} ${initial.demo_mode ? 'sample' : 'identity-reviewed'} listings. This directory is separate from nationwide public search. Check report times before using bed counts.`);
    }
    directoryButton.addEventListener('click', showDirectory);
    onlineButton.addEventListener('click', () => {
        cancelPending(); setMode('online'); clearResults();
        areaTitle.textContent = 'India'; fitResults();
        say('Choose a city to search public hospital locations across India.');
        document.getElementById('india-city').focus();
    });
    document.getElementById('fit-map').addEventListener('click', fitResults);
    if (initial.focused_hospital !== null) {
        showDirectory();
        const index = initial.hospitals.findIndex(row => row.id === initial.focused_hospital);
        if (index >= 0) selectRow(index);
    } else if (form.dataset.autosearch === 'true') {
        // A city selected in site search follows the same validated local search flow.
        form.requestSubmit();
    }
})();
