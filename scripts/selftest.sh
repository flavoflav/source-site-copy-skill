#!/usr/bin/env bash
# scripts/selftest.sh - run ONCE at Step 0.5, from the project root, after
# copying the skill's scripts/ into the project. Proves the toolchain and the
# scorer before any capture: lint every shipped script, then score three
# known-answer images (blank ~0, self 100, shifted somewhere between).
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"; fail=0
for t in agent-browser vips vipsheader vipsthumbnail odiff jq python3 exiftool aria2c; do
  command -v "$t" >/dev/null || { echo "MISSING tool: $t"; fail=1; }
done
python3 -c "import numpy, PIL, bs4" 2>/dev/null || { echo "MISSING python: numpy pillow beautifulsoup4 (pip install --break-system-packages numpy pillow beautifulsoup4)"; fail=1; }
if command -v shellcheck >/dev/null; then shellcheck -S warning "$HERE"/*.sh || fail=1; else echo "  (shellcheck not installed - skipping shell lint)"; fi
for f in "$HERE"/*.py; do python3 -m py_compile "$f" || fail=1; done
for f in "$HERE"/*.js; do node --check "$f" 2>/dev/null || fail=1; done

T=$(mktemp -d "${TMPDIR:-/tmp}/selftest.XXXXXX"); trap 'rm -rf "$T"' EXIT
vips black "$T/b.v" 400 300 --bands 3 && vips linear "$T/b.v" "$T/white.png" "0 0 0" "255 255 255"
vips black "$T/k.v" 400 60 --bands 3
vips insert "$T/white.png" "$T/k.v" "$T/page.png" 0 100
vips insert "$T/white.png" "$T/k.v" "$T/shift.png" 0 108
vips bandjoin_const "$T/page.png" "$T/page_rgba.png" 255
BLANK=$("$HERE/parity.sh" "$T/page.png" "$T/white.png")
SELF=$("$HERE/parity.sh" "$T/page.png" "$T/page.png")
SHIFT=$("$HERE/parity.sh" "$T/page.png" "$T/shift.png")
ALPHA=$("$HERE/parity.sh" "$T/page_rgba.png" "$T/shift.png")
python3 - "$BLANK" "$SELF" "$SHIFT" "$ALPHA" <<'PY' || fail=1
import sys
blank, self_, shift, alpha = map(float, sys.argv[1:])
bad = []
if blank > 5: bad.append(f'blank={blank} (want ~0)')
if self_ < 99.9: bad.append(f'self={self_} (want 100)')
if not (10 < shift < 95): bad.append(f'shift={shift} (want discrimination)')
if abs(alpha - shift) > 0.5: bad.append(f'alpha={alpha} vs {shift} (alpha band leaking into the mask)')
print(('SCORER FAIL: ' + '; '.join(bad)) if bad else f'scorer ok: blank={blank} self={self_} shift={shift} alpha={alpha}')
sys.exit(1 if bad else 0)
PY
odiff --help 2>&1 | grep -q -- '--diff-mask' || { echo "odiff lacks --diff-mask; check odiff --help and adjust measure.sh"; fail=1; }
[ "$fail" = 0 ] && echo "SELFTEST OK" || { echo "SELFTEST FAILED - fix before Step 1"; exit 1; }
