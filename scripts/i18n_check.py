#!/usr/bin/env python3
"""i18n_check.py - are the translated nodes on Source complete and well formed?

  i18n_check.py --site https://x.cms.acquia.site --bundles article,event
  i18n_check.py --selftest

Languages come from recon/languages.json (or --lang fr,de). It reads public
JSON:API only. FAIL (exit 1): a node with no translation, rich text whose format
is missing or differs from the original, escaped tags, a literal "∅". WARN: a
long string identical to the original (often a name or text already in that
language; read them). Lists can be cached for about 15 minutes.
"""
import argparse
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

SKIP_KEYS = {'path', 'langcode', 'default_langcode', 'metatag'}  # metatag is generated


def fetch_all(url):
    rows = {}
    while url:
        with urllib.request.urlopen(url, timeout=60) as r:
            doc = json.load(r)
        for item in doc['data']:
            rows[item['id']] = item['attributes']
        url = (doc.get('links', {}).get('next') or {}).get('href')
    return rows


def texts(value, where):
    """Yield (path, string) for every string inside an attribute."""
    if isinstance(value, str):
        yield where, value
    elif isinstance(value, list):
        for i, v in enumerate(value):
            yield from texts(v, f'{where}.{i}')
    elif isinstance(value, dict):
        for k, v in value.items():
            if k != 'processed':
                yield from texts(v, f'{where}.{k}')


def problems(source, target, lang):
    """(fails, warns) for one node: its attributes in both languages."""
    fails, warns = [], []
    got = target.get('langcode')
    if got and got != lang:
        return [f'not translated (served "{got}")'], warns
    for key, value in target.items():
        if key in SKIP_KEYS:
            continue
        original = source.get(key)
        for i, item in enumerate(value if isinstance(value, list) else [value]):
            if not (isinstance(item, dict) and 'processed' in item and item.get('value')):
                continue
            before = original[i] if isinstance(original, list) and i < len(original) else original
            want = before.get('format') if isinstance(before, dict) else None
            if not item.get('format') or (want and item['format'] != want):
                fails.append(f'{key}: text format {item.get("format")!r}, original {want!r}')
            if '&lt;p' in (item.get('processed') or ''):
                fails.append(f'{key}: HTML tags are escaped')
        originals = dict(texts(original, key))
        for where, text in texts(value, key):
            if '∅' in text:
                fails.append(f'{where}: literal ∅')
            elif len(text) >= 25 and ' ' in text and originals.get(where) == text and not where.endswith(('.url', '.uri', '.format')):
                warns.append(f'{where}: same as the original: {text[:60]!r}')
    return fails, warns


def check(site, api, bundles, langs, show=3):
    bad = 0
    for bundle in bundles:
        base = f'{site.rstrip("/")}/{api.strip("/")}/node/{bundle}'
        # Without a sort, paged results repeat and drop nodes.
        source = fetch_all(f'{base}?{urllib.parse.urlencode({"sort": "title,created"})}')
        for lang in langs:
            query = urllib.parse.urlencode({'langCode': lang, 'includeFallback': '1', 'sort': 'title,created'})
            target = fetch_all(f'{base}?{query}')
            failed = warned = 0
            same = {}  # field -> examples: many are names, so group them
            for uuid in source:
                attrs = source[uuid]
                fails, warns = problems(attrs, target[uuid], lang) if uuid in target else (['missing from the translated list'], [])
                name = f"{bundle} {attrs.get('drupal_internal__nid', '')} {attrs.get('title', '')[:40]!r}"
                for f in fails:
                    print(f'FAIL {lang} {name}: {f}')
                for w in warns:
                    same.setdefault(w.split(':')[0], []).append(f'{name}: {w}')
                failed += bool(fails)
                warned += bool(warns)
            for field, examples in same.items():
                for line in examples[:show]:
                    print(f'WARN {lang} {line}')
                if len(examples) > show:
                    print(f'WARN {lang} {bundle} {field}: {len(examples) - show} more the same as the original (--all-warnings lists them)')
            print(f'{bundle} [{lang}]: {len(source)} nodes, {failed} failing, {warned} with warnings')
            if not source:
                print(f'FAIL {bundle}: no nodes found, so nothing was checked')
                failed = 1
            bad += failed
    return 1 if bad else 0


def selftest():
    en = {'langcode': 'en', 'title': 'A title that is long enough to compare',
          'body': {'value': '<p>Hi</p>', 'format': 'canvas_html_block', 'processed': '<p>Hi</p>'}}
    good = {'langcode': 'fr', 'title': 'Un titre assez long pour être comparé',
            'body': {'value': '<p>Salut</p>', 'format': 'canvas_html_block', 'processed': '<p>Salut</p>'}}
    bare = {**good, 'body': {'value': '<p>Salut</p>', 'format': None, 'processed': '&lt;p&gt;Salut&lt;/p&gt;'}}
    assert problems(en, good, 'fr') == ([], [])
    assert problems(en, en, 'fr')[0] == ['not translated (served "en")']
    assert len(problems(en, bare, 'fr')[0]) == 2
    assert problems(en, {**good, 'title': '∅'}, 'fr')[0] == ['title: literal ∅']
    assert len(problems(en, {**good, 'title': en['title']}, 'fr')[1]) == 1
    print('i18n_check selftest ok')
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--site')
    ap.add_argument('--api', default='api', help='JSON:API prefix (api or jsonapi)')
    ap.add_argument('--bundles', help='comma separated node types')
    ap.add_argument('--lang', help='comma separated codes; default from recon/languages.json')
    ap.add_argument('--all-warnings', action='store_true')
    ap.add_argument('--selftest', action='store_true')
    o = ap.parse_args()
    if o.selftest:
        return selftest()
    if not (o.site and o.bundles):
        ap.error('--site and --bundles are required')
    if o.lang:
        langs = o.lang.split(',')
    else:
        conf = Path('recon/languages.json')
        if not conf.exists():
            sys.exit('recon/languages.json is missing: run languages.py init, or pass --lang')
        langs = [t['code'] for t in json.loads(conf.read_text())['translations']]
    if not langs:
        print('one language: nothing to check')
        return 0
    return check(o.site, o.api, o.bundles.split(','), langs, 10**9 if o.all_warnings else 3)


if __name__ == '__main__':
    sys.exit(main())
