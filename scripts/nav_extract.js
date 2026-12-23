// scripts/nav_extract.js - main + footer navigation from the live DOM.
//
// Eval once with window.__navState unset to get the DEFAULT state (roots and
// footer columns). nav_capture.sh then hovers each root that opens a panel and
// re-evals with window.__navState = <root index> to collect the panel's links,
// because many sites populate megamenu children only on hover.
(function () {
  // Same-site links become paths. Anything else (another host or subdomain,
  // mailto:, tel:) keeps its full URL, or the menu item would point nowhere.
  const bare = (host) => host.replace(/^www\./, '');
  const abs = (h) => { try { const u = new URL(h, location.href); return /^https?:$/.test(u.protocol) && bare(u.host) === bare(location.host) ? u.pathname + u.search : u.href; } catch { return h; } };
  const vis = (el) => { const r = el.getBoundingClientRect(); const c = getComputedStyle(el); return r.width > 1 && r.height > 1 && c.visibility !== 'hidden' && c.opacity !== '0'; };
  const txt = (el) => (el.innerText || el.textContent || '').replace(/\s+/g, ' ').trim();
  const header = document.querySelector('header, [role="banner"]') || document.body;
  const nav = header.querySelector('nav, [role="navigation"]') || header;
  const rootsEl = [...nav.querySelectorAll(':scope > ul > li, :scope > a, :scope > button, [role="menubar"] > *, :scope > div > ul > li')]
    .filter((el) => vis(el) && txt(el));
  const state = window.__navState;
  if (state !== undefined) {
    const root = rootsEl[state];
    const panel = root.querySelector('[role="menu"],[class*="dropdown" i],[class*="megamenu" i],[class*="submenu" i],ul,div') || root;
    const links = [...panel.querySelectorAll('a[href]')].filter(vis).filter((a) => a !== root.querySelector(':scope > a'));
    const heads = [...panel.querySelectorAll('h2,h3,h4,strong,[class*="heading" i]')].filter(vis).map(txt);
    return JSON.stringify({ index: state, links: links.map((a) => ({ label: txt(a), href: abs(a.getAttribute('href')) })), headings: heads });
  }
  const roots = rootsEl.map((el, i) => {
    const a = el.matches('a') ? el : el.querySelector(':scope > a, :scope > button');
    const hasPanel = !!(el.querySelector('[role="menu"],[class*="dropdown" i],[class*="megamenu" i],[class*="submenu" i],ul') || (a && (a.getAttribute('aria-haspopup') || a.hasAttribute('aria-expanded'))));
    return { index: i, label: txt(a || el).split('\n')[0], href: a && a.getAttribute('href') ? abs(a.getAttribute('href')) : null, kind: hasPanel ? 'dropdown' : 'link' };
  });
  const logoEl = header.querySelector('a[href="/"] img, [class*="logo" i] img, a[href="/"]');
  const sticky = ['sticky', 'fixed'].includes(getComputedStyle(header).position);
  const cta = [...header.querySelectorAll('a[class*="btn" i], a[class*="button" i], a[class*="cta" i]')].filter(vis).map((a) => ({ label: txt(a), href: abs(a.getAttribute('href')) }))[0] || null;
  const footer = document.querySelector('footer, [role="contentinfo"]');
  const columns = [];
  if (footer) {
    const lists = [...footer.querySelectorAll('ul, nav, [class*="column" i], [class*="col-" i]')].filter((l) => l.querySelectorAll('a[href]').length >= 2 && !l.querySelector('ul ul'));
    const seen = new Set();
    for (const l of lists) {
      const links = [...l.querySelectorAll('a[href]')].filter(vis).filter((a) => !seen.has(a));
      if (links.length < 2) continue;
      links.forEach((a) => seen.add(a));
      let h = l.previousElementSibling; while (h && !/^H[1-6]$|^P$|^STRONG$/.test(h.tagName)) h = h.previousElementSibling;
      const heading = h ? txt(h) : (l.closest('[class*="col" i]')?.querySelector('h2,h3,h4,strong') ? txt(l.closest('[class*="col" i]').querySelector('h2,h3,h4,strong')) : '');
      columns.push({ heading, links: links.map((a) => ({ label: txt(a), href: abs(a.getAttribute('href')) })) });
    }
  }
  const social = footer ? [...footer.querySelectorAll('a[href*="facebook"],a[href*="twitter"],a[href*="x.com"],a[href*="linkedin"],a[href*="instagram"],a[href*="youtube"]')].map((a) => ({ label: a.getAttribute('aria-label') || txt(a) || a.hostname, href: a.href })) : [];
  const legal = footer ? [...footer.querySelectorAll('a[href]')].filter((a) => /privacy|terms|disclaimer|accessib|cookie|legal/i.test(txt(a) + a.getAttribute('href'))).map((a) => ({ label: txt(a), href: abs(a.getAttribute('href')) })) : [];
  const copyright = footer ? (txt(footer).match(/©[^\n]{0,80}/) || [null])[0] : null;
  return JSON.stringify({
    nav: { logo: logoEl ? { text: logoEl.tagName === 'IMG' ? logoEl.alt : txt(logoEl), image: logoEl.tagName === 'IMG' ? logoEl.currentSrc : null } : null,
           sticky, background: { top: getComputedStyle(header).backgroundColor }, menuMachineName: 'main-nav', items: roots, cta,
           search: { present: !!header.querySelector('[type="search"], [aria-label*="search" i], [class*="search" i]') },
           mobile: { drawer: !!header.querySelector('[class*="hamburger" i], [aria-label*="menu" i], [class*="toggle" i]') } },
    footer: { menuMachineName: 'footer-nav', columns, legalLinks: legal, socialLinks: social, copyright },
  });
})();
