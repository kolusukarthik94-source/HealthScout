/* Refresh existing public regions without reloading forms, bookings or patient data. */
(() => {
    'use strict';
    const selectors = '[data-availability-region]';
    const mapDataId = 'india-directory-data';
    if (!document.querySelector(selectors) && !document.getElementById(mapDataId)) return;
    const url = new URL(location.href);
    // Booking confirmation query parameters are private and irrelevant to bed reports.
    if (/^\/hospitals\/\d+$/.test(url.pathname)) {
        const sample=url.searchParams.get('show_sample')==='true';url.search='';
        if(sample)url.searchParams.set('show_sample','true');
    }
    if (url.pathname === '/') url.pathname = '/availability/home';
    url.hash = '';
    let busy = false;
    let lastAttempt = 0;

    function syncStatus(message) { document.querySelectorAll('[data-public-sync]').forEach(el=>el.textContent=message); }

    function unavailable(region) {
        region.removeAttribute('data-bed-expires');
        const message = document.createElement('p');
        message.setAttribute('role', 'status');
        message.textContent = 'Current availability unknown — refreshing is unavailable. Retrying automatically; contact the hospital to confirm.';
        region.replaceChildren(message);
    }

    async function refresh() {
        if (busy || document.hidden || Date.now() - lastAttempt < 1000) return;
        busy = true;
        lastAttempt = Date.now();
        const controller = new AbortController();
        const timeout = setTimeout(() => controller.abort(), 10000);
        try {
            // Omit cookies: these are public censuses, never account or patient records.
            const response = await fetch(url, {credentials: 'omit', cache: 'no-store',
                signal: controller.signal, headers: {'Accept': 'text/html'}});
            if (!response.ok || response.redirected) throw new Error('Refresh failed');
            const page = new DOMParser().parseFromString(await response.text(), 'text/html');
            const regions = [...document.querySelectorAll(selectors)];
            const replacements = regions.map(region => page.querySelector(`[data-availability-region="${region.dataset.availabilityRegion}"]`));
            if (replacements.some(region => !region)) throw new Error('Missing census');
            let mapData = null;
            if (document.getElementById(mapDataId)) {
                mapData = JSON.parse(page.getElementById(mapDataId).textContent);
                if (!Array.isArray(mapData.hospitals)) throw new Error('Missing directory');
            }
            regions.forEach((region, index) => {
                const replacement = replacements[index];
                // Preserve keyboard focus on directory action links across an update.
                const focusedLink = region.contains(document.activeElement) ? document.activeElement.closest('a')?.getAttribute('href') : null;
                region.replaceChildren(...replacement.childNodes);
                if (replacement.hasAttribute('data-bed-expires')) region.dataset.bedExpires = replacement.dataset.bedExpires;
                else region.removeAttribute('data-bed-expires');
                if (focusedLink) [...region.querySelectorAll('a')].find(a => a.getAttribute('href') === focusedLink)?.focus({preventScroll: true});
            });
            syncStatus('Checked '+new Date().toLocaleTimeString([], {hour:'2-digit',minute:'2-digit',second:'2-digit'})+' · hospital report time shown below');
            if (mapData) document.dispatchEvent(new CustomEvent('healthscout:availability', {detail: mapData.hospitals}));
        } catch (_) {
            syncStatus('Connection unavailable — current bed availability unknown. Retrying automatically.');
            document.querySelectorAll(selectors).forEach(unavailable);
            document.dispatchEvent(new CustomEvent('healthscout:availability', {detail: null}));
        } finally {
            clearTimeout(timeout);
            busy = false;
        }
    }

    function expireReports() {
        let expired = false;
        document.querySelectorAll('[data-bed-expires]').forEach(report => {
            if (Number(report.dataset.bedExpires) * 1000 <= Date.now()) {
                const region = report.closest(selectors);
                if (region) { unavailable(region); expired = true; }
            }
        });
        if (expired) refresh();
    }
    setInterval(refresh, 30000);
    setInterval(expireReports, 1000);
    document.addEventListener('visibilitychange', () => { if (!document.hidden) { expireReports(); refresh(); } });
    // Losing internet does not mean the local HealthScout server is unavailable.
    document.addEventListener('healthscout:connection', event => {
        if (event.detail?.available) { lastAttempt = 0; refresh(); }
    });
    window.addEventListener('online', refresh);
    window.addEventListener('offline', () => {
        syncStatus('Offline — current bed availability unknown.');
        document.querySelectorAll(selectors).forEach(unavailable);
        document.dispatchEvent(new CustomEvent('healthscout:availability', {detail: null}));
    });
    window.addEventListener('pageshow', event => { if (event.persisted) refresh(); });
    expireReports();
})();
