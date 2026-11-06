/* Public offline directory only. Never cache accounts, bookings, reports or writes. */
const CACHE_NAME = 'healthscout-cache-v13-national-distance';
const OFFLINE_URL = '/static/offline.html';
const PUBLIC_ASSETS = [OFFLINE_URL, '/static/css/design-tokens.css', '/static/css/offline.css', '/static/css/gradient-theme.css', '/static/js/offline-directory.js',
    '/static/js/offline-page.js', '/static/js/offline-status.js', '/static/js/scout-guide.js',
    '/static/data/offline-hospitals.json', '/static/fonts/Manrope-Variable.ttf',
    '/static/fonts/DMSans-Variable.ttf', '/static/manifest.json'];
self.addEventListener('install', event => {
    event.waitUntil(caches.open(CACHE_NAME).then(cache => cache.addAll(PUBLIC_ASSETS.map(url => new Request(new URL(url, self.location.origin), {cache: 'reload'})))).then(() => self.skipWaiting()));
});
self.addEventListener('activate', event => {
    event.waitUntil(caches.keys().then(names => Promise.all(names
        .filter(name => name.startsWith('healthscout-cache-') && name !== CACHE_NAME)
        .map(name => caches.delete(name)))).then(() => self.clients.claim()));
});
async function network(request) {
    const controller = new AbortController(), timer = setTimeout(() => controller.abort(), 4000);
    try { return await fetch(request, {signal: controller.signal, cache: 'no-cache'}); }
    finally { clearTimeout(timer); }
}
self.addEventListener('fetch', event => {
    if (event.request.method !== 'GET') return;
    const url = new URL(event.request.url);
    if (url.origin !== self.location.origin) return;
    if (event.request.mode === 'navigate') {
        event.respondWith(network(event.request).then(response => {
            if (response.status >= 500) throw new Error('Server unavailable');
            return response;
        }).catch(async () => (await caches.open(CACHE_NAME)).match(OFFLINE_URL).then(saved => saved ||
            new Response('HealthScout is unavailable. Reconnect and open it once to prepare offline access.',
                {status:503,headers:{'Content-Type':'text/plain;charset=utf-8'}}))));
        return;
    }
    // A fixed allowlist excludes API responses, private pages, queries and remote map tiles.
    if (!PUBLIC_ASSETS.includes(url.pathname) || url.search) return;
    event.respondWith(network(event.request).then(async response => {
        if (response.status >= 500) throw new Error('Server unavailable');
        if (response.ok && response.type !== 'opaque') {
            const cache = await caches.open(CACHE_NAME);
            await cache.put(event.request, response.clone());
        }
        return response;
    }).catch(async () => (await caches.open(CACHE_NAME)).match(event.request).then(saved => saved ||
        new Response('Offline asset unavailable', {status:503}))));
});
self.addEventListener('message', event => {
    if (event.data?.type !== 'HEALTHSCOUT_OFFLINE_STATUS' || !event.ports?.[0]) return;
    event.waitUntil((async () => {
        const cache = await caches.open(CACHE_NAME);
        const ready = (await Promise.all(PUBLIC_ASSETS.map(url => cache.match(url)))).every(Boolean);
        event.ports[0].postMessage({ready});
    })());
});
