#!/usr/bin/env bash
# scripts/nav_capture.sh <home-url> [session=<project>-nav] [--wb] [--force]
#
# A recon/nav.json or footer-nav.json that was supplied or edited by hand is KEPT;
# the new capture goes to nav.captured.json / footer-nav.captured.json beside it.
# --force replaces it after a .bak copy. Live page loads are paced by live.sh
# (exit 43 off limits, 44 gone, 75 site refused).
#
# --wb  capture the BUILD side (Workbench preview home) for the Step 7 nav-state
#       diff: writes recon/screens/wb{,-<viewport>}/_nav-*.png and recon/nav.wb.json /
#       recon/footer-nav.wb.json. Never touches the live capture.
#
# Step 1a. Captures main + footer navigation under the capture contract:
#   recon/nav.json, recon/footer-nav.json (menu seeds for Step 4b, component
#   specs for Step 5), $DESK/_nav-default.png, one
#   _nav-<label>.png per opened panel, _nav-scrolled.png, _footer-default.png,
#   and _nav-closed.png / _nav-open.png at every other viewport.
# Panels are opened by hover (mouseenter+mouseover+focus) and their links are
# re-read AFTER opening - many sites populate megamenu children only then.
set -euo pipefail
P=$(basename "$PWD" | tr -cd 'A-Za-z0-9')  # browser sessions are global to the machine: name them per project
URL="$1"; S="${2:-$P-nav}"; WB=0; FORCE=""
for a in "$@"; do case "$a" in --wb) WB=1;; --force) FORCE=--force;; esac; done
case "$S" in --*) S="$P-nav";; esac
HERE="$(cd "$(dirname "$0")" && pwd)"
if [ "$WB" = 1 ]; then DESK=recon/screens/wb; PRE=recon/screens/wb-; NAV=recon/nav.wb.json; FOOT=recon/footer-nav.wb.json
else DESK=recon/screens/desktop; PRE=recon/screens/; NAV=recon/.nav.new.json; FOOT=recon/.footer-nav.new.json; fi
mkdir -p "$DESK"
DW=$(python3 "$HERE/viewports.py" get desktop width); DH=$(python3 "$HERE/viewports.py" get desktop height)
unwrap () { if head -c1 "$1" | grep -q '"'; then jq -r . "$1" > "$1.tmp" && mv "$1.tmp" "$1"; fi; }
crop () { w=$(vipsheader -f width "$1"); [ "$w" = "$2" ] || { vips crop "$1" "$1.t.png" 0 0 "$2" "$(vipsheader -f height "$1")"; mv "$1.t.png" "$1"; }; }

# Same contract as capture.sh: scrollbar hidden, viewport = target, DPR 1.
# shellcheck source=/dev/null
[ "$WB" = 1 ] || . "$HERE/live.sh"
load () { # <width> <height>
  agent-browser --session "$S" set viewport "$1" "$2" 1 >/dev/null
  if [ "$WB" = 1 ]; then agent-browser --session "$S" open "$URL" >/dev/null
  else live_open "$S" "$URL" || exit $?
  fi
  agent-browser --session "$S" wait --load networkidle >/dev/null 2>&1 || true
  agent-browser --session "$S" eval --stdin < "$HERE/wake.js" >/dev/null
agent-browser --session "$S" eval 'const s=document.createElement("style");s.textContent="html{scrollbar-width:none!important}html::-webkit-scrollbar{display:none!important}*,*::before,*::after{transition:none!important;animation:none!important}";document.head.appendChild(s);document.querySelectorAll("[id*=cookie i],[class*=cookie i],[id*=consent i],[class*=consent i]").forEach(e=>e.remove());document.fonts.status' >/dev/null
}
load "$DW" "$DH"
agent-browser --session "$S" eval --stdin < "$HERE/scrollthrough.js" >/dev/null

agent-browser --session "$S" eval --stdin < "$HERE/nav_extract.js" > recon/.nav-default.json; unwrap recon/.nav-default.json
agent-browser --session "$S" screenshot $DESK/_nav-default.png >/dev/null; crop $DESK/_nav-default.png "$DW"

# Open every root that has a panel; re-read its links while open.
n=$(jq '.nav.items | length' recon/.nav-default.json)
jq '.nav' recon/.nav-default.json > "$NAV"
[ "$n" -gt 0 ] || echo "WARN no top-level items found in the header: $NAV has no menu. Fill it in from the screenshots, or copy this script and fix the selectors for this site."
for ((i = 0; i < n; i++)); do
  kind=$(jq -r ".nav.items[$i].kind" recon/.nav-default.json); label=$(jq -r ".nav.items[$i].label" recon/.nav-default.json)
  [ "$kind" = "link" ] && continue
  agent-browser --session "$S" eval --stdin >/dev/null <<EOF2
