#!/usr/bin/env python3
"""languages.py - which languages this copy has (recon/languages.json).

  languages.py detect <site-url>                 what the home page declares
  languages.py init --primary en                 one language
  languages.py init --primary en --add fr:live --add de
  languages.py targets                           "code source", one per line

`fr:live` takes the live site's own French where a page has one and translates
the rest; `de` (or `de:translate`) translates everything from the primary.
Run init only with the user's answer. `detect` is a hint, never the answer.
"""
import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sitemap  # noqa: E402  paced fetch and the live-site stop rule

FILE = Path('recon/languages.json')
CODE = re.compile(r'^[a-z]{2,3}(-[a-z]{2,4})?$')


class Declared(HTMLParser):
    def __init__(self):
        super().__init__()
        self.html_lang, self.alternates = None, {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'html':
            self.html_lang = a.get('lang')
        code = (a.get('hreflang') or '').lower()
        if code and code != 'x-default' and a.get('href'):
            self.alternates.setdefault(code, a['href'])


def detect(url):
    sitemap.check_block()
    page = Declared()
    page.feed(sitemap.fetch(url).decode('utf-8', 'replace'))
    print(json.dumps({'htmlLang': page.html_lang,
                      'declared': {k: urljoin(url, v) for k, v in page.alternates.items()}},
                     indent=1, ensure_ascii=False))


def init(primary, adds):
    primary = primary.lower()
    translations = []
    for item in adds:
        code, _, source = item.lower().partition(':')
        source = source or 'translate'
        if not CODE.match(code) or source not in ('live', 'translate'):
            sys.exit(f'bad --add "{item}": use a language code, optionally :live or :translate')
        if code == primary or code in [t['code'] for t in translations]:
            sys.exit(f'"{code}" is listed twice')
        translations.append({'code': code, 'source': source})
    if not CODE.match(primary):
        sys.exit(f'bad --primary "{primary}"')
    FILE.parent.mkdir(exist_ok=True)
    FILE.write_text(json.dumps({'multilingual': bool(translations), 'primary': primary,
                                'translations': translations}, indent=1) + '\n')
    print(f'{FILE}: primary {primary}; ' + (', '.join(f"{t['code']} ({t['source']})" for t in translations) or 'no translations'))


def load():
    if not FILE.exists():
        sys.exit(f'{FILE} is missing: ask the Step 0.5 language questions, then run languages.py init')
    return json.loads(FILE.read_text())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('detect').add_argument('url')
    i = sub.add_parser('init')
    i.add_argument('--primary', required=True)
    i.add_argument('--add', action='append', default=[])
    sub.add_parser('targets')
    o = ap.parse_args()
    if o.cmd == 'detect':
        detect(o.url)
    elif o.cmd == 'init':
        init(o.primary, o.add)
    else:
        for t in load()['translations']:
            print(t['code'], t['source'])


if __name__ == '__main__':
    main()
