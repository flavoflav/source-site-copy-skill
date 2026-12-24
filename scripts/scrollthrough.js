// Fires every scroll reveal and lazy load, returns to the top, then removes
// scroll-only states so a full-page screenshot shows the page at rest.
// Runs on BOTH sides of a diff (live and build).
(async function(){
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  // Sections under content-visibility:auto (WP Rocket lazy render and others)
  // have no height until they come near the viewport, so an unscrolled section
  // measures 0px and is missing from the spec. Uncover them first. Only `auto`:
  // `hidden` is content the site hides on purpose.
  const uncover = () => document.querySelectorAll('body, body *').forEach(e => {
    if (getComputedStyle(e).contentVisibility === 'auto') e.style.setProperty('content-visibility', 'visible', 'important'); });
  // Script-driven lazy loaders (WP Rocket, vanilla-lazyload) cancel a load when
  // the element leaves the viewport again, which a fast scroll does. Swap the
  // real URLs in ourselves.
  const unlazy = () => {
    document.querySelectorAll('[data-lazy-srcset]').forEach(e => { if (e.dataset.lazySizes) e.setAttribute('sizes', e.dataset.lazySizes); e.setAttribute('srcset', e.dataset.lazySrcset); });
    document.querySelectorAll('img[data-lazy-src]').forEach(i => { if (i.getAttribute('src') !== i.dataset.lazySrc) i.src = i.dataset.lazySrc; });
    document.querySelectorAll('[data-bg]').forEach(e => { const u = e.getAttribute('data-bg'); if (u) e.style.backgroundImage = /^url\(|gradient\(/.test(u) ? u : 'url("' + u + '")'; });
  };
  document.querySelectorAll('img[loading="lazy"]').forEach(i => i.loading = 'eager');
  uncover(); unlazy();
  const h = window.innerHeight;
  let scrolled = 0;
  // Height is re-read every step because lazy content makes the page grow; the
  // step cap ends an infinite feed.
  for (let y = 0, n = 0; y < document.documentElement.scrollHeight && n < 200; y += h, n++) { window.scrollTo(0, y); await sleep(150); scrolled = Math.max(scrolled, window.scrollY); }
  // A smooth-scroll script or a modal can hold the page at the top: nothing below loads.
  const blocked = scrolled === 0 && document.documentElement.scrollHeight > h * 1.5;
  uncover(); unlazy();
  // Every visible image must be decoded, or the capture holds empty frames.
  const pending = () => [...document.images].filter(i => i.getBoundingClientRect().width > 1 && !(i.complete && i.naturalWidth)).length;
  const t0 = Date.now();
  while (pending() && Date.now() - t0 < 15000) await sleep(200);
  await sleep(1500); // number counters run for about a second once scrolled into view
  // Chat widgets: frames pinned to the window, whatever the vendor calls them.
  // Last, because they arrive late. Live has them, the build never will.
  document.querySelectorAll('iframe').forEach(f => {
    for (let e = f; e && e !== document.body; e = e.parentElement)
      if (getComputedStyle(e).position === 'fixed') return e.style.setProperty('display', 'none', 'important');
  });
  window.scrollTo(0, 0); await sleep(300);
  // Carousels that auto-scroll or auto-play never sit still: hold the first slide.
  // Splide needs a stylesheet rule, because it keeps rewriting the inline transform.
  document.querySelectorAll('.splide.is-initialized').forEach((s, i) => {
    const l = s.querySelector('.splide__list'), f = l && l.querySelector('.splide__slide:not(.splide__slide--clone)');
    if (!f) return;
    l.setAttribute('data-pin', i);
    const a = f.getBoundingClientRect(), b = l.getBoundingClientRect();
    const st = document.createElement('style');
    st.textContent = '.splide__list[data-pin="' + i + '"]{transform:translate(' + (b.left - a.left) + 'px,' + (b.top - a.top) + 'px)!important}';
    document.head.appendChild(st);
  });
  const $ = window.jQuery;
  if ($ && $.fn.slick) $('.slick-initialized').each(function () {
    // another jQuery copy may own this slider; that must not fail the capture
    try { $(this).slick('slickPause'); $(this).slick('slickGoTo', 0, true); } catch (e) {}
  });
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
  return (blocked ? 'SCROLL-BLOCKED ' : '') + document.fonts.status + (n ? ' PENDING_IMAGES=' + n : '');
})()
