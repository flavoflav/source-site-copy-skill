#!/usr/bin/env python3
"""fetch_list.py <list.txt> -d <dir> [--delay 0.5]

Downloads a URL list from a live site, one file at a time. Takes the aria2c
input format (URL line, optional "  out=path" line). Files already on disk are
skipped, so a re-run resumes. A host that answers 429/503, or fails 3 times in a
row, is left alone for the rest of the run: exit 75. Other failures: exit 1.

SITECOPY_FAST=1 hands the list to aria2c with 16 connections instead. Only for a
site you own or that allowlisted you.
"""
import argparse, json, os, sys, time, urllib.error, urllib.request
from collections import Counter
from pathlib import Path
from urllib.parse import unquote, urlparse

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('list'); ap.add_argument('-d', '--dir', required=True); ap.add_argument('--delay', type=float, default=0.5)
o = ap.parse_args()
if os.environ.get('SITECOPY_FAST') == '1':
    os.execvp('aria2c', ['aria2c', '-j', '16', '-d', o.dir, '-i', o.list, '--max-tries=3', '--retry-wait=2', '--auto-file-renaming=false'])

FLAG = Path('recon/.live-blocked'); COOL = int(os.environ.get('LIVE_COOLDOWN', 1800))
try: site = urlparse(json.loads(Path('recon/pages.json').read_text())[0]['url']).netloc
except Exception: site = None

jobs = []
for line in Path(o.list).read_text().splitlines():
    if line[:1].isspace():
        if line.strip().startswith('out=') and jobs: jobs[-1][1] = line.strip()[4:]
    elif line.strip() and not line.startswith('#'):
        u = line.split('\t')[0].strip(); jobs.append([u, unquote(urlparse(u).path.rsplit('/', 1)[-1]) or 'index.html'])

base = Path(o.dir).resolve(); streak, stopped, taken, n = Counter(), {}, {}, Counter()
try:
    if FLAG.exists() and time.time() - int(FLAG.read_text().split()[0]) < COOL: stopped[site] = 'still blocked from an earlier run'
except (ValueError, IndexError): pass
for url, out in jobs:
    host = urlparse(url).netloc; dest = (base / out).resolve()
    if base not in dest.parents: print(f'SKIP {url}: {out} is outside {o.dir}'); n['failed'] += 1; continue
    if taken.setdefault(dest, url) != url: print(f'SKIP {url}: same file name as {taken[dest]}; give it an out= line'); n['failed'] += 1; continue
    if dest.exists() and dest.stat().st_size: n['already there'] += 1; continue
    if host in stopped: n['not tried'] += 1; continue
    dest.parent.mkdir(parents=True, exist_ok=True); part = dest.with_name(dest.name + '.part')
    time.sleep(o.delay)
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 site-copy'}), timeout=60) as r, open(part, 'wb') as f:
            while chunk := r.read(1 << 16): f.write(chunk)
            want = r.headers.get('Content-Length')
        if want and part.stat().st_size != int(want): raise OSError('transfer cut short')
        part.replace(dest); n['downloaded'] += 1; streak[host] = 0
    except Exception as ex:
        part.unlink(missing_ok=True); n['failed'] += 1; print(f'FAIL {url}: {ex}')
        code = ex.code if isinstance(ex, urllib.error.HTTPError) else None
        if code in (404, 410): streak[host] = 0; continue          # missing file, healthy host
        streak[host] += 1
        if code in (429, 503) or streak[host] >= 3:
            stopped[host] = str(ex); print(f'STOP {host}: {ex}. Nothing more is requested from it in this run.')
            if host == site: FLAG.write_text(f'{int(time.time())}\n{ex} while downloading from {host}\n')
print(', '.join(f'{v} {k}' for k, v in n.items()) or 'nothing to do')
sys.exit(75 if n['not tried'] or stopped else 1 if n['failed'] else 0)
