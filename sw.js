/* Recipe Box
   Network-first: an online visit stores fresh files and shows them immediately.
   Offline visits use the last copy. Bump CACHE to drop every stored copy at once. */
const CACHE = "recipe-box-v2";

const SHELL = [
  "./index.html",
  "./manifest.json",
  "./icons/favicon-32.png",
  "./icons/apple-touch-icon.png",
  "./icons/icon-192.png",
  "./icons/icon-512.png"
];

self.addEventListener("install", (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE);
    await addAllSafe(cache, SHELL);
    try {
      const res = await fetch("./recipes/index.json", { cache: "no-cache" });
      if (res.ok) {
        const index = await res.clone().json();
        await cache.put("./recipes/index.json", res);
        const ids = Array.isArray(index) ? index : (index.recipes || []);
        await addAllSafe(cache, ids.map((id) => "./recipes/" + String(id).replace(/\.json$/i, "") + ".json"));
      }
    } catch (e) {}
    await self.skipWaiting();
  })());
});

self.addEventListener("activate", (event) => {
  event.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(keys.filter((key) => key !== CACHE).map((key) => caches.delete(key)));
    await self.clients.claim();
  })());
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  let url;
  try { url = new URL(req.url); } catch (e) { return; }
  if (url.origin !== self.location.origin) return;
  if (url.pathname.endsWith("/sw.js")) return;

  event.respondWith((async () => {
    const cache = await caches.open(CACHE);
    try {
      const fresh = await fetch(req.url, { cache: "no-cache", credentials: "same-origin" });
      if (fresh && fresh.ok && fresh.type === "basic" && !fresh.redirected) {
        try { await cache.put(req, fresh.clone()); } catch (err) {}
      }
      return fresh;
    } catch (e) {
      const cached = await caches.match(req) || await caches.match(req.url);
      if (cached) return cached;
      if (req.mode === "navigate") {
        const page = await caches.match("./index.html");
        if (page) return page;
      }
      throw e;
    }
  })());
});

async function addAllSafe(cache, urls) {
  await Promise.all(urls.map(async (url) => {
    try {
      const res = await fetch(url, { cache: "no-cache" });
      if (res && res.ok && !res.redirected) await cache.put(url, res);
    } catch (e) {}
  }));
}
