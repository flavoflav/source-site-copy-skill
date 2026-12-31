#!/usr/bin/env bash
# scripts/measure.sh <slug> <width> <pass>     (scripts/diff_pass.sh calls this)
# Ends with one verdict line: PASS, FAIL (naming the gates), STOP or PLATEAU.
# Env: INPUTS  fingerprint from next_pages.py, so an unchanged pass is not repeated.
# Stages 0-6 of the site-copy measurement pipeline for one page. Run after all
# screenshots for the pass have landed (capture.sh on both sides).
# Safe to run from several agents at once: the ledger append is locked.
set -u
slug=$1; W=$2; PASS=$3
case "$PASS" in ''|*[!0-9]*) echo "FAIL pass label '$PASS' is not a number: scripts/measure.sh <slug> <width> <pass>"; exit 2;; esac
BP=$(python3 scripts/viewports.py name "$W") || exit 1
TARGET=$(python3 scripts/viewports.py target "$BP" "$slug") || exit 1
L=recon/screens/$BP/$slug.png; B=recon/screens/wb-$BP/$slug.png
[ "$BP" = desktop ] && B=recon/screens/wb/$slug.png
mkdir -p recon/diffs recon/layout
for f in "$L" "$B"; do
  [ -f "$f" ] || { echo "FAIL missing $f"; exit 1; }
  [ "$(vipsheader -f width "$f")" -eq "$W" ] || { echo "FAIL width $f is $(vipsheader -f width "$f") not $W - fix the capture (DPR/viewport), do not diff"; exit 1; }
done

# A build picture older than a file the page is built from shows an earlier build
# (a capture that failed, or was not run again). Scoring it could pass stale work.
python3 - "$slug" "$B" <<'PY' || exit 1
import os, sys
sys.path.insert(0, 'scripts')
from next_pages import files_for
slug, shot = sys.argv[1:]
taken = os.path.getmtime(shot)
newer = [str(f) for f in files_for(slug) if f.stat().st_mtime > taken]
if newer:
    sys.exit(print(f'FAIL stale {shot}: {newer[0]} changed after it was taken - capture the build again (scripts/diff_pass.sh does)') or 1)
PY

# Stage 0 - layout ledger from the structural specs on both sides. The first
# entry is the one to fix; everything below it is shifted by it.
CASCADE=""
if [ -f "recon/spec/$slug.wb.$BP.json" ] && [ -f "recon/spec/$slug.$BP.json" ]; then
  python3 scripts/spec_conform.py "recon/spec/$slug.$BP.json" "recon/spec/$slug.wb.$BP.json" \
    --sections-only --json "recon/layout/$slug.$BP.ledger.json" > "recon/layout/$slug.$BP.ledger.txt" 2>&1 || true
  # cascadeFromY = live y of the first section-level SIZE/MISSING/EXTRA finding.
  CASCADE=$(python3 - "$slug" "$BP" <<'PY'
import json, sys, re
slug, bp = sys.argv[1], sys.argv[2]
try:
    f = json.load(open(f'recon/layout/{slug}.{bp}.ledger.json'))
    live = json.load(open(f'recon/spec/{slug}.{bp}.json'))
except Exception:
    print(''); sys.exit()
for x in f:
    if x['depth'] == 1 and x['kind'] in ('SIZE', 'MISSING', 'EXTRA'):
        m = re.search(r'/(\d+)', x['node'])
        if m and int(m.group(1)) < len(live['sections']):
            s = live['sections'][int(m.group(1))]['rect']; print(s['y'] + s['h']); sys.exit()
print('')
PY
)
else
  echo "WARN $slug: no wb spec for $BP - layout ledger skipped (capture.sh --wb writes it)"
fi

# Stage 3b - the gates a score cannot see: text props that never rendered, live
# copy the build does not show, images that load but draw nothing.
CONTENT=true; TEXT=true; IMAGES=true
if [ -f "pages/$slug.json" ]; then
  python3 scripts/content_check.py "$slug" "$BP" > "recon/layout/$slug.$BP.content.txt" 2>&1 || CONTENT=false
  head -3 "recon/layout/$slug.$BP.content.txt"
