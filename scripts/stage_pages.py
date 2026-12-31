#!/usr/bin/env python3
"""stage_pages.py shells|pages|collect|status|--selftest [--only slug,slug] [--out DIR]

Prepares a folder from which `canvas push` sends Canvas pages and nothing else.
It never contacts the site itself.

  shells    one empty page per pages/*.json, without components, so the push
            creates the pages and touches nothing else
  pages     the real pages, with the media ids of recon/media-target-ids.json
            and the page ids of recon/source-pages.json filled in
  collect   after a push: save the page ids it wrote; exit 1 while pages are missing
  status    which pages have an id

`shells` and `pages` print the push command to run next. The folder is outside
the project: the CLI and Tailwind skip files that a .gitignore covers.

Why a copy: the push decides "create or update" from a uuid in the page file and
images from `_provenance`. Without the uuid every push creates the page again;
without the provenance every image arrives empty. The files in pages/ are
regenerated and must work in Workbench, so they hold neither.
"""
import hashlib, json, os, re, shutil, sys, tempfile
from pathlib import Path

IDS, PAGES = Path('recon/media-target-ids.json'), Path('recon/source-pages.json')
VIDEO = re.compile(r'\.(mp4|webm|mov|m4v)($|\?)', re.I)
PUSH = 'npx canvas push --no-content-templates --no-page-templates --no-include-brand-kit'
COPY = ('package.json', 'jsconfig.json', 'tsconfig.json', 'components.json')


def load(p, default):
    return json.loads(p.read_text()) if p.exists() else default


def save(p, data):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n')


def records():
    """recon/source-pages.json as {slug: record}; a list or a slug-keyed object."""
    raw = load(PAGES, [])
    rows = raw if isinstance(raw, list) else [{'slug': k, **v} for k, v in raw.items()]
    return {r['slug']: r for r in rows}


def media_ids():
    out = {}
    for key, v in load(IDS, {}).items():
        v = v if isinstance(v, dict) else {'target_id': v}
        if isinstance(v.get('target_id'), int):
            url = v.get('url') or v.get('sourceUrl') or (v.get('resolved') or {}).get('src')
            for k in (key, v.get('localPath')):
                if k:
                    out[k[len('public'):] if k.startswith('public/') else k] = {'id': v['target_id'], 'url': url}
    return out


def is_file(v):
    return isinstance(v, dict) and isinstance(v.get('src'), str)


def fill(elements, ids, where, problems, videos, components):
    for key, el in elements.items():
        if el['type'].removeprefix('js.') not in components or not el['type'].startswith('js.'):
            problems.append(f"{where}: {el['type']} is not a component in src/components (the CLI says \"type: Invalid ...\")")
        for name, v in (el.get('props') or {}).items():
            if is_file(v) and (VIDEO.search(v['src']) or 'poster' in v):
                videos.append(f'{where}: {el["type"]} {key} prop {name}')
            elif is_file(v):
                hit = ids.get(v['src'])
                if hit:
                    el.setdefault('_provenance', {})[name] = {'target_id': hit['id'], 'source_url': v['src']}
                elif not (el.get('_provenance') or {}).get(name):
                    problems.append(f"{where}: no media id for {v['src'][:90]} ({name})")
            elif isinstance(v, str) and v.lstrip()[:1] in ('[', '{') and '/media/' in v:
                def swap(m):
                    hit = ids.get(m[1])
                    if not hit:
                        problems.append(f'{where}: no media id for {m[1]} (inside {name})')
                        return m[0]
                    return json.dumps(hit['url'] or f"/media/{hit['id']}")
                el['props'][name] = re.sub(r'"(/media/[^"]+\.[A-Za-z0-9]+)"', swap, v)


def stage(shells, only, out):
    known, ids, problems, videos, new = records(), media_ids(), [], [], []
    slugs = only or sorted(p.stem for p in Path('pages').glob('*.json'))
    components = {re.search(r'^machineName:\s*[\'"]?([\w-]+)', p.read_text(), re.M)[1] for p in Path('src/components').glob('*/component.yml')}
    staged, seen = {}, {}
    for slug in slugs:
        page = json.loads(Path(f'pages/{slug}.json').read_text())
        path, uuid = page.get('path', ''), known.get(slug, {}).get('uuid') or page.get('uuid')
        if not re.match(r'/[^/]', path):
            problems.append(f'{slug}: path "{path}" fails on the site and leaves an orphan page at every try; use /home and set_homepage')
        if path in seen:
            problems.append(f'{slug}: same path as {seen[path]} ({path})')
        seen[path] = slug
        if known.get(slug) and not uuid:
            problems.append(f'{slug}: {PAGES} has this page without its uuid (list_entities canvas_page shows it); pushing would create it twice')
        if shells and uuid:
            continue
        page = {k: v for k, v in page.items() if k != 'uuid'}
        if shells:
            page = {'title': page['title'], 'path': path, 'description': page.get('description', ''), 'elements': {}}
        else:
            fill(page['elements'], ids, slug, problems, videos, components)
        staged[slug] = {'uuid': uuid, **page} if uuid else page
        if not uuid:
            new.append(slug)
    if problems:
        print(f'{len(problems)} problems, nothing staged:', *problems[:30], sep='\n  ')
        return 1
    if out.exists():
        if not (out / '.stage_pages').exists():
            sys.exit(f'{out} exists and was not made by this script; choose another --out')
        shutil.rmtree(out)
    (out / 'pages').mkdir(parents=True)
    (out / '.stage_pages').write_text('')
    for name in COPY:
        if Path(name).exists():
            shutil.copy(name, out)
    for name in ('node_modules', '.env', 'public'):
        if Path(name).exists():
            os.symlink(Path(name).resolve(), out / name)
    config = {k: v for k, v in load(Path('canvas.config.json'), {}).items() if k not in ('regionsDir', 'layoutPath')}
    config.update(pagesDir='pages', sync={'pages': True, 'contentTemplates': False, 'pageTemplates': False})
    if shells:
        config['componentDir'] = 'no-components'
        (out / 'no-components').mkdir()
    else:
        shutil.copytree('src', out / 'src')
    save(out / 'canvas.config.json', config)
    for slug, page in staged.items():
        save(out / 'pages' / f'{slug}.json', page)
    print(f'{len(staged)} pages staged: {len(new)} to create, {len(staged) - len(new)} to update')
    if new and not shells:
        print('  create:', ', '.join(new))
    if videos:
        print('  set these videos through MCP after every push, the CLI cannot send them:', *videos, sep='\n    ')
    if staged:
        print(f'  next: (cd {out} && {PUSH})')
    return 0


