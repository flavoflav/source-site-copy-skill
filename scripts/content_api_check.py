#!/usr/bin/env python3
"""content_api_check.py - does imported content reach a visitor? (Step 4c)

  content_api_check.py --site https://x.cms.acquia.site --bundle blog_post --expected 89
  content_api_check.py --selftest

Reads the public site without signing in; changes nothing. FAIL (exit 1): the
number of nodes differs from --expected or from the site's own count, entries
hidden from visitors, a node without an address, an image that cannot be
included, body text missing from the served HTML. WARN: images without alt text.
Lists can be cached: a wrong count just after an import is worth a second look.
"""
import argparse
import html
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

BODY_MIN = 0.8  # share of body samples that must be in the served HTML


def get(url):
    """(status, text). An error status is an answer here, not an exception."""
    request = urllib.request.Request(url, headers={'User-Agent': 'content-api-check'})
    try:
        with urllib.request.urlopen(request, timeout=60) as r:
            return r.status, r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode('utf-8', 'replace')


def detail(text):
    try:
        return json.loads(text)['errors'][0]['detail']
    except (ValueError, KeyError, IndexError, TypeError):
        return 'not a JSON:API answer: check --site, --api and --bundle'


def collection(url):
    """Every row, plus the first page's meta. Follows links.next to the end."""
    rows, meta = [], None
    while url:
        status, text = get(url)
        if status != 200:
            sys.exit(f'FAIL {url}\n  {status}: {detail(text)}')
        doc = json.loads(text)
        rows += doc['data']
        meta = doc.get('meta', {}) if meta is None else meta
        if doc.get('meta', {}).get('omitted'):
            meta['omitted'] = True
        url = (doc.get('links', {}).get('next') or {}).get('href')
    return rows, meta


def words(text):
    """Lower-case words. Bound props sit in the HTML as escaped JSON, so undo
    both kinds of escaping before the tags go."""
    text = html.unescape(html.unescape(text))
    text = re.sub(r'\\+u([0-9a-fA-F]{4})', lambda m: chr(int(m[1], 16)), text)
    text = re.sub(r'\\+[nrt]', ' ', text).replace('\\', '')
    text = re.sub(r'</?[a-zA-Z][^<>]*>', ' ', html.unescape(text))
    return ' '.join(re.findall(r'\w+', text.lower()))


def body_share(body, page):
    """(found, samples): four-word samples of the body present in the page."""
    # Keep attribute values: that is where bound props live.
    page = words(re.sub(r'<(?=[^<>]*\bprops=)', ' ', page))
    w = words(body).split()
    samples = [' '.join(w[i:i + 4]) for i in range(0, len(w) - 3, 15)]
    return sum(s in page for s in samples), len(samples)


def image_fields(rows):
    found = set()
    for row in rows:
        for name, rel in row.get('relationships', {}).items():
            data = rel.get('data')
            for item in data if isinstance(data, list) else [data]:
                if item and item.get('type') == 'media--image':
                    found.add(name)
    return sorted(found)


