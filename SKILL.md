---
name: site-copy
description: >-
  Copy a live website into Acquia Source (Canvas or Nebula) Workbench as components, styles, navigation, pages, AND Drupal content types with React components that render nodes via SWR. Full migration — visual clone to ≥97% parity, plus dynamic content (blog posts, articles, case studies, products) lifted into editor-managed content types with image fields, body HTML, and entity references, not hardcoded into static pages. Use whenever the user wants to copy, clone, recreate, or migrate any website into Source, Workbench, Canvas, Nebula, or Conductor — even without saying "skill" or "Source" explicitly. Triggers on "copy this site", "rebuild [URL] in Workbench", "recreate [URL] in Source", "clone [URL] for Canvas", "import all blog posts from [URL]", "migrate [URL]'s content into Drupal content types", "make a content type for X from [URL]", or any request to recreate a live site's design OR bring its repeatable content (blog, news, products, team) into Drupal as editor-managed content types.
---

# Site Copy to Source Workbench

Copy **$ARGUMENTS** into local Acquia Source Workbench.

## The score, defined once

**`PARITY_TARGET = 97`** on the **content-masked score printed by `scripts/parity.sh`** (mean absolute difference over the ink mask, 0–100). That one function produces the page score, the blank control, the self control, the reproducibility ceiling and the Step 5 component gate. Nothing else is a score: not odiff's changed-pixel count at any threshold or flag, not a percentage read off a diff image, not a rubric.

A page **passes** when all six hold: (1) latest ledger entry ≥ PARITY_TARGET, (2) that entry's controls passed — `self > 99.9` and `score − blank ≥ 10`; the blank floor is recorded beside every score and never thresholded, because it is arithmetic set by ink darkness and coverage (6 on a stark page, 33–40 on a light photo-heavy one), (3) `heightDeltaPct` within ±10%, (4) layout ledger clean, (5) render assertions pass, (6) the side-by-side was opened and every functional delta is resolved. Do not chase points past the bar: 97→99 buys anti-aliasing and sub-pixel drift editors never see. Do not claim a pass the ledger does not support.

**Build from `recon/spec/`, never from a screenshot alone.** Past runs plateaued at 65–88% because every padding, container width, gap, type size and image crop was guessed from pictures; Step 7 paid for all of them at once. Step 1.5 measures those numbers off the live DOM, Steps 2–3 derive the catalog and tokens from the measurements, Step 5 proves each component numerically conformant before it replicates. Step 7 confirms; it does not construct.

Every gotcha from past runs lives in **[references/lessons.md](references/lessons.md)**, tagged `[rule]` or `[observed — verify]`. Where a lesson and a measurement disagree, the measurement wins; report the contradiction.

---

## Project shape (decide before anything else)

Every target is a **Canvas code-components project**: `canvas.config.*`, `src/components/*/component.yml`, `npx canvas validate|push`. There is no separate "Nebula pipeline". Detect three flags and write them to `recon/project.json`:

| Flag | Signal | Effect |
|---|---|---|
| `nebulaScaffold` | `AGENTS.md` says the repo was scaffolded from Nebula; `nebula-*` skills under `.agents/skills/` or `.claude/skills/`; an `examples/components/` tree | Load the `nebula-*` **convention** skills at Steps 5–6 (component creation from examples, validation, Workbench pages). Capture, decompose, tokens, gates and diff are unchanged. |
| `regions` | `canvas.config` has `regionsDir` and `layoutPath` renders `<Region name=…>` | Chrome (navigation, footer) is authored **once** in `regions/*.json` (Step 6), never inlined per page. |
| `remote` | `CANVAS_SITE_URL` (`.env`, `.env.local`, shell, MCP config) ends with `.cms.acquia.site`, or the user says Acquia Source | `source`: pages and media go through Source MCP; the CLI contract in Step 8 is narrow. Otherwise `local`. Getting this wrong later destroys local work. |

If none of the Canvas signals is present, stop and ask: this skill needs a Canvas project to write into (create one with `@drupal-canvas/create` first).

---

## Step 0 — Load skills lazily

**Mandatory now: `local-power-tools`.** Its mapping table is a hard rule during site-copy: `htmlq`/`beautifulsoup4` for HTML extraction, `aria2c` for every multi-URL download, `exiftool` to validate images before upload, `vips` for all image conversion, `yt-dlp`+`ffmpeg` for video, `sd` for literal rewrites across `pages/*.json`, `ast-grep` for structural code refactors, `yq` for `component.yml`, `odiff` for the diff mask, `difft` for reviewing passes, `scc` for report counts, `shellcheck` on any shell you author. Read its `SKILL.md` in full; if it is missing, stop and tell the user.

**`agent-browser` loads at Step 1a**, the only step where you drive it by hand (hover, snapshot). Every other browser interaction in this skill is inside `scripts/capture.sh` and `scripts/nav_capture.sh`, so the full skill text is not needed before then. agent-browser ≥ 0.27 also ships version-matched docs: `agent-browser skills get core`.

Everything else loads at the step that first needs it. A resumed run does not re-read skills for steps already done.