fi
python3 scripts/text_check.py "$slug" "$BP" > "recon/layout/$slug.$BP.text.txt" 2>&1 || TEXT=false
head -4 "recon/layout/$slug.$BP.text.txt"
if [ -f "recon/render/$slug.wb.$BP.json" ] && [ -f "recon/render/$slug.$BP.json" ]; then
  python3 - "$slug" "$BP" <<'PY' | tee "recon/layout/$slug.$BP.render.txt"
import json, os, sys
slug, bp = sys.argv[1], sys.argv[2]
L = json.load(open(f'recon/render/{slug}.{bp}.json')); Wb = json.load(open(f'recon/render/{slug}.wb.{bp}.json'))
bad = []
if L['bandCount'] != Wb['bandCount']: bad.append(f"bandCount live {L['bandCount']} wb {Wb['bandCount']} (missing/extra section - a page bug, fix before pixels)")
skip = ((json.load(open('recon/parity.json')) if os.path.exists('recon/parity.json') else {}).get('imageExceptions') or {}).get(slug) or {}
short = L['visibleImgCount'] - skip.get('count', 0) - Wb['visibleImgCount']
if short > 0: bad.append(f"IMAGES: live shows {L['visibleImgCount']} image(s), the build {Wb['visibleImgCount']} (left out on purpose? scripts/ledger.py skip-images)")
if Wb['visibleImgCount'] < Wb['imgCount']: bad.append('IMAGES: ' + f"{Wb['imgCount']-Wb['visibleImgCount']} image(s) load but render nothing on wb")
if 'duplicateImgSrcs' in L and len(Wb['duplicateImgSrcs']) > len(L['duplicateImgSrcs']): bad.append(f"duplicate assets on wb: {Wb['duplicateImgSrcs'][:3]}")
missing = sorted(set(L['fontsLoaded']) - set(Wb['fontsLoaded']))
if missing: bad.append(f"fonts loaded on live but not wb: {missing} (self-host them or record a known ceiling)")
if L.get('h1') and Wb.get('h1') and (L['h1']['size'] != Wb['h1']['size'] or L['h1']['weight'] != Wb['h1']['weight']): bad.append(f"h1 live {L['h1']['size']}/{L['h1']['weight']} wb {Wb['h1']['size']}/{Wb['h1']['weight']}")
print(('RENDER READ ' + slug + ': ' + '; '.join(bad)) if bad else ('RENDER OK ' + slug))
PY
  grep -q 'IMAGES: ' "recon/layout/$slug.$BP.render.txt" && IMAGES=false
else
  echo "no render capture for $slug.$BP on both sides"; IMAGES=false
fi

# Stage 1 - CROP to the shorter. Never pad: padding scores missing content as
# agreement and blinds the metric to how much of the page is absent.
HA=$(vipsheader -f height "$L"); HB=$(vipsheader -f height "$B")
M=$(( HA < HB ? HA : HB ))
LOCK=recon/.parity.lock; HELD=0   # the ledger lock; the trap gives it back if this pass dies holding it
T=$(mktemp -d "${TMPDIR:-/tmp}/measure.XXXXXX"); trap 'rm -rf "$T"; [ "$HELD" = 1 ] && rmdir "$LOCK" 2>/dev/null' EXIT
vips crop "$L" "$T/ln.png" 0 0 "$W" "$M"
vips crop "$B" "$T/bn.png" 0 0 "$W" "$M"
HEIGHT_DELTA=$(python3 -c "print(round(100*($HB-$HA)/$HA, 1))")