def check(site, api, bundle, expected, pages):
    fails, warns = [], []
    base = f'{site.rstrip("/")}/{api.strip("/")}/node/{bundle}'
    rows, meta = collection(f'{base}?{urllib.parse.urlencode({"sort": "title,created"})}')
    unique = len({r['id'] for r in rows})
    print(f'{bundle}: {unique} nodes visible to a visitor')
    if not rows:
        fails.append('no nodes: not published, or not visible without signing in')
    if expected is not None and unique != expected:
        fails.append(f'{unique} nodes, expected {expected}')
    if meta.get('count') not in (None, unique):
        fails.append(f'the site counts {meta["count"]} nodes but served {unique}')
    if meta.get('omitted'):
        fails.append('the site is hiding entries from visitors (meta.omitted)')
    bare = [r['attributes'].get('title') for r in rows if not (r['attributes'].get('path') or {}).get('alias')]
    if bare:
        fails.append(f'{len(bare)} nodes without an address, e.g. {bare[0]!r}')

    for field in image_fields(rows):
        query = urllib.parse.urlencode({'include': f'{field}.media_image', 'page[limit]': 50, 'sort': 'title,created'})
        status, text = get(f'{base}?{query}')
        if status != 200:
            fails.append(f'include={field}.media_image: {status}: {detail(text)}')
            continue
        media = [i for i in json.loads(text).get('included', []) if i['type'] == 'media--image']
        metas = [((m['relationships'].get('media_image') or {}).get('data') or {}).get('meta', {}) for m in media]
        blank = sum(not m.get('alt') for m in metas)
        print(f'  {field}: {len(media)} images included in the first page')
        if blank:
            warns.append(f'{field}: {blank} of {len(media)} images have no alt text (right only for decoration)')

    # The longest bodies: a stub of ten words proves nothing.
    def body_of(row):
        body = row['attributes'].get('body')
        body = body[0] if isinstance(body, list) and body else body
        return (body.get('processed') or '') if isinstance(body, dict) else ''
    picked = [r for r in sorted(rows, key=lambda r: -len(body_of(r)))
              if (r['attributes'].get('path') or {}).get('alias') and body_of(r)][:pages]

    def served(row):
        path = row['attributes']['path']['alias']
        status, text = get(site.rstrip('/') + urllib.parse.quote(path))
        return path, status, body_share(body_of(row), text) if status == 200 else (0, 0)
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(served, picked))
    for path, status, (found, total) in results:
        if status != 200:
            fails.append(f'{path}: {status} for a visitor')
        elif total and found / total < BODY_MIN:
            fails.append(f'{path}: {found} of {total} body samples in the served HTML - bind the body to a prop in the content template')
    good = [r for r in results if r[1] == 200 and r[2][1] and r[2][0] / r[2][1] >= BODY_MIN]
    print(f'  body text in the served HTML: {len(good)} of {len(results)} pages checked')
    if rows and not picked:
        warns.append('no body field to check: read one page logged out')
    for w in warns:
        print(f'WARN {bundle} {w}')
    for f in fails:
        print(f'FAIL {bundle} {f}')
    return 1 if fails else 0


def selftest():
    text = ' '.join(f'word{n}' for n in range(60))
    body = f'<p>{text} caf\u00e9 &amp; bar</p>'
    bound = html.escape(json.dumps({'content': ['raw', body]}))
    island = f'<html><canvas-island props="{bound}"></canvas-island></html>'
    assert body_share(body, island)[0] == body_share(body, island)[1] > 3
    assert body_share(body, f'<main>{body}</main>')[0] > 3
    assert body_share(body, '<html><canvas-island props="{}"></canvas-island></html>')[0] == 0
    rows = [{'relationships': {'hero': {'data': None}, 'uid': {'data': {'type': 'user--user'}}}},
            {'relationships': {'hero': {'data': {'type': 'media--image'}}, 'gallery': {'data': [{'type': 'media--image'}]}}}]
    assert image_fields(rows) == ['gallery', 'hero']
    assert detail('{"errors":[{"detail":"no such field"}]}') == 'no such field' and detail('<html>').startswith('not a JSON:API')
    print('content_api_check selftest ok')
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--site')
    ap.add_argument('--api', default='api', help='JSON:API prefix (api or jsonapi)')
    ap.add_argument('--bundle')
    ap.add_argument('--expected', type=int, help='nodes you imported')
    ap.add_argument('--pages', type=int, default=4, help='node pages to read (default 4)')
    ap.add_argument('--selftest', action='store_true')
    o = ap.parse_args()
    if o.selftest:
        return selftest()
    if not (o.site and o.bundle):
        ap.error('--site and --bundle are required')
    return check(o.site, o.api, o.bundle, o.expected, o.pages)


if __name__ == '__main__':
    sys.exit(main())
