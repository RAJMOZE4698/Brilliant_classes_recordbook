if('serviceWorker' in navigator)navigator.serviceWorker.register('/sw.js');
document.querySelectorAll('[data-n]').forEach(e=>{const n=+e.dataset.n,s=performance.now();const f=t=>{const p=Math.min((t-s)/700,1);e.textContent=Math.round(n*p).toLocaleString('en-IN');if(p<1)requestAnimationFrame(f)};requestAnimationFrame(f)});