# Ink polarity: pinned per site by ceiling.sh (parity.json._ceiling.ink); the
# environment may override. Auto-detect per pass is NOT comparable across passes.
if [ -z "${INK:-}" ] && [ -f recon/parity.json ]; then INK=$(jq -r '._ceiling.ink // empty' recon/parity.json); fi
export INK
# Stage 2 - CONTROLS, through the ONE scorer (scripts/parity.sh). A score
# reported without these is not a measurement. The blank FLOOR is recorded,
# never thresholded: it is arithmetic set by how dark the ink is and how much
# canvas it covers (6 on a stark page, 33-40 on a light photo-heavy one).
vips black "$T/c.v" "$W" "$M" --bands 3
vips linear "$T/c.v" "$T/blank.png" "0 0 0" "255 255 255"
./scripts/parity.sh "$T/ln.png" "$T/blank.png" > "$T/blank.txt" &
./scripts/parity.sh "$T/ln.png" "$T/ln.png" > "$T/self.txt" &
SCORE=$(./scripts/parity.sh "$T/ln.png" "$T/bn.png")
wait
BLANK=$(cat "$T/blank.txt"); SELF=$(cat "$T/self.txt")
python3 -c "
import sys
self_, blank, score = float('$SELF'), float('$BLANK'), float('$SCORE')
sys.exit(0 if self_ > 99.9 and (score - blank) >= 10 else 1)" || {
  echo "METRIC INVALID for $slug: self=$SELF blank=$BLANK score=$SCORE (need self>99.9 and score-blank>=10) - not recording"
  exit 1; }

# Stage 3 - odiff renders ONLY the diff mask that Stage 4 localizes against.
# Its changed-pixel count is not used as the score (see scripts/parity.sh).
odiff --threshold="${ODIFF_T:-0.1}" --diff-mask --parsable-stdout \
      "$T/ln.png" "$T/bn.png" "recon/diffs/$slug-$BP-diff.png" >/dev/null 2>&1 || true

# Stage 4 - localize, then name the offending components.
if [ -f "recon/diffs/$slug-$BP-diff.png" ]; then
  python3 scripts/diff_bands.py "recon/diffs/$slug-$BP-diff.png" "recon/diffs/$slug-$BP-regions.json" 100 "$CASCADE" >/dev/null
  # catalog.json spans are desktop y positions; they name nothing at other widths.
  [ "$BP" = desktop ] && [ -f recon/catalog.json ] && python3 scripts/name_bands.py "$slug" "recon/diffs/$slug-$BP-regions.json"
fi

# Stage 6 - side-by-side for review. Writing it is not reviewing it. Two
# versions: a 700px-wide overview and a FULL-RESOLUTION one under
# recon/screens/review/ for reading text and detail (the DPR-1 measurement
# capture is too coarse to review at thumbnail size).
mkdir -p recon/screens/review
vips embed "$L" "$T/lf.png" 0 0 "$W" "$(( HA > HB ? HA : HB ))" --background "200 200 200"
vips embed "$B" "$T/bf.png" 0 0 "$W" "$(( HA > HB ? HA : HB ))" --background "200 200 200"
vips arrayjoin "$T/lf.png $T/bf.png" "recon/screens/review/$slug-$BP-sbs-full.png" --across 2 --shim 24 --background "120 120 120"
vipsthumbnail "$L" --size 700x100000 -o "$T/sl.png"
vipsthumbnail "$B" --size 700x100000 -o "$T/sw.png"
sh1=$(vipsheader -f height "$T/sl.png"); sw1=$(vipsheader -f height "$T/sw.png")
SP=$(( sh1 > sw1 ? sh1 : sw1 ))
vips embed "$T/sl.png" "$T/slp.png" 0 0 700 "$SP" --background "200 200 200"
vips embed "$T/sw.png" "$T/swp.png" 0 0 700 "$SP" --background "200 200 200"
vips arrayjoin "$T/slp.png $T/swp.png" "recon/diffs/$slug-$BP-sbs.png" --across 2 --shim 12

# What this pass saw. scripts/ledger.py judge() turns it into a verdict, together
# with the score and height, by whatever target is in force when it is asked.
GATES="{\"content\":$CONTENT,\"text\":$TEXT,\"images\":$IMAGES}"
# Ledger append. Several agents run this concurrently, so the read-modify-write
# is serialised with an atomic mkdir lock and a per-process temp file.
[ -f recon/parity.json ] || echo '{}' > recon/parity.json
TS=$(date -u +%FT%TZ)
for _ in $(seq 1 100); do
  if mkdir "$LOCK" 2>/dev/null; then HELD=1; break; fi
  # A scorer that was killed leaves its lock behind: one older than a minute is nobody's.
  [ -n "$(find "$LOCK" -maxdepth 0 -mmin +1 2>/dev/null)" ] && rmdir "$LOCK" 2>/dev/null
  sleep 0.2