(function(){
  const header=document.querySelector('header, [role="banner"]')||document.body;
  const nav=header.querySelector('nav, [role="navigation"]')||header;
  const roots=[...nav.querySelectorAll(':scope > ul > li, :scope > a, :scope > button, [role="menubar"] > *, :scope > div > ul > li')].filter(el=>{const r=el.getBoundingClientRect();return r.width>1&&r.height>1&&(el.innerText||'').trim();});
  const el=roots[$i]; const a=el.querySelector(':scope > a, :scope > button')||el;
  for (const t of ['pointerenter','pointerover','mouseenter','mouseover']) { el.dispatchEvent(new MouseEvent(t,{bubbles:true})); a.dispatchEvent(new MouseEvent(t,{bubbles:true})); }
  a.focus(); if (a.getAttribute('aria-expanded')==='false') a.click();
  window.__navState=$i; return 'hovered';
})()
EOF2
  sleep 0.4
  agent-browser --session "$S" eval --stdin < "$HERE/nav_extract.js" > "recon/.nav-$i.json"; unwrap "recon/.nav-$i.json"
  safe=$(echo "$label" | tr -cs 'A-Za-z0-9' '-' | sed 's/-$//')
  agent-browser --session "$S" screenshot "$DESK/_nav-${safe}.png" >/dev/null; crop "$DESK/_nav-${safe}.png" "$DW"
  links=$(jq '.links' "recon/.nav-$i.json"); heads=$(jq '.headings' "recon/.nav-$i.json")
  jq --argjson i "$i" --argjson l "$links" --argjson h "$heads" \
     '.items[$i].links = $l | .items[$i].kind = (if ($l|length) > 8 or ($h|length) > 1 then "megamenu" else "dropdown" end) | .items[$i].panelHeadings = $h' \
     "$NAV" > "$NAV.t" && mv "$NAV.t" "$NAV"
  agent-browser --session "$S" eval 'window.__navState=undefined; document.activeElement && document.activeElement.blur(); document.body.dispatchEvent(new MouseEvent("mouseover",{bubbles:true})); 1' >/dev/null
  rm -f "recon/.nav-$i.json"
done

# Sticky / scrolled state, then footer.
agent-browser --session "$S" eval 'window.scrollTo(0,900); 1' >/dev/null; sleep 0.8
agent-browser --session "$S" eval 'window.scrollTo(0,600); 1' >/dev/null; sleep 1.2
agent-browser --session "$S" screenshot $DESK/_nav-scrolled.png >/dev/null; crop $DESK/_nav-scrolled.png "$DW"
agent-browser --session "$S" eval 'const h=document.querySelector("header, [role=banner]"); JSON.stringify({pos:h&&getComputedStyle(h).position, bg:h&&getComputedStyle(h).backgroundColor, top:h&&h.getBoundingClientRect().top})' > recon/.nav-scrolled.json; unwrap recon/.nav-scrolled.json
jq --slurpfile s recon/.nav-scrolled.json '.background.scrolled = $s[0].bg | .sticky = ($s[0].pos == "fixed" or $s[0].pos == "sticky" or $s[0].top == 0)' "$NAV" > "$NAV.t" && mv "$NAV.t" "$NAV"
agent-browser --session "$S" eval 'window.scrollTo(0,document.documentElement.scrollHeight); 1' >/dev/null; sleep 0.4
agent-browser --session "$S" screenshot $DESK/_footer-default.png >/dev/null; crop $DESK/_footer-default.png "$DW"
jq '.footer' recon/.nav-default.json > "$FOOT"

# Every other viewport: closed, then open the drawer (or whatever the button opens).
for bp in $(python3 "$HERE/viewports.py" list | grep -vx desktop); do
  O="$PRE$bp"; W=$(python3 "$HERE/viewports.py" get "$bp" width); mkdir -p "$O"
  load "$W" "$(python3 "$HERE/viewports.py" get "$bp" height)"
  agent-browser --session "$S" screenshot "$O/_nav-closed.png" >/dev/null; crop "$O/_nav-closed.png" "$W"
  agent-browser --session "$S" eval '(()=>{const v=e=>{const r=e.getBoundingClientRect();return r.width>1&&r.height>1&&getComputedStyle(e).visibility!=="hidden"};for(const q of ["header [class*=hamburger i]","header [class*=burger i]","header [aria-label*=menu i]","header [class*=toggle i]","header button"]){const b=[...document.querySelectorAll(q)].find(v);if(b){b.click();return true}}return false})()' >/dev/null; sleep 2
  agent-browser --session "$S" screenshot "$O/_nav-open.png" >/dev/null; crop "$O/_nav-open.png" "$W"
done
rm -f recon/.nav-default.json recon/.nav-scrolled.json
echo "nav: $(jq '.items|length' "$NAV") roots ($(jq '[.items[]|select(.kind!="link")]|length' "$NAV") with panels); footer: $(jq '.columns|length' "$FOOT") columns"
if [ "$WB" = 0 ]; then
  # shellcheck disable=SC2086
  python3 "$HERE/keep.py" recon/nav.json "$NAV" captured $FORCE
  # shellcheck disable=SC2086
  python3 "$HERE/keep.py" recon/footer-nav.json "$FOOT" captured $FORCE
  rm -f "$NAV" "$FOOT"; NAV=recon/nav.json
fi
echo "REVIEW $NAV against $DESK/_nav-*.png: heuristics find roots and panels, a human confirms kinds, columns and labels."
