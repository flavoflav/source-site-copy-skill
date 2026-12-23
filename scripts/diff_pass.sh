#!/usr/bin/env bash
# scripts/diff_pass.sh <viewport[,viewport]> [--all] [--only slug,slug]
#
# One Step 7 pass in one command: work out which page views still need work,
# capture only those from the build, score them in parallel, rebuild the
# dashboard, and print what is left. Run it again after each round of fixes.
#
#   scripts/diff_pass.sh desktop          first pass: every page at desktop
#   scripts/diff_pass.sh tablet,mobile    second pass, once desktop is done
#   scripts/diff_pass.sh all --all        the one final check of everything
#
# Tablet and mobile are refused while a desktop view is unfinished (--all overrides).
# Exit 0 = every requested view is done, 1 = views left to fix, 2 = could not run.
# Env: SESSIONS (default 3 browsers), JOBS (default 4 scorers).
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
BPS="${1:?usage: diff_pass.sh <viewport[,viewport]|all> [--all] [--only slug,slug]}"; shift
ALL=""; ONLY=""
while [ $# -gt 0 ]; do case "$1" in --all) ALL=--all; shift;; --only) ONLY="${2:-}"; [ -n "$ONLY" ] || { echo "--only wants slug,slug"; exit 2; }; shift 2;; *) echo "unknown $1"; exit 2;; esac; done
[ "$BPS" = all ] && BPS=$(python3 "$HERE/viewports.py" list | paste -sd, -)
TPL=$(jq -r '.previewUrl // empty' recon/project.json 2>/dev/null)
[ -n "$TPL" ] || { echo "recon/project.json has no previewUrl (Step 6.5)"; exit 2; }
HARNESS=$(jq -r 'if .harness == false then "" else "--harness" end' recon/project.json)

for s in ${ONLY//,/ }; do
  jq -e --arg s "$s" 'any(.[]; .slug == $s)' recon/pages.json >/dev/null || { echo "--only: no page '$s' in recon/pages.json (have: $(jq -r '[.[].slug] | join(", ")' recon/pages.json))"; exit 2; }
done
mkdir -p recon/logs
# mktemp, not a fixed name: page agents run passes for their own pages at the same time.
PLAN=$(mktemp recon/logs/pass.XXXXXX); trap 'rm -f "$PLAN" "$PLAN".*' EXIT
plan () { # <viewports> [--all] -> $PLAN, limited to --only
  # shellcheck disable=SC2086
  python3 "$HERE/next_pages.py" "$1" ${2:-} > "$PLAN.o" || exit 2
  awk -F'\t' -v o=",$ONLY," 'o == ",," || index(o, "," $2 ",")' "$PLAN.o" > "$PLAN"
}
case ",$BPS," in *,desktop,*) ;; *) if [ -z "$ALL" ]; then
  plan desktop
  if [ -s "$PLAN" ]; then echo "DESKTOP FIRST: not finished at desktop: $(cut -f2 "$PLAN" | paste -sd' ' -). Run scripts/diff_pass.sh desktop until 0 are left."; exit 2; fi
fi;; esac
plan "$BPS" $ALL
if [ ! -s "$PLAN" ]; then echo "NOTHING TO DO: every requested view at $BPS is done and unchanged"; exit 0; fi
echo "$(wc -l < "$PLAN" | tr -d ' ') page view(s) to check at $BPS"

T0=$(date +%s)
# shellcheck disable=SC2086
CAPSESSION="pass$$-" "$HERE/capture_all.sh" "${SESSIONS:-3}" --wb "$TPL" $HARNESS --plan "$PLAN" > "$PLAN.cap" 2>&1
grep -E '^(FAIL|WARN)' "$PLAN.cap" || true
T1=$(date +%s)
# A pass number per page view, so the ledger stays readable when views are skipped.
while IFS=$'\t' read -r bp slug inputs; do
  w=$(python3 "$HERE/viewports.py" get "$bp" width)
  n=$(jq --arg s "$slug" --argjson w "$w" '[.[$s][]? | select(.width == $w)] | length + 1' recon/parity.json 2>/dev/null || echo 1)
  printf '%s\t%s\t%s\t%s\n' "$slug" "$w" "$n" "$inputs"
done < "$PLAN" > "$PLAN.jobs"
# shellcheck disable=SC2016
xargs -P "${JOBS:-4}" -L1 bash -c 'INPUTS="$4" "$0/measure.sh" "$1" "$2" "$3" > "$5.$1.$2.log" 2>&1' "$HERE" < <(awk -v p="$PLAN" '{print $0 "\t" p}' "$PLAN.jobs") || true
left=0
while IFS=$'\t' read -r slug w _; do
  log="$PLAN.$slug.$w.log"
  if grep -E '^(PASS|STOP) ' "$log"; then :
  else left=$((left + 1)); grep -E '^(FAIL|PLATEAU|METRIC INVALID)' "$log" || { echo "FAIL $slug @$w: no verdict"; tail -5 "$log"; }
    # No result this time, so the score from an earlier pass must not stand.
    grep -qE '^(FAIL|PLATEAU) .*@' "$log" || python3 "$HERE/ledger.py" void "$slug" "$w"; fi
  grep -hE '^(  LOST|RENDER READ .*IMAGES)' "$log" | head -4
  cp "$log" "recon/logs/$slug.$w.log"
done < "$PLAN.jobs"
python3 "$HERE/build_dashboard.py" . || true
echo "capture $((T1 - T0))s, scoring $(($(date +%s) - T1))s. $left view(s) left to fix. Details: recon/logs/<slug>.<width>.log"
[ "$left" = 0 ]
