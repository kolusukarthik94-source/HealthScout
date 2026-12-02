/* One public search surface. Suggestions contain public directory data only. */
(() => {
    'use strict';
    const form = document.querySelector('form[data-main-search]');
    if (!form) return; // Private appointment and map searches have their own source.
    const input = form.querySelector('#healthscout-search');
    const panel = document.getElementById('searchSuggestions');
    const list = document.getElementById('searchSuggestionList');
    const message = document.getElementById('searchSuggestionMessage');
    const status = document.getElementById('searchLiveStatus');
    let timer, controller, generation = 0, selected = -1, options = [];
    input.setAttribute('role', 'combobox');
    input.setAttribute('aria-autocomplete', 'list');
    input.setAttribute('aria-controls', list.id);
    input.setAttribute('aria-expanded', 'false');

    function close() {
        clearTimeout(timer); controller?.abort(); generation++;
        panel.hidden = true; input.setAttribute('aria-expanded', 'false');
        input.removeAttribute('aria-activedescendant'); selected = -1;
    }
    function open() { panel.hidden = false; input.setAttribute('aria-expanded', 'true'); }
    function revealDoctor(link) {
        const url = new URL(link.href);
        if (url.pathname === location.pathname && url.hash.startsWith('#doctor-') && typeof window.filterDoctorsBySpec === 'function') {
            const all = document.querySelector('[data-filter-specialty="all"]');
            if (all) window.filterDoctorsBySpec('all', all);
        }
    }
    function addGroup(title, rows) {
        if (!rows.length) return;
        const group = document.createElement('div');
        group.setAttribute('role', 'group'); group.setAttribute('aria-label', title);
        const heading = document.createElement('p');
        heading.className = 'search-suggestion-group'; heading.textContent = title;
        heading.setAttribute('role', 'presentation'); group.append(heading);
        for (const row of rows) {
            const link = document.createElement('a');
            link.className = 'search-suggestion'; link.href = row.href;
            link.id = `search-option-${options.length}`;
            link.setAttribute('role', 'option'); link.setAttribute('aria-selected', 'false');
            link.tabIndex = -1;
            const main = document.createElement('span');
            const name = document.createElement('strong'); name.textContent = row.name;
            const detail = document.createElement('small'); detail.textContent = row.detail;
            const action = document.createElement('span'); action.textContent = row.action;
            main.append(name, detail); link.append(main, action); group.append(link); options.push(link);
        }
        list.append(group);
    }
    async function getJSON(url, signal) {
        const response = await fetch(url, {signal, credentials: 'omit', cache: 'no-store'});
        if (!response.ok) throw new Error('Search suggestions unavailable');
        return response.json();
    }
    async function suggest() {
        const query = input.value.trim();
        if (query.length < 2) { close(); return; }
        controller?.abort(); controller = new AbortController();
        const signal = controller.signal, version = ++generation;
        const controllerForRequest = controller;
        const timeout = setTimeout(() => controllerForRequest.abort(), 7000);
        selected = -1; options = []; list.replaceChildren();
        input.removeAttribute('aria-activedescendant');
        message.textContent = 'Finding hospitals, doctors and cities…'; open();
        const params = new URLSearchParams(new FormData(form)); params.set('q', query);
        const placeParams = new URLSearchParams({city: query, state: 'all'});
        try {
            const [hospitalsResult, citiesResult] = await Promise.allSettled([
                getJSON(`/api/v1/hospitals?${params}`, signal),
                getJSON(`/api/v1/india/places?${placeParams}`, signal)
            ]);
            if (version !== generation || document.activeElement !== input) return;
            list.replaceChildren(); options = [];
            const hospitals = hospitalsResult.status === 'fulfilled' ? hospitalsResult.value : [];
            const cities = citiesResult.status === 'fulfilled' ? citiesResult.value.places : [];
            const words = query.toLocaleLowerCase().split(/\s+/);
            const doctors = hospitals.flatMap(hospital => (hospital.doctors || []).filter(doctor => {
                const searchable = `${doctor.name} ${doctor.specialty} ${hospital.name} ${hospital.district} ${hospital.state}`.toLocaleLowerCase();
                return words.every(word => searchable.includes(word));
            }).map(doctor => ({name: doctor.name, detail: `${doctor.specialty} · ${hospital.name}`, action: 'View doctor', href: `/hospitals/${encodeURIComponent(hospital.id)}#doctor-${encodeURIComponent(doctor.id)}`})));
            addGroup('Hospitals', hospitals.slice(0, 3).map(hospital => ({name: hospital.name, detail: `${hospital.district}, ${hospital.state}`, action: 'View hospital', href: `/hospitals/${encodeURIComponent(hospital.id)}`})));
            addGroup('Doctors', doctors.slice(0, 3));
            addGroup('Cities across India', cities.slice(0, 3).map(place => ({name: place.name, detail: `${place.district || place.name}, ${place.state} · Public locations; beds unknown`, action: 'Open map', href: `/map?${new URLSearchParams({city: place.name, state: place.state})}`})));
            const unavailable = hospitalsResult.status === 'rejected' || citiesResult.status === 'rejected';
            message.textContent = unavailable ? 'Some suggestions are unavailable. Press Search to see available results.' : options.length ? 'Choose a match, or press Search to see all results.' : 'No quick matches. Try a hospital, doctor, specialty or city, or press Search.';
            status.textContent = `${options.length} suggestions. ${message.textContent}`;
        } finally { clearTimeout(timeout); }
    }
    input.addEventListener('input', () => {
        close(); list.replaceChildren(); options = [];
        if (input.value.trim().length >= 2) timer = setTimeout(suggest, 280);
    });
    form.addEventListener('change', event => {
        if (event.target !== input) close();
    });
    input.addEventListener('keydown', event => {
        if (event.key === 'Escape') { close(); return; }
        if (event.key === 'Enter' && !panel.hidden && selected >= 0) {
            event.preventDefault(); revealDoctor(options[selected]); window.location.assign(options[selected].href); close(); return;
        }
        if (!['ArrowDown', 'ArrowUp'].includes(event.key) || panel.hidden || !options.length) return;
        event.preventDefault();
        selected = (selected + (event.key === 'ArrowDown' ? 1 : -1) + options.length) % options.length;
        options.forEach((option, index) => option.setAttribute('aria-selected', String(index === selected)));
        input.setAttribute('aria-activedescendant', options[selected].id);
        options[selected].scrollIntoView({block: 'nearest'});
    });
    form.addEventListener('submit', close);
    list.addEventListener('click', event => {
        const link = event.target.closest('a.search-suggestion');
        if (link) { revealDoctor(link); close(); }
    });
    document.addEventListener('pointerdown', event => { if (!form.contains(event.target)) close(); });
    document.addEventListener('focusin', event => { if (!form.contains(event.target)) close(); });
    window.addEventListener('pagehide', close);
})();
