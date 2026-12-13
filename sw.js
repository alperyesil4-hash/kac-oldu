// Offline support: try the network first, fall back to the last saved copy.
const C = 'kac-oldu-v3';
const SHELL = ['./', './index.html', './manifest.webmanifest', './icon-192.png', './icon-512.png'];
self.addEventListener('install', e => { e.waitUntil(caches.open(C).then(c => c.addAll(SHELL))); self.skipWaiting(); });
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k.startsWith('kac-oldu-') && k !== C).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', e => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'GET') return;
  const mine = u.origin === location.origin || (u.hostname === 'raw.githubusercontent.com' && u.pathname.endsWith('/prices.json'));
  if (!mine) return; // live crypto prices etc. go straight to the network
  e.respondWith(fetch(e.request).then(r => {
    if (r.ok) { const copy = r.clone(); const key = u.hostname === 'raw.githubusercontent.com' ? u.origin + u.pathname : e.request; caches.open(C).then(c => c.put(key, copy)); }
    return r;
  }).catch(() => caches.match(u.hostname === 'raw.githubusercontent.com' ? u.origin + u.pathname : e.request).then(r => r || caches.match('./index.html'))));
});
