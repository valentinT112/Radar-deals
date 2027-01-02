// Păstrează doar interfața, ca aplicația să se deschidă și fără semnal. Datele tale nu se păstrează niciodată aici.
const SHELL = "radar-4.0.0", FILES = ["/", "/style.css", "/app.js", "/views.js", "/ui.js", "/manifest.webmanifest", "/icon-192.png"];
self.addEventListener("install", e => e.waitUntil(caches.open(SHELL).then(c => c.addAll(FILES)).then(() => self.skipWaiting())));
self.addEventListener("activate", e => e.waitUntil(caches.keys().then(k => Promise.all(k.filter(x => x !== SHELL).map(x => caches.delete(x)))).then(() => self.clients.claim())));
self.addEventListener("fetch", e => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET" || u.origin !== location.origin || u.pathname.startsWith("/api/") || u.pathname === "/health") return;
  const key = e.request.mode === "navigate" ? "/" : e.request;
  e.respondWith(fetch(e.request).then(r => { if (r.ok) { const c = r.clone(); caches.open(SHELL).then(x => x.put(key, c)); } return r; }).catch(() => caches.match(key).then(r => r || Response.error())));
});
self.addEventListener("push", e => {
  let d = {}; try { d = e.data.json(); } catch { /* mesaj gol */ }
  e.waitUntil(self.registration.showNotification(String(d.title || "Radar Deals"), {body: String(d.body || ""), tag: d.tag, icon: "/icon-192.png", badge: "/icon-192.png", data: {url: d.url}}));
});
self.addEventListener("notificationclick", e => {
  e.notification.close();
  const u = new URL(e.notification.data?.url || "/", location.origin), to = u.origin === location.origin ? u.href : location.origin + "/";
  e.waitUntil(self.clients.matchAll({type: "window"}).then(w => w.length ? w[0].focus().then(c => c.navigate(to)) : self.clients.openWindow(to)));
});
