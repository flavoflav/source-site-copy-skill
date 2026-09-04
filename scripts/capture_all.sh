#!/usr/bin/env bash
# scripts/capture_all.sh [sessions=3] [--wb <preview-url-template>]
#
# Step 1 driver: captures every page in recon/pages.json at BOTH breakpoints
# under the capture contract, in N parallel agent-browser sessions. Pages are
# assigned by their `group` field when present, else round-robin.
#
# Live:  scripts/capture_all.sh 3
# Build: scripts/capture_all.sh 3 --wb 'http://localhost:5176/preview/{slug}'
#        ({slug} is substituted; add --harness after the template for Workbench)
set -euo pipefail
N="${1:-3}"; shift || true
MODE=""; TPL=""
while [ $# -gt 0 ]; do case "$1" in --wb) TPL="$2"; MODE="--wb"; shift 2;; --harness) MODE="--harness"; shift;; *) echo "unknown $1"; exit 2;; esac; done
[ -f recon/pages.json ] || { echo "recon/pages.json missing - run scripts/sitemap.py first"; exit 1; }

jq -r 'to_entries[] | [(.value.group // ((.key % '"$N"') + 1)), .value.slug, .value.url] | @tsv' recon/pages.json > recon/.capture-plan.tsv
run_group () {
  g=$1
  while IFS=$'\t' read -r grp slug url; do
    [ "$grp" = "$g" ] || continue
    if [ -n "$TPL" ]; then url="${TPL//\{slug\}/$slug}"; fi
    for bp in desktop mobile; do
      # shellcheck disable=SC2086
      ./scripts/capture.sh "cap$g" "$slug" "$url" "$bp" $MODE || echo "FAIL $slug $bp"
    done
  done < recon/.capture-plan.tsv
  agent-browser --session "cap$g" close >/dev/null 2>&1 || true
}
export -f run_group; export TPL; export MODE
seq 1 "$N" | xargs -P "$N" -I{} bash -c 'run_group {}'
# Completeness gate - a partial spec is the most expensive failure in this skill.
fail=0
for f in recon/spec/*.desktop.json; do
  case "$f" in *.wb.*) continue;; esac
  python3 scripts/spec_verify.py "$f" || fail=1
done
[ "$fail" = 0 ] && echo "ALL SPECS PLAUSIBLE" || { echo "SPEC GATE FAILED - fix before Step 2"; exit 1; }
