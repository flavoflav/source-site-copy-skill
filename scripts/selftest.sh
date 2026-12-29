#!/usr/bin/env bash
# scripts/selftest.sh - run ONCE at Step 0.5, from the project root, after
# copying the skill's scripts/ into the project. Proves the toolchain and the
# scorer before any capture: lint every shipped script, then score three
# known-answer images (blank ~0, self 100, shifted somewhere between).
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"; fail=0
for t in agent-browser vips vipsheader vipsthumbnail odiff jq python3 exiftool aria2c; do
  command -v "$t" >/dev/null || { echo "MISSING tool: $t"; fail=1; }
done
python3 -c "import numpy, PIL, bs4" 2>/dev/null || { echo "MISSING python: numpy pillow beautifulsoup4 (pip install --break-system-packages numpy pillow beautifulsoup4)"; fail=1; }
if command -v shellcheck >/dev/null; then shellcheck -S warning "$HERE"/*.sh || fail=1; else echo "  (shellcheck not installed - skipping shell lint)"; fi
for f in "$HERE"/*.py; do python3 -m py_compile "$f" || fail=1; done
for f in "$HERE"/*.js; do node --check "$f" 2>/dev/null || fail=1; done
python3 "$HERE/i18n_check.py" --selftest || fail=1
python3 "$HERE/content_api_check.py" --selftest || fail=1
python3 "$HERE/stage_pages.py" --selftest || fail=1

T=$(mktemp -d "${TMPDIR:-/tmp}/selftest.XXXXXX"); trap 'rm -rf "$T"' EXIT
vips black "$T/b.v" 400 300 --bands 3 && vips linear "$T/b.v" "$T/white.png" "0 0 0" "255 255 255"
vips black "$T/k.v" 400 60 --bands 3
vips insert "$T/white.png" "$T/k.v" "$T/page.png" 0 100
vips insert "$T/white.png" "$T/k.v" "$T/shift.png" 0 108
vips bandjoin_const "$T/page.png" "$T/page_rgba.png" 255
BLANK=$("$HERE/parity.sh" "$T/page.png" "$T/white.png")
SELF=$("$HERE/parity.sh" "$T/page.png" "$T/page.png")
SHIFT=$("$HERE/parity.sh" "$T/page.png" "$T/shift.png")
ALPHA=$("$HERE/parity.sh" "$T/page_rgba.png" "$T/shift.png")
python3 - "$BLANK" "$SELF" "$SHIFT" "$ALPHA" <<'PY' || fail=1
import sys
blank, self_, shift, alpha = map(float, sys.argv[1:])
bad = []
if blank > 5: bad.append(f'blank={blank} (want ~0)')
if self_ < 99.9: bad.append(f'self={self_} (want 100)')
if not (10 < shift < 95): bad.append(f'shift={shift} (want discrimination)')
if abs(alpha - shift) > 0.5: bad.append(f'alpha={alpha} vs {shift} (alpha band leaking into the mask)')
print(('SCORER FAIL: ' + '; '.join(bad)) if bad else f'scorer ok: blank={blank} self={self_} shift={shift} alpha={alpha}')
sys.exit(1 if bad else 0)
PY
# The pass rules, on a made-up page: a whole missing section must fail even when
# the score beats a low target, and only pages built from a changed file re-run.
if ! ( set -e; cd "$T"; mkdir -p recon/screens/mobile recon/screens/wb-mobile recon/render recon/spec pages src/components/{hero,quote}
  cp -R "$HERE" scripts; python3 scripts/viewports.py init >/dev/null
  python3 - <<'PY'
import json
from PIL import Image, ImageDraw
im = Image.new('RGB', (375, 4000), 'white'); d = ImageDraw.Draw(im)
for y in range(0, 4000, 40): d.rectangle((20, y, 300, y + 18), fill='black')
im.save('recon/screens/mobile/a.png'); im.save('recon/screens/wb-mobile/a.png')
d.rectangle((0, 1800, 375, 2200), fill='white'); im.save('recon/screens/wb-mobile/b.png')
Image.open('recon/screens/mobile/a.png').save('recon/screens/mobile/b.png')
lines = [f'line number {n} of the page copy' for n in range(20)]
def render(name, t, imgs=0): json.dump({'bandCount': 1, 'imgCount': imgs, 'visibleImgCount': imgs, 'duplicateImgSrcs': [], 'fontsLoaded': [], 'textLines': t, 'textDigest': ' '.join(t)}, open(f'recon/render/{name}.mobile.json', 'w'))
render('a', lines); render('a.wb', lines); render('b', lines); render('b.wb', lines[:9] + lines[11:])
# c: pictures missing, d: short labels missing. Both look identical to the scorer.
for s in 'cd':
    for side in ('mobile', 'wb-mobile'): Image.open('recon/screens/mobile/a.png').save(f'recon/screens/{side}/{s}.png')
labels = [f'label {n}' for n in range(6)]
render('c', lines, 3); render('c.wb', lines, 1); render('d', lines + labels); render('d.wb', lines + labels[:2])
json.dump([{'slug': 'a', 'url': 'x'}, {'slug': 'b', 'url': 'x'}, {'slug': 'c', 'url': 'x'}, {'slug': 'd', 'url': 'x'}], open('recon/pages.json', 'w'))
for s, c in (('a', 'hero'), ('b', 'quote'), ('c', 'quote'), ('d', 'quote')):
    json.dump({'elements': {'e': {'type': f'js.{c}', 'props': {}}}}, open(f'pages/{s}.json', 'w')); open(f'src/components/{c}/index.jsx', 'w').write('1')
PY
  touch recon/screens/*mobile/*.png   # captured after the build files, as in a real pass
  python3 scripts/next_pages.py mobile > plan
  while IFS=$'\t' read -r _ s i; do INPUTS=$i ./scripts/measure.sh "$s" 375 1 > "$s.log" 2>&1 < /dev/null & done < plan; wait
  grep -q '^PASS a ' a.log || { echo "RULES FAIL: an identical page did not pass"; tail -3 a.log; exit 1; }
  grep -qE '^FAIL b @375: text; score (8|9)' b.log || { echo "RULES FAIL: a missing section was not caught"; tail -3 b.log; exit 1; }
  grep -q '^FAIL c @375: images' c.log || { echo "RULES FAIL: missing pictures were not caught"; tail -3 c.log; exit 1; }
  grep -q '^FAIL d @375: text' d.log || { echo "RULES FAIL: missing labels were not caught"; tail -3 d.log; exit 1; }
  queued () { [ "$(python3 scripts/next_pages.py mobile | cut -f2 | xargs)" = "$1" ]; }
  queued "b c d" || { echo "RULES FAIL: a finished page was queued again"; exit 1; }
  mv recon/screens/wb-mobile/a.png kept; queued "a b c d" || { echo "RULES FAIL: a failed capture kept its old pass"; exit 1; }
  mv kept recon/screens/wb-mobile/a.png; queued "b c d" || { echo "RULES FAIL: an unchanged page was queued"; exit 1; }
  cp recon/render/a.mobile.json kept; echo >> recon/render/a.mobile.json
  queued "a b c d" || { echo "RULES FAIL: a new live capture kept the old score"; exit 1; }
  mv kept recon/render/a.mobile.json
  echo 2 > src/components/hero/index.jsx
  queued "a b c d" || { echo "RULES FAIL: a changed component did not queue its page"; exit 1; }
  python3 scripts/ledger.py ceiling b@375 95 test
  ./scripts/measure.sh b 375 2 < /dev/null 2>&1 | grep -q '^FAIL b ' || { echo "RULES FAIL: a ceiling excused missing content"; exit 1; }
  python3 - <<'PY' || { echo "RULES FAIL: targets and ceilings are not judged afresh"; exit 1; }
import sys; sys.path.insert(0, 'scripts')
from ledger import judge
e = {'parity': 71.2, 'blank': 20, 'self': 100, 'heightDeltaPct': 1, 'gates': {'content': True, 'text': True, 'images': True}}
assert judge(e, 80, {'value': 71})[0] == 'STOP' and judge(e, 80, None)[0] == 'FAIL' and judge(e, 80, {'value': 57})[0] == 'FAIL'
assert judge(e, 70, None)[0] == 'PASS' and judge({**e, 'void': True}, 70, None)[0] == 'VOID'
tall = {**e, 'parity': 99.5, 'heightDeltaPct': -8}
assert judge(tall, 99, None)[0] == 'PASS' and judge(tall, 90, None)[1] == ['height']
PY
  refused () { { ./scripts/measure.sh b 375 "$1" < /dev/null 2>&1 || true; } | grep -q "$2"; }
  refused final '^FAIL pass label' || { echo "RULES FAIL: a pass label that is not a number was accepted"; exit 1; }
  touch src/components/quote/index.jsx
  refused 3 '^FAIL stale ' || { echo "RULES FAIL: a picture older than its component was scored"; exit 1; }
  touch recon/screens/wb-mobile/b.png; echo '{"b":1}' > recon/parity.json
  refused 4 '^FAIL b: ledger append failed' || { echo "RULES FAIL: a lost ledger entry went unreported"; exit 1; }
); then fail=1; else echo "pass rules ok"; fi
# A page is built from its own template only: a second template must not re-queue
# every page, and a template without a place for the page must be refused.
if ! ( set -e; mkdir "$T/chrome"; cd "$T/chrome"; mkdir -p page-templates regions pages src; PYTHONPATH="$HERE" python3 - <<'PY'
import json
from pathlib import Path
from pagelib import node, page_content, write_page, write_page_template
from next_pages import chrome_for
write_page_template('page-templates/default.json', 'Default', [node('navigation'), node('site_main', slots={'content': [page_content()]}), node('footer')], default=True)
write_page_template('page-templates/bare.json', 'Bare', [page_content()])
write_page('pages/home.json', 'Home', '/', [])
write_page('pages/quote.json', 'Quote', '/quote', [], page_variant='bare')
Path('regions/header.json').write_text('{}')
assert [p.name for p in chrome_for('home')] == ['default.json'] and [p.name for p in chrome_for('quote')] == ['bare.json']
types = [e['type'] for e in json.loads(Path('page-templates/default.json').read_text())['elements'].values()]
assert types == ['js.navigation', 'js.site_main', 'marker.page_content', 'js.footer'], types
try: write_page_template('page-templates/x.json', 'X', [node('navigation')])
except ValueError: pass
else: raise AssertionError('a template without page_content() was written')
write_page('pages/lost.json', 'Lost', '/lost', [], page_variant='gone')
try: chrome_for('lost')
except SystemExit: pass
else: raise AssertionError('a page naming a template that does not exist was accepted')
for p in Path('page-templates').glob('*.json'): p.unlink()
assert [p.name for p in chrome_for('home')] == ['header.json']
PY
); then echo "PAGE TEMPLATES FAIL"; fail=1; else echo "page templates ok"; fi
odiff --help 2>&1 | grep -q -- '--diff-mask' || { echo "odiff lacks --diff-mask; check odiff --help and adjust measure.sh"; fail=1; }
if [ "$fail" != 0 ]; then echo "SELFTEST FAILED - fix before Step 1"; exit 1; fi
echo "SELFTEST OK"
