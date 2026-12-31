// scripts/raw_extract.js — one combined eval per page: images, background
// images, hero poster, computed tokens, copy, and band geometry.
//
// Written to recon/raw/<slug>.json by scripts/capture.sh. Step 4 builds the
// media inventory from it; Step 7's render assertions check the build against
// its `bands`, `imgs` and `styles` values.
(function () {
  const imgs = Array.from(document.querySelectorAll('img'))
    .map((i) => ({ src: i.currentSrc || i.src, alt: i.alt || '', w: i.naturalWidth, h: i.naturalHeight }))
    .filter((x) => x.src && !x.src.startsWith('data:'));
  const bgImgs = [];
  document.querySelectorAll('*').forEach((el) => {
    const bi = getComputedStyle(el).backgroundImage;
    if (bi && bi !== 'none' && bi.includes('url(')) {
      const m = bi.match(/url\(["']?([^"')]+)["']?\)/);
      if (m && !m[1].startsWith('data:')) bgImgs.push({ src: new URL(m[1], location.href).href, role: 'bg' });
    }
  });
  // <picture> sources, from the whole document. recon/html holds <main> only, and
  // a CMS often puts the hero band outside it: classify.py reads these first.
  const pictures = Array.from(document.querySelectorAll('picture')).map((pic) => {
    const c = {};
    pic.querySelectorAll('source[srcset]').forEach((s) => {
      const mq = s.getAttribute('media') || '';
      const url = s.getAttribute('srcset').trim().split(',')[0].trim().split(/\s+/)[0];
      const key = mq.includes('min-width') ? 'desktop' : mq.includes('max-width') ? 'mobile' : 'any';
      if (url && !(key in c)) c[key] = url;
    });
    const img = pic.querySelector('img');
    c.imgSrc = img ? img.getAttribute('src') : null;
    return c;
  });
  const heroVideo = document.querySelector('section video, [class*="hero" i] video');
  const rootStyle = getComputedStyle(document.documentElement);
  const customProps = {};
  for (const name of rootStyle) if (name.startsWith('--')) customProps[name] = rootStyle.getPropertyValue(name).trim();
  const sample = (sel) => {
    const el = document.querySelector(sel);
    if (!el) return null;
    const c = getComputedStyle(el);
    return { color: c.color, bg: c.backgroundColor, radius: c.borderRadius, weight: c.fontWeight, size: c.fontSize, family: c.fontFamily };
  };
  const body = getComputedStyle(document.body);
  const typ = (el) => el && { size: getComputedStyle(el).fontSize, weight: getComputedStyle(el).fontWeight,
                              family: getComputedStyle(el).fontFamily, color: getComputedStyle(el).color,
                              lh: getComputedStyle(el).lineHeight };
  const text = [];
  document.querySelectorAll('main h1, main h2, main h3, main h4, main p, main li, main button, main a')
    .forEach((el) => { const t = (el.innerText || '').trim(); if (t && t.length < 800) text.push(`[${el.tagName}] ${t}`); });
  const bands = Array.from(document.querySelectorAll('main > *, main > * > section, body > * > *')).map((el) => {
    const r = el.getBoundingClientRect(); const c = getComputedStyle(el);
    return { tag: el.tagName, y0: Math.round(r.top + scrollY), y1: Math.round(r.bottom + scrollY), bg: c.backgroundColor };
  });
  return JSON.stringify({
    imgs, bgImgs, pictures,
    heroPoster: heroVideo?.poster || null,
    styles: {
      bodyFont: body.fontFamily, bodyColor: body.color, bodyBg: body.backgroundColor, bodySize: body.fontSize,
      h1: typ(document.querySelector('h1')), h2: typ(document.querySelector('h2')),
      customProps,
      interactive: { link: sample('main a[href]'), buttonPrimary: sample('main button, main [class*="btn" i], main a[class*="button" i]') },
    },
    text, bands,
    docHeight: document.documentElement.scrollHeight,
  });
})();
