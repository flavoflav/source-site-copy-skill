# Step 1.5 — Structural spec: measure the live site before building anything

**Why this file exists.** Past runs built components from screenshots and a prose catalog, then discovered in Step 7 that every padding, container width, grid gap, font size, and image crop had been guessed. Each guess is a delta; Step 7 paid for all of them at once, and parity landed at 65–88% before the loop even started. This step captures the numbers off the live DOM *before* the build, turns them into measured tokens and a measured component catalog, and gives Step 5 a numeric conformance check so a component is proven correct before it replicates into pages. Step 7 becomes confirmation, not construction.

Four artifacts come out of this step, all under `recon/`:

| Artifact | Produced by | Consumed by |
|---|---|---|
| `spec/<slug>.<viewport>.json` | `scripts/spec_extract.js` (browser eval) | everything below, Step 5 conformance, Step 7 ledger |
| `fonts.json` + `fonts/*` + `css/*.css` + `breakpoints.json` | same eval + `fetch_list.py` | Step 3 tokens, Step 5 font self-hosting, Step 7 font parity |
| `tokens.json` (measured, with usage counts) | `scripts/tokens_histogram.py` | Step 3, Step 5 |
| `catalog-proposal.json` | `scripts/fingerprint.py` | Step 2 (replaces the class-name signature pass) |

Then `scripts/spec_conform.py` compares a Workbench render against the spec numerically — the Step 5 component gate and the Step 7 layout ledger are both this one script.

Every script below ships as a file in the skill's `scripts/` folder; copy the
whole folder into the project's `scripts/` directory at the start of Step 1
rather than retyping them from the listings. The listings are the same code, kept
here so the reasoning next to each one survives.

