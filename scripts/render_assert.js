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
  const imgs = [...d.querySelectorAll('img')];
  const srcs = imgs.map((i) => i.getAttribute('src') || '');
  const visible = imgs.filter((i) => {
    if (!i.complete || i.naturalWidth === 0) return false;
    const r = i.getBoundingClientRect();
    return r.width > 2 && r.height > 2 && getComputedStyle(i).opacity !== '0';
  });
  const h1 = d.querySelector('h1');
  const hdr = d.querySelector('header');
  const cs = (el, k) => (el ? getComputedStyle(el)[k] : null);
  return JSON.stringify({
    bandCount: bands.length,
    bandBackgrounds: bands.map((b) => cs(b, 'backgroundColor')),
    headerBg: cs(hdr, 'backgroundColor'),
    imgCount: srcs.length,
    visibleImgCount: visible.length,
    duplicateImgSrcs: [...new Set(srcs.filter((s, i) => s && srcs.indexOf(s) !== i))],
    h1: h1 && { size: cs(h1, 'fontSize'), weight: cs(h1, 'fontWeight'), color: cs(h1, 'color'), family: cs(h1, 'fontFamily') },
    fontsLoaded: [...new Set([...d.fonts].filter((f) => f.status === 'loaded').map((f) => f.family.replace(/["']/g, '')))],
    docHeight: d.documentElement.scrollHeight,
    // normalized visible text, for content_check.py (props that never render)
    textDigest: (d.body.innerText || '').replace(/\s+/g, ' ').trim(),
  });
})();
