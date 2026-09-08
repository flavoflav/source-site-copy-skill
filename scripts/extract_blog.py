# scripts/extract_blog.py [bundle] — Stage 2: dumped HTML -> one structured JSON per node.
# Generic for any repeatable content bundle (blog, news, case_study, ...):
#   python3 scripts/extract_blog.py <bundle>   reads recon/<bundle>/html, writes recon/<bundle>/raw
# Add the site's real selectors at the top of extract() and prefer them over the heuristics.
# bs4 owns all extraction: it tolerates the malformed markup real sites emit, runs
# offline (re-tune a selector without re-scraping), and diffs cleanly between runs.
import json, re, sys
from pathlib import Path
from bs4 import BeautifulSoup

BUNDLE   = sys.argv[1] if len(sys.argv) > 1 else 'blog'
HTML_DIR = Path(f'recon/{BUNDLE}/html')
OUT_DIR  = Path(f'recon/{BUNDLE}/raw'); OUT_DIR.mkdir(parents=True, exist_ok=True)

MONTHS  = 'January|February|March|April|May|June|July|August|September|October|November|December'
DATE_RE = re.compile(rf'\b(?:{MONTHS})\s+\d{{1,2}},\s+\d{{4}}\b')
NAME_RE = re.compile(r"^[A-Z][a-z'-]+(?:\s[A-Z][a-z'-]+){1,3}$")
# Noise to strip from the body — soupsieve supports the case-insensitive `i` flag.
NOISE   = ('form', '[class*="form" i]', '[class*="cta" i]', '[class*="related" i]',
           '[class*="share" i]', '[class*="newsletter" i]', '[class*="author" i]', 'button')
KEEP_ATTRS = {'href', 'src', 'alt', 'colspan', 'rowspan'}  # structural only

def extract(html):
    soup = BeautifulSoup(html, 'html.parser')   # tolerant; swap to 'lxml' if installed
    article = soup.find('article') or soup.find('main') or soup
    root = soup.find(attrs={'data-src-url': True})
    url = root.get('data-src-url') if root else None

    h1 = article.find('h1')
    title = h1.get_text(strip=True) if h1 else ''

    # Subtitle: first moderate, sentence-like <p> whose nearest preceding H1 is the title.
    subtitle = None
    for p in article.find_all('p'):
        if h1 is not None and p.find_previous('h1') is h1:
            t = p.get_text(strip=True)
            if 30 <= len(t) <= 300 and t[-1:] in '.!?':
                subtitle = t
                break

    # Hero: first body image whose Stage-1-stamped naturalWidth (data-nw) >= 600.
    hero = None
    for img in article.find_all('img'):
        w = int(img.get('data-nw') or img.get('width') or 0)
        if w >= 600:
            hero = {'src': img.get('src', ''), 'alt': img.get('alt', '')}
            break

    # Body: the container whose *direct* children hold the most (>=2 <p> and >=1 <h2>).
    body_el, best = None, 0
    for c in article.find_all(['div', 'section', 'article']):
        kids = c.find_all(recursive=False)
        p  = sum(1 for k in kids if k.name == 'p')
        h2 = sum(1 for k in kids if k.name == 'h2')
        score = (p + h2 * 2) if (p >= 2 and h2 >= 1) else 0
        if score > best:
            best, body_el = score, c

    body_html, inline_images = '', []
    if body_el is not None:
        for junk in body_el.select(', '.join(NOISE)):
            junk.decompose()
        for img in body_el.find_all('img'):
            inline_images.append({'src': img.get('src', ''), 'alt': img.get('alt', '')})
        for el in body_el.find_all(True):                       # strip presentation attrs
            el.attrs = {k: v for k, v in el.attrs.items() if k in KEEP_ATTRS}
        body_html = body_el.decode_contents().strip()

    # Date: <time> first, else a "Month DD, YYYY" match in the article text.
    published = None
    time_el = article.find('time')
    if time_el is not None:
        published = time_el.get('datetime') or time_el.get_text(strip=True)
    if not published:
        m = DATE_RE.search(article.get_text(' ', strip=True))
        published = m.group(0) if m else None

    # Author: an "About the author" heading, then the next name line + bio paragraph.
    author = {'name': None, 'bio': None}
    auth_h = article.find(lambda t: t.name in ('h2', 'h3', 'h4')
                          and re.search(r'about the author|meet the author', t.get_text(), re.I))
    if auth_h is not None:
        for el in auth_h.find_all_next(['p', 'strong', 'span']):
            t = el.get_text(strip=True)
            if not author['name'] and NAME_RE.match(t):
                author['name'] = t
            elif author['name'] and el.name == 'p' and len(t) > 30:
                author['bio'] = t
                break

    return {'url': url, 'title': title, 'subtitle': subtitle, 'hero': hero,
            'publishedDate': published, 'bodyHtml': body_html,
            'inlineImages': inline_images, 'author': author}

for path in sorted(HTML_DIR.glob('*.html')):
    rec = extract(path.read_text(encoding='utf-8'))
    rec['slug'] = path.stem
    (OUT_DIR / f'{path.stem}.json').write_text(json.dumps(rec, indent=2))
    print('OK ' if rec['title'] else 'WARN', path.stem, '' if rec['title'] else '(no title)')
