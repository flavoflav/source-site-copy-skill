// scripts/render_assert.js - what pixels cannot tell you. Run on BOTH sides
// (capture.sh does) and compared by measure.sh. Catches the class of defect a
// diff score is structurally blind to: a band on the wrong ground, a header
// variant that does not match its hero, an image that loads but renders
// nothing (a fill="white" SVG on a white band has naturalWidth > 0 and is
// invisible), the same asset placed twice, a wrong h1.
(function () {
  const d = document;
  const main = d.querySelector('main') || d.body;
  const bands = [...main.children].filter((b) => {
    const r = b.getBoundingClientRect(); return r.height > 2 && r.width > 2;
  });
  // Images in closed panels (display: none) are not expected to show.
  const imgs = [...d.querySelectorAll('img')].filter((i) => i.offsetParent || getComputedStyle(i).position === 'fixed');
  const srcs = imgs.map((i) => i.getAttribute('src') || '');
  const visible = imgs.filter((i) => {
    if (!i.complete || i.naturalWidth === 0) return false;
    const r = i.getBoundingClientRect();
    return r.width > 2 && r.height > 2 && getComputedStyle(i).opacity !== '0';
  });
  const h1 = d.querySelector('h1');
  const hdr = d.querySelector('header');
  const cs = (el, k) => (el ? getComputedStyle(el)[k] : null);
  // Text a visitor can see, one entry per block, for text_check.py (live copy
  // the build lost). innerText is not enough: it includes text clipped out of
  // view, such as a transcript inside a closed video player.
  function textLines() {
    const shown = new Map();
    const seen = (el) => {
      if (shown.has(el)) return shown.get(el);
      const r = el.getBoundingClientRect();
      let ok = r.width > 1 && r.height > 1 && el.checkVisibility({ opacityProperty: true, visibilityProperty: true });
      for (let a = el.parentElement; ok && a && a !== d.body; a = a.parentElement) {
        const c = getComputedStyle(a);
        if (c.display === 'contents' || (c.overflowX === 'visible' && c.overflowY === 'visible')) continue;
        const b = a.getBoundingClientRect();
        ok = Math.min(r.right, b.right) - Math.max(r.left, b.left) > 1 && Math.min(r.bottom, b.bottom) - Math.max(r.top, b.top) > 1;
      }
      shown.set(el, ok);
      return ok;
    };
    const blocks = new Map();
    const w = d.createTreeWalker(d.body, NodeFilter.SHOW_TEXT);
    while (w.nextNode()) {
      const el = w.currentNode.parentElement;
      if (!w.currentNode.data.trim() || !el || /^(SCRIPT|STYLE|NOSCRIPT)$/.test(el.tagName) || !seen(el)) continue;
      let b = el;
      while (b.parentElement && getComputedStyle(b).display.startsWith('inline')) b = b.parentElement;
      blocks.set(b, (blocks.get(b) || '') + w.currentNode.data);
    }
    return [...blocks.values()].map((t) => t.replace(/\s+/g, ' ').trim());
  }
  return JSON.stringify({
    bandCount: bands.length,
    bandBackgrounds: bands.map((b) => cs(b, 'backgroundColor')),
    headerBg: cs(hdr, 'backgroundColor'),
    imgCount: srcs.length,
    visibleImgCount: visible.length,
    duplicateImgSrcs: [...new Set(srcs.filter((s, i) => s && srcs.indexOf(s) !== i))],
    h1: h1 && { size: cs(h1, 'fontSize'), weight: cs(h1, 'fontWeight'), color: cs(h1, 'color'), family: cs(h1, 'fontFamily') },
    fontsLoaded: [...new Set([...d.fonts].filter((f) => f.status === 'loaded').map((f) => f.family.replace(/["']/g, '').toLowerCase()))],
    docHeight: d.documentElement.scrollHeight,
    textLines: textLines(),
    // all page text and labels, shown or in a closed panel, for content_check.py
    // (props that never render)
    textDigest: [
      d.body.innerText || '',
      ...[...d.querySelectorAll('main, header, footer')].map((e) => {
        const w = d.createTreeWalker(e, NodeFilter.SHOW_TEXT);
        const o = [];
        while (w.nextNode()) o.push(w.currentNode.data);
        return o.join(' ');
      }),
      ...[...d.querySelectorAll('[alt],[aria-label],[placeholder],[title]')].flatMap((e) =>
        ['alt', 'aria-label', 'placeholder', 'title'].map((k) => e.getAttribute(k) || '')),
    ].join(' ').replace(/\s+/g, ' ').trim(),
  });
})();
