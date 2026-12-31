#!/usr/bin/env bash
# scripts/capture.sh <session> <slug> <url> <viewport> [--wb] [--harness] [--no-raw] [--prime] [--short-ok]
# <viewport> is a name from recon/viewports.json: desktop, tablet, mobile (scripts/viewports.py).
#
# THE capture contract, as a script. Both sides of every diff MUST run this -
# if the live reference and the build are captured differently, the diff measures
# the capture, not the build. Prose contracts drift; a script cannot.
#
# Modes:
#   (none)     live reference. Writes recon/screens/<viewport>/<slug>.png,
#              recon/spec/<slug>.<bp>.json, recon/raw/<slug>.json, recon/html/<slug>.html,
#              recon/render/<slug>.<bp>.json
#   --wb       the URL is the build (a directly openable preview document).
#              Writes recon/screens/wb{,-<viewport>}/, recon/spec/<slug>.wb.<bp>.json,
#              recon/render/<slug>.wb.<bp>.json. NEVER touches the live reference.
#   --harness  like --wb, but the URL is a preview harness (Canvas Workbench)
#              that renders the page inside an iframe: hoists the iframe document
#              into the parent and strips harness-injected chrome first.
#   --no-raw   skip raw_extract/html dump (ceiling.sh uses this).
#   --review   ALSO take a DPR-2 capture into recon/screens/review/ AFTER the
#              measurement capture. For eyes only - never fed to parity.sh.
#   --prime    this session has not loaded the page at desktop yet. Browsers reuse
#              a larger cached srcset image, and the live reference was captured
#              desktop first, so load desktop once before a smaller viewport.
#   --short-ok a build capture no taller than the viewport is not a failure
#              (component_gate.py: a page that holds one short band so far; it
#              checks the band itself rendered).
# Env: OUTDIR / SPECDIR override the output directories (ceiling.sh,
# component_gate.py); with SPECDIR the render file is <name>.render.json beside
# the spec. The live pacing variables are in live.sh.
# Exit codes for a live page: 43 off limits, 44 gone (404/410), 75 site refused.
#
# WIDTH, the part that silently corrupts everything downstream:
#   * A visible scrollbar takes width from the page, on scrolling pages only, so
#     widths drift BETWEEN PAGES IN ONE RUN. And `screenshot --full` drops the
#     scrollbar and lays the page out again at the full viewport width, so the
#     old "target + scrollbar" viewport measured specs at 1440 and photographed
#     1455. Fix: hide the scrollbar and set viewport = target, so specs and
#     pixels come from one layout.
#   * The crop below still guards against content wider than the page.
# Assert, never assume: this script fails loudly rather than emitting a bad PNG.
set -euo pipefail
S="$1"; SLUG="$2"; URL="$3"; BP="$4"; shift 4
WB=0; HARNESS=0; RAW=1; REVIEW=0; PRIME=0; SHORT_OK=0
for a in "$@"; do case "$a" in --wb) WB=1;; --harness) WB=1; HARNESS=1;; --no-raw) RAW=0;; --review) REVIEW=1;; --prime) PRIME=1;; --short-ok) SHORT_OK=1;; *) echo "unknown flag $a"; exit 2;; esac; done

HERE="$(cd "$(dirname "$0")" && pwd)"
TARGET=$(python3 "$HERE/viewports.py" get "$BP" width); H=$(python3 "$HERE/viewports.py" get "$BP" height)
W=$TARGET; OUT="recon/screens/$BP"
if [ "$WB" = 1 ]; then
  [ "$BP" = "desktop" ] && OUT=recon/screens/wb || OUT="recon/screens/wb-$BP"
  SPEC="recon/spec/${SLUG}.wb.${BP}.json"; RENDER="recon/render/${SLUG}.wb.${BP}.json"; RAW=0
else
  SPEC="recon/spec/${SLUG}.${BP}.json"; RENDER="recon/render/${SLUG}.${BP}.json"
