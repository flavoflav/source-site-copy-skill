// Fires every scroll reveal and lazy load, returns to the top, then removes
// scroll-only states so a full-page screenshot shows the page at rest.
// Runs on BOTH sides of a diff (live and build).
(async function(){
  // Script-driven lazy loaders (WP Rocket, vanilla-lazyload) cancel a load when
  // the element leaves the viewport again, which a fast scroll does. Swap the
  // real URLs in ourselves.
  const unlazy = () => {
    document.querySelectorAll('[data-lazy-srcset]').forEach(e => { if (e.dataset.lazySizes) e.setAttribute('sizes', e.dataset.lazySizes); e.setAttribute('srcset', e.dataset.lazySrcset); });
    document.querySelectorAll('img[data-lazy-src]').forEach(i => { if (i.getAttribute('src') !== i.dataset.lazySrc) i.src = i.dataset.lazySrc; });
    document.querySelectorAll('[data-bg]').forEach(e => { const u = e.getAttribute('data-bg'); if (u) e.style.backgroundImage = /^url\(|gradient\(/.test(u) ? u : 'url("' + u + '")'; });
  };
  document.querySelectorAll('img[loading="lazy"]').forEach(i => i.loading = 'eager');
  unlazy();
  const h = window.innerHeight, H = document.documentElement.scrollHeight;
  for (let y = 0; y < H; y += h) { window.scrollTo(0, y); await new Promise(r => setTimeout(r, 150)); }
  unlazy();
  // Every visible image must be decoded, or the capture holds empty frames.
  const pending = () => [...document.images].filter(i => i.getBoundingClientRect().width > 1 && !(i.complete && i.naturalWidth)).length;
  const t0 = Date.now();
  while (pending() && Date.now() - t0 < 15000) await new Promise(r => setTimeout(r, 200));
  // Chat widgets: frames pinned to the window, whatever the vendor calls them.
  // Last, because they arrive late. Live has them, the build never will.
  document.querySelectorAll('iframe').forEach(f => {
    for (let e = f; e && e !== document.body; e = e.parentElement)
      if (getComputedStyle(e).position === 'fixed') return e.style.setProperty('display', 'none', 'important');
  });
  window.scrollTo(0, 0); await new Promise(r => setTimeout(r, 300));
  // Parallax scripts set a transform on scroll and do not undo it at the top.
  document.querySelectorAll('[class*="parallax" i]').forEach(e => e.style.removeProperty('transform'));
  // A playing video is never the same twice. Clip it away so the fallback image
  // behind it shows; the build must put its poster behind the video too. Not
  // visibility or opacity: spec_extract.js would drop the video from the spec.
  document.querySelectorAll('video').forEach(v => { v.pause(); v.style.setProperty('clip-path', 'inset(100%)', 'important'); });
  // A "reveal" footer is position:fixed under the page, with an empty spacer of
  // the same height. A full-page screenshot leaves that spacer blank.
  document.querySelectorAll('footer').forEach(f => {
    if (getComputedStyle(f).position !== 'fixed') return;
    const fh = f.getBoundingClientRect().height, p = f.previousElementSibling;
    if (p && !p.textContent.trim() && !p.querySelector('img,video,svg,iframe') && Math.abs(p.getBoundingClientRect().height - fh) <= 2)
      p.style.setProperty('display', 'none', 'important');
    f.style.setProperty('position', 'relative', 'important');
  });
  const n = pending();
  return document.fonts.status + (n ? ' PENDING_IMAGES=' + n : '');
})()
