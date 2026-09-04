#!/usr/bin/env python3
# scripts/diff_bands.py <diff-mask.png> <out.json> [band_px=100] [cascade_from_y]
# Localizes odiff --diff-mask output to horizontal bands. Join y-ranges against
# recon/catalog.json "regions" to name the offending components.
# Optional cascade_from_y (layout_ledger .cascadeFromY): bands at/below it
# are reported separately as "shadow" so the model doesn't chase them.
import sys, json
import numpy as np
from PIL import Image

diff_path, out_path = sys.argv[1], sys.argv[2]
band = int(sys.argv[3]) if len(sys.argv) > 3 else 100
cascade = int(sys.argv[4]) if len(sys.argv) > 4 and sys.argv[4] not in ("", "None") else None

img = np.asarray(Image.open(diff_path).convert("RGBA"))
h = img.shape[0]
changed = img[:, :, 3] > 0                       # diff-mask: any opaque pixel is a delta
row_counts = changed.sum(axis=1)
nb = (h + band - 1) // band
band_counts = np.add.reduceat(row_counts, np.arange(0, h, band))

bands = [{"y0": i * band, "y1": min((i + 1) * band, h), "diffPx": int(c)}
         for i, c in enumerate(band_counts) if c > 0]
signal = [b for b in bands if cascade is None or b["y0"] < cascade]
shadow = [b for b in bands if cascade is not None and b["y0"] >= cascade]
signal.sort(key=lambda b: -b["diffPx"])
json.dump({"image": diff_path, "bandPx": band, "cascadeFromY": cascade,
           "bands": signal, "shadowBands": shadow}, open(out_path, "w"), indent=1)
print(f"{len(signal)} signal bands, {len(shadow)} shadow; top 3: {signal[:3]}")
