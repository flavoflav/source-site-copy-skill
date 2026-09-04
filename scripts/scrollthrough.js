(async function(){
  document.querySelectorAll('img[loading="lazy"]').forEach(i => i.loading = 'eager');
  const h = window.innerHeight, H = document.documentElement.scrollHeight;
  for (let y = 0; y < H; y += h) { window.scrollTo(0, y); await new Promise(r => setTimeout(r, 150)); }
  window.scrollTo(0, 0); await new Promise(r => setTimeout(r, 300));
  return document.fonts.status;
})()
