#!/usr/bin/env bash
# scripts/parity.sh <base.png> <comp.png>   ->  parity 0-100
#
# THE scoring function. The page score, the blank control, the self control,
# the ceiling and the Step 5 component gate all call THIS - a control that
# exercises a different code path proves nothing.
#
# parity = 100 * (1 - meanAbsDiff over the ink mask / 255)
#
# "Ink" is anything on the minority side of 128 in EITHER image. On a light
# page that is "darker than 128"; on a dark-ground page the polarity flips
# automatically (INK=dark|light overrides the auto-detect). The cutoff is 128,
# not 250: a light band tint is ~97% identical to white, so a loose cutoff lets
# a blank canvas score in the 90s on a page with large tinted bands.
#
# Inputs are flattened to 3 bands first. An alpha band would otherwise enter
# the mask: measured, RGBA-vs-RGB scored 40.6 where RGB-vs-RGB scored 76.5 on
# the same 8px shift.
#
# This deliberately does NOT use odiff's changed-pixel count. Measured: with
# `--antialiasing` odiff reports ZERO differing pixels between a full page and a
# blank rectangle. odiff is used in measure.sh only to render the diff MASK that
# band localization runs against.
set -u
A="$1"; B="$2"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT

# Flatten ONLY when an alpha band exists: vips flatten on a 3-band image
# would treat band 3 as alpha and strip it.
prep () { if [ "$(vipsheader -f bands "$1")" -ge 4 ] || [ "$(vipsheader -f bands "$1")" = 2 ]; then vips flatten "$1" "$2" --background "255 255 255"; else vips copy "$1" "$2"; fi; }
prep "$A" "$T/af.v"
prep "$B" "$T/bf.v"
vips colourspace "$T/af.v" "$T/a.v" b-w
vips colourspace "$T/bf.v" "$T/b.v" b-w
vips extract_band "$T/a.v" "$T/a1.v" 0
vips extract_band "$T/b.v" "$T/b1.v" 0

# Polarity: ink is the minority side of 128 on the BASE image.
OP=less
case "${INK:-auto}" in
  dark)  OP="less" ;;
  light) OP="more" ;;
  *)     MEAN=$(vips avg "$T/a1.v"); OP=$(python3 -c "print('more' if float('$MEAN') < 128 else 'less')")
         python3 -c "
m=float('$MEAN')
if abs(m-128) < 10: print(f'WARN parity.sh: base mean {m:.1f} is within 10 of the 128 cutoff; auto polarity is unstable here. Pin it: INK=dark or INK=light (ceiling.sh records it in parity.json._ceiling.ink)', file=__import__('sys').stderr)" ;;
esac

vips subtract "$T/a1.v" "$T/b1.v" "$T/d0.v"
vips abs "$T/d0.v" "$T/d.v"
vips relational_const "$T/a1.v" "$T/ma.v" "$OP" 128
vips relational_const "$T/b1.v" "$T/mb.v" "$OP" 128
vips boolean "$T/ma.v" "$T/mb.v" "$T/u.v" or
vips linear "$T/u.v" "$T/uf.v" 0.00392156862 0
vips multiply "$T/d.v" "$T/uf.v" "$T/dm.v"
S=$(vips avg "$T/dm.v")
F=$(vips avg "$T/uf.v")
python3 -c "
f = float('$F'); s = float('$S')
print(round(100 * (1 - (s / f) / 255), 2) if f > 0.0005 else 0.0)"
