// scripts/dump_article.js - Stage 1 of the content-type scrape, run by
// scripts/dump_bundle.sh after the page has loaded and been scrolled through.
//
// The browser's only job: resolve URLs to absolute, stamp each <img> with its
// rendered naturalWidth/Height (BeautifulSoup cannot compute these), tag the
// root with the source URL, and hand back the article HTML. No field
// extraction here: that is Stage 2 (scripts/extract_blog.py), offline.
(function () {
  const abs = (u) => { try { return new URL(u, location.href).href; } catch (e) { return u; } };
  const scope = document.querySelector('article') || document.querySelector('main') || document.body;
  // Work on a copy: the page itself stays as it loaded.
  const live = Array.from(scope.querySelectorAll('img'));
  const copy = scope.cloneNode(true);
  Array.from(copy.querySelectorAll('img')).forEach((img, i) => {
    const from = live[i] || img;
    const src = abs(from.currentSrc || from.src || img.getAttribute('src') || '');
    if (src) img.setAttribute('src', src);
    img.setAttribute('data-nw', String(from.naturalWidth || 0));
    img.setAttribute('data-nh', String(from.naturalHeight || 0));
    img.removeAttribute('srcset');
    img.removeAttribute('sizes');
  });
  copy.querySelectorAll('a[href]').forEach((a) => a.setAttribute('href', abs(a.getAttribute('href'))));
  copy.querySelectorAll('script, style, noscript, template').forEach((e) => e.remove());
  copy.setAttribute('data-src-url', location.href);
  copy.setAttribute('data-lang', document.documentElement.lang || '');
  return copy.outerHTML;
})()
