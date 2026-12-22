// 렛츠인슈 셸 캐시 — 화면(HTML)은 네트워크 우선, 정적 자산은 캐시 우선.
const CACHE = 'lets-insu-shell-v3';
self.addEventListener('install', e => {
  self.skipWaiting();
  e.waitUntil(caches.open(CACHE).then(c => Promise.allSettled([c.add('./'), c.add('./manifest.webmanifest')])));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k.startsWith('lets-insu-') && k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.destination === 'iframe' || /\.pdf$/.test(new URL(req.url).pathname)) return;   // 약관 원문은 캐시에 쌓지 않는다
  if (req.mode === 'navigate') {
    e.respondWith(
      fetch(req).then(r => { const copy = r.clone(); caches.open(CACHE).then(c => c.put(req, copy)); return r; })
        .catch(() => caches.match(req).then(r => r || caches.match('./')))
    );
    return;
  }
  e.respondWith(caches.match(req).then(r => r || fetch(req)));
});
