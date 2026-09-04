#!/usr/bin/env python3
"""ink.py — where does the text actually land?

THE FIRST RUNG OF THE STEP 7 LADDER. Reach for this before the diff image.

spec_extract.js emits a TEXT NODE for live inline text, whose rect is the *ink
box*, and an ELEMENT node for a block, whose rect is the *line box*. So the live
and build specs can report an identical `y` while the rendered glyphs sit 7px
apart. Matching element boxes then does nothing, repeatedly. Measure the ink.

usage: ink.py <live.png> <build.png> <x> <y> <w> <h>
Prints ink row/col extents for both, in absolute page coordinates, and the delta.
"""
import subprocess, sys, tempfile, os
import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
live, build, x, y, w, h = sys.argv[1], sys.argv[2], *map(int, sys.argv[3:7])

def extents(src):
    fd, tmp = tempfile.mkstemp(suffix='.png'); os.close(fd)
    subprocess.run(['vips', 'crop', src, tmp, str(x), str(y), str(w), str(h)], check=True)
    a = np.asarray(Image.open(tmp).convert('L')); os.unlink(tmp)
    rows = np.where((a < 128).any(axis=1))[0]
    cols = np.where((a < 128).any(axis=0))[0]
    if not len(rows):
        return None
    return (y + rows.min(), y + rows.max(), x + cols.min(), x + cols.max())

L, B = extents(live), extents(build)
if L is None or B is None:
    print(f"  live={'no ink' if L is None else 'ink'}  build={'no ink' if B is None else 'ink'}"
          "  — widen the crop or check the page rendered")
    sys.exit(0)
print(f"  live  rows {L[0]}-{L[1]}  cols {L[2]}-{L[3]}")
print(f"  build rows {B[0]}-{B[1]}  cols {B[2]}-{B[3]}")
dy, dx = B[0] - L[0], B[2] - L[2]
print(f"  delta dy={dy:+d}  dx={dx:+d}")
if dy and not dx:
    print(f"  → vertical only: adjust the spacing ABOVE this element by {-dy:+d}px.")
elif dx and not dy:
    print("  → horizontal only: indent/padding/measure, not vertical rhythm.")
elif not dx and not dy:
    print("  → aligned. If the band still scores low, the delta is colour or weight, not position.")
