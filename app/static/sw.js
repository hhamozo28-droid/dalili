/* dalili — Service Worker (PWA)
   - يخزّن واجهة التطبيق الثابتة (CSS/JS/الأيقونات/صفحة العمل بدون إنترنت)
   - صفحات المحتوى (الدليل/الدروس) تُطلب من الشبكة أولاً ثم من الذاكرة المؤقتة
   - لا يخزّن أي طلبات POST (التوليد/الدخول) ولا أي محتوى خاص إلا بعد فتحه
*/
const CACHE_VERSION = "dalili-v1";
const APP_SHELL = [
  "/static/css/style.css",
  "/static/js/main.js",
  "/static/manifest.webmanifest",
  "/static/icons/icon-192.png",
  "/static/icons/icon-512.png",
  "/static/favicon-32.png",
  "/offline",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_VERSION).then((cache) => cache.addAll(APP_SHELL)).then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE_VERSION).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;

  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  // لا نتدخّل في مسارات الفحص أو تسجيل الخروج
  if (url.pathname.startsWith("/api/") || url.pathname === "/logout") return;

  // 1) التنقّل بين الصفحات: الشبكة أولاً، وعند الانقطاع نعرض الصفحة المخزّنة أو صفحة العمل بدون إنترنت
  if (req.mode === "navigate") {
    event.respondWith(
      fetch(req)
        .then((res) => {
          const copy = res.clone();
          caches.open(CACHE_VERSION).then((cache) => cache.put(req, copy)).catch(() => {});
          return res;
        })
        .catch(() =>
          caches.match(req).then((cached) => cached || caches.match("/offline"))
        )
    );
    return;
  }

  // 2) الملفات الثابتة: من الذاكرة المؤقتة أولاً مع تحديث في الخلفية
  if (url.pathname.startsWith("/static/")) {
    event.respondWith(
      caches.match(req).then((cached) => {
        const network = fetch(req)
          .then((res) => {
            const copy = res.clone();
            caches.open(CACHE_VERSION).then((cache) => cache.put(req, copy)).catch(() => {});
            return res;
          })
          .catch(() => cached);
        return cached || network;
      })
    );
  }
});
