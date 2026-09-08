(function () {
  const MAX_DEPTH = 10;         // sections → row → column → card → text. 7 truncates card internals on CMS markup.
  const TEXT_MAX = 200;
  const KEYS = [
    'display','position','flexDirection','flexWrap','justifyContent','alignItems',
    'gridTemplateColumns','gridTemplateRows','gap','rowGap','columnGap',
    'paddingTop','paddingRight','paddingBottom','paddingLeft',
    'marginTop','marginRight','marginBottom','marginLeft',
    'maxWidth','minHeight',
    'backgroundColor','backgroundImage','backgroundSize','backgroundPosition',
    'color','fontFamily','fontSize','fontWeight','lineHeight','letterSpacing',
    'textTransform','textAlign','textDecorationLine',
    'borderRadius','borderTopWidth','borderBottomWidth','borderColor','borderTopStyle',
    'boxShadow','opacity','objectFit','aspectRatio','overflow','zIndex',
  ];
  // Values that carry no information; dropped from output so only real styling remains.
  const DEFAULTS = {
    display:'block', position:'static',
    paddingTop:'0px', paddingRight:'0px', paddingBottom:'0px', paddingLeft:'0px',
    marginTop:'0px', marginRight:'0px', marginBottom:'0px', marginLeft:'0px',
    lineHeight:'normal', fontWeight:'400', flexDirection:'row', flexWrap:'nowrap', justifyContent:'normal',
    alignItems:'normal', gridTemplateColumns:'none', gridTemplateRows:'none',
    gap:'normal', rowGap:'normal', columnGap:'normal', maxWidth:'none', minHeight:'0px',
    backgroundColor:'rgba(0, 0, 0, 0)', backgroundImage:'none', backgroundSize:'auto',
    backgroundPosition:'0% 0%', letterSpacing:'normal', textTransform:'none',
    textAlign:'start', textDecorationLine:'none', borderRadius:'0px', borderTopWidth:'0px',
    borderBottomWidth:'0px', borderTopStyle:'none', boxShadow:'none', opacity:'1',
    objectFit:'fill', aspectRatio:'auto', overflow:'visible', zIndex:'auto',
  };
  // Inherited type properties are only meaningful on nodes that render text.
  const TYPE_KEYS = new Set(['color','fontFamily','fontSize','fontWeight','lineHeight','letterSpacing','textTransform','textAlign','textDecorationLine']);
  const TEXT_ROLES = new Set(['h1','h2','h3','h4','h5','h6','p','a','button','li','input','quote','text']);
  const ROLE = {
    H1:'h1',H2:'h2',H3:'h3',H4:'h4',H5:'h5',H6:'h6',P:'p',A:'a',BUTTON:'button',
    IMG:'img',PICTURE:'img',SVG:'svg',VIDEO:'video',UL:'list',OL:'list',LI:'li',
    INPUT:'input',TEXTAREA:'input',SELECT:'input',FORM:'form',BLOCKQUOTE:'quote',
    NAV:'nav',HEADER:'header',FOOTER:'footer',SECTION:'section',ARTICLE:'article',
    TABLE:'table',
  };
  const px = v => Math.round(parseFloat(v) || 0);

  function visible(el, cs, r) {
    if (cs.display === 'none' || cs.visibility === 'hidden') return false;
    if (parseFloat(cs.opacity) === 0) return false;
    // A float-based column collapses to height 0 while its children lay out
    // normally — Bootstrap's `.col-*` main-content column does exactly this. A
    // plain rect test discards the container AND everything inside it, which is
    // how an entire page's content silently vanishes from the spec. Fall back to
    // the union of the children before calling it invisible.
    if (r.width < 1 || r.height < 1) return unionRect(el) !== null;
    return true;
  }
  // Bounding box of an element's laid-out descendants, or null if it has none.
  function unionRect(el) {
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity, found = false;
    for (const c of el.children) {
      if (/^(SCRIPT|STYLE|NOSCRIPT|TEMPLATE|LINK|META)$/.test(c.tagName)) continue;
      const cs = getComputedStyle(c);
      if (cs.display === 'none' || cs.visibility === 'hidden') continue;
      let r = c.getBoundingClientRect();
      if (r.width < 1 || r.height < 1) { const u = unionRect(c); if (!u) continue; r = u; }
      x0 = Math.min(x0, r.left); y0 = Math.min(y0, r.top);
      x1 = Math.max(x1, r.right); y1 = Math.max(y1, r.bottom);
      found = true;
    }
    if (!found) return null;
    return { left: x0, top: y0, right: x1, bottom: y1, width: x1 - x0, height: y1 - y0 };
  }
  function ownText(el) {
    let t = '';
    for (const n of el.childNodes) if (n.nodeType === 3) t += n.textContent;
    t = t.replace(/\s+/g, ' ').trim();
    return t ? t.slice(0, TEXT_MAX) : null;
  }
  // A wrapper is a div/span with exactly one element child, no own text, no padding,
  // no background, no border. It adds nothing a builder needs; recurse through it.
  function isWrapper(el, cs) {
    if (!/^(DIV|SPAN)$/.test(el.tagName)) return false;
    if (el.children.length !== 1 || ownText(el)) return false;
    if (px(cs.paddingTop) || px(cs.paddingBottom) || px(cs.paddingLeft) || px(cs.paddingRight)) return false;
    if (cs.backgroundColor !== DEFAULTS.backgroundColor || cs.backgroundImage !== 'none') return false;
    // Border WIDTH, not style: Tailwind preflight sets `* { border-style: solid }`
    // with 0 width, which made every div a non-wrapper on the build side and
    // reported phantom EXTRA nodes in every spec_conform run.
    if (px(cs.borderTopWidth) || px(cs.borderBottomWidth) || px(cs.borderLeftWidth) || px(cs.borderRightWidth) || cs.boxShadow !== 'none') return false;
    if (cs.display === 'grid' || cs.display === 'flex') return false;   // layout wrappers matter
    if (cs.maxWidth !== 'none') return false;                            // containers matter
    return true;
  }
  function role(el, cs) {
    if (ROLE[el.tagName]) return ROLE[el.tagName];
    if (el.getAttribute('role') === 'button') return 'button';
    if (cs.display === 'grid') return 'grid';
    if (cs.display === 'flex' || cs.display === 'inline-flex') return cs.flexDirection.startsWith('column') ? 'col' : 'row';
    return ownText(el) ? 'text' : 'box';
  }
  function styles(cs, isText) {
    const s = {};
    const hasBorder = px(cs.borderTopWidth) || px(cs.borderBottomWidth);
    for (const k of KEYS) {
      const v = cs[k];
      if (v === undefined || v === '' || v === DEFAULTS[k]) continue;
      if (TYPE_KEYS.has(k) && !isText) continue;
      if ((k === 'borderColor' || k === 'borderTopStyle') && !hasBorder) continue;
      s[k] = v;
    }
    return s;
  }
  function walk(el, depth) {
    const cs = getComputedStyle(el);
    let r = el.getBoundingClientRect();
    if (!visible(el, cs, r)) return null;
    if (r.width < 1 || r.height < 1) r = unionRect(el) || r;
    if (el.tagName === 'SCRIPT' || el.tagName === 'STYLE' || el.tagName === 'NOSCRIPT') return null;
    if (isWrapper(el, cs) && depth > 0) return walk(el.children[0], depth);
    const rl = role(el, cs);
    const node = {
      tag: el.tagName.toLowerCase(),
      role: rl,
      rect: { x: Math.round(r.left + scrollX), y: Math.round(r.top + scrollY), w: Math.round(r.width), h: Math.round(r.height) },
      s: styles(cs, TEXT_ROLES.has(rl) || !!ownText(el)),
    };
    if (el.id) node.id = el.id;
    const cls = (el.getAttribute('class') || '').split(/\s+/).filter(Boolean).slice(0, 4);
    if (cls.length) node.cls = cls;                  // reference only — never key on it
    const t = ownText(el); if (t) node.text = t;
    if (el.tagName === 'IMG') {
      node.img = { src: el.currentSrc || el.src, alt: el.alt || '', nw: el.naturalWidth, nh: el.naturalHeight };
    } else if (el.tagName === 'VIDEO') {
      node.video = { src: el.currentSrc || el.src || null, poster: el.poster || null };
    } else if (el.tagName === 'SVG' || el.tagName === 'svg') {
      node.svg = { viewBox: el.getAttribute('viewBox'), fill: cs.fill };
    }
    if (el.tagName === 'A') node.href = el.getAttribute('href');
    const kids = [];
    if (depth < MAX_DEPTH && !node.img && !node.svg && !node.video) {
      for (const c of el.children) { const k = walk(c, depth + 1); if (k) kids.push(k); }
    } else if (el.children.length) {
      node.truncated = el.children.length;
    }
    if (kids.length) node.kids = kids;
    return node;
  }

  // Roots: the children of the PAGE WRAPPER — never of <main>.
  //
  // Rooting at <main> drops whole regions on CMS markup, because a CMS puts
  // chrome regions OUTSIDE <main>: on a stock Drupal/Bootstrap theme the
  // page-title band is `div.region-title`, a SIBLING of the main wrapper, and
  // the sidebar is an <aside> sibling of <main> inside the row. A main-rooted
  // walk emitted neither, so two site-wide components had no measurements at
  // all and the token histogram never saw their colours or type roles.
  //
  // Instead descend from <body> through single-child wrappers to the first
  // element that actually branches, and take its children as the roots.
  let page = document.body;
  for (;;) {
    // "Substantial" excludes skip-links and clearfixes: a 1x1 visually-hidden
    // anchor is a child of <body> on many themes and would otherwise read as a
    // branch, stranding the descent at <body>.
    const kids = Array.from(page.children).filter((c) => {
      if (/^(SCRIPT|STYLE|NOSCRIPT|TEMPLATE|LINK|META)$/.test(c.tagName)) return false;
      const r = c.getBoundingClientRect();
      return r.width * r.height >= 400;
    });
    if (kids.length === 1) { page = kids[0]; continue; }
    break;
  }
  const roots = [];
  for (const c of page.children) {
    if (/^(SCRIPT|STYLE|NOSCRIPT|TEMPLATE|LINK|META)$/.test(c.tagName)) continue;
    const r = c.getBoundingClientRect();
    if (r.width * r.height < 400) continue;
    roots.push(c);
  }
  const sections = [];
  for (const rt of roots) {
    const n = walk(rt, 0);
    if (!n) continue;
    // A bare page-wrapper (no styling of its own, several children) is not a
    // section; its children are. Applied repeatedly so a wrapper nested inside a
    // wrapper still resolves to the real sections.
    const flatten = (node, depth) => {
      if (depth < 3 && node.role === 'box' && node.kids && node.kids.length > 1 && Object.keys(node.s).length === 0) {
        return node.kids.flatMap((k) => flatten(k, depth + 1));
      }
      return [node];
    };
    sections.push(...flatten(n, 0));
  }
  return JSON.stringify({
    url: location.href,
    viewport: { w: innerWidth, h: innerHeight, dpr: devicePixelRatio, scrollHeight: document.documentElement.scrollHeight },
    sections,
  });
})()
