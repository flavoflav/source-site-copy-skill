#!/usr/bin/env bash
# scripts/capture_all.sh [sessions] [--resume] [--wb <preview-url-template>] [--bp name,name] [--plan file]
#
# Step 1 driver: captures every page in recon/pages.json at every viewport in
# recon/viewports.json under the capture contract, in N agent-browser sessions. Pages are
# assigned by their `group` field when present, else round-robin.
#
# Live:   scripts/capture_all.sh             1 session, page loads spaced by live.sh
# Resume: scripts/capture_all.sh --resume    skip the views the stopped run finished
# Build:  scripts/capture_all.sh 3 --wb 'http://localhost:5176/preview/{slug}'   no delay
#         ({slug} is substituted; add --harness after the template for Workbench)
# Exit 75: the live site refused or stopped answering. Wait, then --resume.
# A live page that is gone (404/410) is reported DEAD and listed in
# recon/dead-pages.txt; one behind a login or forbidden is OFF LIMITS.
# --bp limits the viewports; --plan captures only the "viewport<TAB>slug" lines in
# a file (scripts/diff_pass.sh writes one). A build view that fails is retried
# twice, one at a time; exit 1 if it still fails. Env: CAPSESSION session name prefix (default <project>-cap).
set -euo pipefail
N=""; MODE=""; TPL=""; BPS=""; PLAN=""; RESUME=0
case "${1-}" in -*) ;; *) N="${1-}"; [ $# = 0 ] || shift;; esac
HERE="$(cd "$(dirname "$0")" && pwd)"
P=$(basename "$PWD" | tr -cd 'A-Za-z0-9')  # browser sessions are global to the machine: name them per project
CAPSESSION="${CAPSESSION:-$P-cap}"
while [ $# -gt 0 ]; do case "$1" in --wb) TPL="$2"; MODE="--wb"; shift 2;; --harness) MODE="--harness"; shift;; --bp) BPS="$2"; shift 2;; --plan) PLAN="$2"; shift 2;; --resume) RESUME=1; shift;; *) echo "unknown $1"; exit 2;; esac; done
[ -f recon/pages.json ] || { echo "recon/pages.json missing - run scripts/sitemap.py first"; exit 1; }
# The live site gets one paced session unless told otherwise; the build is local.
if [ -n "$TPL" ]; then N="${N:-3}"; else
  N="${N:-1}"
  # shellcheck source=/dev/null
  . "$HERE/live.sh"
  live_blocked && exit 75
fi

ALLBPS=$(python3 "$HERE/viewports.py" list | paste -sd, -) || exit 1
T=$(mktemp -d "${TMPDIR:-/tmp}/capall.XXXXXX"); trap 'rm -rf "$T"' EXIT
if [ -n "$PLAN" ]; then cut -f1,2 "$PLAN" > "$T/want"
else jq -r '.[].slug' recon/pages.json | while read -r s; do tr ',' '\n' <<< "${BPS:-$ALLBPS}" | sed "s/\$/\t$s/"; done > "$T/want"; fi
if [ -z "$TPL" ]; then
  mkdir -p recon/.captured
  # A fresh run forgets the marks of the views it is about to take, and no others.
  if [ "$RESUME" = 0 ]; then
    rm -f recon/dead-pages.txt
    while IFS=$'\t' read -r bp slug; do rm -f "recon/.captured/${slug}.${bp}"; done < "$T/want"
  fi
fi
# Round-robin over the pages actually wanted, so a short list still uses every session.
jq -r '.[] | [.slug, .url, (.group // "")] | @tsv' recon/pages.json | awk -F'\t' -v n="$N" '
  NR==FNR { want[$2] = want[$2] "," $1; next }
  $1 in want { g = $3 != "" ? ($3 - 1) % n + 1 : i++ % n + 1; print g "\t" $1 "\t" $2 "\t" want[$1] "," }' "$T/want" - > "$T/plan"
run_group () {
  g=$1; s="$CAPSESSION$g"; stop=0
  while IFS=$'\t' read -r grp slug url want; do
    [ "$grp" = "$g" ] || continue
    if [ -n "$TPL" ]; then url="${TPL//\{slug\}/$slug}"; fi
    prime=--prime
    for bp in ${ALLBPS//,/ }; do
      case "$want" in *",$bp,"*) ;; *) continue;; esac
      if [ -z "$TPL" ] && [ -f "recon/.captured/${slug}.${bp}" ] && [ -f "recon/screens/${bp}/${slug}.png" ]; then
        echo "SKIP $slug $bp (already captured)"; continue  # prime stays set: this session has not loaded the page
      fi
      rc=0
      # shellcheck disable=SC2086
      out=$("$HERE/capture.sh" "$s" "$slug" "$url" "$bp" $MODE $prime < /dev/null 2>&1) || rc=$?
      if [ "$rc" = 0 ]; then printf '%s\n' "$out"
      elif [ -n "$TPL" ]; then  # retried below; indented so diff_pass.sh does not report it
        printf '%s\n' "$out" | sed 's/^/  first try: /'; printf '%s\t%s\t%s\n' "$bp" "$slug" "$url" >> "$T/retry"
      else
        [ -z "$out" ] || printf '%s\n' "$out"
        case "$rc" in
          44) echo "DEAD $slug: $url returns 404/410 - remove it from recon/pages.json"; echo "$slug $url" >> recon/dead-pages.txt; break;;
          43) echo "OFF LIMITS $slug: $url needs a login or is forbidden - skipped"; break;;
          75) stop=1; break;;
          *) echo "FAIL $slug $bp"; printf '%s\t%s\n' "$bp" "$slug" >> "$T/failed";;
        esac
      fi
      # A live view taken with --prime has loaded desktop already: once is enough.
      if [ "$bp" = desktop ] || { [ -z "$TPL" ] && [ "$rc" = 0 ]; }; then prime=""; fi
    done
    [ "$stop" = 0 ] || break
  done < "$T/plan"
  agent-browser --session "$s" close >/dev/null 2>&1 || true
  [ "$stop" = 0 ] || return 75
}
export -f run_group; export TPL MODE ALLBPS HERE T CAPSESSION
rc=0; seq 1 "$N" | xargs -P "$N" -I{} bash -c 'run_group {}' || rc=$?
if [ -z "$TPL" ] && [ -f recon/.live-blocked ]; then
  echo "STOPPED: $(sed -n 2p recon/.live-blocked). $(find recon/.captured -type f | wc -l | tr -d ' ') captures are done and kept. Wait, then: scripts/capture_all.sh --resume${BPS:+ --bp $BPS}${PLAN:+ --plan $PLAN}"
  exit 75
