# scripts/decompose_signatures.py — rank recurring block structures across pages.
from pathlib import Path
from collections import Counter
from bs4 import BeautifulSoup

sig_pages = {}   # signature -> set of page slugs
sig_count = Counter()
for path in sorted(Path('recon/html').glob('*.html')):
    soup = BeautifulSoup(path.read_text(encoding='utf-8'), 'html.parser')
    main = soup.find('main') or soup.body or soup
    for el in main.find_all(['section', 'div', 'article', 'li'], recursive=True):
        classes = ' '.join(sorted(el.get('class', [])))
        if not classes:                      # unclassed wrappers carry no signal
            continue
        kids = '>'.join(c.name for c in el.find_all(recursive=False) if c.name)
        sig = f'{el.name}.{classes} [{kids}]'
        sig_count[sig] += 1
        sig_pages.setdefault(sig, set()).add(path.stem)

for sig, n in sig_count.most_common(40):
    pages = sig_pages[sig]
    print(f'{n:3d}×  on {len(pages):2d} page(s)  {sig[:110]}')
