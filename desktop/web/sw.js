// Meleven driver (M11) — Live Network-First PWA Service Worker
// Always loads the latest version straight from your PC (zero stale cache!)
// Shows a clean M11 reconnect screen only if the PC is powered off or unreachable.
const OFFLINE_HTML = `<!DOCTYPE html><html lang="tr"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><title>Meleven driver (M11)</title><style>body{margin:0;min-height:100vh;background:#050806;color:#f3f7f5;font-family:Segoe UI,system-ui,sans-serif;display:grid;place-items:center;padding:24px;text-align:center}.box{background:#0b130e;border:1px solid #00e664;border-radius:18px;padding:26px 22px;max-width:340px;box-shadow:0 0 28px rgba(0,230,100,.14)}h2{margin:0 0 8px;color:#00e664;font-size:18px}p{margin:0 0 16px;color:#8fa698;font-size:13px;line-height:1.45}button{background:#00e664;color:#04130a;border:none;border-radius:10px;padding:11px 22px;font-weight:800;font-size:13px;cursor:pointer}</style></head><body><div class="box"><h2>Meleven driver (M11)</h2><p>Bilgisayarına şu an ulaşılamıyor. PC açık ve aynı Wi-Fi ağındaysan tekrar dene.</p><button onclick="location.reload()">↻ Tekrar Bağlan</button></div></body></html>`;

self.addEventListener("install", () => {
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(self.clients.claim());
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.pathname.startsWith("/api/")) return;

  // Always network-first with cache bypass so PC updates appear immediately on phone!
  event.respondWith(
    fetch(req, { cache: "no-store" }).catch(() => {
      if (req.mode === "navigate") {
        return new Response(OFFLINE_HTML, {
          status: 200,
          headers: { "Content-Type": "text/html; charset=utf-8" },
        });
      }
      return new Response("", { status: 503 });
    })
  );
});
