const CACHE="ai-crypto-signals-v7";
const CORE=["./","./index.html","./styles.css","./app.js","./chart-data.js","./analysis.js","./modules.js","./signal-filters.js","./manifest.webmanifest","./icon.svg"];
self.addEventListener("install",e=>e.waitUntil(caches.open(CACHE).then(c=>c.addAll(CORE))));
self.addEventListener("activate",e=>e.waitUntil((async()=>{const names=await caches.keys();await Promise.all(names.filter(name=>name.startsWith("ai-crypto-signals-")&&name!==CACHE).map(name=>caches.delete(name)));await self.clients.claim();})()));
self.addEventListener("fetch",e=>{
  const u=new URL(e.request.url);
  if(e.request.method!=="GET"||u.origin!==self.location.origin||u.pathname.includes("/data/")||u.pathname.startsWith("/api/"))return;
  e.respondWith(caches.match(e.request).then(r=>r||fetch(e.request).then(res=>{
    const copy=res.clone();caches.open(CACHE).then(c=>c.put(e.request,copy));return res;
  })));
});
