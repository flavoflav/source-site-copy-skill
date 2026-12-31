#!/usr/bin/env python3
"""i18n_check.py - is the translated content on Source complete and well formed?

  i18n_check.py --site https://x.cms.acquia.site --bundles article,event
  i18n_check.py --site https://x.cms.acquia.site --bundles article --kinds node,media,menu
  i18n_check.py --site https://x.cms.acquia.site --preflight
  i18n_check.py --selftest

Languages come from recon/languages.json (or --lang fr,de). It reads public
JSON:API only. FAIL (exit 1): a node, page or menu link with no translation, an
image with alt text and no translation (unless recon/i18n/<code>/tm.json maps
that text to itself), rich text whose format is missing or
differs from the original, escaped tags, a literal "∅". WARN: a string identical
to the original (often a name or text already in that language; read them).
Lists can be cached for about 15 minutes.

--preflight asks for a made-up language. A site that honours langCode answers
422; one that ignores it answers 200 and serves the original.
"""
import argparse
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

SKIP_KEYS = {'path', 'langcode', 'default_langcode', 'metatag', 'metatags'}  # metatags are generated
KINDS = ('node', 'page', 'media', 'menu')


def fetch_doc(url):
    try:
        with urllib.request.urlopen(url, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        body = e.read().decode('utf-8', 'replace')
        try:
            body = json.loads(body)['errors'][0]['detail']
        except (ValueError, KeyError, IndexError, TypeError):
            body = body[:200]
        sys.exit(f'FAIL {url}\n  {e.code}: {body}')


def fetch_all(url, pick=lambda item: item['attributes']):
    rows = {}
    while url:
        doc = fetch_doc(url)
        for item in doc['data']:
            rows[item['id']] = pick(item)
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
            elif len(text) >= 25 and ' ' in text and originals.get(where) == text and not where.endswith(('.url', '.uri', '.format', '.inputs')):
                warns.append(f'{where}: same as the original: {text[:60]!r}')
    return fails, warns


def kept(lang):
    """Strings the translation memory deliberately leaves as they are."""
    memory = Path(f'recon/i18n/{lang}/tm.json')
    return {k for k, v in json.loads(memory.read_text()).items() if k == v} if memory.exists() else set()


def media_attrs(item):
    """An image's language and alt text (the alt sits on the file reference)."""
    ref = (item.get('relationships', {}).get('media_image') or {}).get('data') or {}
    return {'langcode': item['attributes'].get('langcode'), 'title': item['attributes'].get('name', ''),
            'alt': (ref.get('meta') or {}).get('alt') or ''}


def media_problems(source, target, lang, keep=()):
    # A visitor only meets the alt text; the name is for editors. An alt that is
    # a person's or company's name reads the same in both languages.
    if not source['alt'] or source['alt'] in keep:
        return [], []
    if target.get('langcode') != lang:
        return [f'not translated (served "{target.get("langcode")}"), alt {source["alt"][:60]!r}'], []
    if '∅' in target['alt']:
        return ['alt: literal ∅'], []
    return [], [f'alt: same as the original: {source["alt"][:60]!r}'] if target['alt'] == source['alt'] else []


def menu_problems(source, target, lang):
    """Menu links carry no usable language mark, so compare the titles."""
    if '∅' in target.get('title', ''):
        return ['title: literal ∅'], []
    same = source.get('title') and target.get('title') == source.get('title')
    return [], [f'title: same as the original: {source["title"][:60]!r}'] if same else []


def report(label, lang, source, target, judge, show):
    """Print one collection's findings; return how many entries fail."""
    failed = warned = 0
    failures, same = [], {}  # field -> examples: many are names, so group them
    for uuid, attrs in source.items():
        fails, warns = judge(attrs, target[uuid], lang) if uuid in target else (['missing from the translated list'], [])
        name = f"{label} {attrs.get('drupal_internal__nid', '')} {attrs.get('title', '')[:40]!r}"
        failures += [f'FAIL {lang} {name}: {f}' for f in fails]
        for w in warns:
            same.setdefault(w.split(':')[0], []).append(f'{name}: {w}')
        failed += bool(fails)
        warned += bool(warns)
    limit = max(show, 20)
    print('\n'.join(failures[:limit]), end='\n' if failures else '')
    if len(failures) > limit:
        print(f'FAIL {lang} {label}: {len(failures) - limit} more (--all lists them)')
    for field, examples in same.items():
        for line in examples[:show]:
            print(f'WARN {lang} {line}')
        if len(examples) > show:
            print(f'WARN {lang} {label} {field}: {len(examples) - show} more the same as the original (--all lists them)')
    print(f'{label} [{lang}]: {len(source)} entries, {failed} failing, {warned} with warnings')
    return failed


def check(site, api, bundles, langs, show=3, kinds=KINDS, menus=()):
    root = f'{site.rstrip("/")}/{api.strip("/")}'
    # (label, path, how to read a row, how to judge it)
    jobs = [(b, f'node/{b}', None, problems) for b in bundles] if 'node' in kinds else []
    if 'page' in kinds:
        jobs.append(('page', 'page', None, problems))
    if 'media' in kinds:
        jobs.append(('image', 'media/image', media_attrs, media_problems))
    if 'menu' in kinds:
        jobs += [(m, f'menu_items/{m}', None, menu_problems) for m in menus]
    bad = 0
    for label, path, pick, judge in jobs:
        # Without a sort, paged results repeat and drop entries.
        sort = {} if path.startswith('menu_items') else {'sort': 'name,created' if judge is media_problems else 'title,created'}
        read = {'pick': pick} if pick else {}
        source = fetch_all(f'{root}/{path}?{urllib.parse.urlencode(sort)}'.rstrip('?'), **read)
        if not source:
            print(f'FAIL {label}: nothing found, so nothing was checked')
            bad += 1
            continue
        for lang in langs:
            query = urllib.parse.urlencode({'langCode': lang, 'includeFallback': '1', **sort})
            target = fetch_all(f'{root}/{path}?{query}', **read)
            keep = kept(lang)
            rule = (lambda a, b, c: media_problems(a, b, c, keep)) if judge is media_problems else judge
            bad += report(label, lang, source, target, rule, show)
            if judge is menu_problems and all(target.get(k, {}).get('title') == v.get('title') for k, v in source.items()):
                print(f'FAIL {lang} {label}: every link has its original title, so the menu is not translated')
                bad += 1
    return 1 if bad else 0


def preflight(site, api):
    url = f'{site.rstrip("/")}/{api.strip("/")}/page?langCode=zz'
    try:
        with urllib.request.urlopen(url, timeout=60) as r:
            status = r.status
    except urllib.error.HTTPError as e:
        status = e.code
    if status == 422:
        print('preflight ok: this site honours langCode')
        return 0
    if status == 200:
        print('FAIL preflight: this site ignores langCode (it served a made-up language). Lists and menus '
              'would stay in the original, and an API edit meant for a translation would hit the original. Tell the user.')
    else:
        print(f'FAIL preflight: {url} answered {status}, so language support is unknown')
    return 1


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
    image = {'langcode': 'en', 'title': 'a.jpg', 'alt': 'A red door'}
    assert media_problems(image, image, 'fr')[0] and media_problems({**image, 'alt': ''}, image, 'fr') == ([], [])
    assert media_problems(image, {**image, 'langcode': 'fr', 'alt': 'Une porte rouge'}, 'fr') == ([], [])
    assert media_problems(image, image, 'fr', {'A red door'}) == ([], [])
    assert menu_problems({'title': 'Home'}, {'title': 'Accueil'}, 'fr') == ([], [])
    assert menu_problems({'title': 'Home'}, {'title': 'Home'}, 'fr')[1] and menu_problems({'title': 'Home'}, {'title': '∅'}, 'fr')[0]
    print('i18n_check selftest ok')
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--site')
    ap.add_argument('--api', default='api', help='JSON:API prefix (api or jsonapi)')
    ap.add_argument('--bundles', help='comma separated node types')
    ap.add_argument('--lang', help='comma separated codes; default from recon/languages.json')
    ap.add_argument('--kinds', default=','.join(KINDS), help='any of node,page,media,menu (default: all)')
    ap.add_argument('--menus', default='main-nav,footer-nav', help='menu machine names')
    ap.add_argument('--preflight', action='store_true', help='does the site honour langCode at all?')
    ap.add_argument('--all', '--all-warnings', dest='all', action='store_true', help='list every finding')
    ap.add_argument('--selftest', action='store_true')
    o = ap.parse_args()
    if o.selftest:
        return selftest()
    kinds = o.kinds.split(',')
    if not o.site or set(kinds) - set(KINDS):
        ap.error(f'--site is required, and --kinds takes {",".join(KINDS)}')
    if o.preflight:
        return preflight(o.site, o.api)
    if 'node' in kinds and not o.bundles:
        ap.error('--bundles is required to check nodes')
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
    return check(o.site, o.api, (o.bundles or '').split(','), langs, 10**9 if o.all else 3, kinds, o.menus.split(','))


if __name__ == '__main__':
    sys.exit(main())
