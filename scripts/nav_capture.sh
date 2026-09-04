#!/usr/bin/env bash
# scripts/nav_capture.sh <home-url> [session=nav]
#
# Step 1a. Captures main + footer navigation under the capture contract:
#   recon/nav.json, recon/footer-nav.json (menu seeds for Step 4b, component
#   specs for Step 5), recon/screens/desktop/_nav-default.png, one
#   _nav-<label>.png per opened panel, _nav-scrolled.png, _footer-default.png,
#   and recon/screens/mobile/_nav-closed.png / _nav-open.png.
# Panels are opened by hover (mouseenter+mouseover+focus) and their links are
# re-read AFTER opening - many sites populate megamenu children only then.
set -euo pipefail
URL="$1"; S="${2:-nav}"
HERE="$(cd "$(dirname "$0")" && pwd)"
mkdir -p recon/screens/desktop recon/screens/mobile
unwrap () { if head -c1 "$1" | grep -q '"'; then jq -r . "$1" > "$1.tmp" && mv "$1.tmp" "$1"; fi; }
crop () { w=$(vipsheader -f width "$1"); [ "$w" = "$2" ] || { vips crop "$1" "$1.t.png" 0 0 "$2" "$(vipsheader -f height "$1")"; mv "$1.t.png" "$1"; }; }

# Desktop, same contract as capture.sh (viewport = target + scrollbar, DPR 1).
agent-browser --session "$S" set viewport 1455 900 1 >/dev/null
agent-browser --session "$S" open "$URL" >/dev/null
agent-browser --session "$S" wait --load networkidle >/dev/null 2>&1 || true
agent-browser --session "$S" eval 'const s=document.createElement("style");s.textContent="html{overflow-y:scroll!important}*,*::before,*::after{transition:none!important;animation:none!important}";document.head.appendChild(s);document.querySelectorAll("[id*=cookie i],[class*=cookie i],[id*=consent i],[class*=consent i]").forEach(e=>e.remove());document.fonts.status' >/dev/null

agent-browser --session "$S" eval --stdin < "$HERE/nav_extract.js" > recon/.nav-default.json; unwrap recon/.nav-default.json
agent-browser --session "$S" screenshot recon/screens/desktop/_nav-default.png >/dev/null; crop recon/screens/desktop/_nav-default.png 1440

# Open every root that has a panel; re-read its links while open.
n=$(jq '.nav.items | length' recon/.nav-default.json)
jq '.nav' recon/.nav-default.json > recon/nav.json
for i in $(seq 0 $((n - 1))); do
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
  agent-browser --session "$S" screenshot "recon/screens/desktop/_nav-${safe}.png" >/dev/null; crop "recon/screens/desktop/_nav-${safe}.png" 1440
  links=$(jq '.links' "recon/.nav-$i.json"); heads=$(jq '.headings' "recon/.nav-$i.json")
  jq --argjson i "$i" --argjson l "$links" --argjson h "$heads" \
     '.items[$i].links = $l | .items[$i].kind = (if ($l|length) > 8 or ($h|length) > 1 then "megamenu" else "dropdown" end) | .items[$i].panelHeadings = $h' \
     recon/nav.json > recon/nav.json.t && mv recon/nav.json.t recon/nav.json
  agent-browser --session "$S" eval 'window.__navState=undefined; document.activeElement && document.activeElement.blur(); document.body.dispatchEvent(new MouseEvent("mouseover",{bubbles:true})); 1' >/dev/null
  rm -f "recon/.nav-$i.json"
done

# Sticky / scrolled state, then footer.
agent-browser --session "$S" eval 'window.scrollTo(0,600); 1' >/dev/null; sleep 0.4
agent-browser --session "$S" screenshot recon/screens/desktop/_nav-scrolled.png >/dev/null; crop recon/screens/desktop/_nav-scrolled.png 1440
agent-browser --session "$S" eval 'const h=document.querySelector("header, [role=banner]"); JSON.stringify({pos:h&&getComputedStyle(h).position, bg:h&&getComputedStyle(h).backgroundColor, top:h&&h.getBoundingClientRect().top})' > recon/.nav-scrolled.json; unwrap recon/.nav-scrolled.json
jq --slurpfile s recon/.nav-scrolled.json '.background.scrolled = $s[0].bg | .sticky = ($s[0].pos == "fixed" or $s[0].pos == "sticky" or $s[0].top == 0)' recon/nav.json > recon/nav.json.t && mv recon/nav.json.t recon/nav.json
agent-browser --session "$S" eval 'window.scrollTo(0,document.documentElement.scrollHeight); 1' >/dev/null; sleep 0.4
agent-browser --session "$S" screenshot recon/screens/desktop/_footer-default.png >/dev/null; crop recon/screens/desktop/_footer-default.png 1440
jq '.footer' recon/.nav-default.json > recon/footer-nav.json

# Mobile: closed, then open the drawer.
agent-browser --session "$S" set viewport 390 812 1 >/dev/null
agent-browser --session "$S" open "$URL" >/dev/null
agent-browser --session "$S" wait --load networkidle >/dev/null 2>&1 || true
agent-browser --session "$S" screenshot recon/screens/mobile/_nav-closed.png >/dev/null; crop recon/screens/mobile/_nav-closed.png 375
agent-browser --session "$S" eval 'const b=document.querySelector("header [class*=hamburger i], header [aria-label*=menu i], header [class*=toggle i], header button"); b && b.click(); !!b' >/dev/null; sleep 0.5
agent-browser --session "$S" screenshot recon/screens/mobile/_nav-open.png >/dev/null; crop recon/screens/mobile/_nav-open.png 375
rm -f recon/.nav-default.json recon/.nav-scrolled.json
echo "nav: $(jq '.items|length' recon/nav.json) roots ($(jq '[.items[]|select(.kind!="link")]|length' recon/nav.json) with panels); footer: $(jq '.columns|length' recon/footer-nav.json) columns -> recon/nav.json, recon/footer-nav.json"
echo "REVIEW recon/nav.json against recon/screens/desktop/_nav-*.png: heuristics find roots and panels, a human confirms kinds, columns and labels."