fi
OUT="${OUTDIR:-$OUT}"
# The spec and the render file share a name, so in one folder the render file gets its own.
if [ -n "${SPECDIR:-}" ]; then SPEC="$SPECDIR/$(basename "$SPEC")"; RENDER="$SPECDIR/$(basename "$RENDER" .json).render.json"; fi
mkdir -p "$OUT" "$(dirname "$SPEC")" "$(dirname "$RENDER")" recon/raw recon/html
# A failed build capture must not leave a picture to be scored: not the last
# pass's, and not a bad one of its own (the viewport-height check runs after the shot).
if [ "$WB" = 1 ]; then
  rm -f "$OUT/${SLUG}.png"
  trap '[ $? = 0 ] || rm -f "$OUT/${SLUG}.png"' EXIT
fi

unwrap () { if head -c1 "$1" | grep -q '"'; then jq -r . "$1" > "$1.tmp" && mv "$1.tmp" "$1"; fi; }

# Every load of the live site is paced, and a refusal stops the run.
# shellcheck source=/dev/null
[ "$WB" = 1 ] || . "$HERE/live.sh"
load () { # <width> <height>
  agent-browser --session "$S" set viewport "$1" "$2" 1 >/dev/null
  if [ "$WB" = 1 ]; then agent-browser --session "$S" open "$URL" >/dev/null
  else live_open "$S" "$URL" || exit $?
  fi
  agent-browser --session "$S" wait --load networkidle >/dev/null 2>&1 || true
  if [ "$HARNESS" = 1 ]; then
    sleep 2
    FLAT=$(agent-browser --session "$S" eval --stdin < "$HERE/flatten_iframe.js")
    case "$FLAT" in *flattened*) ;; *) echo "FAIL ${SLUG}.${BP}: flatten returned ${FLAT}"; exit 1;; esac
  fi
  agent-browser --session "$S" eval --stdin < "$HERE/wake.js" >/dev/null
}
load "$W" "$H"
if [ "$PRIME" = 1 ] && [ "$BP" != desktop ] && agent-browser --session "$S" eval '!!document.querySelector("img[srcset],source[srcset]")' | grep -q true; then
  load "$(python3 "$HERE/viewports.py" get desktop width)" "$(python3 "$HERE/viewports.py" get desktop height)"
  agent-browser --session "$S" eval --stdin < "$HERE/scrollthrough.js" >/dev/null
  load "$W" "$H"
fi

# Determinism pass. Overlay chrome exists on live only; animations and carousels
# change frame to frame; FOUT swaps typography mid-load. Strip, freeze, pin.
FONTS=$(agent-browser --session "$S" eval --stdin <<'EOF2'
(function(){
  const sb = document.createElement('style');
  sb.textContent = 'html{scrollbar-width:none!important}html::-webkit-scrollbar{display:none!important}'
    // a light/dark switch that delayed scripts add on some loads and not others
    + '.dark-light-mode:not(html):not(body){display:none!important}';
  document.head.appendChild(sb);
  document.querySelectorAll(
    '[id*="cookie" i],[class*="cookie" i]:not(a),[id*="consent" i],[class*="consent" i],'+
    '[id*="onetrust" i],[class*="onetrust" i],[id*="intercom" i],[class*="drift" i],'+
    '[id*="hubspot-messages" i],[class*="crisp-client" i],[id*="usercentrics" i]'
  ).forEach(e => e.remove());
  const s = document.createElement('style');
  s.textContent = '*,*::before,*::after{animation:none!important;transition:none!important;scroll-behavior:auto!important;caret-color:transparent!important}';
  document.head.appendChild(s);
  document.querySelectorAll('[class*="carousel" i] [style*="transform"],[class*="slider" i] [style*="transform"],[class*="swiper" i] [style*="transform"]')
    .forEach(el => el.style.transform = 'none');
  window.dispatchEvent(new Event('resize')); // carousels re-measure at the final width
  return document.fonts.status;
})()
EOF2
)
# Scroll-through: fires every IntersectionObserver reveal so nothing is measured
# at opacity 0, then returns to top so sticky nav is in its default state.
FONTS=$(agent-browser --session "$S" eval --stdin < "$HERE/scrollthrough.js")
case "$FONTS" in *SCROLL-BLOCKED*) echo "FAIL ${SLUG}.${BP}: the page would not scroll (smooth-scroll script or modal) - lazy content never loaded"; exit 1;; esac
case "$FONTS" in *loaded*) ;; *) echo "WARN ${SLUG}.${BP}: document.fonts.status=${FONTS} (want loaded) - FOUT frames read as type deltas";; esac
case "$FONTS" in *PENDING_IMAGES*) echo "WARN ${SLUG}.${BP}: ${FONTS} - some images never loaded";; esac

