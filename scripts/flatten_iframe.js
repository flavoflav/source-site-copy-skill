// Hoist a preview harness's iframe document into the parent so `screenshot
// --full` captures the whole page instead of just the viewport.
//
// Root attributes come across too: theme, lang and root custom properties live
// on <html>, and dropping them loses global styling on every page at once.
//
// It also strips harness-injected chrome. A preview harness may set inline
// styles that exist in NO stylesheet — Canvas Workbench injects
// `style="padding: 1rem"` on <main>, which insets every full-bleed band by 32px.
// That is capture chrome, not site styling: neutralise it HERE, never by
// compensating in layout or component code, which would ship the hack.
(function () {
  const iframe = document.querySelector('iframe');
  if (!iframe) return 'no iframe';
  const inner = iframe.contentDocument;
  if (!inner || !inner.body) return 'no inner document';
  for (const a of inner.documentElement.attributes)
    document.documentElement.setAttribute(a.name, a.value);
  document.head.innerHTML = '';
  inner.head
    .querySelectorAll('style, link[rel="stylesheet"], link[rel="preload"]')
    .forEach((s) => document.head.appendChild(s.cloneNode(true)));
  for (const a of inner.body.attributes) document.body.setAttribute(a.name, a.value);
  document.body.innerHTML = '';
  // The hoisted <body> must not paint over out-of-flow layers behind the content.
  inner.body.style.background = 'transparent';
  document.body.appendChild(inner.body);
  document.querySelectorAll('main[style]').forEach((m) => {
    m.style.paddingLeft = '0px'; m.style.paddingRight = '0px';
    m.style.paddingTop = '0px'; m.style.paddingBottom = '0px';
  });
  return 'flattened:' + document.body.innerHTML.length;
})();
