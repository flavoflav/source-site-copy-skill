#!/usr/bin/env bash
# scripts/ceiling.sh <slug> <url> [width, default desktop]
#
# MANDATORY Step 7 pre-flight. Captures the LIVE page twice under the identical
# contract and scores it against itself. That is the reproducibility ceiling: no
# build can score above what the capture pipeline achieves on identical content.
#
# Captures go to a temp directory - this never overwrites the Step 1 reference.
set -u
slug=$1; url=$2; W=${3:-$(python3 scripts/viewports.py get desktop width)}
BP=$(python3 scripts/viewports.py name "$W") || exit 1
P=$(basename "$PWD" | tr -cd 'A-Za-z0-9')  # browser sessions are global to the machine: name them per project
T=$(mktemp -d "${TMPDIR:-/tmp}/ceil.XXXXXX"); trap 'rm -rf "$T"' EXIT

OUTDIR="$T/A" SPECDIR="$T/A" ./scripts/capture.sh "$P-ceilA" "$slug" "$url" "$BP" --no-raw >/dev/null || exit $?
OUTDIR="$T/B" SPECDIR="$T/B" ./scripts/capture.sh "$P-ceilB" "$slug" "$url" "$BP" --no-raw >/dev/null || exit $?
agent-browser --session "$P-ceilA" close >/dev/null 2>&1 || true
agent-browser --session "$P-ceilB" close >/dev/null 2>&1 || true

HA=$(vipsheader -f height "$T/A/$slug.png"); HB=$(vipsheader -f height "$T/B/$slug.png")
M=$(( HA < HB ? HA : HB ))
vips crop "$T/A/$slug.png" "$T/a.png" 0 0 "$W" "$M"
vips crop "$T/B/$slug.png" "$T/b.png" 0 0 "$W" "$M"
# Pin ink polarity ONCE per site. Auto-detection flips between passes when the
# page mean sits near the 128 cutoff, making scores non-comparable; measure.sh
# reads the pinned value from parity.json._ceiling.ink.
vips colourspace "$T/a.png" "$T/g.v" b-w; vips extract_band "$T/g.v" "$T/g1.v" 0
MEAN=$(vips avg "$T/g1.v")
INKPOL=${INK:-$(python3 -c "print('light' if float('$MEAN') < 128 else 'dark')")}
python3 -c "
m=float('$MEAN')
print(f'ink polarity: {\"$INKPOL\"} (page mean {m:.1f}; {\"UNSTABLE - pinned, keep it\" if abs(m-128)<10 else \"clear\"})')"
C=$(INK="$INKPOL" ./scripts/parity.sh "$T/a.png" "$T/b.png" 2>/dev/null)

[ -f recon/parity.json ] || echo '{}' > recon/parity.json
jq --argjson c "$C" --arg s "$slug" --arg t "$(date -u +%FT%TZ)" --arg w "$W" --arg ink "$INKPOL" \
   '.["_ceiling"] = {"parity": $c, "slug": $s, "width": ($w|tonumber), "ink": $ink, "ts": $t} | .ceilings //= {}' \
   recon/parity.json > "$T/pc.json" && mv "$T/pc.json" recon/parity.json

echo "reproducibility ceiling: $C  (live vs live, $slug @${W})"
python3 -c "
c = float('$C')
if c < 99.0:
    print(f'  WARNING: the pipeline itself only reproduces to {c}. Something in the')
    print('  capture is nondeterministic - check the determinism pass, fonts, and DPR')
    print('  BEFORE reading any build score. Report this to the user; do not silently')
    print('  chase deltas smaller than this.')
else:
    print('  Pipeline is reproducible. A low build score is a real gap, not noise.')
import sys; sys.path.insert(0, 'scripts')
import viewports
cfg = viewports.load()
for bp in viewports.ordered(cfg):
    for slug in [None, *cfg['pages']]:
        want, got = viewports.asked(cfg, bp, slug), viewports.target(cfg, bp, slug)
        if got < want: print(f'  TARGET LOWERED, tell the user: {slug or \"every page\"} at {bp}, asked {want}, best possible here {got}')"