| Script | Role |
|---|---|
| `selftest.sh` | **Run once at Step 0.5.** Lints every script and proves the scorer on known-answer images. |
| `sitemap.py` | Step 1b page discovery from the sitemaps, one language per run (falls back to `nav.json`); writes `pages.json` with capture groups and `urls-all.json` for content-type candidates. Keeps files it did not write. |
| `nav_capture.sh` + `nav_extract.js` | Step 1a: main + footer navigation, hover-opened panels, sticky and mobile states → `nav.json`, `footer-nav.json`, `_nav-*.png`. |
| `capture.sh` | **The capture contract, executable.** Both sides of every diff run this (`--wb` / `--harness` for the build side). |
| `capture_all.sh` | Runs `capture.sh` for every page in `pages.json`, every viewport, then the completeness gate. Live: 1 paced session, `--resume` after a stop. Build: 3 parallel sessions; failed views are retried one at a time. |
| `live.sh` | Sourced by every script that loads a live page: spacing, stop on refusal, cooldown. Exits 43 off limits, 44 gone, 75 refused. |
| `fetch_list.py` | Paced, resumable downloads from the live site (fonts, media). |
| `keep.py` | Keeps supplied or hand-edited recon files when `nav_capture.sh` or `sitemap.py` would overwrite them. |
| `wake.js` | Fires the pointer movement that delayed-JavaScript plugins (WP Rocket) wait for, so carousels and widgets start before capture. |
| `link_assets.sh` | Links `public/{media,fonts}` into Canvas Workbench's publicDir, which 0.15 needs (Step 6.5). Local preview only. |
| `recon_derive.sh` | **Step 1.5 in one command**: fonts/breakpoints/stylesheets, self-hosted fonts + known ceilings, `tokens_histogram`, `fingerprint`, `classify`, `ceiling`. |
| `classify.py` | **Step 2.0 census.** Chrome families clustered on measured header/footer height, band census across pages, renders-nothing list, `<picture>` hero sources → `recon/census.json`. |
| `bands.py` | Shared band layer for multi-page runs: `band()`, `gap()` (raises on an unknown gap), `lift()` HTML→prose, `hold_height()` for embeds; reads `recon/bands.json`. |
| `path_contract.py` | Step 6 gate: page `path` == the nav's href; writes `recon/navmap.json` for `resolveHref`. |
| `content_check.py` | Stage 3b: every text prop in the page spec appears in the build's rendered text. |
| `prose_verify.py` | Per-declaration check of hand-authored prose/list/img rules against live, per text role. |
| `render_assert.js` | Render assertions + loaded fonts on both sides → `recon/render/`; compared by `measure.sh`. |
| `flatten_iframe.js` | Hoists a preview harness's iframe into the parent; strips harness-injected chrome. |
| `spec_extract.js` | The DOM walk → `recon/spec/<slug>.<bp>.json`. |
| `spec_verify.py` | **Completeness gate.** Fails a partial spec before anything consumes it. |
| `raw_extract.js` | Images, tokens, copy, bands → `recon/raw/<slug>.json`. |
| `css_extract.js` | Fonts, `@font-face` sources, breakpoints, stylesheets. |
| `tokens_histogram.py` | Measured tokens with usage counts. |
| `fingerprint.py` | Groups sections by structural shape → catalog proposal. |
| `spec_conform.py` | Numeric conformance: the Step 5 gate and Step 7 layout ledger. |
| `component_gate.py` | **The Step 5 gate in one command**: captures the gate page into `recon/gate/<component>/`, pairs the live and build sections, runs `spec_conform.py`, scores both bands with `parity.sh` and the blank control, and keeps `recon/components.json`. `status` lists what is left. |
| `dump_bundle.sh` + `dump_article.js` | Step 4c and 4d: the paced, resumable dump of content-type pages (and a live site's own translations) for `extract_blog.py`. Uses `live.sh` like every other live request. |
| `guard.py` | The rules that used to be prose, enforced: a git pre-commit hook that keeps each fleet role inside its own files (`recon/owners.json`), and a Claude Code command hook that refuses `canvas pull`, a push without `--no-pages`, and tree-wide git commands during a fleet. |
| `handback.py` | Checks and merges what fleet agents hand back (`recon/handback/<role>.json`): findings grouped by file, most reported first. |
| `ceiling.sh` | **Reproducibility ceiling.** Run once per site before any diffing. |
| `parity.sh` | **The** scorer — page score and both controls call this one function. |
| `ink.py` | Ink-vs-box diagnostic; the first rung of the Step 7 ladder. |
| `measure.sh` | One page, one pass: ledger, render assertions, crop, controls, score, mask, bands, side-by-side, locked ledger append. Refuses a build picture older than the files it was built from. |
| `pagelib.py` | Step 6 page/region templater: `node()`/`emit()` enforce parent-before-child element order. |

## Table of contents

1. Capture contract (applies to Step 1 too — the live screenshots are the reference)
2. `spec_extract.js` — the DOM walk
3. Fonts, stylesheets, breakpoints
4. `tokens_histogram.py` — tokens as measured frequencies
5. `fingerprint.py` — structural component boundaries and variants
6. `spec_conform.py` — numeric conformance (Step 5 gate and Step 7 ledger)
7. What the catalog entry looks like now
8. What this does not capture

---

## 1. Capture contract — run `scripts/capture.sh`, do not hand-roll it

Every live-site capture in Step 1 is the *reference* for Step 7. If it is captured
under different conditions than the build side, the diff measures the conditions,
not the build. **Both sides run the same script:**

```bash
scripts/capture.sh live-d <slug> <live-url>    desktop              # live reference
scripts/capture.sh wb-d   <slug> <preview-url> desktop --wb         # build: directly openable preview document
scripts/capture.sh wb-d   <slug> <workbench-url> desktop --harness  # build: page inside a harness iframe (Workbench)
scripts/capture_all.sh                                              # every page in pages.json, every viewport, 1 paced session
```

`--wb` and `--harness` write to `recon/screens/wb{,-<viewport>}/` and `recon/spec/<slug>.wb.<bp>.json`; they never touch the live reference. Both sides also write `recon/render/` (render assertions and loaded fonts) for Step 7 stage 3b.

Prose contracts drift between the two sides; a script cannot. What it enforces:

1. **Content width, deterministically.** This is the part that silently corrupts
   everything downstream, and "pin the viewport to 1440" does **not** achieve it:
   - A visible scrollbar takes width from the page on scrolling pages only, so
     widths drift between pages in the same run.
   - `screenshot --full` drops the scrollbar and lays the page out again at the
     full viewport width. The old fix (viewport = target + scrollbar) therefore
     measured specs at 1440 and photographed 1455. Fix: hide the scrollbar and
     set viewport = target, so specs and pixels come from one layout.
   - The screenshot is still cropped to target, for content wider than the page.
   - Then *measure* `clientWidth` and correct once. Assert, never assume.
2. **DPR 1.** On a Retina Mac the default is DPR 2 → a 2880px PNG → the Step 7
   normalize discards the right half and every score after it is fiction.
3. **Determinism pass.** Overlay chrome and chat widgets (frames pinned to the window) removed, animations and transitions
   frozen, carousels pinned, fonts loaded.
4. **Scroll-through**, then back to top: fires every IntersectionObserver reveal
   so nothing is measured at `opacity: 0`, and leaves sticky nav in its default
   state.
5. **Spec extraction after all of the above, in the same session, before the
   screenshot** — so the spec and the PNG describe the same DOM state.
6. **A capture at exactly viewport height means the page did not render.** An
   empty body screenshots perfectly cleanly; this is otherwise invisible and the
   script fails loudly on it for the build side.

### Verify the spec is complete before anything consumes it

```bash
scripts/spec_verify.py recon/spec/<slug>.desktop.json
```

A partial spec is the most expensive failure in this skill, because nothing
downstream can detect it: the token histogram simply reports fewer roles, the
fingerprint proposes fewer components, and the whole build proceeds from a third
of the page. The gate checks vertical coverage against `scrollHeight`, that at
least one full-bleed section was captured, and that the node count is plausible.
**Run it on every page, and stop the run if it fails.**

---

## 2. `scripts/spec_extract.js` — the DOM walk

**Root at the page wrapper, never at `<main>`.** A CMS puts chrome regions
*outside* `<main>`: on a stock Drupal/Bootstrap theme the page-title band is a
sibling of the main wrapper and the sidebar is an `<aside>` sibling of `<main>`.
A main-rooted walk emits neither. Worse, Bootstrap's content column is
float-collapsed to `height: 0`, so a plain rect test discards the column **and
everything inside it**. On a verified run those two together cut node counts to
22–40 per page; rooting at the page wrapper and falling back to the union of a
collapsed element's children took the same pages to 45–161, and recovered four
type roles and two colours the token pass had never seen — including the band
colour used on 12 of 13 pages.

One eval, run on **both** the live page and (in Step 5/7) the Workbench render. It walks the page's top-level sections and emits every visible element with its geometry, layout mode, box model, surface, and type, collapsing pure wrappers so the tree stays readable. Only non-default style values are emitted, which keeps a 10-page spec under a few hundred KB.

`capture.sh` pipes it in the same session, after the determinism pass and scroll-through and before the screenshot.

> **The script is the source of truth: [`scripts/spec_extract.js`](../scripts/spec_extract.js).**
> The full listing that used to sit here has been removed rather than updated.
> It drifted the moment the script was fixed — the copy in this file still read
> `MAX_DEPTH = 7` and still rooted the walk at `<main>` after both had been
> corrected in the script, which is the same two-sources-of-truth failure that
> Stage 3 of the measurement reference exists to prevent. Read the file; its
> comments carry the reasoning.

The invariants that matter, and why each is there:

| Invariant | Why |
|---|---|
| Roots are the **page wrapper's** children, never `<main>`'s | A CMS puts chrome regions outside `<main>`; a main-rooted walk drops the page-title band and the sidebar entirely. |
| `visible()` falls back to the **union rect of children** | A float-collapsed column has `height: 0` while its children lay out normally. Discarding it discards the whole content column. |
| `MAX_DEPTH = 10` | At 7, card internals truncate before reaching text on nested CMS markup. |
| Pure wrappers collapse, containers do not | A `max-width` or a background makes an element a real container worth measuring. |
| Only **non-default** computed values are emitted | Keeps a 10-page spec to a few hundred KB and leaves only real styling in the output. |
| Class names are recorded but **never keyed on** | Tailwind, CSS Modules and styled-components make them meaningless. |

Notes on reading the output: `rect.y` is document-relative (scroll offset added) so a section's `[y, y+h]` is its band in the full-page screenshot — write it straight into `recon/catalog.json` `regions`. `s` holds only values that differ from the default, so an empty `s` means "unstyled box." `cls` is kept so a human can find the element in devtools; **no script in this skill keys on class names**, because Tailwind, CSS Modules, and styled-components make them meaningless.

Run it for every page at every viewport through the driver, never by hand
(the loop that used to sit here skipped the determinism pass and the width
assertion, which is exactly the drift the script exists to prevent):

```bash
scripts/capture_all.sh        # 1 paced session; ends with spec_verify.py on every page
```

Every page is captured at every viewport, specs and screenshots. The responsive *structure* (stacking order, column collapse, hidden elements) is what stops the builder from guessing breakpoints.

---

## 3. Fonts, stylesheets, breakpoints

Same session, one more eval. Fonts are the single most common permanent ceiling in Step 7; finding out here, before a component exists, is the difference between self-hosting them on day one and discovering the delta on pass four.

> **Ships as [`scripts/css_extract.js`](../scripts/css_extract.js).**

Returns every loaded font family/weight, every `@font-face` src URL (resolved
absolute so `fetch_list.py` can fetch them), the media-query breakpoints ranked by rule
count, and the compiled stylesheets. Cross-origin sheets that cannot be read are
listed separately rather than silently skipped.

**A font that cannot be fetched is a known ceiling** — record it in
`recon/parity.json` and tell the user before a component exists, rather than
discovering it as an unexplained typography delta on every page in Step 7.

```bash
agent-browser --session live-d eval --stdin < scripts/css_extract.js > /tmp/css.json
jq '{fonts, faces}'   /tmp/css.json > recon/fonts.json
jq '.media'           /tmp/css.json > recon/breakpoints.json
jq -r '.cssText'      /tmp/css.json > recon/css/inline-and-same-origin.css
# Cross-origin sheets can't be read from JS — fetch them, plus every @font-face file, in one paced run.
{ jq -r '.crossOrigin[]' /tmp/css.json; jq -r '.faces[].urls[]' /tmp/css.json; } | sort -u > recon/css-urls.txt
python3 scripts/fetch_list.py recon/css-urls.txt -d recon/css
# Move the font binaries where the Workbench can serve them; record what actually landed.
mkdir -p public/fonts && find recon/css -type f \( -name '*.woff2' -o -name '*.woff' -o -name '*.ttf' -o -name '*.otf' \) -exec mv {} public/fonts/ \;
ls public/fonts > recon/fonts-downloaded.txt
```

What to do with it:

- **`recon/fonts.json`** — every family/weight/style the page actually loaded (`status: loaded`). Cross-check against `public/fonts/`. A loaded family with no downloadable file (Typekit/Adobe Fonts, licensed CDN, `local()` only) is a **known ceiling**: write it to `recon/parity.json` as `"knownCeiling": "font <family> unavailable"` now and tell the user now. The Step 7 font parity check then confirms rather than discovers.
- **`recon/breakpoints.json`** — media conditions ranked by rule count. The top two or three (`(min-width: 768px)`, `(min-width: 1024px)`…) are the site's real breakpoints. Use them in the Workbench Tailwind theme (`--breakpoint-md: 768px`) so responsive behavior flips at the same widths as the live site — the mobile spec at 375 tells you *what* collapses; this tells you *where*.
- **`recon/css/*.css`** — the compiled stylesheets. On a Tailwind or design-system site the `:root` block and the utility scale are the token set, verbatim. Grep them with `htmlq`-free plain tools (they are CSS, not HTML): `rg -o -- '--[a-z0-9-]+:\s*[^;]+' recon/css/*.css | sort | uniq -c | sort -rn`.

---

## 4. `scripts/tokens_histogram.py` — tokens as measured frequencies

Replaces the hand-written `recon/tokens.json`. Every value comes from the spec with a count; the builder never has to decide whether `24px` or `32px` is the section gap, because the file says `32px` appears 214 times and `24px` appears 9.

> **Ships as [`scripts/tokens_histogram.py`](../scripts/tokens_histogram.py).**

| Invariant | Why |
|---|---|
| Every value carries a **usage count** | A value used 200 times is a token; a value used twice is a per-component override. The count is what tells them apart. |
| Backgrounds are weighted **by area** | The four band colours that make 95% of the page outrank a hundred badge tints. |
| Type is keyed on the full combination | family + size + weight + line-height + tracking + transform — not size alone, which merges distinct roles. |
| Reads only what the spec captured | **Garbage in, garbage out**: an incomplete spec silently yields fewer roles and colours. Run `spec_verify.py` first — on one run a partial spec cost 4 type roles and 2 colours, one of them the band colour used on 12 of 13 pages. |

Reading the output: a value with a count of 1–3 is a one-off, not a token — leave it as a per-component override. Anything with double-digit counts goes into the Workbench token set under a name you choose. The `examples` map tells you which real elements use each type combination, so naming `(Inter, 48, 700, 56)` as `display` and `(Inter, 18, 400, 28)` as `body-lg` is a lookup, not a judgment. Backgrounds are weighted by area so the four band colours that make up 95% of the page outrank a hundred badge tints.

---

## 5. `scripts/fingerprint.py` — structural component boundaries and variants

Replaces the class-name signature pass in Step 2. The fingerprint of a section is the *shape* of its subtree — layout modes and role sequences, repeats collapsed — so a card grid on `/about` and the same grid on `/services` match even when their classes are hashed and their copy differs. Sections that share a fingerprint are one component; the style keys that differ between instances are its variants.

> **Ships as [`scripts/fingerprint.py`](../scripts/fingerprint.py).**

| Invariant | Why |
|---|---|
| Groups by **computed layout + role sequence**, never class names | Tailwind, CSS Modules and styled-components emit one unique class set per element; a class-name signature returns one group per element and tells you nothing. |
| Runs of identical siblings collapse to `*` | A 3-card grid and a 7-card grid are the same component with a different item count. |
| Style keys that differ **within** a group are printed as its variants | That difference is the variant list for the catalog entry — it is measured, not guessed. |
| Each instance carries its `y0/y1` band | Copied straight into `catalog.json` `regions`, which is what lets Step 7 name components from dirty bands. |

**It under-resolves on deeply nested CMS markup.** On a 13-page Drupal site it
proposed 5–6 groups for what was really a 16-component catalog. Treat the ranked
table as the starting point and reconcile it against the screenshots — on that
kind of markup the screenshots do more of the work than this script does.

Reading the table: **many instances on many pages → common/shared component**; **many instances on one page → a repeater on that page (the `*` in the shape shows which child repeats)**; **count 1 → unique, but check the `loose` key first — a hero with an image and a hero without one usually land in the same group with `backgroundImage` listed as a variant, which is exactly the "one component with variants" decision Step 2 wants made objectively.** Two groups whose shapes differ by a single optional child (a badge, an eyebrow) are one component with an optional prop; merge them by hand. Each instance carries `y0/y1`, which is the `regions` entry for `recon/catalog.json`.

---

## 6. `scripts/spec_conform.py` — numeric conformance

One script, two uses. **Step 5 component gate:** live spec of one section vs Workbench spec of the rendered component. **Step 7 layout ledger:** full-page live spec vs full-page Workbench spec. It aligns nodes by role sequence (LCS), compares the numbers within tolerance, and prints the mismatches top-most first — because the top-most mismatch is the one that shifts everything below it.

> **Ships as [`scripts/spec_conform.py`](../scripts/spec_conform.py).**

| Invariant | Why |
|---|---|
| One extraction function drives **both** sides | A mismatch is then a named property on a named element, not a dirty band you still have to diagnose. This is why it replaced the separate `layout_ledger.py`. |
| Findings ordered **shallowest first** | `MISSING`/`EXTRA` (structure) before `SIZE` before `BOX`/`TYPE`/`LAYOUT`/`COLOR`. The top finding usually causes the ones beneath it. |
| `--sections-only` for the Step 7 ledger | Section counts and heights only — the cheap pass that catches a cascade before any pixel work. |
| Default tolerance 2px (Step 5), 8px (ledger) | Tight enough to catch a real delta, loose enough to ignore sub-pixel rounding. |

**Step 5 gate usage.** Put the component on its gate page with the same props as the live instance (real copy, real images), then let `component_gate.py` do the rest. It captures that page under the capture contract, finds the build section that renders the live one (by its text, then by structure; `--wb-section M` overrides), and runs this script on the pair:

```bash
python3 scripts/component_gate.py heroBanner home            # runs: spec_conform.py <live spec> <build spec> --section N --wb-section M --tol 2
```

No findings = numerically conformant; the same command then scores the two bands. Findings = the list *is* the fix list, in order, also kept in `recon/gate/<component>/conform.txt`. The first `SIZE` or `MISSING` finding at the shallowest depth is the one to fix first; everything below it is usually a consequence. Desktop only: the second pass of Step 7 checks the other sizes.

**Step 7 ledger usage.** `python3 scripts/spec_conform.py recon/spec/<slug>.desktop.json recon/spec/<slug>.wb.desktop.json --sections-only` replaces `layout_ledger.py`. Same alignment, same tolerance, one extraction function on both sides. Drop `--sections-only` to get the full per-element list for the page when the pixel diff flags a band — it names the element and the property, which is faster than reading a diff image.

---

## 7. What the catalog entry looks like now

`recon/components.md` entries gain a measured spec block per breakpoint. The builder in Step 5 writes the component from this block; the "props sketch" is derived from it, not written first.

```markdown
## featureGrid
- **Class:** shared
- **Appears on:** home, services, about
- **Fingerprint:** section[h2 p grid[box[img h3 p]*]]  (recon/catalog-proposal.json group 3)
- **Screenshot refs:** ./recon/screens/desktop/home.png (2140–3010px), ./recon/screens/desktop/services.png (880–1750px)
- **Variants:** 3-col (home, services) | 4-col (about); backgroundColor #ffffff | #f5f7fa
- **Props sketch:** eyebrow?, title, intro, items[{icon, title, body}], columns, tone
- **Base:** cardGrid (Source Component Library) | new
- **Spec (desktop 1440):** section pad 96/0/96/0 · bg #f5f7fa · container maxW 1200 · heading type/h2 (Inter 40/48 w700, #0b1220, center) · intro type/body-lg (18/28 w400, #4b5563) mt 16 · grid 3 cols gap 32 mt 56 · card pad 32 radius 12 bg #fff shadow/card · icon 48×48 · card title 20/28 w600 mt 24 · card body 16/26 w400 mt 8
- **Spec (tablet 768):** grid 2 cols gap 24 (switches at 1024) · rest as desktop
- **Spec (mobile 375):** section pad 64/20/64/20 · grid 1 col gap 24 · heading 32/40 · card pad 24
- **Notes:** icon is inline SVG, fill = text color (render as <img> only if MID exists)
```

Every number in the spec block is read from `recon/spec/<slug>.desktop.json` at the instance's section index, and the type roles are the names given in `recon/tokens.json`. When an instance differs from the block, that difference is a variant, and it is listed as one.

---

## 8. What this does not capture

- **`:hover`, `:focus`, and open/closed interaction states.** Computed styles reflect the current state only. Step 1a's hover captures still own dropdown, megamenu, drawer, and sticky states. The CSS dump in section 3 makes hover rules greppable (`rg ':hover' recon/css/`) when a button's hover colour matters, which is a second-order gain.
- **JS-driven layout.** Carousels, masonry, counters, and scroll-linked effects are measured in whatever frame the determinism pass pinned them to. That is the correct reference for parity, but not a description of the behaviour; note the behaviour in the catalog entry.
- **Content inside `truncated` nodes.** `MAX_DEPTH = 10` is enough for section → row → column → card → text on CMS markup. If a component's leaves are still truncated (deeply nested design-system markup), raise `MAX_DEPTH` for that page rather than guessing.
- **Pseudo-elements.** `::before`/`::after` decorations (underlines, dividers, icon fonts) are visible in the screenshot but not in the spec. They show up as small pixel deltas in Step 7 and are usually one line of CSS.
