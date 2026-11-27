// Mseto Lab service worker: keeps the rating form usable when the venue Wi-Fi drops.
// Pages and assets: network first, cached copy as fallback. Ratings are queued by rate.js.
const CACHE = "mseto-v2";
const ASSETS = ["/rate", "/static/style.css", "/static/rate.js"];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(ASSETS)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== location.origin) return;
  const cacheable = ASSETS.includes(url.pathname) || url.pathname.startsWith("/api/sessions/");
  if (!cacheable) return;
  e.respondWith(
    fetch(e.request)
      .then((res) => {
        const copy = res.clone();
        if (res.ok) caches.open(CACHE).then((c) => c.put(e.request, copy));
        return res;
      })
      .catch(() => caches.match(e.request, { ignoreSearch: url.pathname === "/rate" }))
  );
});
