/* Private pages refresh through the same authorized backend routes as normal navigation.
   No patient records are copied to browser storage or sent to another service. */
(() => {
  'use strict';
  const root = document.querySelector('[data-live-page]');
  if (!root) return;
  const viewer = document.body.dataset.liveViewer;
  const status = root.querySelector('[data-live-status]');
  const button = root.querySelector('[data-live-refresh]');
  const reload = root.querySelector('[data-live-reload]');
  const regionSelector = '[data-live-region]';
  const url = new URL(location.href);
  ['msg', 'err', 'auto_whatsapp'].forEach(key => url.searchParams.delete(key));
  url.hash = '';
  let controller, generation = 0, busy = false, stopped = false, printing = false;
  let lastAttempt = 0, staleCensus = false;
  const previous = new Map();
  const setStatus = (message, state = 'ok') => {
    status.textContent = message;
    status.closest('.live-sync').dataset.state = state;
  };
  function abort() { generation++; controller?.abort(); busy = false; button.disabled = stopped; }
  function stale(message) {
    root.querySelectorAll(regionSelector).forEach(region => region.classList.add('live-stale'));
    setStatus(message, 'warning');
  }
  function revoke() {
    stopped = true; abort();
    root.querySelectorAll(regionSelector).forEach(region => region.replaceChildren());
    root.querySelectorAll('form button, form input, form select').forEach(el => el.disabled = true);
    setStatus('Account access changed. Reload and sign in to continue.', 'warning');
    reload.hidden = false;
  }
  function editing(region) {
    return region.querySelector('form[data-live-dirty], form[data-busy]') ||
      (region.contains(document.activeElement) && document.activeElement.matches('input, select, textarea'));
  }
  async function refresh() {
    if (busy || stopped || printing || document.hidden || Date.now() - lastAttempt < 1000) return;
    busy = true; lastAttempt = Date.now(); button.disabled = true;
    controller = new AbortController();
    const token = ++generation;
    const timeout = setTimeout(() => controller.abort(), 10000);
    try {
      const response = await fetch(url, {credentials:'same-origin', cache:'no-store', signal:controller.signal,
        headers:{Accept:'text/html', 'X-HealthScout-Live':'1'}});
      if (token !== generation) return;
      if ([401,403,404].includes(response.status) || response.redirected ||
          (response.ok && response.headers.get('X-HealthScout-Viewer') !== viewer)) { revoke(); return; }
      if (!response.ok || !response.headers.get('content-type')?.includes('text/html')) throw Error('Unavailable');
      const page = new DOMParser().parseFromString(await response.text(), 'text/html');
      if (token !== generation) return;
      const updatedRoot = page.querySelector('[data-live-page]');
      if (updatedRoot?.dataset.livePage !== root.dataset.livePage) { revoke(); return; }
      const regions = [...root.querySelectorAll(regionSelector)];
      const updates = regions.map(region => [...updatedRoot.querySelectorAll(regionSelector)]
        .find(next => next.dataset.liveRegion === region.dataset.liveRegion));
      if (updates.some(next => !next)) throw Error('Missing update');
      let deferred = false;
      regions.forEach((region, index) => {
        const next = updates[index], content = next.innerHTML;
        if (editing(region)) { deferred = true; return; }
        if (previous.get(region.dataset.liveRegion) !== content) {
          const open = [...region.querySelectorAll('details[open][data-live-details]')].map(el => el.dataset.liveDetails);
          const active = region.contains(document.activeElement) ? document.activeElement : null;
          const href = active?.closest('a')?.getAttribute('href');
          const item = active?.closest('[data-live-item]')?.dataset.liveItem;
          region.replaceChildren(...next.childNodes);
          region.querySelectorAll('[data-live-details]').forEach(el => el.open = open.includes(el.dataset.liveDetails));
          if (href) [...region.querySelectorAll('a')].find(el => el.getAttribute('href') === href &&
            (!item || el.closest('[data-live-item]')?.dataset.liveItem === item))?.focus({preventScroll:true});
          previous.set(region.dataset.liveRegion, content);
        }
        region.classList.remove('live-stale');
      });
      // Never silently advance a bed form's revision or overwrite staff-entered counts.
      if (root.dataset.livePage.endsWith('-beds') && updatedRoot.dataset.bedRevision !== root.dataset.bedRevision) {
        staleCensus = true; reload.hidden = false;
        root.querySelectorAll('form[data-enhanced] button').forEach(el => el.disabled = true);
      }
      if (updatedRoot.dataset.bedUsable === '0') {
        root.querySelectorAll('form[action="/admin/workspace/beds"] button').forEach(el => el.disabled = true);
      }
      const checked = new Date().toLocaleTimeString([], {hour:'2-digit', minute:'2-digit', second:'2-digit'});
      setStatus(staleCensus ? 'Bed records changed. Reload before saving; your entries are preserved.' :
        deferred ? 'Updates waiting. Finish your current selection or reload.' :
        `Checked ${checked} · checks every 15 seconds`, staleCensus || deferred ? 'warning' : 'ok');
      document.dispatchEvent(new Event('healthscout:live'));
    } catch (_) {
      if (token === generation) stale('Connection unavailable. Showing last received records; retrying automatically.');
    } finally {
      clearTimeout(timeout);
      if (token === generation) { busy = false; button.disabled = stopped; }
    }
  }
  root.addEventListener('change', event => {
    const form = event.target.closest('form');
    if (form?.closest(regionSelector)) form.dataset.liveDirty = '1';
  });
  button.addEventListener('click', refresh);
  setInterval(refresh, 15000);
  document.addEventListener('visibilitychange', () => { if (document.hidden) abort(); else refresh(); });
  document.addEventListener('healthscout:connection', event => {
    if (event.detail?.available) { lastAttempt = 0; refresh(); }
  });
  window.addEventListener('online', refresh);
  window.addEventListener('offline', () => { abort(); stale('Offline. Showing last received records; reconnect to check.'); });
  window.addEventListener('pagehide', abort);
  window.addEventListener('pageshow', event => { if (event.persisted) refresh(); });
  window.addEventListener('beforeprint', () => { printing = true; abort(); });
  window.addEventListener('afterprint', () => { printing = false; refresh(); });
  refresh();
})();
