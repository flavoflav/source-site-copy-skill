# Step 7 — Measurement pipeline (local compute)

This is the mechanics companion to **Step 7** in SKILL.md. Open it when you're running the visual diff loop and need the exact commands and the `scripts/` tooling. The loop's logic — what to capture, when to re-diff, how a page passes — lives in SKILL.md; this file is the tooling.

Everything here is a shell loop, not a model task. Nothing below requires judgment.

---

## Table of contents

0. [Stage 0 — Capture assertions and the layout ledger](#stage-0--capture-assertions-and-the-layout-ledger)
1. [Stage 1 — Normalize dimensions (crop, never pad)](#stage-1--normalize-dimensions-crop-to-the-shorter-never-pad)
2. [Stage 2 — (removed)](#stage-2--removed-coarse-pass-at-half-resolution)
3. [Stage 3 — Measured similarity](#stage-3--measured-similarity)
4. [Stage 4 — Localize deltas by component (diff_bands.py)](#stage-4--localize-deltas-by-component-diff_bandspy)
5. [Stage 5 — Parity ledger](#stage-5--parity-ledger)
6. [Ledger queries](#ledger-queries)
7. [One-shot per-page driver](#one-shot-per-page-driver)

---

## Stage 0 — Capture assertions and the layout ledger

### Width assertion (DPR guard)

Both PNGs must be exactly the capture width. A Retina session at DPR 2 produces 2880px and the embed in Stage 1 silently crops it.

```bash
W=$(python3 scripts/viewports.py get desktop width)
for f in live.png wb.png; do
  w=$(vipsheader -f width "$f")
  [ "$w" -eq "$W" ] || { echo "FAIL: $f is ${w}px wide, expected $W — fix the agent-browser viewport/DPR and re-capture"; exit 1; }
done
```

### Reproducibility ceiling (run ONCE per site, before any diffing)

`scripts/ceiling.sh <slug> <url> <width>` captures the **live page twice** under
the identical contract and scores it against itself. That is the ceiling: no
build can score above what the capture pipeline achieves on identical content.

Without it there is no way to separate "the build is wrong" from "this target is
unreachable on this site", and the run will either chase deltas smaller than its
own noise floor or abandon real ones. On a verified run this printed **99.96**,
which proved a page scoring 86 had a genuine 13-point gap rather than measurement
noise — and that single number justified the work that took 10 of 13 pages to 99+.
The opposite result is just as valuable: a ceiling of 94 means 97 is unreachable
and you must tell the user before spending passes on it.

Record it as `_ceiling` in `recon/parity.json` and state the target relative to
it. **PARITY_TARGET is only meaningful once the ceiling is known.**

### Metric control assertions (run before reading ANY page score)

**A score reported without its control is not a measurement.** The width guard
above proves the *capture* is sane; this proves the *instrument* is. Without it
a scoring bug is invisible — the original pipeline reported 78–93% on pages that
were plainly different, and nothing in the loop could tell.

**The blank floor is NOT a constant, and gating on an absolute value is wrong.**
It is arithmetic: the floor is set by how dark the page's ink is and how much of
the canvas it covers. On a verified run the homepage ink averaged value 85 over
25.9% of the page, giving `100 x (1 - 169.6/255) = 33.5` — matching the measured
33.5 exactly. A light, photo-heavy site sits at 33-40; a stark one sits near 6.
An absolute `blank < 20` would have declared every measurement on that site
invalid and aborted a run whose pages later scored 99+.

So gate on what the control is actually FOR — that the instrument is wired
(`self`) and that it discriminates (`margin`) — and record the floor per page so
no score is ever read out of context.

Two known-answer inputs, per page, per pass:

```bash
# 1. The blank floor. Recorded beside every score; NOT a pass/fail bound.
vips black /tmp/ctl.v "$W" "$M" --bands 3
vips linear /tmp/ctl.v /tmp/blank.png "0 0 0" "255 255 255"
BLANK=$(parity live-n.png /tmp/blank.png)

# 2. An image against itself must score 100. Catches masking/normalization bugs.
SELF=$(parity live-n.png live-n.png)

# 3. The page score must clear the blank floor by a real margin. Absolute
#    bounds alone are not enough: a page with large tinted bands legitimately
#    has a higher blank floor than a stark one.
SCORE=$(parity live-n.png wb-n.png)
python3 - <<EOF || { echo "Fix the instrument before reading any page score."; exit 1; }
import sys
blank, self_, score = $BLANK, $SELF, $SCORE
bad = []
if self_ < 99.9:           bad.append(f"self={self_} (want 100)")
if score - blank < 10:     bad.append(f"margin={round(score-blank,1)} (want >=10)")
if bad:
    print("METRIC INVALID: " + "; ".join(bad)); sys.exit(1)
EOF
```

Abort the run on failure. Do not record scores from a pass whose controls
failed, and never reason about parity from them.

### Layout ledger — use `spec_conform.py --sections-only`

There is no `layout_ledger.py`. It was superseded by
[`scripts/spec_conform.py`](../scripts/spec_conform.py):

```bash
python3 scripts/spec_conform.py recon/spec/<slug>.desktop.json \
                                recon/spec/<slug>.wb.desktop.json --sections-only
```

Same alignment, same tolerance, and — the reason it replaced the separate script —
**one extraction function on both sides**, so a mismatch is a named property on a
named element rather than a band you still have to diagnose. Flags section-count
mismatches and any section whose height differs by more than the tolerance, ordered
top to bottom. **The first entry is the one to fix**; everything below it is shifted
by it, so re-run before reading any band underneath.

Join a shift's `liveTop` against `recon/catalog.json` `regions` to name the component. A section-count mismatch means a missing or extra block — that is a Step 6 page bug, fix it before any pixel work.

## Stage 1 — Normalize dimensions (crop to the shorter, never pad)

**Crop both to the *minimum* height. Never pad to the max.**

Padding to the max was the original instruction and it is wrong — badly enough
that it inverts the metric. Padding a short Workbench page up to a tall live
page fills the tail with white, and the live tail it is compared against is
itself 70–90% background, so the two agree on most of those pixels. Missing
content therefore scores as *agreement*, and the shorter the build the more free
parity it earns.

Measured, using this file's own Stage 3 settings against a real marketing page:
a **100% blank white page** scored **55.88%**, and scored *exactly* 55.88% at
60%, 40%, 20% and 10% of the live height — the metric could not see how much of
the page was missing at all. A real, fully built page scored **43.22%**, i.e.
12.7 points *worse than an empty rectangle*.

Crop instead, and carry the height difference as its own reported number:

```bash
HA=$(vipsheader -f height live.png); HB=$(vipsheader -f height wb.png)
M=$(( HA < HB ? HA : HB ))                  # MIN — crop, do not pad
vips crop live.png live-n.png 0 0 "$W" "$M"
vips crop wb.png   wb-n.png   0 0 "$W" "$M"
HEIGHT_DELTA_PCT=$(python3 -c "print(round(100*($HB-$HA)/$HA, 1))")
```

Missing content is reported as missing content. It never enters the pixel score
as agreement. `HEIGHT_DELTA_PCT` is gated separately in Stage 5.

## Stage 2 — (removed) Coarse pass at half resolution

**Deleted deliberately.** The coarse pass existed to skip a full-res odiff when
a canvas-normalized score was already comfortably above the bar. That score is
gone (see Stage 3), and the replacement is a vips reduction that runs in well
under a second on a 1440×20,000 page — there is nothing left to optimize.

More importantly, a second scoring path is a second thing to keep calibrated,
and Stage 0's controls would have to run against it too. One scoring function,
used for the page score *and* both controls, is the whole point.

## Stage 3 — Measured similarity

```bash
# odiff is used ONLY to render the diff mask that Stage 4 localizes against.
# Its pixel count is NOT the score — see below.
odiff --threshold=0.1 --diff-mask --parsable-stdout \
      live-n.png wb-n.png recon/diffs/<slug>-diff.png; RC=$?   # ODIFF_T env overrides in measure.sh
# RC 0 = identical, 22 = pixels differ (normal), 21 = layout differ, else = tool error
# Note: no --antialiasing here. With it, odiff emitted an EMPTY mask against a
# blank reference, which would leave Stage 4 with nothing to localize.
```

- **Do NOT score with odiff's changed-pixel count, at any threshold.** Use odiff
  to produce the **diff mask image** for Stage 4 band localization — that is what
  it is good at — and compute the *score* with vips as below.

  Measured on a real rebuild, live page vs a blank white canvas (the answer must
  be ~0):

  | odiff flags | changed px | implied parity |
  |---|---|---|
  | `--antialiasing --threshold=0.1` | **0** | **100.0** |
  | `--antialiasing --threshold=0.0` | **0** | **100.0** |
  | `--threshold=0.1` | 620,380 | 91.5 |
  | `--threshold=0.0` | 7,629,028 | ~0 |

  **`--antialiasing` reported zero differing pixels between a full page of
  content and an empty rectangle.** When one side is uniform, the AA heuristic
  classifies essentially every edge pixel on the other side as antialiased and
  discards it. Without the flag there is a 10× cliff between threshold 0.02 and
  0.05, and no setting exists where a blank canvas scores low *and* a real page
  scores high. The changed-pixel count is not a similarity measure.

- **Score = content-masked mean absolute difference, computed with vips:**

  ```bash
  # parity = 100 * (1 - meanAbsDiff over the ink mask / 255)
  vips colourspace live-n.png /tmp/a.v b-w
  vips colourspace wb-n.png   /tmp/b.v b-w
  vips subtract /tmp/a.v /tmp/b.v /tmp/d0.v && vips abs /tmp/d0.v /tmp/d.v
  # "Ink" = darker than 128 in EITHER image. 128, not 250: a light band tint
  # (#f7f9f9) is 97% identical to white, so a loose cutoff lets a blank canvas
  # score 92% on a page with big tinted bands.
  vips relational_const /tmp/a.v /tmp/ma.v less 128
  vips relational_const /tmp/b.v /tmp/mb.v less 128
  vips boolean /tmp/ma.v /tmp/mb.v /tmp/u.v or
  vips linear /tmp/u.v /tmp/uf.v 0.00392156862 0        # 255 -> 1.0
  vips multiply /tmp/d.v /tmp/uf.v /tmp/dm.v
  S=$(vips avg /tmp/dm.v); F=$(vips avg /tmp/uf.v)
  SCORE=$(python3 -c "
f=float('$F'); s=float('$S')
print(round(100*(1-(s/f)/255),2) if f>0.0005 else 0.0)")
  ```

  On a dark-ground site invert the mask (`more 128`); the rule is "ink, not
  paper". Ship this as `scripts/parity.sh` and use the *same* function for the
  score, the blank control and the self control — a control that exercises a
  different code path proves nothing.

  **Verified across six pages of a real rebuild:** blank controls 5.9–15.1,
  self-diff 100.0 on every page, builds 20.6–74.3, and every build separated
  from its blank by ≥14 points. The same six pages scored 42–92% under the old
  canvas-normalized odiff count — inflation of 20–50 points per page.
- `--parsable-stdout` prints `diffCount;diffPercentage`. Exit code **22 is the normal "images differ" result** — do not `set -e` past it or treat it as failure.
- `--diff-mask` writes only the changed pixels on a transparent background. Without it odiff paints red over a copy of the base image, and Stage 4 would count every red pixel in the *design* (buttons, brand colour) as a delta.
- Do not add `--antialiasing`, and do not hand-annotate anti-aliased regions either: the table above is what the flag does to the mask, and the score already absorbs edge differences that small.
- `--threshold` is per-pixel colour distance 0–1; 0.1 is odiff's default and the right bar. 0.05 flags JPEG re-encode noise on every Step 4 image.
- Flag spellings drift between odiff versions. Run `odiff --help` once at the start of Step 7 and adjust; if `--parsable-stdout` is absent, parse the `Different pixels: N (P%)` line instead.

## Stage 3.5 — Ink vs box: the FIRST thing to check on a dirty band

**Reach for this before the diff image.** `spec_extract.js` emits a **text node**
for live inline text — whose rect is the *ink box* — and an **element node** for a
block, whose rect is the *line box*. So the live and build specs can report an
**identical `y`** while the rendered glyphs sit 7px apart:

```
date element   live y=1885 h=22    build y=1885 h=24     <- identical y
rendered ink   live 1890-1903      build 1897-1909       <- 7px apart
```

On a verified run this cost three fix attempts that moved the score by ~0 each,
because each one aligned element boxes. Aligning the *ink* moved the band 41 -> 48
immediately, and the same technique later took a page from 61 to 100.

```bash
scripts/ink.py recon/screens/desktop/<slug>.png recon/screens/wb/<slug>.png <x> <y> <w> <h>
```

Two rules that follow from it:

- **A diff mask where every glyph is edge-outlined rather than solid-filled is an
  OFFSET, not a styling problem.** Solid shapes mean the wrong thing is drawn;
  outlines mean the right thing is drawn in the wrong place.
- **In a text-sparse band, a few pixels of offset drops the score to its blank
  floor** even when the styling is perfect, because thin glyph ink stops
  overlapping entirely. Do not read such a band's absolute number as a quality
  judgement — check ink alignment first, and trust the structural evidence
  (band boundaries, landmark positions, height delta) over the score.

## Stage 4 — Localize deltas by component (diff_bands.py)

Run against the **diff mask** from Stage 3. It sums changed pixels per horizontal band and emits `recon/diffs/<slug>-<bp>-regions.json`; join the dirty bands' y-ranges against `recon/catalog.json` `regions` to get **components ranked by diff-pixel count**. The model then diagnoses the top offenders instead of visually re-walking a 15,000px page.

> **Ships as [`scripts/diff_bands.py`](../scripts/diff_bands.py)**, with
> [`scripts/name_bands.py`](../scripts/name_bands.py) doing the catalog join that
> turns dirty y-ranges into component names. Needs `numpy` and `pillow`
> (`pip install numpy pillow --break-system-packages`). Both are vectorized — a
> full page sums in well under a second, where the original per-pixel Python loop
> took 10-20s and was the slowest thing in the loop.

Example join against the catalog: a dirty band at `y0: 600, y1: 700` on `home` maps to whichever component's `catalog.json` entry has `"regions": {"home": [<y0 ≤ 700>, <y1 ≥ 600>]}` — overlapping spans name the component. When `shadowBands` is non-empty, the fix is the first entry in `recon/layout/<slug>.<bp>.ledger.json` (the section whose bottom edge is `cascadeFromY`); re-diff after that fix before reading any shadow band.

## Stage 5 — Parity ledger

`recon/parity.json` is the single source of truth for scores. Append one entry per page per pass:

```json
{ "home": [ {"pass": 1, "width": 1440, "parity": 99.72, "blank": 24.1, "self": 100.0,
              "heightDeltaPct": 0.0, "metric": "content-masked-mae", "ts": "2026-12-22T18:04:00Z",
              "target": 99, "gates": {"content": true, "text": true, "images": true},
              "inputs": "0322685913cc5f09"} ],
  "ceilings": { "research@768": {"value": 71.24, "reason": "stats wrap on purpose"} } }
```

- The Step 8 report table generates from this file — never hand-assemble it.
- The plateau rule triggers from it mechanically: the last two passes at one viewport each improving by less than 0.5 and still below target → stop patching, do the structural analysis in SKILL.md.
- `ceilings` (written with `scripts/ledger.py ceiling`) records a delta the toolchain cannot close (a font unavailable on the Workbench side, a third-party embed). It is reported, never hidden, and it excuses the score only, never missing content.
- `inputs` is a fingerprint of everything the view is built from and compared with; `next_pages.py` skips the view while it holds. Verdicts are not stored: `ledger.py judge()` works them out from today's targets.
- Record `blank` and `self` alongside every score. An entry without its controls
  is not evidence.

### Pass gate

`measure.sh` applies it and prints one verdict per page view. SKILL.md, "The
score, defined once", is the rule; this is where each part comes from.

| gate | from | relaxes with a lower target? |
|---|---|---|
| score ≥ target | `viewports.py target <viewport> <slug>` | it is the target |
| controls: `self > 99.9`, `score − blank ≥ 10` | `parity.sh` | no |
| height within ±10%, ±3% when the target is below 97 | Stage 1 | no, it tightens |
| every text prop rendered | `content_check.py` | no |
| at most 3% of the words in live's sentences missing, and at most two short labels | `text_check.py` | no |
| as many visible `<img>` as live, and every loaded one visible | `render_assert.js` | no |

`STOP` (within 2 of a recorded page ceiling) excuses the score only. Then open the
side-by-side once and write the read-out in `recon/diffs/<slug>.md`.

What a score lets through, measured on live pages scored against a damaged copy
of themselves:

| damage | score, six page views |
|---|---|
| one middling section blanked (6–10% of the page) | 91–99 |
| the largest section blanked (10–21%) | 79–94 |
| everything below the first section moved 4px | 85–95 |
| everything below the first section moved 24px | 72–88 |

So a low score is often one early shift, and a high score can hide a missing
section. That is why the other gates do not move with the target.

## Stage 0.5 — Render assertions (what pixels cannot tell you)

Cheap, deterministic, and they catch the class of defect a diff score is
structurally blind to. `capture.sh` runs [`scripts/render_assert.js`](../scripts/render_assert.js)
on both sides into `recon/render/<slug>.<bp>.json` / `<slug>.wb.<bp>.json`, and
`measure.sh` compares them (`RENDER OK` / `RENDER FAIL` in
`recon/layout/<slug>.<bp>.render.txt`). It also carries the loaded-font list,
so the Step 7 font parity check is the same comparison.

`visibleImgCount` is a gate. Read the rest when a page fails (`RENDER READ` in the log); they compare
markup, so a page can differ here and still be right:

- `bandCount` differs from live → missing or extra section (Step 6 page bug).
- `bandBackgrounds` dark/light sequence differs from live → a band is on the
  wrong ground.
- `headerBg` does not contrast with the first band's background → the header
  variant does not match the hero it sits above.
- `visibleImgCount < imgCount` → an image loads but renders nothing. **A
  `fill="white"` SVG on a white band has `naturalWidth > 0` and is invisible.
  Checking that a file loaded is not checking that it renders.**
- `duplicateImgSrcs` non-empty → the same asset placed twice on one page.
- `h1` size/weight/colour differ materially from live.

## Stage 6 — Side-by-side review (once per page view)

```bash
vipsthumbnail "$L" --size 700x100000 -o /tmp/l.png
vipsthumbnail "$B" --size 700x100000 -o /tmp/w.png
lh=$(vipsheader -f height /tmp/l.png); wh=$(vipsheader -f height /tmp/w.png)
P=$(( lh > wh ? lh : wh ))
vips embed /tmp/l.png /tmp/lp.png 0 0 700 "$P" --background "200 200 200"
vips embed /tmp/w.png /tmp/wp.png 0 0 700 "$P" --background "200 200 200"
vips arrayjoin "/tmp/lp.png /tmp/wp.png" "recon/diffs/${slug}-${bp}-sbs.png" \
  --across 2 --shim 12 --background "120 120 120"
```

**Open the image and look at it, and write down what you see.** `measure.sh`
writes two: `recon/diffs/<slug>-<bp>-sbs.png` (700px overview) and
`recon/screens/review/<slug>-<bp>-sbs-full.png` (full resolution, for reading
text and detail — the DPR-1 measurement capture is too coarse at thumbnail
size, which is how a run optimised numbers it could see precisely and never
noticed a component rendering none of its text). Writing it to disk is not review. The ranked
bands from Stage 4 tell you *where* to look; they never substitute for looking.
Every defect the original loop missed — wrong header colour, a logo wall
rendering nothing, a duplicated hero image, a light band where the source is a
dark full-bleed band — is obvious in this image within seconds and invisible to
every number above it.

(Padding is fine *here*: this output is for human comparison, never scored.)

## Ledger queries

Report table (Step 8):

```bash
jq -r '.ceilings as $c | to_entries[] | select(.value | type == "array" and length > 0) | select(.key != "knownCeilings") | .key as $k | .value | group_by(.width)[] | [$k, last.width, last.parity, last.target, last.blank, last.self, last.heightDeltaPct, length, (($c["\($k)@\(last.width)"] // $c[$k]).reason // "")] | @tsv' recon/parity.json
```

What is left at a viewport, without running anything:

```bash
python3 scripts/next_pages.py tablet,mobile
```

## One-shot per-page driver

`scripts/diff_pass.sh <viewport>` runs a whole pass; it calls the per-page script below for each view that needs it.

> **Ships as [`scripts/measure.sh`](../scripts/measure.sh).**
> Run `scripts/measure.sh <slug> <width> <pass>` after all screenshots for the
> pass have landed. It wires Stages 0-6 together: width assertion, layout ledger
> (`spec_conform.py --sections-only`, cascade y derived from the first
> section-level finding), render assertions, crop-to-shorter, the controls, the
> score via `parity.sh`, the diff mask, band localization + `name_bands.py`, the
> side-by-side, and a **locked** ledger append that is safe under parallel agents.
> Outputs are suffixed by breakpoint (`<slug>-desktop-sbs.png`, `<slug>-mobile-regions.json`).

The coarse 0.5× shortcut is deliberately gone from the driver. It existed to
save time on a canvas-normalized score whose top 1.5 points were the only part
that mattered; on a content-normalized score the whole range carries signal, and
the saving is not worth a second scale to keep calibrated. Add it back only with
its own control assertions.