fi
[ "$rc" = 0 ] || { echo "CAPTURE FAILED: a capture session died"; exit 1; }
# Parallel browsers starve each other ("Resource temporarily unavailable", or a
# viewport-height picture), so those build views go again with nothing else running.
if [ -s "$T/retry" ]; then
  while IFS=$'\t' read -r bp slug url; do
    ok=0
    for _ in 1 2; do
      # shellcheck disable=SC2086
      "$HERE/capture.sh" "${CAPSESSION}r" "$slug" "$url" "$bp" $MODE --prime < /dev/null && { ok=1; break; }
      agent-browser --session "${CAPSESSION}r" close >/dev/null 2>&1 || true
      sleep 2
    done
    [ "$ok" = 1 ] || { echo "FAIL $slug $bp"; printf '%s\t%s\n' "$bp" "$slug" >> "$T/failed"; }
  done < "$T/retry"
  agent-browser --session "${CAPSESSION}r" close >/dev/null 2>&1 || true
fi
if [ -n "$TPL" ]; then  # the spec gate below is about the live reference
  [ -s "$T/failed" ] && exit 1
  exit 0
fi
# Completeness gate - a partial spec is the most expensive failure in this skill.
fail=0
while IFS=$'\t' read -r bp slug; do
  grep -qxF "$bp"$'\t'"$slug" "$T/failed" 2>/dev/null && { echo "NOT CAPTURED: $slug at $bp"; fail=1; }
done < "$T/want"
for f in recon/spec/*.desktop.json; do
  case "$f" in *.wb.*) continue;; esac
  python3 scripts/spec_verify.py "$f" || fail=1
done
if [ "$fail" != 0 ]; then echo "SPEC GATE FAILED - fix before Step 2"; exit 1; fi
echo "ALL SPECS PLAUSIBLE"
