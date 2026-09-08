#!/usr/bin/env bash
# scripts/measure.sh <slug> <width> <pass>
# Stages 0-6 of the site-copy measurement pipeline for one page. Run after all
# screenshots for the pass have landed (capture.sh on both sides).
# Safe to run from several agents at once: the ledger append is locked.
set -u
slug=$1; W=$2; PASS=$3
BP=desktop; L=recon/screens/desktop/$slug.png;  B=recon/screens/wb/$slug.png
if [ "$W" = 375 ]; then BP=mobile; L=recon/screens/mobile/$slug.png; B=recon/screens/wb-mobile/$slug.png; fi
mkdir -p recon/diffs recon/layout
for f in "$L" "$B"; do
  [ -f "$f" ] || { echo "FAIL missing $f"; exit 1; }
  [ "$(vipsheader -f width "$f")" -eq "$W" ] || { echo "FAIL width $f is $(vipsheader -f width "$f") not $W - fix the capture (DPR/viewport), do not diff"; exit 1; }
done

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

# Stage 3b - render assertions, wb vs live; then the content-rendered check
# (every text prop in the page spec must appear in the build's innerText).
[ -f "pages/$slug.json" ] && python3 scripts/content_check.py "$slug" "$BP" | tee "recon/layout/$slug.$BP.content.txt" | tail -3
if [ -f "recon/render/$slug.wb.$BP.json" ] && [ -f "recon/render/$slug.$BP.json" ]; then
  python3 - "$slug" "$BP" <<'PY' | tee "recon/layout/$slug.$BP.render.txt"
import json, sys
slug, bp = sys.argv[1], sys.argv[2]
L = json.load(open(f'recon/render/{slug}.{bp}.json')); Wb = json.load(open(f'recon/render/{slug}.wb.{bp}.json'))
bad = []
if L['bandCount'] != Wb['bandCount']: bad.append(f"bandCount live {L['bandCount']} wb {Wb['bandCount']} (missing/extra section - a page bug, fix before pixels)")
if Wb['visibleImgCount'] < Wb['imgCount']: bad.append(f"{Wb['imgCount']-Wb['visibleImgCount']} image(s) load but render nothing on wb")
if Wb['duplicateImgSrcs']: bad.append(f"duplicate assets on wb: {Wb['duplicateImgSrcs'][:3]}")
missing = sorted(set(L['fontsLoaded']) - set(Wb['fontsLoaded']))
if missing: bad.append(f"fonts loaded on live but not wb: {missing} (self-host them or record a known ceiling)")
if L.get('h1') and Wb.get('h1') and (L['h1']['size'] != Wb['h1']['size'] or L['h1']['weight'] != Wb['h1']['weight']): bad.append(f"h1 live {L['h1']['size']}/{L['h1']['weight']} wb {Wb['h1']['size']}/{Wb['h1']['weight']}")
print(('RENDER FAIL ' + slug + ': ' + '; '.join(bad)) if bad else ('RENDER OK ' + slug))
PY
fi

# Stage 1 - CROP to the shorter. Never pad: padding scores missing content as
# agreement and blinds the metric to how much of the page is absent.
HA=$(vipsheader -f height "$L"); HB=$(vipsheader -f height "$B")
M=$(( HA < HB ? HA : HB ))
T=$(mktemp -d "${TMPDIR:-/tmp}/measure.XXXXXX"); trap 'rm -rf "$T"' EXIT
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
BLANK=$(./scripts/parity.sh "$T/ln.png" "$T/blank.png")
SELF=$(./scripts/parity.sh "$T/ln.png" "$T/ln.png")
SCORE=$(./scripts/parity.sh "$T/ln.png" "$T/bn.png")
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
  [ -f recon/catalog.json ] && python3 scripts/name_bands.py "$slug" "recon/diffs/$slug-$BP-regions.json"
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

# Ledger append. Several agents run this concurrently, so the read-modify-write
# is serialised with an atomic mkdir lock and a per-process temp file.
[ -f recon/parity.json ] || echo '{}' > recon/parity.json
TS=$(date -u +%FT%TZ)
LOCK=recon/.parity.lock
for _ in $(seq 1 100); do
  if mkdir "$LOCK" 2>/dev/null; then break; fi
  sleep 0.2
done
if jq --arg s "$slug" --argjson p "$PASS" --argjson o "$SCORE" --argjson b "$BLANK" \
   --argjson f "$SELF" --argjson h "$HEIGHT_DELTA" --arg t "$TS" --arg w "$W" \
   '.[$s] += [{"pass":$p,"width":($w|tonumber),"parity":$o,"blank":$b,"self":$f,
               "heightDeltaPct":$h,"metric":"content-masked-mae","ts":$t}]' \
   recon/parity.json > "$T/parity.json"; then
  mv "$T/parity.json" recon/parity.json
else
  echo "WARN: ledger append failed for $slug"
fi
rmdir "$LOCK" 2>/dev/null || true
echo "$slug pass $PASS @${W}: parity=$SCORE (blank=$BLANK self=$SELF margin=$(python3 -c "print(round($SCORE-$BLANK,2))") ink=${INK:-auto}) height=${HEIGHT_DELTA}% cascade=${CASCADE:-none}"
echo "  LOOK: recon/screens/review/$slug-$BP-sbs-full.png (full res)  overview: recon/diffs/$slug-$BP-sbs.png  ledger: recon/layout/$slug.$BP.ledger.txt"

# Stopping rules - mechanical, so no page burns 36 passes at 70.
python3 - "$slug" "$W" <<'PY2'
import json, sys
slug, w = sys.argv[1], int(sys.argv[2])
p = json.load(open('recon/parity.json'))
hist = [e for e in p.get(slug, []) if e.get('width') == w]
ceil = (p.get('ceilings') or {}).get(slug)
last = hist[-1]['parity'] if hist else None
if ceil and last is not None and last >= ceil['value'] - 2:
    print(f"  STOP {slug}: {last} is within 2 of this page's ceiling {ceil['value']} ({ceil['reason']}). Record the residual in recon/diffs/{slug}.md; do not run another pass.")
if len(hist) >= 3:
    d1, d2 = hist[-1]['parity'] - hist[-2]['parity'], hist[-2]['parity'] - hist[-3]['parity']
    if d1 < 0.5 and d2 < 0.5 and last < 97:
        print(f"  PLATEAU {slug}: last two passes moved {d2:+.2f} then {d1:+.2f} (<0.5 each). Stop patching. Open the full-res side-by-side, name the structural cause (missing block, wrong variant, unobtainable asset), fix that or set a page ceiling (jq '.ceilings[\"{slug}\"]={{value:N,reason:\"...\"}}'), and write the residual to recon/diffs/{slug}.md.")
PY2
