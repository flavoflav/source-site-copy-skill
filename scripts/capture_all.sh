#!/usr/bin/env bash
# scripts/capture_all.sh [sessions=3] [--wb <preview-url-template>] [--bp name,name] [--plan file]
#
# Step 1 driver: captures every page in recon/pages.json at every viewport in
# recon/viewports.json under the capture contract, in N parallel agent-browser sessions. Pages are
# assigned by their `group` field when present, else round-robin.
#
# Live:  scripts/capture_all.sh 3
# Build: scripts/capture_all.sh 3 --wb 'http://localhost:5176/preview/{slug}'
#        ({slug} is substituted; add --harness after the template for Workbench)
# --bp limits the viewports; --plan captures only the "viewport<TAB>slug" lines in
# a file (scripts/diff_pass.sh writes one). A build view that fails is retried
# twice, one at a time; exit 1 if it still fails. Env: CAPSESSION session name prefix (default <project>-cap).
set -euo pipefail
N="${1:-3}"; shift || true
MODE=""; TPL=""; BPS=""; PLAN=""
HERE="$(cd "$(dirname "$0")" && pwd)"
P=$(basename "$PWD" | tr -cd 'A-Za-z0-9')  # browser sessions are global to the machine: name them per project
CAPSESSION="${CAPSESSION:-$P-cap}"
while [ $# -gt 0 ]; do case "$1" in --wb) TPL="$2"; MODE="--wb"; shift 2;; --harness) MODE="--harness"; shift;; --bp) BPS="$2"; shift 2;; --plan) PLAN="$2"; shift 2;; *) echo "unknown $1"; exit 2;; esac; done
[ -f recon/pages.json ] || { echo "recon/pages.json missing - run scripts/sitemap.py first"; exit 1; }

ALLBPS=$(python3 "$HERE/viewports.py" list | paste -sd, -) || exit 1
T=$(mktemp -d "${TMPDIR:-/tmp}/capall.XXXXXX"); trap 'rm -rf "$T"' EXIT
if [ -n "$PLAN" ]; then cut -f1,2 "$PLAN" > "$T/want"
else jq -r '.[].slug' recon/pages.json | while read -r s; do tr ',' '\n' <<< "${BPS:-$ALLBPS}" | sed "s/\$/\t$s/"; done > "$T/want"; fi
# Round-robin over the pages actually wanted, so a short list still uses every session.
jq -r '.[] | [.slug, .url, (.group // "")] | @tsv' recon/pages.json | awk -F'\t' -v n="$N" '
  NR==FNR { want[$2] = want[$2] "," $1; next }
  $1 in want { g = $3 != "" ? ($3 - 1) % n + 1 : i++ % n + 1; print g "\t" $1 "\t" $2 "\t" want[$1] "," }' "$T/want" - > "$T/plan"
run_group () {
  g=$1; s="$CAPSESSION$g"
  while IFS=$'\t' read -r grp slug url want; do
    [ "$grp" = "$g" ] || continue
    if [ -n "$TPL" ]; then url="${TPL//\{slug\}/$slug}"; fi
    prime=--prime
    for bp in ${ALLBPS//,/ }; do
      case "$want" in *",$bp,"*) ;; *) continue;; esac
      # shellcheck disable=SC2086
      if out=$("$HERE/capture.sh" "$s" "$slug" "$url" "$bp" $MODE $prime < /dev/null 2>&1); then printf '%s\n' "$out"
      elif [ -n "$TPL" ]; then  # retried below; indented so diff_pass.sh does not report it
        printf '%s\n' "$out" | sed 's/^/  first try: /'; printf '%s\t%s\t%s\n' "$bp" "$slug" "$url" >> "$T/retry"
      else printf '%s\nFAIL %s %s\n' "$out" "$slug" "$bp"; printf '%s\t%s\n' "$bp" "$slug" >> "$T/failed"; fi
      [ "$bp" = desktop ] && prime=""
    done
  done < "$T/plan"
  agent-browser --session "$s" close >/dev/null 2>&1 || true
}
export -f run_group; export TPL MODE ALLBPS HERE T CAPSESSION
seq 1 "$N" | xargs -P "$N" -I{} bash -c 'run_group {}'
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
