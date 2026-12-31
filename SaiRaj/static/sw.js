// Only design files are cached. Student data is never stored on the device.
const C='sbc-v1';
self.addEventListener('install',e=>e.waitUntil(caches.open(C).then(c=>c.addAll(['/static/style.css','/static/app.js']))));
self.addEventListener('fetch',e=>{if(new URL(e.request.url).pathname.startsWith('/static/'))e.respondWith(fetch(e.request).catch(()=>caches.match(e.request)))});
