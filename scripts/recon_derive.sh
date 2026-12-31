#!/usr/bin/env bash
# scripts/recon_derive.sh <home-url> [session=<project>-cap1]
#
# Step 1.5 in one command, run once after capture_all.sh has landed every page:
#   fonts + @font-face sources + breakpoints + stylesheets  (css_extract.js, fetch_list.py)
#   self-host every fetchable font; list the unfetchable ones as known ceilings
#   tokens_histogram.py  -> recon/tokens.json (measured, with counts)
#   fingerprint.py       -> recon/catalog-proposal.json
#   classify.py          -> recon/census.json (families, band types, heroes, gaps)
#   ceiling.sh           -> parity.json._ceiling + pinned ink polarity
# Everything downstream (Step 2 catalog, Step 3 tokens, Step 4 heroes, Step 7
# target) reads these files. Nothing here needs judgment; read what it prints.
set -euo pipefail
P=$(basename "$PWD" | tr -cd 'A-Za-z0-9')  # browser sessions are global to the machine: name them per project
URL="$1"; S="${2:-$P-cap1}"
HERE="$(cd "$(dirname "$0")" && pwd)"
[ -f recon/pages.json ] || { echo "recon/pages.json missing - run scripts/sitemap.py and capture_all.sh first"; exit 1; }
mkdir -p recon/css public/fonts
unwrap () { if head -c1 "$1" | grep -q '"'; then jq -r . "$1" > "$1.tmp" && mv "$1.tmp" "$1"; fi; }

echo "== fonts, breakpoints, stylesheets"
agent-browser --session "$S" set viewport "$(python3 "$HERE/viewports.py" get desktop width)" "$(python3 "$HERE/viewports.py" get desktop height)" 1 >/dev/null
# shellcheck source=/dev/null
. "$HERE/live.sh"
live_open "$S" "$URL" || exit $?
agent-browser --session "$S" wait --load networkidle >/dev/null 2>&1 || true
agent-browser --session "$S" eval --stdin < "$HERE/css_extract.js" > recon/css-raw.json
unwrap recon/css-raw.json
jq '{fonts, faces}' recon/css-raw.json > recon/fonts.json
jq '.media' recon/css-raw.json > recon/breakpoints.json
jq -r '.cssText' recon/css-raw.json > recon/css/inline-and-same-origin.css
{ jq -r '.crossOrigin[]? // empty' recon/css-raw.json; jq -r '.faces[].urls[]? // empty' recon/css-raw.json; } | grep -E '^https?://' | sort -u > recon/css-urls.txt || true
if [ -s recon/css-urls.txt ]; then
  python3 "$HERE/fetch_list.py" recon/css-urls.txt -d recon/css || echo "  WARN: some css/font URLs failed (see above)"
fi
find recon/css -type f \( -name '*.woff2' -o -name '*.woff' -o -name '*.ttf' -o -name '*.otf' \) -exec mv -f {} public/fonts/ \;
ls public/fonts > recon/fonts-downloaded.txt
agent-browser --session "$S" close >/dev/null 2>&1 || true

# Families the live page loaded but no @font-face file could be fetched for
# (Typekit/Adobe Fonts, licensed CDN, local()) are KNOWN CEILINGS. Record them
# now, before a component exists, not as an unexplained typography delta later.
python3 - <<'PY'
import json, re, pathlib
f = json.load(open('recon/fonts.json'))
loaded = sorted({x['family'] for x in f.get('fonts', []) if x.get('status') == 'loaded'})
have = ' '.join(p.name.lower() for p in pathlib.Path('public/fonts').iterdir())
faces = {x['family'] for x in f.get('faces', [])}
missing = [fam for fam in loaded if fam.lower().replace(' ', '') not in have.replace('-', '').replace('_', '') and not re.match(r'^(system-ui|-apple-system|arial|helvetica|georgia|times|verdana|tahoma|courier|monospace|serif|sans-serif)', fam, re.I)]
p = pathlib.Path('recon/parity.json'); d = json.loads(p.read_text()) if p.exists() else {}
d.setdefault('knownCeilings', [])
for fam in missing:
    entry = f"font {fam} unavailable (loaded on live, no fetchable @font-face file)"
    if entry not in d['knownCeilings']: d['knownCeilings'].append(entry)
p.write_text(json.dumps(d, indent=1))
print(f"  fonts loaded on live: {', '.join(loaded) or '-'}")
print(f"  self-hosted in public/fonts: {len(have.split()) if have else 0} file(s)")
if missing: print(f"  KNOWN CEILING (tell the user now): {', '.join(missing)}")
PY

echo "== tokens (measured, with counts)";      python3 "$HERE/tokens_histogram.py"
echo "== structural fingerprint";              python3 "$HERE/fingerprint.py"
echo "== template & chrome census";            python3 "$HERE/classify.py"
FIRST_SLUG=$(jq -r '.[0].slug' recon/pages.json); FIRST_URL=$(jq -r '.[0].url' recon/pages.json)
echo "== reproducibility ceiling ($FIRST_SLUG)"; "$HERE/ceiling.sh" "$FIRST_SLUG" "$FIRST_URL"
echo "== done: recon/{fonts,breakpoints,tokens,catalog-proposal,census}.json, parity.json._ceiling. Commit: wip: site-copy capture"
