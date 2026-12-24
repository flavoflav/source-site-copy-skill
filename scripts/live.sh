#!/usr/bin/env bash
# scripts/live.sh - sourced by every script that loads the LIVE site.
#
# A site that is crawled too fast drops the IP, and every capture after that is
# worthless. So live page loads are spaced out across ALL sessions, a refused
# load stops the run, and nothing touches the site again until it has rested.
#
#   live_open <session> <url>   0  loaded
#                              44  page is gone (404/410)
#                               1  other HTTP error on this page
#                              43  this page is off limits (401, or 403 while home loads)
#                              75  site refused or stopped answering
#
# Env: LIVE_DELAY     seconds between live page loads, all sessions (default 5)
#      LIVE_BACKOFF   seconds before the one retry of a load that failed (60)
#      LIVE_COOLDOWN  seconds a block keeps every live script from starting (1800)
#      SITECOPY_FAST=1  no delay. Only for a site you own or that allowlisted you.
# bash 3.2 safe (macOS): no flock, no associative arrays.
LIVE_DELAY="${LIVE_DELAY:-5}"; LIVE_BACKOFF="${LIVE_BACKOFF:-60}"; LIVE_COOLDOWN="${LIVE_COOLDOWN:-1800}"
[ "${SITECOPY_FAST:-0}" = 1 ] && LIVE_DELAY=0
LIVE_FLAG=recon/.live-blocked; LIVE_LAST=recon/.live-last; LIVE_LOCK=recon/.live.lock

live_blocked () { # prints why and returns 0 while a block is still cooling down
  [ -f "$LIVE_FLAG" ] || return 1
  local since why left
  since=$(head -1 "$LIVE_FLAG" | tr -dc '0-9'); why=$(sed -n 2p "$LIVE_FLAG")
  left=$(( LIVE_COOLDOWN - ($(date +%s) - ${since:-0}) ))
  if [ "$left" -le 0 ]; then rm -f "$LIVE_FLAG"; return 1; fi
  echo "LIVE SITE BLOCKED: ${why}. Next try allowed in $(( (left + 59) / 60 )) min. Ask the site owner to allowlist this IP; delete ${LIVE_FLAG} to override." >&2
}

live_turn () { # wait for this load's slot
  [ "$LIVE_DELAY" = 0 ] && return 0
  local n=0 last wait
  mkdir -p recon
  until mkdir "$LIVE_LOCK" 2>/dev/null; do
    n=$((n + 1)); [ "$n" -gt $(( LIVE_DELAY + 30 )) ] && { rmdir "$LIVE_LOCK" 2>/dev/null || true; n=0; } # holder died
    sleep 1
  done
  last=$(cat "$LIVE_LAST" 2>/dev/null || echo 0)
  wait=$(( ${last:-0} + LIVE_DELAY - $(date +%s) ))
  [ "$wait" -gt 0 ] && sleep "$wait"
  date +%s > "$LIVE_LAST"
  rmdir "$LIVE_LOCK" 2>/dev/null || true
}

live_status () { # HTTP status of the loaded page; down = error page, or never left the old one
  agent-browser --session "$1" eval '(function(){if(window.__leaving||location.protocol==="chrome-error:"||location.href==="about:blank")return "http=down";var n=performance.getEntriesByType("navigation")[0];return "http="+((n&&n.responseStatus)||0)})()' 2>/dev/null | sed -n 's/.*http=\([a-z0-9]*\).*/\1/p' | head -1
}

live_open () {
  local s="$1" url="$2" try rc st
  mkdir -p recon
  for try in 1 2; do
    live_blocked && return 75
    live_turn; rc=0
    agent-browser --session "$s" eval 'window.__leaving=1' >/dev/null 2>&1 || true
    agent-browser --session "$s" open "$url" >/dev/null 2>&1 || rc=$?
    st=$(live_status "$s")
    case "$st" in
      404|410) return 44;;
      401) return 43;;
      403)                                      # this page, or this IP? ask the home page once
        sleep "$LIVE_BACKOFF"; live_turn
        agent-browser --session "$s" eval 'window.__leaving=1' >/dev/null 2>&1 || true
        agent-browser --session "$s" open "$(printf '%s' "$url" | cut -d/ -f1-3)/" >/dev/null 2>&1 || true
        case "$(live_status "$s")" in 2??|3??) return 43;; esac
        printf '%s\nHTTP 403 on %s and on the home page\n' "$(date +%s)" "$url" > "$LIVE_FLAG"; live_blocked || true; return 75;;
      429|503) printf '%s\nHTTP %s on %s\n' "$(date +%s)" "$st" "$url" > "$LIVE_FLAG"; live_blocked || true; return 75;;
      4??|5??) echo "HTTP ${st} on ${url}" >&2; return 1;;
      2??|3??) return 0;;                       # answered, even if a slow asset timed out the load
      0) [ "$rc" = 0 ] && return 0;;            # the browser does not report a status
      *) ;;                                     # no answer: back off, retry once
    esac
    [ "$try" = 1 ] && { echo "no answer from ${url}; one retry in ${LIVE_BACKOFF}s" >&2; sleep "$LIVE_BACKOFF"; }
  done
  printf '%s\nno answer from %s\n' "$(date +%s)" "$url" > "$LIVE_FLAG"; live_blocked || true
  return 75
}
