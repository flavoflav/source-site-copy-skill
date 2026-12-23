#!/usr/bin/env python3
"""text_check.py <slug> <viewport>
Live copy that the build does not show. Exit 1 when more than 3% of the words in
sentences (lines of four words or more) are gone, or more than two different short
lines (labels, links, headings), counted by how often each appears.

A score cannot be trusted for this: with one whole section blanked out, real
pages still scored 79-99 (page-wide average), so an 80 target would pass them.
Copy that is left out on purpose (a third-party embed):
  python3 scripts/ledger.py skip-text <slug> "words from that line"
"""
import json, re, sys

import ledger

slug, bp = sys.argv[1:3]
live, build = (json.load(open(f'recon/render/{slug}{x}.{bp}.json')) for x in ('', '.wb'))
if 'textLines' not in live:
    sys.exit(f'{slug}.{bp}: the live capture predates textLines; capture the live page again')
# Chinese, Japanese and Korean have no spaces: count each character as a word.
CJK = '\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af'
norm = lambda t: ' '.join(re.findall(rf'[{CJK}]|[^\W{CJK}]+', t.lower()))
page = lambda r: ' ' + '  '.join(norm(t) for t in r['textLines']).replace(' ', '  ') + ' '
times = lambda t, text: text.count(' ' + norm(t).replace(' ', '  ') + ' ')
want, have = page(live), page(build)
allowed = [norm(x) for x in (ledger.read().get('textExceptions') or {}).get(slug, [])]
lines = [t for t in dict.fromkeys(live['textLines']) if norm(t) and not any(x and x in norm(t) for x in allowed)]
words = lambda ts: sum(len(norm(t).split()) for t in ts)
long = [t for t in lines if words([t]) >= 4]
short = list({norm(t): t for t in lines if words([t]) < 4}.values())
lost = [t for t in long if not times(t, have)]
gone = [t for t in short if times(t, have) < times(t, want)]
share = 100 * words(lost) / max(words(long), 1)
print(f'{slug}.{bp}: {share:.1f}% of words in sentences lost ({len(lost)} of {len(long)} lines); {len(gone)} of {len(short)} short lines lost')
for t in lost[:8] + gone[:8]:
    print(f'  LOST: {t[:110]}')
sys.exit(1 if share > 3 or len(gone) > 2 else 0)