def collect(out):
    known, missing = records(), []
    for p in sorted((out / 'pages').glob('*.json')):
        page = json.loads(p.read_text())
        if not page.get('uuid'):
            missing.append(p.stem)
            continue
        known.setdefault(p.stem, {'slug': p.stem, 'entity_type': 'canvas_page'}).update(uuid=page['uuid'], path=page['path'])
    save(PAGES, list(known.values()))
    print(f'{sum(1 for r in known.values() if r.get("uuid"))} pages have an id in {PAGES}')
    if missing:
        print('not created:', ', '.join(missing), '\n  look for them on the site first (list_entities canvas_page), then stage them again with --only, one at a time')
    return 1 if missing else 0


def status():
    known = records()
    slugs = sorted(p.stem for p in Path('pages').glob('*.json'))
    without = [s for s in slugs if not known.get(s, {}).get('uuid')]
    print(f'{len(slugs) - len(without)}/{len(slugs)} pages have a uuid', *without, sep='\n  ')
    return 1 if without else 0


def selftest():
    import contextlib, io
    os.chdir(tempfile.mkdtemp())
    quiet = contextlib.redirect_stdout(io.StringIO())
    out, img = Path(tempfile.mkdtemp()) / 'push', {'src': '/media/a.jpg', 'alt': 'a'}
    Path('src/components/pic').mkdir(parents=True)
    Path('src/components/pic/component.yml').write_text('name: Pic\nmachineName: pic\n')
    def page(slug, path, props, kind='js.pic'):
        save(Path(f'pages/{slug}.json'), {'title': slug, 'path': path, 'elements': {'e': {'type': kind, 'props': props}}})
    page('home', '/home', {'image': img, 'items': '[{"src":"/media/a.jpg"}]'})
    save(IDS, {'public/media/a.jpg': 7})
    with quiet:
        assert stage(True, None, out) == 0
        shell = load(out / 'pages/home.json', 0)
        assert shell['elements'] == {} and not (out / 'src').exists() and 'uuid' not in shell
        assert collect(out) == 1, 'a page without an id counts as missing'
        save(out / 'pages/home.json', {**shell, 'uuid': 'u1'})
        assert collect(out) == 0 and records()['home']['uuid'] == 'u1'
        assert stage(False, None, out) == 0
        sent = load(out / 'pages/home.json', 0)
        el = sent['elements']['e']
        assert sent['uuid'] == 'u1' and el['_provenance']['image']['target_id'] == 7 and el['props']['image'] == img
        assert el['props']['items'] == '[{"src":"/media/7"}]' and '"uuid"' not in Path('pages/home.json').read_text()
        assert load(out / 'canvas.config.json', 0)['sync'] == {'pages': True, 'contentTemplates': False, 'pageTemplates': False}
        for args in (('root', '/', {}), ('noid', '/n', {'image': {'src': '/media/b.jpg'}}), ('ext', '/x', {'image': {'src': 'https://a.b/c.jpg'}}), ('kind', '/k', {}, 'js.gone'), ('bare', '/b', {}, 'pic'), ('twice', '/home', {})):
            page(*args)
            assert stage(False, None if args[0] == 'twice' else [args[0]], out) == 1, args
            Path(f'pages/{args[0]}.json').unlink()
        save(PAGES, {'home': {'page_id': 3}})
        assert stage(False, None, out) == 1, 'a known page without uuid must not be pushed'
    print('stage_pages selftest ok')
    return 0


if __name__ == '__main__':
    a = sys.argv[1:]
    opt = lambda n, d: a[a.index(n) + 1] if n in a else d
    out, only = Path(opt('--out', f"{tempfile.gettempdir()}/canvas-push-{hashlib.sha1(os.getcwd().encode()).hexdigest()[:8]}")), opt('--only', '')
    run = {'shells': lambda: stage(True, only.split(',') if only else None, out), 'pages': lambda: stage(False, only.split(',') if only else None, out),
           'collect': lambda: collect(out), 'status': status, '--selftest': selftest}.get(a[0] if a else '')
    sys.exit(run() if run else __doc__)