done
# Appending without the lock can drop another agent's entry, so do not.
[ "$HELD" = 1 ] || { echo "FAIL $slug: $LOCK is still held after 20s, this pass is NOT recorded - run the pass again"; exit 1; }
if jq --arg s "$slug" --argjson p "$PASS" --argjson o "$SCORE" --argjson b "$BLANK" \
   --argjson f "$SELF" --argjson h "$HEIGHT_DELTA" --arg t "$TS" --arg w "$W" \
   --argjson g "$GATES" --argjson target "$TARGET" --arg i "${INPUTS:-}" \
   '.[$s] += [{"pass":$p,"width":($w|tonumber),"parity":$o,"blank":$b,"self":$f,
               "heightDeltaPct":$h,"metric":"content-masked-mae","ts":$t,
               "target":$target,"gates":$g,"inputs":$i}]' \
   recon/parity.json > "$T/parity.json"; then
  mv "$T/parity.json" recon/parity.json
else
  rmdir "$LOCK" 2>/dev/null || true; HELD=0
  # Going on would print a verdict from the previous pass's entry.
  echo "FAIL $slug: ledger append failed, this pass is NOT recorded - check that recon/parity.json is valid JSON"
  exit 1
fi
rmdir "$LOCK" 2>/dev/null || true; HELD=0
echo "$slug pass $PASS @${W}: parity=$SCORE (blank=$BLANK self=$SELF margin=$(python3 -c "print(round($SCORE-$BLANK,2))") ink=${INK:-auto}) height=${HEIGHT_DELTA}% cascade=${CASCADE:-none}"
echo "  LOOK (once per page view, when it first passes or stops moving): recon/screens/review/$slug-$BP-sbs-full.png (full res)  overview: recon/diffs/$slug-$BP-sbs.png  ledger: recon/layout/$slug.$BP.ledger.txt"

# Verdict and stopping rules - mechanical, so no page burns 36 passes at 70.
python3 - "$slug" "$W" "$TARGET" <<'PY2'
import sys
sys.path.insert(0, 'scripts')
import ledger
slug, w, target = sys.argv[1], int(sys.argv[2]), float(sys.argv[3])
p = ledger.read()
hist = [e for e in p.get(slug, []) if e.get('width') == w]
cap = ledger.ceiling(p, slug, w)
last = hist[-1]; score = last['parity']
verdict, failed = ledger.judge(last, target, cap)
name = f'{slug} @{w}'
if verdict == 'PASS':
    print(f'PASS {name}: {score} (target {target:g})')
elif verdict == 'STOP':
    print(f"STOP {name}: {score} is within 2 of the recorded ceiling {cap['value']:g} ({cap['reason']}). Record the residual in recon/diffs/{slug}.md; do not run another pass.")
else:
    moves = [b['parity'] - a['parity'] for a, b in zip(hist[-3:], hist[-2:])] if len(hist) >= 3 else []
    if failed == ['score'] and len(moves) == 2 and max(moves) < 0.5:
        print(f"PLATEAU {name}: {score} (target {target:g}); the last two passes moved {moves[0]:+.2f} then {moves[1]:+.2f}. Stop patching. Open the full-res side-by-side, name the structural cause (missing block, wrong variant, unobtainable asset), fix that or accept it (python3 scripts/ledger.py ceiling {slug}@{w} {score} \"why\"), and write the residual to recon/diffs/{slug}.md.")
    else:
        over = f"; recorded ceiling {cap['value']:g} is not close to this score, so it excuses nothing" if cap and failed == ['score'] else ''
        print(f"FAIL {name}: {', '.join(failed)}; score {score} (target {target:g}), height {last['heightDeltaPct']}%{over}")
PY2
