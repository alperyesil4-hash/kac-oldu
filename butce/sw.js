// Kaç kaldı? moved to /kac-kald-/; remove this old worker.
self.addEventListener('install',()=>self.skipWaiting());
self.addEventListener('activate',e=>e.waitUntil(self.registration.unregister()));
