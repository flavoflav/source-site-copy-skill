#!/usr/bin/env bash
# scripts/dump_bundle.sh <bundle> <urls-file | ->
#
# Stage 1 of the content-type scrape (Step 4c), and the harvest of a live
# site's own translated pages (Step 4d): renders each URL, lets lazy content
# load, and writes the resolved article HTML to recon/<bundle>/html/<slug>.html
# for scripts/extract_blog.py. One URL per line; "-" reads them from stdin.
# <bundle> may be a path, so a translated copy sits beside the original:
#
#   scripts/dump_bundle.sh blog recon/blog/urls.txt            -> recon/blog/html/
#   scripts/dump_bundle.sh i18n/fr/blog recon/i18n/fr/urls.txt -> recon/i18n/fr/blog/html/
#
# This is the longest crawl of the live site in the skill, so it follows the
# same rules as every other live request (scripts/live.sh): one page at a time,
# LIVE_DELAY seconds apart across all sessions, and a refusal stops the run and
# starts the cooldown that the other live scripts honour too.
# A page that is already dumped is skipped, so running it again resumes.
#
# Exit 75: the site refused or stopped answering. Wait, then run it again.
# Exit 1:  three pages in a row failed for another reason, or two URLs share a slug.
# Pages that are gone (404/410) are listed in recon/<bundle>/dead.txt, not retried.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
USAGE="usage: dump_bundle.sh <bundle> <urls-file|->"
BUNDLE="${1:?$USAGE}"; LIST="${2:?$USAGE}"
[ $# -le 2 ] || { echo "$USAGE"; exit 2; }
OUT="recon/$BUNDLE/html"; DEAD="recon/$BUNDLE/dead.txt"
P=$(basename "$PWD" | tr -cd 'A-Za-z0-9')  # browser sessions are global to the machine: name them per project
S="$P-dump-$(printf '%s' "$BUNDLE" | tr -cd 'A-Za-z0-9')"
mkdir -p "$OUT"
T=$(mktemp -d "${TMPDIR:-/tmp}/dump.XXXXXX"); trap 'agent-browser --session "$S" close >/dev/null 2>&1 || true; rm -rf "$T"' EXIT

slug_of () { printf '%s' "$1" | sed -e 's/[?#].*$//' -e 's:/*$::' -e 's:.*/::'; }
if [ "$LIST" = - ]; then cat > "$T/urls"; else [ -f "$LIST" ] || { echo "no such file: $LIST"; exit 2; }; cp "$LIST" "$T/urls"; fi
grep -E '^https?://' "$T/urls" | sort -u > "$T/todo" || true
[ -s "$T/todo" ] || { echo "no URLs in $LIST"; exit 2; }
# Two URLs with one last path segment would write one file: say so before any request.
while read -r u; do slug_of "$u"; echo; done < "$T/todo" | sort | uniq -d > "$T/dup"
if [ -s "$T/dup" ]; then echo "FAIL these slugs come from more than one URL, so their files would overwrite each other: $(paste -sd' ' "$T/dup")"; exit 1; fi

# shellcheck source=/dev/null
. "$HERE/live.sh"
live_blocked && exit 75
three () { echo "STOPPED: three pages in a row failed. Look at one in a browser before running this again."; exit 1; }
agent-browser --session "$S" set viewport 1280 1200 1 >/dev/null < /dev/null
done_n=0; skip_n=0; miss=0; total=$(wc -l < "$T/todo" | tr -d ' ')
# The list is read on its own descriptor: the browser commands must not eat it.
while read -r url <&3; do
  slug=$(slug_of "$url"); file="$OUT/$slug.html"
  if [ -s "$file" ]; then skip_n=$((skip_n + 1)); continue; fi
  if [ -f "$DEAD" ] && grep -qF "$slug $url" "$DEAD"; then continue; fi   # known gone: not asked for again
  rc=0; live_open "$S" "$url" < /dev/null || rc=$?
  case "$rc" in
    0) ;;
    44) echo "GONE $slug: $url returns 404/410"; echo "$slug $url" >> "$DEAD"; continue;;
    43) echo "OFF LIMITS $slug: $url needs a login or is forbidden - skipped"; continue;;
    75) echo "STOPPED: the live site refused or stopped answering. $((done_n + skip_n)) of $total pages are dumped and kept. Wait, then run this again."; exit 75;;
    *) echo "ERR $slug: $url"; miss=$((miss + 1)); [ "$miss" -lt 3 ] || three; continue;;
  esac
  agent-browser --session "$S" wait --load networkidle >/dev/null 2>&1 < /dev/null || true
  agent-browser --session "$S" eval --stdin < "$HERE/wake.js" >/dev/null 2>&1 || true
  agent-browser --session "$S" eval 'document.querySelectorAll("img[loading=lazy]").forEach(function(i){i.loading="eager"})' >/dev/null 2>&1 < /dev/null || true
  state=$(agent-browser --session "$S" eval --stdin < "$HERE/scrollthrough.js" 2>/dev/null || true)
  case "$state" in *SCROLL-BLOCKED*) echo "WARN $slug: the page would not scroll - lazy images may be missing from the dump";; esac
  if agent-browser --session "$S" eval --stdin < "$HERE/dump_article.js" > "$T/page.raw" 2>"$T/err" \
     && jq -r . "$T/page.raw" > "$T/page.html" 2>>"$T/err" && grep -q 'data-src-url=' "$T/page.html"; then
    mv "$T/page.html" "$file"; done_n=$((done_n + 1)); miss=0
    echo "OK $slug"
  else
    echo "ERR $slug: no article HTML came back ($(head -c 200 "$T/err" | tr '\n' ' '))"; miss=$((miss + 1)); [ "$miss" -lt 3 ] || three
  fi
done 3< "$T/todo"
echo "$done_n dumped, $skip_n already there, of $total. Next: python3 scripts/extract_blog.py $BUNDLE"
[ ! -s "$DEAD" ] || echo "gone pages are listed in $DEAD"