# Content width must equal TARGET or the diff measures the scrollbar. Measure and
# correct once; a page whose own CSS fights this is a bug worth failing on.
CW=$(agent-browser --session "$S" eval 'document.documentElement.clientWidth' | tr -dc '0-9')
if [ "$CW" != "$TARGET" ]; then
  agent-browser --session "$S" set viewport "$(( TARGET + (W - CW) ))" "$H" 1 >/dev/null
  CW=$(agent-browser --session "$S" eval 'document.documentElement.clientWidth' | tr -dc '0-9')
  [ "$CW" = "$TARGET" ] || { echo "FAIL ${SLUG}.${BP}: clientWidth ${CW} != ${TARGET}"; exit 1; }
fi

# The reference is about to be overwritten: unmarked until it is whole again.
# (Not earlier: a refused load writes nothing and must not cost --resume a view.)
[ "$WB" = 1 ] || [ -n "${OUTDIR:-}" ] || rm -f "recon/.captured/${SLUG}.${BP}"
agent-browser --session "$S" eval --stdin < "$HERE/spec_extract.js" > "$SPEC"
unwrap "$SPEC"
# Render assertions + loaded font list (Step 7 stage 3b compares wb vs live).
agent-browser --session "$S" eval --stdin < "$HERE/render_assert.js" > "$RENDER"
unwrap "$RENDER"

if [ "$RAW" = 1 ]; then
  agent-browser --session "$S" eval --stdin < "$HERE/raw_extract.js" > "recon/raw/${SLUG}.json" 2>/dev/null || true
  [ -s "recon/raw/${SLUG}.json" ] && unwrap "recon/raw/${SLUG}.json"
  agent-browser --session "$S" eval 'document.querySelector("main")?.outerHTML || document.body.outerHTML' > "recon/html/${SLUG}.raw"
  jq -r . "recon/html/${SLUG}.raw" > "recon/html/${SLUG}.html" && rm -f "recon/html/${SLUG}.raw"
fi

SHOT="$OUT/${SLUG}.png"
# The first full-page shot can leave large off-screen images unpainted: warm up.
agent-browser --session "$S" screenshot "$SHOT" --full >/dev/null
sleep 1
agent-browser --session "$S" screenshot "$SHOT" --full >/dev/null
SW=$(vipsheader -f width "$SHOT")
if [ "$SW" != "$TARGET" ]; then
  vips crop "$SHOT" "${SHOT}.tmp.png" 0 0 "$TARGET" "$(vipsheader -f height "$SHOT")"
  mv "${SHOT}.tmp.png" "$SHOT"
fi

SH_H=$(vipsheader -f height "$SHOT")
# A capture at exactly viewport height means the page did NOT render - an empty
# body still screenshots cleanly. Fail loudly; this is otherwise invisible.
if [ "$SH_H" -le "$H" ] && [ "$WB" = 1 ] && [ "$SHORT_OK" = 0 ]; then
  echo "FAIL ${SLUG}.${BP}: capture is exactly viewport height (${TARGET}x${SH_H}) - the page did not render. Check the component tree before trusting any score."
  exit 1
fi
if [ "$REVIEW" = 1 ]; then
  mkdir -p recon/screens/review
  RV="recon/screens/review/${SLUG}.${BP}$([ "$WB" = 1 ] && echo '.wb').png"
  if agent-browser --session "$S" set viewport "$W" "$H" 2 >/dev/null 2>&1 && agent-browser --session "$S" screenshot "$RV" --full >/dev/null 2>&1; then
    agent-browser --session "$S" set viewport "$W" "$H" 1 >/dev/null 2>&1 || true
  else
    echo "WARN ${SLUG}.${BP}: DPR-2 review capture failed (session may not support a scale change); use recon/screens/review/*-sbs-full.png from measure.sh instead"
  fi
fi
# Marks a finished live reference for capture_all.sh --resume.
[ "$WB" = 1 ] || [ -n "${OUTDIR:-}" ] || { mkdir -p recon/.captured; touch "recon/.captured/${SLUG}.${BP}"; }
echo "OK ${SLUG}.${BP}$([ "$WB" = 1 ] && echo ' wb') $(vipsheader -f width "$SHOT")x${SH_H}"