| Load at | Skill | Why |
|---|---|---|
| Step 1.5 | `references/step-1-structural-spec.md` | the spec extractor, histogram, fingerprint and conformance scripts |
| Step 2 | `canvas-design-decomposition` | catalog from the structural spec + screenshots |
| Step 3 | `canvas-styling-conventions` | token vocabulary |
| Step 4b | `canvas-navigation-components`; `acquia-source-navigation-menus` (Source only) | nav data patterns; menu creation via MCP |
| Step 4c | `canvas-content-templates` + `references/step-4c-content-types.md` + `references/content-type-migration.md` | only if the user opted into content types |
| Step 5 | `canvas-component-definition`, `canvas-component-metadata`, `canvas-component-composability`, `canvas-component-utils`, `canvas-data-fetching`, `canvas-workbench`, `canvas-source-lessons-learned`; **+** `nebula-component-creation`, `nebula-component-validation` when `nebulaScaffold` | authoring contract; cross-project error reference |
| Step 6 | `canvas-page-definition`, `canvas-regions`; `acquia-source-canvas-pages` (Source; if not installed, Step 8's MCP contract below is self-contained — proceed); **+** `nebula-workbench-pages`, `nebula-node-page-scaffold` when `nebulaScaffold` | page and region specs |
| Step 7 | `references/step-7-measurement.md`; `nebula-visual-verification` (optional, when `nebulaScaffold`) | the measurement pipeline |
| Step 8 | `canvas-component-push` | dependency-order retries |

If a skill in this table is missing when its step arrives and its content is not duplicated here, stop and tell the user which one.

---

## Step 0.5 — Pre-flight

0. **Scripts and self-test.** Copy the skill's `scripts/` folder into the project's `scripts/` and run `scripts/selftest.sh`. It lints every script and scores three known-answer images through `parity.sh` (blank ≈ 0, self = 100, shifted in between, alpha-safe). It must print `SELFTEST OK`; if it lists a missing tool, install it before Step 1. Never retype scripts from a listing.
1. **Git baseline.** `git status` clean, or ask the user to commit or stash. Authoring on top of uncommitted work loses it at the next sync command.
2. **Commit checkpoints.** After each batch: `git add -A && git commit -m "wip: site-copy <stage>"`. Git is the only recovery path from a destructive `canvas pull`.
3. **Page inventory, before the questions.** `python3 scripts/sitemap.py <url>` reads `sitemap.xml` (one request, every URL) and writes `recon/urls-all.json` grouped by path prefix plus a capped `recon/pages.json`. Repeated prefixes (`/blog/…` ×17) are the content-type candidates. If there is no sitemap it falls back to `recon/nav.json`, so run it again after Step 1a.
4. **One round of questions, one `AskUserQuestion` call** (plain text if the tool is unavailable), then wait:
   - **Push contract.** "This is a Canvas project{, Nebula-scaffolded}{, with regions} targeting {Acquia Source | local-only}. I will push components only via `canvas push --yes --include-pages false --include-content-templates false` and never run `--include-pages`, `canvas reconcile-media` or `canvas pull` against Source. Pages and media go through Source MCP. Confirm?"
   - **Content types.** List the repeated prefixes from `urls-all.json` with counts and ask which become Drupal content types; one-off pages stay static. Record in `recon/content-types.json`. The editor workflow is the user's call.
   - **Component library (Canvas).** "Use the Acquia Source Component Library (https://github.com/flavoflav/source-components) as the base? It installs 65 primitives into `src/components` so the work is restyling, not deriving." Record in `recon/component-library.json`.
5. **Source MCP gate (remote = source).** The Source MCP server's tools are named `create_media`, `create_canvas_page`, `batch_add_components_to_page`, `publish_canvas_page`, `create_menu`, `create_menu_item`, `publish_auto_saves`, `list_entities`, and for Step 4c `create_content_type`, `batch_add_fields_to_content_type`, `batch_create_nodes`; the `mcp__<server>__` prefix is assigned by the harness and varies, so match on the bare name. If they are absent, stop and ask the user to connect the server; do not go past Step 3 without it. **Verify the binding:** `list_entities(entity_type="node", limit=1)` and check `canonicalUrl` matches the site the user is working on; if not, the session is bound to a sibling install and the user must re-auth before any write (re-auth is a harness action you cannot trigger).
6. **Library install (if yes).** `npx drupal-source-components` in the project root. Verify: `ls src/components | wc -l` reports the library count, `src/global.css` carries the four ramps (white, black, gray, primary). `npm run code:fix && npx canvas validate` must pass as installed. Write `recon/library-index.json` (one entry per component: `machineName`, family, slots, purpose from its `component.yml`) — Step 2 joins the catalog against it. Commit as its own checkpoint. Downstream: catalog entries gain a `Base:` line; tokens are translated onto the library ramps (set `data-theme="light"` first if the site is light; the library ships dark); library components are **restyled in place**, never forked; unused ones are removed before push.

---

## Step 1 — Capture

Nothing here is a model task except reviewing `nav.json`. Run the scripts; read what they print.

### 1a — Navigation (main + footer), first

Load `agent-browser` now. Then:

```bash
scripts/nav_capture.sh <home-url>
```

It applies the capture contract, extracts every header nav root, **hovers each root that has a panel and re-reads the panel's links while open** (megamenu children are often populated only on hover), screenshots default / each panel / scrolled / footer / mobile closed / mobile open into `recon/screens/`, and writes `recon/nav.json` and `recon/footer-nav.json` with `menuMachineName` `main-nav` / `footer-nav`. Both become Drupal menus on Source (Step 4b) and the specs for the `navigation` and `footer` components (Step 5). **Review `nav.json` against the `_nav-*.png` screenshots**: the heuristics find roots, panels and footer columns; you confirm `kind` (link / dropdown / megamenu), column headings, the CTA and the locale switcher. Fix by hand with `jq`; the file is the seed for real menus, so it must be right. Legal, social and newsletter items are footer chrome, not menu children.

### 1b — Pages

`recon/pages.json` already exists from Step 0.5 (sitemap) — re-run `scripts/sitemap.py` now if it fell back to `nav.json`. Cap at 12 pages for the visual clone (`--all` for a full crawl); content-type bundles are captured in Step 4c, not here. Each entry carries a `group` for parallel capture.

### 1c — Everything else, in one parallel pass

```bash
scripts/capture_all.sh 3
```

Three `agent-browser` sessions, every page at **1440 desktop and 375 mobile**, each through `scripts/capture.sh`: viewport = target + scrollbar at DPR 1, overlay chrome stripped, animations frozen, carousels pinned, fonts loaded, scroll-through then back to top, `clientWidth` asserted, spec extracted **in the same DOM state** as the screenshot, screenshot cropped to target. Per page it writes `recon/spec/<slug>.<bp>.json` (the structural spec), `recon/raw/<slug>.json` (images, background images, hero poster, root custom properties, copy, band geometry), `recon/html/<slug>.html` (post-hydration DOM for bs4), `recon/render/<slug>.<bp>.json` (render assertions + loaded fonts) and `recon/screens/<bp>/<slug>.png`. It ends by running `spec_verify.py` on every desktop spec; **a partial spec is the most expensive failure in this skill** because nothing downstream can detect it, so a failed gate stops the run. Never re-fetch a page with raw HTTP for analysis: that returns the pre-hydration shell.

Tuning capture on a big site (2 vs 3 sessions, `networkidle` vs `load`) is measured with `hyperfine`, not eyeballed.

### 1.5 — Fonts, tokens, structure (read the reference first)

Read [references/step-1-structural-spec.md](references/step-1-structural-spec.md). Then, once:

```bash
agent-browser --session cap1 open <home-url> && agent-browser --session cap1 wait --load networkidle
agent-browser --session cap1 eval --stdin < scripts/css_extract.js > recon/css-raw.json
jq -r . recon/css-raw.json > /tmp/css.json 2>/dev/null || cp recon/css-raw.json /tmp/css.json
jq '{fonts, faces}' /tmp/css.json > recon/fonts.json; jq '.media' /tmp/css.json > recon/breakpoints.json
mkdir -p recon/css && jq -r '.cssText' /tmp/css.json > recon/css/inline-and-same-origin.css
{ jq -r '.crossOrigin[]' /tmp/css.json; jq -r '.faces[].urls[]' /tmp/css.json; } | sort -u > recon/css-urls.txt
aria2c -j 8 -d recon/css -i recon/css-urls.txt --max-tries=3 --auto-file-renaming=false
mkdir -p public/fonts && find recon/css -type f \( -name '*.woff2' -o -name '*.woff' -o -name '*.ttf' -o -name '*.otf' \) -exec mv {} public/fonts/ \;
python3 scripts/tokens_histogram.py     # recon/tokens.json, with usage counts
python3 scripts/fingerprint.py          # recon/catalog-proposal.json, ranked table
```

A loaded family with no downloadable file (Typekit, licensed CDN, `local()` only) is a **known ceiling**: write it to `recon/parity.json` as `"knownCeiling"` and tell the user now, not on diff pass four. Read the two console summaries. Verify: every page has both spec files, `vipsheader -f width` on a desktop screenshot prints `1440`, every family in `fonts.json` is in `public/fonts/` or a recorded ceiling. Commit: `wip: site-copy capture`.

---

## Step 2 — Decompose into a component catalog

Decomposition is **structure-first** (`recon/catalog-proposal.json`) and **visually confirmed** (screenshots). The fingerprint groups say what actually repeats and which style keys vary between repeats; screenshots catch what shape cannot (a decorative background, a pseudo-element divider). Screenshots alone over-split and under-catch, which is why the proposal comes first. Load `canvas-design-decomposition` and walk the ranked table against the screenshots, merging groups that differ by one optional child into one component with an optional prop.

| Class | Definition |
|---|---|
| **Common** | on every page (navigation, footer, breadcrumb) |
| **Shared** | on 2+ pages but not all |
| **Unique** | on < 25% of pages |

**Most important rule in this skill:** two blocks that look similar are **one component with variants**, not two components. Fewer components, more variants, higher fidelity, faster build. Navigation is always its own top-level common component.

Write `recon/components.md`, one entry per component, exactly this shape:

```markdown
## heroBanner
- **Class:** common
- **Appears on:** home, about, services
- **Screenshot refs:** ./recon/screens/desktop/home.png (0–720px), ./recon/screens/desktop/about.png (0–560px)
- **Fingerprint:** section[box[h1 p a*] img]  (catalog-proposal.json group 2)
- **Variants:** with-image-right, with-image-left, text-only-centered
- **Props sketch:** eyebrow, title, body, image, primaryCta, secondaryCta, alignment
- **Base:** heroSplit (Source Component Library) | new        ← only when the library was installed
- **Spec (desktop 1440):** section pad 120/0/96/0 · bg #0b1220 · container maxW 1200 · 2-col grid 1fr/1fr gap 64 · h1 type/display (Inter 56/64 w700 #fff) · body type/body-lg mt 24 · cta row gap 16 mt 40 · button pad 12/24 radius 999 bg #0b5fff · image 560×420 fit cover radius 16
- **Spec (mobile 375):** section pad 64/20/64/20 · 1 col gap 32 · h1 36/44 · image full-width 4:3
- **Notes:** image is decorative when alignment=centered
```

The two **Spec** lines are mandatory; every number is read from `recon/spec/<slug>.<bp>.json` at the instance's section index and the type roles are the names given in Step 3. The props sketch is derived from the Spec lines, not written first. **A `Base:` line matches by structure, not look**: a library component with the right slots and skeleton is the base even when its colours and spacing are wrong, because those are fixed in CSS in Step 5.

Write the same catalog to `recon/catalog.json`: `{"heroBanner": {"class": "common", "pages": [...], "regions": {"home": [0, 720], ...}}}`. `pages` drives the hash-gated re-diff; `regions` is the y-span per page copied from the instance's `y0/y1` in `catalog-proposal.json`. `name_bands.py` joins dirty bands against it, so it is load-bearing.

On sites with **stable semantic classes** (a Drupal theme, hand-written CSS) `python3 scripts/decompose_signatures.py` gives a second opinion from `recon/html/*.html`; skip it on Tailwind, CSS Modules or styled-components sites where every element has a unique class set. `fingerprint.py` under-resolves on deeply nested CMS markup (5–6 groups for a 16-component site on one run), so on that markup the screenshots do more of the reconciling.

Sanity: > 15 components for a normal marketing site is over-split; two names that could describe one thing merge; two proposal groups differing by one optional child merge; an entry without Spec lines read from `recon/spec/` is not finished.

---

## Step 3 — Name the measured tokens

`recon/tokens.json` exists with a usage count on every value. This step **names** entries and translates them into the Workbench token files per `canvas-styling-conventions`; it does not invent values.

- **Type roles** from the `examples` map: `display`, `h1`, `h2`, `h3`, `body-lg`, `body`, `small`, `eyebrow`, `button`. A combination used once or twice is a per-component override.
- **Spacing scale** = the double-digit-count values. Do not round; a 56px rhythm is 56.
- **Containers** from the top `containers` entry; Workbench breakpoints from the top two or three `recon/breakpoints.json` conditions so responsive behaviour flips at the same widths.
- **Colours**: backgrounds are area-weighted, so the band colours outrank a hundred badge tints. Name those; low-weight tints are component overrides.
- **Fonts**: every family in `recon/fonts.json` self-hosted from `public/fonts/` with matching `@font-face` weights, or a recorded ceiling. **The font `@import` is the first line of `global.css`** — CSS drops any `@import` that follows a non-import at-rule, and Tailwind 4's `@plugin` is one. Verify with `document.fonts` in the preview, not by reading the file.

Write `recon/tokens-named.json`; leave the histogram untouched so counts stay auditable. Every component consumes tokens. **No hardcoded hex, px or rem in any component**: a raw value with a real count in the histogram is a missing token; a one-off is a commented override naming the live element.

**Two consumption rules, or the tokens silently vanish.** `cn()` is tailwind-merge and it classifies any unrecognised `text-<word>` as a colour, so `cn('text-body', 'text-primary-500')` drops one of the pair, silently, in both directions; three builders hit this independently.
1. Consume a size token as `text-[length:var(--text-x)]` with an explicit `leading-[var(--text-x--line-height)]`, never as `text-x`.
2. Never give a colour token and a size token the same name (`--color-banner` and `--text-banner` both emit `text-banner`; the colour wins).

### Typography: `@tailwindcss/typography` is mandatory

All flowing rich text goes through the plugin's `prose` classes; never hand-roll paragraph/heading/list spacing for body copy. Install (`npm install -D @tailwindcss/typography`), register in `global.css` after the font import (`@import "tailwindcss"; @plugin "@tailwindcss/typography";`), tune the `--tw-prose-*` theme keys to the Step 3 tokens so a bare `prose` block already matches, and apply `prose` (usually `prose max-w-none`, size modifier to match the live measure) to every article body and every `dangerouslySetInnerHTML` block. Then **reset the three defaults that reliably fight measured values** (20–40 points per prose page on a verified run):

```
prose-p:mt-0        /* plugin ships p{margin-top:1.25em}=20px; wins the collapse against a measured 16px and compounds +4px per paragraph */
prose-li:pl-0       /* plugin ships li{padding-left:.375em}; narrows the measure enough to re-wrap long items, changing page height */
[--tw-prose-bullets:var(--color-ink)]   /* default marker grey registers as no ink */
```

Set them as utilities, never `!important`, so real inline styles in the source body still win. Diagnostic: a prose page whose height delta is positive and grows with paragraph count is the plugin's margins, not your spacing. Short UI strings (buttons, nav items, badges) are not prose.

---

## Step 4 — Images: scan, download, validate, convert, upload

**Scan → `aria2c` → `exiftool` → `vips` → Source MCP `create_media`. No CLI media commands. Remote target `local`: stop after the convert step; the local files under `public/media/` are what Workbench serves.**

The Canvas CLI's media upload endpoint (`/canvas/api/v0/media/image/upload`) 503s in bursts on Source for every source format. Never `canvas reconcile-media` or `--include-pages` against Source.

1. **Scan.** Consolidate `recon/raw/*.json` (`imgs`, `bgImgs`, `heroPoster`) into `recon/media.json`: `[{"src","alt","w","h","pages":[…],"role":"hero|content|icon|logo|bg|misc"}]`, deduped by basename.
2. **Download** in one parallel run: build `recon/media-urls.txt` (URL line + `  out=<role>/<basename>` line) from `media.json`, then `aria2c -j 16 -d public/media -i recon/media-urls.txt --max-tries=3 --retry-wait=2`.
3. **Validate**: `exiftool -FileType -ImageWidth -ImageHeight -T -r public/media/ > recon/media-validation.tsv`. `HTML`/`TXT`/`-` = failed download → `validated: false`, listed in `recon/missing-images.md`. Format ≠ extension → convert.
4. **Convert** with `vips`: `vips copy logo.svg logo.png` (Source rejects SVG), `vips copy hero.webp hero.jpg[Q=85]` (many media:image bundles accept only jpg/png/gif). Re-run exiftool after converting.
5. **Upload (Source only).** Per validated file: `create_media(bundle:"image", name, filename, metadata:{alt})` → `{target_id, upload_url}`; `curl -X PUT "<upload_url>" -H "Content-Type: application/octet-stream" --data-binary @<file>` → 2xx. Collect 15–20 `create_media` results, then 10-way parallel PUTs. Write `recon/media-target-ids.json` keyed by **both** original URL and local path **after every batch** — tokens expire after ~15 minutes and you must resume without replaying. Spot-check 3–5 MIDs with `list_entities`; uploaded count must equal validated count.

**Videos.** agent-browser already read the resolved `currentSrc` / manifest URL in Step 1 (never point `yt-dlp` at a page URL); `yt-dlp -o 'public/media/video/%(title)s.%(ext)s' '<url>'`; `ffprobe -v quiet -print_json -show_format -show_streams` for the bundle decision; `ffmpeg -ss 1 -i <file> -frames:v 1 <poster>.jpg` only when the page declared no poster. Posters go through the same validate → upload path.

### Where each image form is used (this table is the whole rule)

| Where | Form | Why |
|---|---|---|
| `pages/*.json`, `regions/*.json`, `mocks.json` | `{"src": "/media/<role>/<file>", "alt", "width", "height"}` — local path, object form | `canvas validate` rejects a bare MID on an image prop; Workbench serves `public/` |
| `component.yml` `examples` for image props | a fully-qualified URL at the real aspect (`https://placehold.co/1200x800`) or omitted | Canvas's own lint requires a full URL there; remember Step 5's `examples` rule |
| Source MCP page/region assembly (Step 8) | **scalar MID integer** (`backgroundImage: 371`) looked up in `recon/media-target-ids.json` | Source resolves it to the full media reference |
| Node fields (Step 4c) | `{"target_id": <mid>}` | entity reference |

No `https://` CDN URLs and no `data:` URIs in page or region JSON: `grep -rE '"src": *"(https?:|data:)' pages/ regions/` must print nothing.

---

## Step 4b — Menus on Source (main + footer) via MCP, before the components that consume them

**Remote = source: mandatory. Remote = local: skip the MCP calls, but the components still take `menuMachineName` and fall back to `itemsJson` / `FALLBACK_LINKS` so they work when a menu exists.** If the menus don't exist when a page first renders, the JSON:API call returns empty and the component falls through to its placeholder, destroying parity for the whole diff loop. Reference: `acquia-source-navigation-menus`.

1. **Create the menus** from `menuMachineName` in `recon/nav.json` and `recon/footer-nav.json`: `create_menu(id="main-nav", label="Main Navigation")`, `create_menu(id="footer-nav", label="Footer Navigation")`. Lowercase, ≤ 32 chars, and not `main`/`footer` (reserved on many installs).
2. **Top-level items**: `create_menu_item(menu_name, title, link, weight, expanded=true)` for each `nav.json.items[]` and each footer column heading. `link` is `route:<nolink>` for panel parents without a destination, `internal:/path` for internal links, `https://…` for external. Capture each returned `uuid`.
3. **Children**: same call with `parent="menu_link_content:<parent-uuid>"`, `weight` increasing in source order.
4. **Publish**: new items are draft auto-saves. `ReadMcpResourceTool(uri="canvas://auto-saves")` → `[{autosave_key, data_hash}]` → one `publish_auto_saves(autosaves=[…])`. If the server reports no resource support, publish from the Drupal UI (Structure → Menus) and note it in the report.
5. **Persist** `recon/menus.json` (title, uuid, id, children per menu).

Verify before Step 5: every top-level item and child is published, and `<source-host>/api/menu_items/main-nav` (the prefix is `/api/` on Canvas, read it from `drupalSettings.canvasData.v0.jsonapiSettings.apiPrefix`) returns a populated linkset.

---

## Step 4c — Content types (only the bundles the user opted into)

Repeatable list content (blog posts, case studies, products, team bios) becomes Drupal content types so editors manage instances and one React component renders any node via JSON:API + SWR. One-off pages stay in `pages/*.json`. The user decided which in Step 0.5; `recon/content-types.json` is the source of truth.

Per bundle: (1) field list from 2–3 example pages; (2) `create_content_type` + one `batch_add_fields_to_content_type` (workflow ID is install-specific — read `/admin/config/workflow/workflows`); (3) two-stage scrape: browser dumps resolved HTML, `scripts/extract_<bundle>.py` (bs4, offline, re-runnable) extracts `{title, subtitle, hero, author, publishedDate, bodyHtml, inlineImages}`; (4) heroes to jpg → `create_media` → PUT, MID map saved per batch; (5) `batch_create_nodes` in chunks of ~8 with `path.alias`; (6) one component per bundle: `slug` prop → bare collection fetch (no `?include=`), per-media second fetch, absolute URLs from `drupalSettings.canvasData.v0.baseUrl`, hero as `background-image`, body via `dangerouslySetInnerHTML` in `prose`, forgiving matcher; (7) optional content template auto-binding `slug` from `path.alias` (deploy via admin UI; CLI push of templates is blocked on Source).

Workflow and decisions: [references/step-4c-content-types.md](references/step-4c-content-types.md). Code and failure log: [references/content-type-migration.md](references/content-type-migration.md). Read the workflow file before starting.

---

## Step 5 — Build components as primitives

Order: **navigation → footer → other common → shared → unique.** Library-based entries are restyled in place from their `Base:` line (classes, variants, spacing, type; prop and slot contracts untouched); `new` entries are authored per `canvas-component-definition` and `canvas-component-metadata` (and `nebula-component-creation` when scaffolded).

Every component: built **from its Spec lines**, not the screenshot (look at the screenshot to understand the design, read the spec to build it); all content via props; all design via tokens; flowing text through `prose`; variants as props, never new components.

### `examples` are production content on Source

Canvas fills any prop absent from a component instance with `examples[0]`, and an explicit `""` is stored by dropping the prop, so it comes back on the next write. On a real client site that put `Jamie Lee`, `5 min read`, `Acme` and `placehold.co` images on live pages. **Write `examples` only for labels that are correct everywhere they appear, or as real values from the site being copied; omit them on every prop that carries per-instance content.** Props listed in `required:` need one and are always set explicitly, so theirs are safe. Audit before the first push:

```bash
grep -rn "examples:" -A2 src/components/*/component.yml
```

### Prop discipline (lint-clean from the start)

Prop ID = exact camelCase of `title` (`itemsHtml` ↔ `Items Html`; never `Items (HTML)`). Check the tree with `yq`, never grep on YAML:

```bash
for f in src/components/*/component.yml; do
  yq -r '.props.properties | to_entries[] | "\(.key) \(.value.title)"' "$f" | while read -r id title; do
    expected=$(echo "$title" | awk '{gsub(/[^a-zA-Z0-9 ]/,""); for(i=1;i<=NF;i++) printf (i==1?tolower(substr($i,1,1)):toupper(substr($i,1,1))) substr($i,2)}')
    [ "$id" = "$expected" ] || echo "MISMATCH $f: id=$id title=\"$title\" (expected $expected)"
  done
done
```

Renames that leak across components are fixed structurally with `ast-grep --update-all` plus a `yq -i` edit per `component.yml`. `npm run code:fix` **before** `npx canvas validate` (keep the project's ESLint authoritative; do not swap in biome). `watchexec -e jsx,yml -- sh -c 'npm run code:fix && npx canvas validate'` keeps validation running during long fix passes. Only `text/html` is a valid `contentMediaType`; for JSON-shaped strings omit it entirely (the failure surfaces at push, not validate).

### Numeric conformance gate (per component, before pixels)

Render the component in the Workbench preview with the **same props as a live instance** (real copy, real images), capture it with `scripts/capture.sh wb-c <component> <preview-url> desktop --wb` (or `--harness`), then:

```bash
python3 scripts/spec_conform.py recon/spec/home.desktop.json recon/spec/<component>.wb.desktop.json --section <i> --tol 2
```

Exit 0 → pixel gate. Non-zero → the output **is** the fix list, shallowest first (`MISSING`/`EXTRA`, then `SIZE`, then `BOX`/`TYPE`/`LAYOUT`/`COLOR`); fix the top finding, re-run. Repeat at 375 against the `.mobile.json` spec. An intended deviation from live goes in the catalog entry's Notes so Step 7 does not rediscover it.

### Component parity gate (≥ 90, one pass, same scorer)

A component bug found in Step 7 has already replicated into every consuming page. Cut the live band with the y-span from `recon/catalog.json`, crop both to the shorter, score with **the** scorer, and run the blank control once so the number means something:

```bash
vips crop recon/screens/desktop/home.png /tmp/ref.png 0 <y0> 1440 <h>
H=$(( $(vipsheader -f height recon/screens/wb/<component>.png) < <h> ? $(vipsheader -f height recon/screens/wb/<component>.png) : <h> ))
vips crop /tmp/ref.png /tmp/ref-n.png 0 0 1440 "$H"; vips crop recon/screens/wb/<component>.png /tmp/wb-n.png 0 0 1440 "$H"
vips black /tmp/c.v 1440 "$H" --bands 3 && vips linear /tmp/c.v /tmp/blank.png "0 0 0" "255 255 255"
scripts/parity.sh /tmp/ref-n.png /tmp/wb-n.png; scripts/parity.sh /tmp/ref-n.png /tmp/blank.png   # score, floor
```

Gate at ≥ 90 with a ≥ 10 margin over the floor. Below that is a structural miss (layout, variant, token): fix it now, before Step 6.

### Navigation component (required)

Own folder, wired to the `main-nav` menu by `menuMachineName` (primary), then `itemsJson` (extra megamenu structure the Drupal model cannot carry), then `FALLBACK_LINKS` (never a blank preview). Must cover: logo, top-level items with `kind: link | dropdown | megamenu`, hover-open panels with hover intent (click on touch, `Escape` and outside click close), multi-column megamenus, sticky/scroll transition per `nav.json`, mobile drawer with accordion sections, keyboard navigation, ARIA (`aria-haspopup`, `aria-expanded`, `aria-current`; no `role="menubar"` on `<nav>`).

```yaml
props:
  properties:
    menuMachineName: { title: Menu Machine Name, type: string, examples: [main-nav] }
    itemsJson:       { title: Items Json, type: string }   # no contentMediaType; parsed in the component
```

**`sortMenu` returns a tree** — parents carry `_hasSubmenu` and `_children`. Mapping every entry to a link collapses every megamenu (this has happened on multiple runs). Walk it:

```jsx
import { useMemo } from 'react';
import useSWR from 'swr';
import { JsonApiClient, sortMenu } from 'drupal-canvas';
const client = new JsonApiClient();

const Navigation = ({ menuMachineName, itemsJson }) => {
  const machineName = (menuMachineName || '').trim();
  const { data, error } = useSWR(machineName ? ['menu_items', machineName] : null, ([t, id]) => client.getResource(t, id));
  const items = useMemo(() => {
    if (machineName && data && !error) {
      const sorted = Array.from(sortMenu(data));
      if (sorted.length) return sorted.map((e) => e._hasSubmenu && e._children?.length
        ? { label: e.title, kind: 'megamenu', columns: [{ links: e._children.map((c) => ({ label: c.title, href: c.href || c.url || '#' })) }] }
        : { label: e.title, kind: 'link', href: e.href || e.url || '#' });
    }
    const parsed = parseItems(itemsJson);          // 2. authored structure
    return parsed.length ? parsed : FALLBACK_LINKS; // 3. Workbench never blank
  }, [machineName, data, error, itemsJson]);
  // ... render ...
};
```

Hover-gap: absolutely-positioned panels do not trigger the parent's `onMouseEnter`, so put the gap **inside** the panel wrapper as transparent padding and clear the close timer on panel enter. Longer timeouts mask the bug.

### Footer component (required, menu-driven)

Same wiring to `footer-nav`: top-level entries render as column headings, `_children` as column links. `legalLinksHtml`, `socialLinksHtml`, `newsletterHeading`, `newsletterCta`, `copyright`, `countryLabel` are plain props — chrome, not menu content. Same fallback chain (menu → `columnsJson` → `FALLBACK_COLUMNS`).

After every 3–4 components: `npm run code:fix && npx canvas validate`, fix immediately, commit. Do not advance until every component passes.

---

## Step 6 — Assemble regions and pages

Generate specs with `scripts/pagelib.py`, never by hand: `node(component, props, slots)` + `emit()` produce an `elements` map in the **required order — a parent must precede every child it references from a slot**, or validation fails with `references unknown or out-of-order parent`. `img(src, alt, w, h)` yields the local object form from `recon/media.json`; `write_page()` / `write_region()` serialise.

1. **Regions first (when `recon/project.json` says `regions`).** `regions/header.json` holds the `navigation` component (`menuMachineName: "main-nav"`); `regions/footer.json` holds `footer` (`menuMachineName: "footer-nav"`, chrome props). `layout.jsx` renders them on every page; page JSON then contains **only** main content. Per `canvas-regions`. When the project has no regions, fall back to navigation first / footer last in every page spec, with the same prop values on every page.
2. **Pages** per `canvas-page-definition` (`nebula-workbench-pages` when scaffolded): components in live-site order, real content via props, `itemsJson` only when the megamenu needs structure the Drupal menu cannot represent. Homepage first, then the two most representative pages, then the rest.
3. After every 3 pages: `npx canvas validate`, commit.

Literal after-the-fact fixes across generated specs use `sd` across `pages/*.json regions/*.json`, not `sed`; structural fixes regenerate through the templater.

---

## Step 6.5 — Host-harness pre-flight (once, before the first diff)

The preview harness is not the site; both of these look like *your* build being wrong.

1. **Assets, by content-type and byte count, never status code.** An SPA harness answers 200 for every path: `curl -s -o /dev/null -w '%{content_type} %{size_download}\n' <preview-origin>/media/<real-image>` must print `image/jpeg <bytes>`, not `text/html 757`. Fix the static mount before diffing anything.
2. **Harness box model.** Canvas Workbench injects `style="padding: 1rem"` on `<main>` (sections measure 1408 instead of 1440). `scripts/flatten_iframe.js` neutralises it at capture time. **An artefact the harness adds is removed in the capture, never compensated for in layout or component code** — that hack would ship to production.

---

## Step 7 — Visual diff loop

Machine-first, not machine-only: scripts normalise, score, localise and rank; the model diagnoses root causes, writes fixes, and **looks at the side-by-side every pass**. Read [references/step-7-measurement.md](references/step-7-measurement.md) before the first pass.

### Pre-flight: the ceiling (once per site)

```bash
scripts/ceiling.sh home <live-url> 1440
```

Live captured twice under the identical contract and scored against itself, recorded as `_ceiling` in `recon/parity.json`. A ceiling of 99.96 on a verified run proved an 86 was a real gap; a ceiling **below PARITY_TARGET** means the target is unreachable on this site — tell the user before spending a single pass.

### Capture both sides, in parallel, then measure in batch

```bash
scripts/capture_all.sh 3 --wb 'http://localhost:5176/<preview-path>/{slug}'     # directly openable preview document
scripts/capture_all.sh 3 --wb 'http://localhost:5176/?page={slug}' --harness     # page inside the Workbench iframe
for s in $(jq -r '.[].slug' recon/pages.json); do scripts/measure.sh "$s" 1440 <pass>; done
for s in home <rep1> <rep2>; do scripts/measure.sh "$s" 375 <pass>; done
```

Prefer the directly openable preview document (read `document.querySelector('iframe').src` in the Workbench tab; if it is a real URL, that is the build side). Fall back to `--harness` when the iframe is `srcdoc`. Land **all** screenshots for the pass first, then run `measure.sh` as one local loop; never interleave screenshot → diff → screenshot. Nav interaction states (each panel open, mobile drawer, scrolled) are captured with `scripts/nav_capture.sh <preview-home-url> wbnav` into a separate directory and diffed **by eye** into `recon/diffs/_nav.md`; they are functional deltas.

`measure.sh` per page: width assertion → layout ledger (`spec_conform.py --sections-only`, first finding names the cascade) → render assertions (band count, backgrounds, visible images, duplicates, fonts, h1) → crop to the shorter → controls through `parity.sh` → score → odiff **mask only** → `diff_bands.py` + `name_bands.py` (components ranked by diff pixels, shadow bands below the cascade separated) → side-by-side → locked ledger append. A pass whose controls fail records nothing.

### Diagnose in this order, nothing else

1. **Layout ledger** (`recon/layout/<slug>.<bp>.ledger.txt`): clear every section-count and height mismatch, top-most first. A count mismatch is a Step 6 page bug.
2. **Render assertions** (`…render.txt`): a wrong band ground, an invisible image, a duplicated asset, a missing font. Pixels cannot see these.
3. **Ink check**: `scripts/ink.py <live.png> <wb.png> <x> <y> <w> <h>` on the top dirty band. A mask of edge-outlined glyphs is an offset, not styling; fix the spacing above the element by the printed delta.
4. **Full `spec_conform.py`** (no `--sections-only`) on the page: named property on a named element, shallowest first. A component-level finding is fixed in the component, not on the page.
5. **Only then** `recon/diffs/<slug>-<bp>-regions.json`, top components first. Write findings to `recon/diffs/<slug>.md`, scoped to the flagged bands; never walk a page top to bottom.

**Fix globally before locally**: a delta in the same component on 3+ pages, or in every section of one page, is a token or `global.css` bug. **Probe before you edit**: inject the candidate CSS at capture time, re-score, report the delta (`practices 81.43 → 99.77 with .prose > p{margin-top:0}`); this is how a component change is justified, especially when another agent owns the file. **Coupled fixes probe together**: two deltas on the same axis can show a regression for a correct fix when probed alone.

### Per pass

1. Apply every functional fix; review with `difft` (`GIT_EXTERNAL_DIFF=difft git diff`) before re-shooting.
2. `git add -A && git commit -m "wip: site-copy diff pass <n>" && git tag sitecopy-pass-<n>`.
3. **Hash-gate the re-diff:**
   ```bash
   PREV=$(git describe --tags --match 'sitecopy-pass-*' --abbrev=0 HEAD~1); CHANGED=$(git diff --name-only "$PREV" HEAD)
   echo "$CHANGED" | grep -qE '^src/global\.css|tokens|tailwind|postcss|fonts/|^regions/|^src/layout' && echo FULL   # global blast radius
   echo "$CHANGED" | grep -oE '^src/components/[^/]+' | sort -u    # else: consuming pages via catalog.json "pages"
   ```
   Re-capture and re-measure only pages that consume a changed component; untouched pages keep their ledger scores. Nav states re-capture only when `navigation` or `footer` changed. One full re-diff of everything runs exactly once, as the final verification before Step 8.
4. A page passes on the six gates above. Otherwise loop.

**Plateau** (two latest ledger entries within 0.3 and below the bar): stop patching that page, list the three largest remaining deltas with root causes (missing prop, token, variant, wrong component, wrong order), make the structural change, resume.

### Anti-patterns that sink the loop

Scoring with anything but `parity.sh` · reporting a score without its controls · capturing at DPR 2 · diffing before the layout ledger · reading the diff image before `spec_conform.py` · discovering in Step 7 that a component was built from the screenshot (a Step 5 failure: fix against its spec, re-run its gates) · gating the re-diff on `src/components/` only · chasing a typography delta whose font is a recorded ceiling · skipping the determinism pass on either side · never opening the side-by-side · marking functional deltas "minor" · building a new component where a variant was missing · fixing the homepage and assuming the rest inherit · skipping mobile or nav-state diffs · claiming a pass the ledger does not support · chasing points past PARITY_TARGET.

---

## Step 8 — Validate, push, report

Commit first: `git add -A && git commit -m "feat: site-copy complete pre-push"`. Then `npm run code:fix && npx canvas validate` must succeed for every component, region and page (`nebula-component-validation` when scaffolded).

### Acquia Source (remote = source)

The CLI contract is narrow on purpose.

**Allowed:** `npx canvas push --yes --include-pages false --include-content-templates false` (components only; `--include-pages` defaults on, so pass `false` explicitly) · `npx canvas validate` · `npx canvas login`.
**Forbidden:** `canvas push --include-pages` (page validation fails with `elements.<uuid>.type: Invalid input` and Source ships back empty pages) · `canvas reconcile-media` (the 503ing upload endpoint) · `canvas pull` with uncommitted work (deletes local components, reverts `global.css`).

1. Push components; retry dependency-order failures per `canvas-component-push`. Push only the library components the pages consume plus your new ones; report the split.
2. Menus exist and are published from Step 4b; every image has a MID in `recon/media-target-ids.json` from Step 4.
3. **Pages via Source MCP**, per `acquia-source-canvas-pages` where installed: `create_canvas_page(title, path, description)` → `page_id`; **one `batch_add_components_to_page` per page** with the full element array in order (12× fewer round-trips against a 15-minute token). `component_id` is the `js.`-prefixed machine name; props go in the same call; image props take the **scalar MID**; JSON-string props with inline image URLs are rewritten to `/media/<mid>`; slots use `temp_id` on the parent and `parent_instance_id` + `slot` on children, parent first. Batches are all-or-nothing: fix every flagged prop and retry the batch. Then `publish_canvas_page(page_id)`. Save `recon/source-pages.json` after each page.
4. **Regions**: `set_page_region_layout` writes a draft; publishing needs `publish_auto_saves` with a `data_hash` from `canvas://auto-saves`. If the server has no resource support, publish the region from the Drupal admin UI and say so in the report.
5. **After any later `canvas push` that touches pages, image props reset to the local object form and render `null` on Source.** Re-run the MID pass with `update_component_props` for every image prop (25 props on one run). Script it from `recon/media-target-ids.json`.
6. `pages/*.json` and `regions/*.json` remain the Workbench preview and the local source of truth; they are never pushed to Source.

**Non-Source Canvas** with page sync: `npx canvas push --yes`; on external-media errors `canvas reconcile-media`, then `push --include-pages`, then `pull --include-pages` — after committing.

If the user did not explicitly ask for a push, stop and ask before any sync command.

### Report

Write `SITE_COPY_REPORT.md`. The pages table is **generated from the ledger**, never hand-assembled:

```bash
jq -r 'to_entries[] | select(.key | startswith("_") | not) | [.key, (.value | last.parity), (.value | last.blank), (.value | last.self), (.value | last.heightDeltaPct), (.value | length), (.value | last.knownCeiling // "")] | @tsv' recon/parity.json
```

Sections: project shape and target · ceiling · pages (parity, blank floor, margin, height delta, passes; desktop and mobile) · components (common / shared / unique; `N from library (restyled) / N new`; `scc --by-file src/components/`) · tokens · media (downloaded, uploaded, MIDs) · navigation and menus (items, states resolved, menus published and serving) · content types · pages and regions on Source (published, MID pass done, region publish path) · pages below PARITY_TARGET with the reason. If any page is below the bar, the skill is not done; the hash gate means only those pages re-enter Step 7.

---

## Definition of done

- `recon/project.json` written before any authoring; push contract confirmed by the user.
- Git clean, commits at every batch boundary, nothing uncommitted at any sync command.
- `scripts/selftest.sh` passed; ceiling recorded; every page in `recon/pages.json` has a final ledger entry that passes all six gates; one full re-diff ran last.
- Every page has a Step 1.5 spec at both breakpoints; every catalog entry has Spec lines read from it; every component passed `spec_conform.py` at 1440 and 375 and the ≥ 90 component gate before it replicated.
- Navigation implements every interaction the live site has; navigation and footer read `main-nav` / `footer-nav` by `menuMachineName`; chrome lives in `regions/` where the project has them.
- Every component validates clean; all content prop-driven; all design token-driven with every token traceable to `recon/tokens.json`; no content-carrying `examples`.
- Source: components pushed via the narrow CLI contract; pages assembled and published via MCP with scalar MIDs; menus created before components; content-type bundles exist with published nodes and one SWR component each.
- The report reflects the ledger, including the blank floors and any known ceilings.

---

## Trigger phrases

"Copy [url] into Workbench" · "Recreate [url] in Source" · "Site copy of [url]" · "Rebuild [url] as Source components" · "Clone [url] into Workbench" · "Match [url]'s design in Source" · "Import all blog posts / case studies from [url] into Source" · "Migrate [url]'s content into Drupal content types" · any request to recreate a live URL's design as Source components or to bring its repeatable content into Drupal content types rendered via SWR.
