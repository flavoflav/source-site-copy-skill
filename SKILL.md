---
name: site-copy
description: >-
  Copy a live website, or build a Figma design, into Acquia Source as Canvas components, styles, navigation, pages, AND Drupal content types with React components that render nodes via SWR; built and verified in the local Nebula project's Workbench, then pushed to Source. Matches a target set per screen size, and lifts dynamic content (blog posts, case studies, products) into editor-managed content types. Use whenever the user wants to copy, clone, recreate, or migrate any website or Figma file into Source, Workbench, Canvas, Nebula, or Conductor, even without saying "skill" or "Source" explicitly. Triggers on "copy this site", "rebuild [URL] in Workbench", "recreate [URL] in Source", "turn this Figma design into a Source site", "import all blog posts from [URL]", "make a content type for X from [URL]", a figma.com/design link to build as a site, or any request to recreate a site's design OR bring its repeatable content (blog, news, products, team) into Drupal as editor-managed content types.
---

# Site Copy into Acquia Source

Copy **$ARGUMENTS** into Acquia Source: build it as Canvas components and pages inside the local Nebula project, verify parity in Workbench, push to Source.

**If the source is a Figma link, read [references/figma.md](references/figma.md) before Step 0.5.** The frames replace the live captures: it says which steps change, and the rest of this file applies as written. Where this file says "live", read "the frame".

## The score, defined once

The **target** is set per viewport by the user in Step 0.5 and lives in `recon/viewports.json` (`scripts/viewports.py`). Defaults: **desktop 1440 at 99, tablet 768 at 80, mobile 375 at 80**, with an optional stricter or looser target for a single page. It applies to the **content-masked score printed by `scripts/parity.sh`** (mean absolute difference over the ink mask, 0–100). That one function produces the page score, the blank control, the self control, the reproducibility ceiling and the Step 5 component gate. Nothing else is a score: not odiff's changed-pixel count at any threshold or flag, not a percentage read off a diff image, not a rubric. "PARITY_TARGET" below means the target in force for that page and viewport.

**Two passes, in this order.** First pass: every page at desktop, until each one is done. Second pass: tablet and mobile. The desktop pass proves content, order, tokens and type, so the second pass is left with responsive rules, which are usually a few components used on many pages. `diff_pass.sh` refuses tablet and mobile while any desktop view is unfinished.

**100 is not a target.** On a 13-page run the best of 104 scores was 99.95 and none was 100. `viewports.py` caps every target at the capture ceiling minus 0.5, so a user who asks for 100 gets "as close as this capture can show" and the loop still ends. Say so when they ask for it.

A page view (one page at one viewport) **passes** when `measure.sh` prints `PASS`, which it does only when all of these hold: (1) score ≥ target; (2) controls passed — `self > 99.9` and `score − blank ≥ 10`; the blank floor is recorded beside every score and never thresholded, because it is arithmetic set by ink darkness and coverage (6 on a stark page, 33–40 on a light photo-heavy one); (3) `heightDeltaPct` within ±10%, or ±3% where the target is below 97; (4) every text prop rendered (`content_check.py`); (5) live's visible copy is there: at most 3% of the words in sentences missing, and at most two different short labels (`text_check.py`); (6) the build shows at least as many images as live, and every one that loads is visible. (`<img>` only: a missing CSS background shows in the score and the look, not here.) **Gates 2–6 do not relax with the target.** A score is a page-wide average: with one whole section blanked out, real pages still scored 79–99, so an 80 target on its own would pass a page with a section missing.

**One look per page view.** Open the side-by-side when a view first passes, or when it stops moving, and write two or three sentences in `recon/diffs/<slug>.md`. That is your duty, not something `PASS` checks. The layout ledger and the other render assertions are for diagnosis, not gates: they compare markup, and on pages scoring 99+ the ledger still listed differences on every one. Do not chase points past the target, and do not claim a pass the ledger does not show.

**Build from `recon/spec/`, never from a screenshot alone.** Past runs plateaued at 65–88% because every padding, container width, gap, type size and image crop was guessed from pictures; Step 7 paid for all of them at once. Step 1.5 measures those numbers off the live DOM, Steps 2–3 derive the catalog and tokens from the measurements, Step 5 proves each component numerically conformant before it replicates. Step 7 confirms; it does not construct.

Every gotcha from past runs lives in **[references/lessons.md](references/lessons.md)**, tagged `[rule]` or `[observed — verify]`. Where a lesson and a measurement disagree, the measurement wins; report the contradiction.

## The pipeline at a glance

Each stage produces named files the next stage reads, and each has a gate that must pass before the next starts. Scripts do the mechanical work; the model decides, reviews and writes code.

| Stage | Command / activity | Produces | Gate |
|---|---|---|---|
| 0 identity & pre-flight | glossary check, `selftest.sh`, language questions, `sitemap.py`, one round of questions, Source MCP gate | `recon/project.json`, `languages.json`, `pages.json`, `urls-all.json`, `viewports.json` | `SELFTEST OK`; languages, push contract, screen sizes and targets answered by the user |
| 1 capture | `nav_capture.sh`, `capture_all.sh` | `nav.json`, `footer-nav.json`, `spec/`, `raw/`, `html/`, `render/`, `screens/` | `spec_verify.py` on every page |
| 1.5 derive | `recon_derive.sh` | `fonts.json`, `tokens.json`, `catalog-proposal.json`, `census.json`, `parity.json._ceiling` | fonts self-hosted or recorded as ceilings; any `TARGET LOWERED` line told to the user |
| 2 catalog | census + proposal + screenshots → decisions | `components.md`, `catalog.json`, `bands.json` | every entry has Spec lines from `recon/spec/` |
| 3 tokens | name the histogram; prose rules; preflight resets | `tokens-named.json`, `src/global.css` | no raw values in components; `prose_verify.py` |
| 4 media | `fetch_list.py` → `exiftool` → `vips` → `create_media` (Source) | `public/media/`, `media.json`, `media-target-ids.json` | uploaded = validated; hero aspects asserted |
| 4b/4c Source data | menus (entity links), content types | `source-pages.json`, `menus.json`, nodes | menus published and serving |
| 4d translate *(multilingual)* | translate incoming content, load node, media and menu translations | `recon/i18n/<code>/tm.json` | dry run shows nothing missing; `i18n_check.py` passes |
| 5 components | one component per band type, navigation first | `src/components/*` | `component_gate.py` prints `PASS` (conformance clean, parity ≥ 90), ≤ 2 nav components |
| 6 pages | `pagelib.py` + `bands.py` build scripts; `build_chrome.py` | `page-templates/*.json`, `pages/*.json`, `navmap.json` | `canvas validate`, `path_contract.py` |
| 7 diff loop | `diff_pass.sh desktop` until done, then `diff_pass.sh tablet,mobile`; look, diagnose, fix, run it again | `parity.json`, `recon/diffs/*` | `PASS` or `STOP` for every page view |
| 8 push & report | components and pages via CLI, header/footer and publishing via MCP | Source pages live, `SITE_COPY_REPORT.md` | report generated from the ledger |

---

## Operator UI

Read [references/operator-ui.md](references/operator-ui.md) before the Step 0.5 questions. It says how to present them, and how to build the parity dashboard (`scripts/build_dashboard.py`) after each Step 7 pass. The UI changes no gate and no approval rule, and it falls back to plain text in a terminal.

---

## Three names, three things (read before pre-flight)

These are used precisely everywhere below. Past runs stalled on "Canvas vs Nebula" questions because they were treated as alternatives; they are not.

| Name | What it is | Where it appears in this skill |
|---|---|---|
| **Nebula** | The scaffolding script and the **local project directory it creates**. site-copy is invoked from inside a Nebula project: `canvas.config.json`, `src/components/*/component.yml`, `pages/`, `page-templates/`, `src/global.css`, and the Workbench dev server (`npm run dev` → `canvas-workbench`). The `nebula-*` skills describe this directory's conventions. | every local step: capture, build, preview, measure |
| **Workbench** | The local preview server inside the Nebula project. It renders the components and page specs and is the **build side of every diff**. Nothing on Workbench is visible to anyone else. | Steps 5–7 |
| **Canvas** | The **visual editor inside Source**. What you build are Canvas code components (`component.yml` + React) and Canvas page and page template layouts. The `canvas` CLI validates locally and pushes components and pages to Canvas; media, menus, page templates and publishing on Source go through Source MCP. | component contract, validation, push |
| **Source** | **Acquia Source, the remote CMS** that hosts Canvas, media, menus, content types and the live site. The only remote target this skill has. | Steps 4, 4b, 4c, 8 |

**Pre-flight identity check.** `canvas.config.json` + `src/components/` + a `dev` script that runs `canvas-workbench` = you are inside a Nebula project. If any is missing, **stop and ask the user to scaffold one with the Nebula script and re-run from inside it**; never scaffold speculatively and never write components anywhere else.

Two flags go into `recon/project.json`:

| Flag | Signal | Effect |
|---|---|---|
| `chrome` | `page-templates` when `npx canvas --version` is 0.24 or later; `regions` when it is older and `canvas.config` has `regionsDir` | Navigation and footer are authored **once** around the page (Step 6), never inlined per page. `page-templates`: set `"sync": {"pages": false, "pageTemplates": false}` in `canvas.config.json` **now**, merged into what is there, or a later push creates every page twice and deletes the site's own templates. `regions`: recommend upgrading before the build. Both: [references/page-templates.md](references/page-templates.md). |
| `remote` | `source` when `CANVAS_SITE_URL` (`.env`, `.env.local`, shell, MCP config) ends with `.cms.acquia.site` or the user names Acquia Source; `workbench-only` when the user scoped the run to a local copy | `source`: media, menus and content types go to Source through Source MCP, components and pages through the narrow CLI contract (Step 8). `workbench-only`: nothing leaves the machine; Steps 4b, 4c and 8's push are skipped and reported as such. Getting this wrong later destroys local work. |

---

## Step 0 — Load skills lazily

**Mandatory now: `local-power-tools`.** Its mapping table is a hard rule during site-copy: `htmlq`/`beautifulsoup4` for HTML extraction, `aria2c` for multi-URL downloads from hosts you control (**downloads from the site being copied go through `scripts/fetch_list.py`**, see Live-site etiquette), `exiftool` to validate images before upload, `vips` for all image conversion, `yt-dlp`+`ffmpeg` for video, `sd` for literal rewrites across `pages/*.json`, `ast-grep` for structural code refactors, `yq` for `component.yml`, `odiff` for the diff mask, `difft` for reviewing passes, `scc` for report counts, `shellcheck` on any shell you author. Read its `SKILL.md` in full; if it is missing, stop and tell the user.

**`agent-browser` loads at Step 1a**, the only step where you drive it by hand (hover, snapshot). Every other browser interaction in this skill is inside `scripts/capture.sh` and `scripts/nav_capture.sh`, so the full skill text is not needed before then. agent-browser ≥ 0.27 also ships version-matched docs: `agent-browser skills get core`.

Everything else loads at the step that first needs it. A resumed run does not re-read skills for steps already done.

| Load at | Skill | Why |
|---|---|---|
| Step 0.5 *(Figma)* | `references/figma.md` | building from Figma frames instead of a live site |
| Step 1.5 | `references/step-1-structural-spec.md` | the spec extractor, histogram, fingerprint and conformance scripts |
| Step 2 | `canvas-design-decomposition` | catalog from the structural spec + screenshots |
| Step 3 | `canvas-styling-conventions` | token vocabulary |
| Step 4b | `canvas-navigation-components`; `acquia-source-navigation-menus` (Source only) | nav data patterns; menu creation via MCP |
| Step 4c | `canvas-content-templates` + `references/step-4c-content-types.md` + `references/content-type-migration.md` | only if the user opted into content types |
| Steps 4d, 5, 8 *(multilingual)* | `references/translation.md` | translating the content, language-aware components, loading and checking translations |
| Step 5 | `canvas-component-definition`, `canvas-component-metadata`, `canvas-component-composability`, `canvas-component-utils`, `canvas-data-fetching`, `canvas-workbench`, `canvas-source-lessons-learned`; `nebula-component-creation`, `nebula-component-validation` (this directory's conventions) | the Canvas component contract; cross-project error reference |
| Step 6 | `canvas-page-definition` + `references/page-templates.md`; `acquia-source-canvas-pages` (Source; if not installed, Step 8's MCP contract below is self-contained — proceed); `nebula-workbench-pages`, `nebula-node-page-scaffold` (this directory's conventions) | page and page template specs |
| Step 7 | `references/step-7-measurement.md`; `nebula-visual-verification` (optional) | the measurement pipeline |
| Step 8 | `canvas-component-push` | dependency-order retries |

If a skill in this table is missing when its step arrives and its content is not duplicated here, stop and tell the user which one.

**Two overrides this skill makes to the generic Canvas skills, stated here so they survive contact with a decomposition-minded agent:**

1. **Navigation is one component.** `canvas-design-decomposition` and `canvas-component-composability` are decomposition-first; for the header, utility strip, sub-nav, section band, mega menu, mobile drawer and footer-nav cluster they are **overridden**. Every seam between nav components is a place for a spacing, caret-reservation or prop-passthrough bug, and those bugs are invisible to the parity metric until they move a row: on one run 7 nav components cost 23% of all commits. Step 5 has the gate.
2. **Chrome is measured, not assumed singular.** Step 2.0's census decides whether there is one header/footer or several, and so how many page templates there are.

---

## Step 0.5 — Pre-flight

0. **Scripts and self-test.** Copy the skill's `scripts/` folder into the project's `scripts/` and run `scripts/selftest.sh`. It lints every script and scores three known-answer images through `parity.sh` (blank ≈ 0, self = 100, shifted in between, alpha-safe). It must print `SELFTEST OK`; if it lists a missing tool, install it before Step 1. Never retype scripts from a listing.
1. **Git baseline.** `git status` clean, or ask the user to commit or stash. Authoring on top of uncommitted work loses it at the next sync command.
2. **Commit checkpoints, by pathspec.** After each batch: `git commit -m "wip: site-copy <stage>" -- <paths you own>`. **Never `git add -A` or a bare `git commit` when more than one agent works the tree**: the index is shared, so it sweeps other agents' in-flight edits into the wrong commit (three times on one run; one instance cost 8.6 points and 5.6% of page height). Git is the only recovery path from a destructive `canvas pull`, so commit often, but only what you own (ownership table in Step 7).
3. **Languages, asked first.** `python3 scripts/languages.py detect <url>` prints what the home page declares (`<html lang>` and `hreflang`). It is a hint, not the answer. Ask in two steps, because the second depends on the first, and wait each time:
   - **"Is this site multilingual? Should the copy on Source be in more than one language?"** Say what `detect` found.
   - If yes: **"Which languages are used?"** Offer the detected ones (several can be picked; others can be typed). Ask which is the **primary** (built first, and Source's default language) and, for each other language the live site publishes, where its text should come from: **the live site's own version where a page has one, translating the rest** (recommended), or **translate everything from the primary**.

   Record the answer: `python3 scripts/languages.py init --primary en --add fr:live --add de` (`init --primary en` for one language). If the answer is yes, read [references/translation.md](references/translation.md) now: it changes how components are built in Step 5, not just what happens at the end. If Source is the target, also run `python3 scripts/i18n_check.py --site <source-public-url> --preflight`: some Source sites ignore the language parameter, and there the translated lists and menus cannot work. If it fails, tell the user before building. Run the inventory below with `--locale <primary>` when the primary's pages sit under a prefix.
4. **Page inventory, before the other questions.** `python3 scripts/sitemap.py <url>` reads the sitemaps named in `robots.txt` (then the usual sitemap paths) and writes `recon/urls-all.json` grouped by parent path, with the source sitemap of each group printed, plus a capped `recon/pages.json`. It requests each picked page once and leaves out dead ones (`--no-check` skips this); `NO DETAIL PAGES?` means every sampled URL in a group is dead, so model that content as data and raise it in the content-type question. It covers one language per run, taken from the URL (`/en/` keeps English only); `--locale xx` or `--locale all` overrides. **A `pages.json` or `urls-all.json` it did not write, or that was edited since, is kept**: the new result goes to `*.sitemap.json` beside it, and `--force` replaces it after a backup. Repeated prefixes (`/blog/…` ×17) are the content-type candidates. If there is no sitemap it falls back to `recon/nav.json`, so run it again after Step 1a.
5. **One round of questions, one `AskUserQuestion` call** (plain text if the tool is unavailable), then wait:
   - **Push contract.** "We are inside a Nebula project. The target is {Acquia Source | Workbench only — nothing is pushed}. On Source I will push components with `canvas push`, and the pages with a second push from a prepared folder; new pages stay unpublished until I publish them. Media, menus and publishing go through Source MCP, and I never run `canvas pull` here. A push also **deletes components on the site that this project does not have**: is this site only for this build? If content types are in scope, may I try one push that adds the content templates? Otherwise you create them in the admin UI. The header and footer go into the site's default page template through MCP; if the site turns out to have several headers, may I also try one page template push, after showing you its plan? I will also add two guards to this project, a git pre-commit hook and a Claude Code command hook, that refuse the commands I just said I never run; `python3 scripts/guard.py uninstall` removes them. Confirm?" Record the answers in `recon/project.json`, then run `python3 scripts/guard.py install` unless the user declined the guards. It says so if either hook could not be added; the rules below hold either way.
   - **Content types.** List the repeated prefixes from `urls-all.json` with counts and ask which become Drupal content types; one-off pages stay static. Record in `recon/content-types.json`. The editor workflow is the user's call.
   - **Viewports and match targets.** "Which three screen sizes should I match, and how closely? I finish desktop on every page first, then do tablet and mobile." Options: **desktop 1440 at 99, tablet 768 and mobile 375 at 80 (recommended)** · homepage 99 at desktop, other pages 95, tablet and mobile 80 · 97 at all three (slowest). Say in the question that other sizes or numbers can be typed in, that 100 is treated as "as close as the capture can show", and that missing text, images or sections fail at any target. Then record the answer:
     ```bash
     python3 scripts/viewports.py init                                                              # the recommended set
     python3 scripts/viewports.py init --set desktop=1440x900:95 --page home:desktop=99             # homepage stricter
     python3 scripts/viewports.py init --set tablet=1024x1366:85 --set mobile=390x844:80            # other sizes
     ```
     If the user changes a target later, edit the number in `recon/viewports.json`; finished views that miss the new target are queued again by themselves. A changed size needs the live pages captured again: `scripts/capture_all.sh --bp tablet`. **This question is not optional:** every script stops until `recon/viewports.json` exists, and running `init` without an answer is guessing for the user.
   - **Component library (Canvas).** "Use the Acquia Source Component Library (https://github.com/flavoflav/source-components) as the base? It installs 65 primitives into `src/components` so the work is restyling, not deriving." Record in `recon/component-library.json`.
6. **Source MCP gate (remote = source).** The Source MCP server's tools are named `create_media`, `create_canvas_page`, `batch_add_components_to_page`, `publish_canvas_page`, `create_menu`, `create_menu_item`, `publish_auto_saves`, `list_entities`, and for Step 4c `create_content_type`, `batch_add_fields_to_content_type`, `batch_create_nodes`; the `mcp__<server>__` prefix is assigned by the harness and varies, so match on the bare name. If they are absent, stop and ask the user to connect the server; do not go past Step 3 without it. **Verify the binding:** `list_entities(entity_type="node", limit=1)` and check `canonicalUrl` matches the site the user is working on; if not, the session is bound to a sibling install and the user must re-auth before any write (re-auth is a harness action you cannot trigger). **Multilingual:** also check that each language is enabled on Source for translation ([references/translation.md](references/translation.md), "Before anything is loaded"); if not, ask the user to turn it on before Step 4b.
7. **Library install (if yes).** `npx drupal-source-components` in the project root. Verify: `ls src/components | wc -l` reports the library count, `src/global.css` carries the four ramps (white, black, gray, primary). `npm run code:fix && npx canvas validate` must pass as installed. Write `recon/library-index.json` (one entry per component: `machineName`, family, slots, purpose from its `component.yml`) — Step 2 joins the catalog against it. Commit as its own checkpoint. Downstream: catalog entries gain a `Base:` line; tokens are translated onto the library ramps (set `data-theme="light"` first if the site is light; the library ships dark); library components are **restyled in place**, never forked; unused ones are removed before push.

---

## Live-site etiquette (applies to every request to the site being copied)

One run crawled a WordPress site at 5 requests at a time; its firewall dropped the IP for the rest of the session. The scripts now prevent that, so use them for every live request and never write a parallel fetch loop against the source site.

- **Page loads** go through `scripts/live.sh`: one session by default, about 5 seconds apart across all sessions. `LIVE_DELAY` changes the spacing. `sitemap.py` paces its own requests a second apart.
- **A refusal stops the run.** A 429, a 503, a 403 that also hits the home page, or no answer to a page load after one retry writes `recon/.live-blocked` and exits **75**. The live scripts then refuse to start for 30 minutes (`LIVE_COOLDOWN`). Tell the user, ask them to get the IP allowlisted, and continue with `scripts/capture_all.sh --resume`. Do not retry in a loop or switch network to get around it.
- **A single page that is gone or closed does not stop the run.** `capture.sh` exits **44** for a 404/410 and **43** for a 401, or a 403 while the home page still loads.
- **Downloads** (fonts, media) use `python3 scripts/fetch_list.py <list> -d <dir>`: aria2c list format, one file at a time, files already there are skipped, same stop rule.
- **Content-type pages and a live site's own translations** (Steps 4c and 4d) are dumped with `scripts/dump_bundle.sh <bundle> <urls-file>`: same spacing, same stop rule, same cooldown, and running it again resumes. It is the longest crawl in the skill, so never write a separate crawler for it.
- **`SITECOPY_FAST=1`** removes the delays. Only when the user confirms they own the site or the IP is allowlisted.
- Build-side captures (`--wb`, `--harness`) are local and are not slowed down.

---

## Step 1 — Capture

Nothing here is a model task except reviewing `nav.json`. Run the scripts; read what they print.

### 1a — Navigation (main + footer), first

Load `agent-browser` now. Then:

```bash
scripts/nav_capture.sh <home-url>
```

It applies the capture contract, extracts every header nav root, **hovers each root that has a panel and re-reads the panel's links while open** (megamenu children are often populated only on hover), screenshots default / each panel / scrolled / footer / mobile closed / mobile open into `recon/screens/`, and writes `recon/nav.json` and `recon/footer-nav.json` with `menuMachineName` `main-nav` / `footer-nav`. Both become Drupal menus on Source (Step 4b) and the specs for the `navigation` and `footer` components (Step 5). **A `nav.json` or `footer-nav.json` that was supplied or edited by hand is kept**; the new capture lands in `nav.captured.json` / `footer-nav.captured.json` for comparison, and `--force` replaces it after a backup. **Review `nav.json` against the `_nav-*.png` screenshots**: the heuristics find roots, panels and footer columns; you confirm `kind` (link / dropdown / megamenu), column headings, the CTA and the locale switcher. Fix by hand with `jq`; the file is the seed for real menus, so it must be right. Legal, social and newsletter items are footer chrome, not menu children.

### 1b — Pages

`recon/pages.json` already exists from Step 0.5 (sitemap) — re-run `scripts/sitemap.py` now if it fell back to `nav.json` (it replaces its own output, never a supplied or edited file). Cap at 12 pages for the visual clone (`--all` for a full crawl); content-type bundles are captured in Step 4c, not here. Each entry carries a `group` for parallel capture.

### 1c — Everything else, in one paced pass

```bash
scripts/capture_all.sh            # --resume after a stop
```

One paced `agent-browser` session on the live site (three for the build side), every page at **every viewport in `recon/viewports.json`** (desktop, then tablet, then mobile), each through `scripts/capture.sh`: scrollbar hidden and viewport = target at DPR 1, chat widgets and overlay chrome stripped, animations frozen, carousels pinned, fonts loaded, scroll-through then back to top, `clientWidth` asserted, spec extracted **in the same DOM state** as the screenshot, screenshot cropped to target. Per page it writes `recon/spec/<slug>.<bp>.json` (the structural spec), `recon/raw/<slug>.json` (images, background images, hero poster, root custom properties, copy, band geometry), `recon/html/<slug>.html` (post-hydration DOM for bs4), `recon/render/<slug>.<bp>.json` (render assertions + loaded fonts) and `recon/screens/<bp>/<slug>.png`. A `PENDING_IMAGES` warning on a live page means its reference has empty frames: capture that page again (`scripts/capture.sh re <slug> <url> <viewport>`) before anything is scored against it. It ends by running `spec_verify.py` on every desktop spec; **a partial spec is the most expensive failure in this skill** because nothing downstream can detect it, so a failed gate stops the run. Pages that return 404/410 are reported as `DEAD` and listed in `recon/dead-pages.txt`; pages behind a login or forbidden are `OFF LIMITS`: remove both from `pages.json`. Any other view that fails fails the gate. A build view that fails under parallel load is retried twice, one at a time, and `capture_all.sh` exits 1 if it still fails. Never re-fetch a page with raw HTTP for analysis: that returns the pre-hydration shell.

Tuning build captures on a big site (2 vs 3 sessions, `networkidle` vs `load`) is measured with `hyperfine`, not eyeballed; never benchmark against the live site. Add `--review` to a `capture.sh` call to also take a DPR-2 capture into `recon/screens/review/` for the eye; it is never fed to the scorer.

### 1.5 — Derive everything from the capture (one command)

Read [references/step-1-structural-spec.md](references/step-1-structural-spec.md) once, then:

```bash
scripts/recon_derive.sh <home-url>
```

It extracts fonts, `@font-face` sources, breakpoints and stylesheets; fetches and self-hosts every font file it can into `public/fonts/` and **records the ones it cannot as known ceilings** in `recon/parity.json` (Typekit, licensed CDN, `local()` only) — tell the user now, not on diff pass four; runs `tokens_histogram.py` (measured tokens with counts), `fingerprint.py` (structural component proposal), `classify.py` (the census, Step 2.0), and `ceiling.sh` on the first page (live captured twice under the identical contract and scored against itself, with the ink polarity pinned for the whole run). Read the console summaries. **`TARGET LOWERED` means the number the user asked for is unreachable on this site; tell them the number in force before anything is built.** Verify: every page has both spec files, `vipsheader -f width` on a desktop screenshot prints `1440`. Commit: `wip: site-copy capture`.

---

## Step 2.0 — Read the census

`recon_derive.sh` already ran `scripts/classify.py` (re-run it with `--label <class-prefix>` when the CMS stamps a block-type class you want as a human-readable label; grouping stays structural). Per-page decomposition alone misses what repeats *across* pages and what differs in the chrome; on one run this step took the second batch from 17 to 8.4 passes per page. `recon/census.json` carries four load-bearing answers — the first two drive decisions whenever the run covers more than 3 pages:

1. **Page families, clustered on measured header and footer heights**, never on class names. One site served two headers and two footers under one shared footer class name; trusting the class shipped the wrong footer and added +576px desktop, +47% of page height, to every page of the second family. Each family becomes one page template (Step 6); the largest is the default.
2. **Band census** — every content block across all pages, typed by structural fingerprint (class-agnostic, so a Tailwind build and a Drupal theme census the same way), with counts and page lists. This is the shared component catalogue: **build one component per band type before any page is built** (the component wave), so page agents assemble from proven parts instead of re-deriving them.
3. **Renders-nothing list** — band types that are 0px tall on live must not become a node.
4. **Heroes from `<picture><source srcset>`** per breakpoint, plus a `HERO TRAP` warning when the runtime `img.src` differs from the desktop source (Step 4).

Identify third-party embeds (calendars, social timelines, maps, video walls) now; they become `hold_height` entries in the band map below.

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
- **Spec (tablet 768):** 2-col grid kept, gap 32 · h1 44/52 · rest as desktop
- **Spec (mobile 375):** section pad 64/20/64/20 · 1 col gap 32 · h1 36/44 · image full-width 4:3
- **Notes:** image is decorative when alignment=centered
```

The three **Spec** lines are mandatory (tablet may list only what differs from desktop, and says where each layout switches: read the site's media and container queries, because a build that switched at 1024 where live switched at 864 was wrong on nine pages); every number is read from `recon/spec/<slug>.<bp>.json` at the instance's section index and the type roles are the names given in Step 3. The props sketch is derived from the Spec lines, not written first. **A `Base:` line matches by structure, not look**: a library component with the right slots and skeleton is the base even when its colours and spacing are wrong, because those are fixed in CSS in Step 5.

Write the same catalog to `recon/catalog.json`: `{"heroBanner": {"class": "common", "pages": [...], "regions": {"home": [0, 720], ...}}}`. `pages` lists where it is used; `regions` is the y-span per page copied from the instance's `y0/y1` in `catalog-proposal.json`. `name_bands.py` joins dirty bands against it, so it is load-bearing.

On sites with **stable semantic classes** (a Drupal theme, hand-written CSS) `python3 scripts/decompose_signatures.py` gives a second opinion from `recon/html/*.html`; skip it on Tailwind, CSS Modules or styled-components sites where every element has a unique class set. `fingerprint.py` under-resolves on deeply nested CMS markup (5–6 groups for a 16-component site on one run), so on that markup the screenshots do more of the reconciling.

Sanity: > 15 components for a normal marketing site is over-split; two names that could describe one thing merge; two proposal groups differing by one optional child merge; an entry without Spec lines read from `recon/spec/` is not finished.

### The band map — `recon/bands.json` (the catalog, keyed the way pages are built)

Now that components have names, map every census band type to one of them: `{"<bandKey>": {"component", "variant", "props": <canonical skeleton>, "slots", "provenBy": null}}` plus `gapRecipes` and `spacerSteps` derived from the census gap histogram, and a `hold_height` entry per third-party embed with its measured heights per breakpoint. `provenBy` is filled in Step 6 with the first build script that ships the band working. `scripts/bands.py` consumes the map (`band()`, `gap()` that raises on an unknown gap instead of guessing, `lift()` for HTML→prose with one attribute policy, `hold_height()`). **Two pages with the same live band type produce the same node shape: one band key, N content sets, never N designs.** This file is what lets several page agents build from one catalogue instead of re-deriving it.

---

## Step 3 — Name the measured tokens

`recon/tokens.json` exists with a usage count on every value. This step **names** entries and translates them into the Workbench token files per `canvas-styling-conventions`; it does not invent values.

- **Type roles** from the `examples` map: `display`, `h1`, `h2`, `h3`, `body-lg`, `body`, `small`, `eyebrow`, `button`. A combination used once or twice is a per-component override.
- **Spacing scale** = the double-digit-count values. Do not round; a 56px rhythm is 56. **The spacer component's steps come from the `bandGaps` histogram** (measured inter-band gaps), not from a design-system scale: a 16/32/64/96/128 scale rounded a 60px CMS rhythm to 64 and drifted 44px into the footer on an 11-spacer page.
- **Containers** from the top `containers` entry; Workbench breakpoints from the top two or three `recon/breakpoints.json` conditions so responsive behaviour flips at the same widths.
- **Colours**: backgrounds are area-weighted, so the band colours outrank a hundred badge tints. Name those; low-weight tints are component overrides.
- **Fonts**: every family in `recon/fonts.json` self-hosted from `public/fonts/` with matching `@font-face` weights, or a recorded ceiling. **The font `@import` is the first line of `global.css`** — CSS drops any `@import` that follows a non-import at-rule, and Tailwind 4's `@plugin` is one. Verify with `document.fonts` in the preview, not by reading the file.

Write `recon/tokens-named.json`; leave the histogram untouched so counts stay auditable. Every component consumes tokens. **No hardcoded hex, px or rem in any component**: a raw value with a real count in the histogram is a missing token; a one-off is a commented override naming the live element.

**Two consumption rules, or the tokens silently vanish.** `cn()` is tailwind-merge and it classifies any unrecognised `text-<word>` as a colour, so `cn('text-body', 'text-primary-500')` drops one of the pair, silently, in both directions; three builders hit this independently.
1. Consume a size token as `text-[length:var(--text-x)]` with an explicit `leading-[var(--text-x--line-height)]`, never as `text-x`.
2. Never give a colour token and a size token the same name (`--color-banner` and `--text-banner` both emit `text-banner`; the colour wins).

### Typography: one `prose` rule set, plugin if the host resolves it, hand-written if not

All flowing rich text renders under one `.prose` rule set; never hand-roll per-band paragraph/heading/list spacing. Prefer `@tailwindcss/typography`: install it, register it in `global.css` after the font import (`@import "tailwindcss"; @plugin "@tailwindcss/typography";`), **then test that it emitted anything**:

```bash
agent-browser --session t eval '[...document.styleSheets].flatMap(s=>{try{return[...s.cssRules]}catch{return[]}}).filter(r=>/\.prose/.test(r.selectorText||"")).length'
```

Run it against the rendered preview (inside the iframe when the harness has one). **Zero means the host does not resolve project plugins** — Workbench (the Nebula dev server) builds the global stylesheet through its own Tailwind instance and this was verified at zero rules with both `@plugin` quoting styles — so uninstall it and hand-write `.prose` in `global.css` from the measured type roles. Either way, tune to the Step 3 tokens so a bare `prose` block matches live, apply `prose` (usually `prose max-w-none`) to every article body and every `dangerouslySetInnerHTML` block, and **verify every declaration against live** with `python3 scripts/prose_verify.py <slug>` on a prose-heavy page once the build side is captured: it compares the most common computed value per text role (p, li, h2, h3, a, img) on both sides and prints each mismatch. A hand-written `.prose` shipped five wrong values on one run, each compounding down the page. **When live computes `normal`, ship `normal`** — a line-height measured from one link-bearing row was wrong for every plain row.

With the plugin, **reset the three defaults that reliably fight measured values** (20–40 points per prose page on a verified run):

```
prose-p:mt-0        /* plugin ships p{margin-top:1.25em}=20px; wins the collapse against a measured 16px and compounds +4px per paragraph */
prose-li:pl-0       /* plugin ships li{padding-left:.375em}; narrows the measure enough to re-wrap long items, changing page height */
[--tw-prose-bullets:var(--color-ink)]   /* default marker grey registers as no ink */
```

Set them as utilities, never `!important`, so real inline styles in the source body still win. Diagnostic: a prose page whose height delta is positive and grows with paragraph count is the plugin's margins, not your spacing. Short UI strings (buttons, nav items, badges) are not prose.

### Preflight is not the live baseline

Live renders on UA defaults; the build renders on Tailwind preflight. **Deleting a rule does not bring the UA default back** — preflight has already zeroed it. When live relies on a UA default, restate the UA value explicitly. The three known collisions:

| preflight rule | what it did on a real run | restate as |
|---|---|---|
| `ol, ul { margin: 0; padding: 0 }` | a list lost its indent, four entries re-wrapped, page grew | `ul, ol { padding-left: 40px; margin: 1em 0 }` (or the measured values) |
| `img { max-width: 100% }` | would have scaled prose images live renders at intrinsic size, ~1000px on one mobile page | `.prose img { max-width: none }` where live does |
| `* { border-style: solid }` (0 width) | made every div a non-wrapper to the spec extractor: phantom `EXTRA` nodes in every conformance run | fixed in `spec_extract.js` (it now keys on border width); still put `border-none` on structural wrappers you add |

---

## Step 4 — Images: scan, download, validate, convert, upload

**Scan → `fetch_list.py` → `exiftool` → `vips` → Source MCP `create_media`. No CLI media commands. Remote `workbench-only`: stop after the convert step; the local files under `public/media/` are what Workbench serves.**

`canvas reconcile-media` is only for a run without Source MCP: it uploads an image once per page that uses it and fails on some at every run ([references/push-pages.md](references/push-pages.md)).

1. **Scan.** Consolidate `recon/raw/*.json` (`imgs`, `bgImgs`, `heroPoster`) into `recon/media.json`: `[{"src","alt","w","h","pages":[…],"role":"hero|content|icon|logo|bg|misc"}]`, deduped by basename. **For any `<img>` inside a `<picture>`, the runtime `img.src` is the wrong source**: at a mobile-ish viewport or before layout settles it resolves to the mobile crop (100% wrong-hero rate on one run, 768×1280 portrait for a 1366×348 banner). Take hero candidates from `recon/census.json` `pages[].heroes` (the `<source srcset>` per breakpoint, written by `recon_derive.sh`), keep **both** derivatives as separate props (`imageDesktop`, `imageMobile`), and **pin derivative names** so scan order cannot hand the bare stem to the wrong raster (`<stem>--desktop.jpg`, `<stem>--mobile.jpg`).
2. **Download** in one paced run: build `recon/media-urls.txt` (URL line + `  out=<role>/<basename>` line) from `media.json`, then `python3 scripts/fetch_list.py recon/media-urls.txt -d public/media`. Re-run it to resume.
3. **Validate**: `exiftool -FileType -ImageWidth -ImageHeight -T -r public/media/ > recon/media-validation.tsv`. `HTML`/`TXT`/`-` = failed download → `validated: false`, listed in `recon/missing-images.md`. Format ≠ extension → convert. **Before any hero prop is written, assert its aspect**: a portrait file (`ImageHeight > ImageWidth`) on a desktop banner is the wrong derivative; fail, do not build.
4. **Convert** with `vips`: `vips copy logo.svg logo.png` (Source rejects SVG), `vips copy hero.webp hero.jpg[Q=85]` (many media:image bundles accept only jpg/png/gif). Re-run exiftool after converting.
5. **Upload (Source only).** Per validated file: `create_media(bundle:"image", name, filename, metadata:{alt})` → `{target_id, upload_url}`; `curl -X PUT "<upload_url>" -H "Content-Type: application/octet-stream" --data-binary @<file>` → 2xx. Collect 15–20 `create_media` results, then 10-way parallel PUTs. Write `recon/media-target-ids.json` keyed by **both** original URL and local path **after every batch** — tokens expire after ~15 minutes and you must resume without replaying. Spot-check 3–5 MIDs with `list_entities`; uploaded count must equal validated count.

**Videos.** The capture clips every `<video>` away on both sides, so put the poster or fallback image behind it in the build. agent-browser already read the resolved `currentSrc` / manifest URL in Step 1 (never point `yt-dlp` at a page URL); `yt-dlp -o 'public/media/video/%(title)s.%(ext)s' '<url>'`; `ffprobe -v quiet -print_json -show_format -show_streams` for the bundle decision; `ffmpeg -ss 1 -i <file> -frames:v 1 <poster>.jpg` only when the page declared no poster. Posters go through the same validate → upload path.

### Where each image form is used (this table is the whole rule)

| Where | Form | Why |
|---|---|---|
| `pages/*.json`, `page-templates/*.json`, `mocks.json` | `{"src": "/media/<role>/<file>", "alt", "width", "height"}` — local path, object form | `canvas validate` rejects a bare MID on an image prop; Workbench serves `public/` once linked (Step 6.5) |
| `component.yml` `examples` for image props | a fully-qualified URL at the real aspect (`https://placehold.co/1200x800`) or omitted | Canvas's own lint requires a full URL there; remember Step 5's `examples` rule |
| Page push (Step 8) | the local form stays; `stage_pages.py` adds `_provenance: {"<prop>": {"target_id": 371}}` to the staged copy | the CLI sends the media id from there; without it the image arrives empty |
| Source MCP page assembly (older CLI) | **scalar MID integer** (`backgroundImage: 371`) looked up in `recon/media-target-ids.json`; in `set_page_variant_layout` it is `{"target_id": 371}` | Source resolves it to the full media reference |
| Node fields (Step 4c) | `{"target_id": <mid>}` | entity reference |

No `https://` CDN URLs and no `data:` URIs in page or page template JSON: `grep -rE '"src": *"(https?:|data:)' pages/ page-templates/` must print nothing.

---

## Step 4b — Menus on Source (main + footer) via MCP, before the components that consume them

**Remote = source: mandatory. Remote = workbench-only: skip the MCP calls, but the components still take `menuMachineName` and fall back to `itemsJson` / `FALLBACK_LINKS` so they work when a menu exists.** If the menus don't exist when a page first renders, the JSON:API call returns empty and the component falls through to its placeholder, destroying parity for the whole diff loop. Reference: `acquia-source-navigation-menus`.

1. **Create the menus** from `menuMachineName` in `recon/nav.json` and `recon/footer-nav.json`: `create_menu(id="main-nav", label="Main Navigation")`, `create_menu(id="footer-nav", label="Footer Navigation")`. Lowercase, ≤ 32 chars, and not `main`/`footer` (reserved on many installs).
2. **Create the page shells first, then link to the entity.** `internal:/path` stores the *alias*; when an editor changes the alias the menu link breaks or points at a stale path, because it was never bound to the entity. So for every in-build page, create an empty shell now (Step 8 fills it): `stage_pages.py shells`, the push it prints, `stage_pages.py collect` ([references/push-pages.md](references/push-pages.md); with a CLI older than 0.26, `create_canvas_page(title, path)`). Record `{slug, entity_type, id, uuid}` in `recon/source-pages.json`, and link with **`entity:<entity_type>/<id>`** (`entity:node/<nid>` for content-type nodes, `entity:canvas_page/<id>` for Canvas pages). Drupal then resolves through the alias system at render time and inherits redirects. Use `internal:/path` **only** for targets with no entity in this build, `route:<nolink>` for panel parents without a destination, `https://…` for external.
3. **Top-level items**: `create_menu_item(menu_name, title, link, weight, expanded=true)` for each `nav.json.items[]` and each footer column heading. Capture each returned `uuid`.
4. **Children**: same call with `parent="menu_link_content:<parent-uuid>"`, `weight` increasing in source order.
5. **Publish**: new items are draft auto-saves. `ReadMcpResourceTool(uri="canvas://auto-saves")` → `[{autosave_key, data_hash}]` → one `publish_auto_saves(autosaves=[…])`. If the server reports no resource support, publish from the Drupal UI (Structure → Menus) and note it in the report.
6. **Persist** `recon/menus.json` (title, uuid, id, children per menu).

Verify before Step 5: every menu item that targets a page in this build is an `entity:` link (zero alias-form links to in-build pages), every top-level item and child is published, and `<source-host>/api/menu_items/main-nav` (the prefix varies by site, `/api/` and `/jsonapi/` have both been seen, so read it from `drupalSettings.canvasData.v0.jsonapiSettings.apiPrefix`) returns a populated linkset.

---

## Step 4c — Content types (only the bundles the user opted into)

Repeatable list content (blog posts, case studies, products, team bios) becomes Drupal content types so editors manage instances and one content template renders every node. One-off pages stay in `pages/*.json`. The user decided which in Step 0.5; `recon/content-types.json` is the source of truth.

Per bundle: (1) field list from 2–3 example pages; (2) `create_content_type` + one `batch_add_fields_to_content_type` (workflow ID is install-specific — read `/admin/config/workflow/workflows`); (3) two-stage scrape: `scripts/dump_bundle.sh <bundle> <urls-file>` dumps the resolved HTML (paced by `live.sh`, resumable), then `scripts/extract_<bundle>.py` (bs4, offline, re-runnable; start from `scripts/extract_blog.py`) extracts `{title, subtitle, hero, author, publishedDate, bodyHtml, inlineImages}`; (4) heroes to jpg → `create_media` → PUT, MID map saved per batch; (5) `batch_create_nodes` in chunks of ~8 with `path.alias`; (6) the node page as parts (`post_header`, `rich_text`, `post_list`) whose fields are **bound to props, never fetched by `slug`**: text fetched in the browser is missing from the served HTML; only `post_list` fetches, through `src/lib/content.js` (`include=<field>.media_image`, only the fields a card shows, `links.next` past 50 rows, `langCode`); (7) the content template that binds them, expressions copied from `npx canvas agents-context content-templates` (try the CLI push once, else the admin UI); (8) `python3 scripts/content_api_check.py --site <source-public-url> --bundle <bundle> --expected <n>` exits 0: it reads the site as a visitor.

Workflow and decisions: [references/step-4c-content-types.md](references/step-4c-content-types.md). Code and failure log: [references/content-type-migration.md](references/content-type-migration.md). Read the workflow file before starting.

Create rich-text values with the `canvas_html_block` format where the field allows it: other formats can print the HTML tags on Source, and a multilingual copy cannot repair this after translating.

---

## Step 4d — Translate the incoming content (multilingual only)

Skip when `recon/languages.json` says `multilingual: false`; if the file is missing, the Step 0.5 language question was never asked, so ask it. Read [references/translation.md](references/translation.md).

Translation is part of the content migration, not an afterthought: every batch of content that comes in is translated before the migration counts as done.

1. `recon/i18n/<code>/STYLE.md`: tone, typography, names that stay, glossary.
2. For a `live` language, harvest the site's own translated pages first, with `scripts/dump_bundle.sh i18n/<code>/<bundle> <urls-file>` (paired by `hreflang`, paced like any live request).
3. Translate everything else that was harvested (node records, page copy for Step 6, menu labels, media names and alt text) into `recon/i18n/<code>/tm.json` (`original → translation`). Chunks can go to parallel agents; live requests stay single-file.
4. Once the originals are on Source, published and in their final text format, load the **node, media and menu** translations with `scripts/translate_forms.js`: dry run, publish one and read it, then the rest, one write at a time.
5. `python3 scripts/i18n_check.py --site <source-public-url> --bundles <bundles> --kinds node,media,menu` must exit 0.

Page and page template translations are loaded in Step 8, after those exist on Source. Without content types, items 1–3 still apply to page copy and menus.

---

## Step 5 — Build components as primitives

Order: **navigation → footer → other common → shared → unique.** Library-based entries are restyled in place from their `Base:` line (classes, variants, spacing, type; prop and slot contracts untouched); `new` entries are authored per `canvas-component-definition` and `canvas-component-metadata` (and `nebula-component-creation`, this directory's convention).

### Architecture contract (what "clean" means here)

- **One folder per component**: `src/components/<machineName>/component.yml` + `index.jsx`, nothing else shared by import except `src/lib/` helpers. One component per census band type; a look-alike is a **variant** (`variant` enum prop mapped through CVA), never a second component.
- **Content via props, structure via slots.** Repeatable children (cards, columns, list items) are a parent slot plus a child component, so editors add and reorder them in Canvas. Single images are Canvas image-schema objects. No hardcoded copy, no `examples` on content-carrying props.
- **Design via tokens only.** Every colour, size, spacing and radius resolves to a `global.css` token from Step 3; a one-off value carries a comment naming the live element it came from.
- **Fetching is confined** to the navigation and footer (menus by `menuMachineName`) and to content-type **list** components (Step 4c). A node page gets its own content as bound props. Every other component is pure render.
- **Language-aware (multilingual only).** Component-written words go through `t()`, internal links through `localHref()`, dates through `formatDate()`, and JSON:API requests, menus included, ask for the language (`src/lib/i18n.js`, [references/translation.md](references/translation.md); on a one-language site the file exists with `CODES = []`). The navigation has a language switcher. Retrofitting this means editing every component again.
- **Built from its Spec lines**, not the screenshot (look at the screenshot to understand the design, read the spec to build it). Responsive behaviour comes from the mobile spec and the measured breakpoints, not guesses.
- **Every gate below runs per component before it is used on a page.** A component bug caught here is one file; caught in Step 7 it is every consuming page.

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

### Component gate (per component, before it is used anywhere else)

**One component, one page, desktop.** Gate each component on the one page that shows most of its variants, not on every page that uses it. On a six-agent run each agent re-captured seven to nine whole pages at two widths after every edit; those loops took three to five minutes each and were the slowest thing in the build. A component bug found in Step 7 has already replicated into every consuming page.

Put the component on that page with the **same props as the live instance** (real copy, real images): write `scripts/build_<slug>.py` for the gate page now, with the bands built so far, and let Step 6 finish it. Do the Step 6.5 harness pre-flight before the first gate, because the gate reads `previewUrl` from `recon/project.json` and an unlinked `public/` scores as missing images. Then:

```bash
python3 scripts/component_gate.py <component> <slug>     # --section N while recon/catalog.json has no y-span for it on that page
```

It captures the page into `recon/gate/<component>/` (a folder of its own, so it never collides with a page capture or another agent's gate), pairs the live section with the build section, runs `spec_conform.py` on that pair at 2px, cuts both bands by their measured rects, scores them with **the** scorer and the blank control, and appends the result to `recon/components.json`. `PASS` = conformance clean, parity ≥ 90, and ≥ 10 over the blank floor. Never crop and score a component by hand: fixed `/tmp` names collide between agents, and a reused screenshot name once scored a false 100.

On `FAIL` the printed findings **are** the fix list, shallowest first (`MISSING`/`EXTRA`, then `SIZE`, then `BOX`/`TYPE`/`LAYOUT`/`COLOR`); fix the top one and run it again. A parity miss with clean conformance is something the spec cannot see (a background, a pseudo-element, an image crop): open `recon/gate/<component>/sbs.png`. Read the line it prints: if it paired the wrong build section, pass `--wb-section M`. Write the tablet and mobile rules from their Spec lines now, but gate on desktop only; the second pass of Step 7 checks the other sizes.

A difference you keep on purpose, or a part with no band of its own (`site_main`, `placeholder`): `python3 scripts/component_gate.py accept <component> "why"`, with the same reason in the catalog entry's Notes so Step 7 does not rediscover it. Child components placed in a gated component's slots are covered by its gate. `python3 scripts/component_gate.py status` lists what is left and exits 0 when nothing is.

### Navigation component (required, and exactly one)

**One `navigation` component and at most one presentational child. Utility strip, sub-nav, section band, mega menu, mobile drawer: variants or data shapes inside it, never sibling components.** This overrides the decomposition skills (Step 0). Gate, before Step 6:

```bash
[ "$(ls src/components | grep -ciE 'nav|menu|header')" -le 2 ] || echo "FAIL: navigation is decomposed - fold it back into one component"
```

Own folder, wired to the `main-nav` menu by `menuMachineName` (primary), then `itemsJson` (extra megamenu structure the Drupal model cannot carry), then `FALLBACK_LINKS` (never a blank preview). **Links resolve through one seam, `resolveHref(item, env)`**: on Source the menu item already carries the entity-bound URL; in Workbench a live href is mapped to the local page path through `recon/navmap.json` (written by `scripts/path_contract.py`) and anything not in the build keeps pointing at the live site. Switching environments must never require a component rewrite. Must cover: logo, top-level items with `kind: link | dropdown | megamenu`, hover-open panels with hover intent (click on touch, `Escape` and outside click close), multi-column megamenus, sticky/scroll transition per `nav.json`, mobile drawer with accordion sections, keyboard navigation, ARIA (`aria-haspopup`, `aria-expanded`, `aria-current`; no `role="menubar"` on `<nav>`).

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
import { sortMenu } from 'drupal-canvas';
import { useJsonApiClient } from 'drupal-canvas/react'; // 0.7.1+; must be imported here, not in src/lib
import { language, PRIMARY } from '@/lib/i18n';         // CODES = [] on a one-language site

const Navigation = ({ menuMachineName, itemsJson }) => {
  const machineName = (menuMachineName || '').trim();
  const client = useJsonApiClient();
  const lang = language();
  const { data, error } = useSWR(client && machineName ? ['menu_items', machineName, lang] : null, ([t, id]) =>
    client.getResource(t, id, lang === PRIMARY ? undefined : { queryString: `langCode=${lang}&includeFallback=1` }));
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

## Step 6 — Assemble page templates and pages

Generate specs with `scripts/pagelib.py`, never by hand: `node(component, props, slots)` + `emit()` produce an `elements` map in the **required order — a parent must precede every child it references from a slot**, or validation fails with `references unknown or out-of-order parent`. `img(src, alt, w, h)` yields the local object form from `recon/media.json`; `write_page()` / `write_page_template()` serialise.

1. **Page templates first.** `scripts/build_chrome.py` writes `page-templates/default.json` with `write_page_template()`: `navigation` (`menuMachineName: "main-nav"`), `site_main` (a `<main>` whose slot holds `page_content()`, exactly once), `footer` (`menuMachineName: "footer-nav"`, chrome props). Workbench draws it around every page; page JSON contains **only** main content. **Census found >1 family:** one template per family, the largest as default, and the other pages name theirs with `write_page(…, page_variant="<id>")`. Never inline chrome into page specs. A project on CLI 0.23 or older uses `regions/` instead. Format, rules and both cases: [references/page-templates.md](references/page-templates.md).
2. **Pages** per `canvas-page-definition` (`nebula-workbench-pages` for this directory): **one build script per page**, `scripts/build_<slug>.py`, that imports `bands.py` and emits `pages/<slug>.json` — regenerate, never hand-edit. Bands in live-site order from `recon/bands.json` (fill `provenBy` on first use), real content via props, `itemsJson` only when the megamenu needs structure the Drupal menu cannot represent. Homepage first, then the two most representative pages, then the rest. **Path contract**: the page's `path` is the href the navigation uses for it, verified mechanically.
3. **Third-party embeds** (calendars, social timelines, maps, video walls): never fabricate a substitute — one probed worse than white. `hold_height(desktop, mobile)` emits a `placeholder` component that holds the measured height and draws nothing, keeping every band below it on its live y; record it as a known residual in `recon/diffs/<slug>.md`. Build the `placeholder` component once (an empty div with responsive heights) when the census lists any embed.
4. After every 3 pages: `npx canvas validate && python3 scripts/path_contract.py`, commit by pathspec. `path_contract.py` fails on any page whose declared `path` differs from the nav's href (one run declared `/about-us` against a nav that pointed at `/about`, found after the build) and writes `recon/navmap.json` for the nav's `resolveHref`.

Literal after-the-fact fixes across generated specs use `sd` across `pages/*.json page-templates/*.json`, not `sed`; structural fixes regenerate through the templater.

---

## Step 6.5 — Host-harness pre-flight (once, before the first component gate)

The preview harness is not the site; both of these look like *your* build being wrong.

1. **Assets, by content-type and byte count, never status code.** Canvas Workbench 0.15 does not serve `public/`: run `scripts/link_assets.sh` after every `npm install`, then restart Workbench. An SPA harness answers 200 for every path: `curl -s -o /dev/null -w '%{content_type} %{size_download}\n' <preview-origin>/media/<real-image>` must print `image/jpeg <bytes>`, not `text/html 757`. Fix the static mount before diffing anything.
2. **Preview URL pattern.** Read `document.querySelector('iframe').src` in the Workbench tab for one page. If it is a real URL, record its template in `recon/project.json` as `previewUrl` (e.g. `http://localhost:5176/preview/{slug}`) with `"harness": false` — that is the build side, opened directly. If it is `about:srcdoc`, record the Workbench page URL template with `"harness": true`.
3. **Harness box model.** Workbench injects `style="padding: 1rem"` on `<main>` (sections measure 1408 instead of 1440). `scripts/flatten_iframe.js` neutralises it at capture time. **An artefact the harness adds is removed in the capture, never compensated for in layout or component code** — that hack would ship to production.

---

## Step 7 — Visual diff loop

Machine-first, not machine-only: scripts normalise, score, localise and rank; the model diagnoses root causes, writes fixes, and **looks at the side-by-side once per page view**. Read [references/step-7-measurement.md](references/step-7-measurement.md) before the first pass.

### Before the first pass

The ceiling is already in `recon/parity.json._ceiling` from Step 1.5 (re-run `scripts/ceiling.sh <slug> <live-url>` if the capture contract changed since). If it printed `TARGET LOWERED`, the user has been told which number is really in force; if the fonts list in `parity.json.knownCeilings` is not empty, set per-page ceilings now for the pages those fonts dominate (stopping rules below) instead of discovering them on pass 30.

### Capture both sides, in parallel, then measure in batch

```bash
scripts/diff_pass.sh desktop          # first pass; repeat after each round of fixes until it prints 0 left
scripts/diff_pass.sh tablet,mobile    # second pass, only then
scripts/diff_pass.sh all --all        # once, at the very end: every page at every size
```

One command is one pass. It works out which page views still need work (`next_pages.py`), captures only those from the build, scores them four at a time, rebuilds `recon/ui/dashboard.html`, and prints one line per view: `PASS`, `FAIL` with the gates that failed, `STOP` or `PLATEAU`. **A finished view is not captured or scored again** unless its page spec, a component it uses, or a shared file (`global.css`, `src/lib`, chrome) has changed since. It reads `previewUrl` from `recon/project.json`; set `"harness": false` there when that URL is the preview document itself. `--only <slug,slug>` limits it to a page agent's own pages. Give the user the dashboard path after the first pass.

Do not run a full pass "to be sure" between fixes. On one 13-page run 25 of 26 page views met the bar on the first scored pass, and everything after it raised the average by 0.17.

Nav interaction states (each panel open, mobile drawer, scrolled) are captured with `scripts/nav_capture.sh <preview-home-url> --wb` (writes `recon/screens/wb/_nav-*.png` and `recon/nav.wb.json`, never the live files) and compared **by eye** with the live `_nav-*.png` into `recon/diffs/_nav.md`; they are functional deltas. Do it once in each pass, and again only when `navigation` or `footer` changed.

`measure.sh` per page view: width assertion → layout ledger (`spec_conform.py --sections-only`, first finding names the cascade) → content, text and image gates → crop to the shorter → controls through `parity.sh` with the **ink polarity pinned by `ceiling.sh`** (auto-detect flips between passes when the page mean sits near 128) → score → odiff **mask only** → `diff_bands.py` + `name_bands.py` → two side-by-sides (a 700px overview and a **full-resolution** one under `recon/screens/review/`) → locked ledger append → verdict. A pass whose controls fail records nothing.

### Diagnose in this order, nothing else

0. **Look first**, at a view that failed for a reason the verdict line does not already explain. Open `recon/screens/review/<slug>-<bp>-sbs-full.png` and write two or three sentences in `recon/diffs/<slug>.md` saying what you see, band by band: a missing block, a wrong ground, wrong order, a component that rendered none of its text. The image answers *what* is wrong in one glance; the numbers below answer *by how much*. This is the same one look per view as above, taken early; add to the read-out when the view passes.
1. **Layout ledger** (`recon/layout/<slug>.<bp>.ledger.txt`): clear every section-count and height mismatch, top-most first. A count mismatch is a Step 6 page bug.
2. **Render assertions and content check** (`…render.txt`, `…content.txt`): a wrong band ground, an invisible image, a duplicated asset, a missing font, a prop that never rendered. Pixels cannot see these.
3. **Ink check**: `scripts/ink.py <live.png> <wb.png> <x> <y> <w> <h>` on the top dirty band. A mask of edge-outlined glyphs is an offset, not styling; fix the spacing above the element by the printed delta.
4. **Full `spec_conform.py`** (no `--sections-only`) on the page: named property on a named element, shallowest first. A component-level finding is fixed in the component, not on the page.
5. **Only then** `recon/diffs/<slug>-<bp>-regions.json`, top components first. Write findings to `recon/diffs/<slug>.md`, scoped to the flagged bands; never walk a page top to bottom.

**Fix globally before locally**: a delta in the same component on 3+ pages, or in every section of one page, is a token or `global.css` bug. **Probe before you edit**: inject the candidate CSS at capture time, re-score, report the delta (`practices 81.43 → 99.77 with .prose > p{margin-top:0}`); this is how a component change is justified, especially when another agent owns the file. **Coupled fixes probe together**: two deltas on the same axis can show a regression for a correct fix when probed alone.

### Per pass

1. Apply every functional fix; review with `difft` (`GIT_EXTERNAL_DIFF=difft git diff`) before re-shooting.
2. `git commit -m "wip: site-copy diff pass <n>" -- <owned paths>` — pathspec, never `-A` (Step 0.5).
3. Run `scripts/diff_pass.sh` again for the same viewport. It decides what to re-check.
4. In the second pass, **fix by component, not by page**. List the failing views, find the component they share, fix it once. One statistics band that wrapped differently took three pages to 57, 66 and 71 at tablet while the rest of each page looked the same. A low score there usually means one early shift, not a page full of faults. Check each page before accepting it: live cut a figure off on only one of the three, so wrapping was an improvement there and a real difference on the other two.
5. A second-pass fix can change desktop. The final `all --all` run catches that; if it queues a desktop page, finish it before Step 8.

### Stopping rules (mechanical — `measure.sh` prints them)

- **Ceilings, and accepted differences.** An unobtainable asset (a licensed font with no file, a third-party embed, an unreproducible widget) caps a page; so does a difference you keep on purpose, such as wrapping a figure that live cuts off. Record it the moment it is known, **for the viewport it affects**: `python3 scripts/ledger.py ceiling <slug>@<width> <score> "<why>"` (`<slug>` alone covers every viewport, so use it only for something like a font). `measure.sh` prints `STOP` when a score is within 2 points of the ceiling and every other gate passes; do not run another pass. Remove or change the ceiling and the view is queued again. Copy or images left out on purpose: `ledger.py skip-text`, `ledger.py skip-images`. A deliberate difference also goes in the report. One run spent 36 passes on a homepage capped by a Typekit font, and recorded the cap in prose after the passes were spent.
- **Plateau.** Two consecutive passes each improving by less than 0.5 → `PLATEAU`: stop patching, open the full-resolution side-by-side, name the structural cause (missing block, wrong variant, wrong order, unobtainable asset), fix that or set a ceiling, and write the residual to `recon/diffs/<slug>.md`. Passes 10–13 of one page moved 70.20 → 70.23 → 70.20 → 70.23 with nothing telling the agent to stop.

### One independent review, for what scores cannot see

When both passes are done, run **one** review round with fresh agents: behaviour (keyboard, focus, menus, search, links, video) and code on Source. On one run this round found the only two blockers, a search form that dropped the visitor's words and slots that always count as filled on Source, on pages already scoring 99+. Give reviewers the ledger and tell them not to re-measure pixels. After the fixes, check **those fixes**; do not start a second full round. If the site has important widths between the three viewports, give one reviewer those widths by name.

### Running with a fleet

**Read [references/fleet.md](references/fleet.md) before spawning any agent** — it has the lead's sequence, how to derive roles from the catalog, the `recon/BRIEF.md` template, the agent prompt preamble and the hand-back protocol. The short form:

When more than one agent works the tree, ownership is explicit or work is lost. Copy this table into `recon/BRIEF.md` and fill it in:

| owner | may write |
|---|---|
| chrome agent | `src/components/navigation/**`, `src/components/footer/**`, `src/components/site_main/**`, `page-templates/**`, `scripts/build_chrome.py` |
| components agent | `src/components/<the folders it is told to own>` |
| page agent `<slug>` | `pages/<slug>.json`, `recon/diffs/<slug>*`, `scripts/build_<slug>.py` |
| lead | `src/global.css`, `canvas.config.json`, `recon/bands.json`, `recon/catalog.json`, `recon/BRIEF.md`, `SITE_COPY_REPORT.md` |

Then make the table binding: `python3 scripts/guard.py owners <role> <glob>...` once per role writes `recon/owners.json`. From then on the commit hook refuses any path outside the committing role, every commit is `SITECOPY_ROLE=<role> git commit -m "..." -- <paths>`, and the command hook refuses `git add -A`, `git stash` and `git reset --hard`. `python3 scripts/guard.py owners --clear` when the fleet is done. Agents work from [references/agent-brief.md](references/agent-brief.md), not from this file: it is the part of the skill that is theirs.

Rules: commit only by pathspec; never `checkout`/`reset` a file you do not own; **a page agent that finds a component or global-CSS bug does not fix it** — it records the finding in its hand-back, `recon/handback/<role>.json`, **with a probe result** (inject the candidate CSS at capture time, re-score, report before → after), and the lead reads them all with `python3 scripts/handback.py merge`. The probe is what makes the report actionable: two page agents independently probed the same three wrong `.prose` rules and handed back numbers, which is how a 17-point global fix landed once. **When the lead lands a global fix, it commits and then messages every running agent that scores taken before it are void and must be re-measured.** Give every agent its own scratch folder and session prefix, and spawn all agents in one message after Steps 0.5–4 are done single-agent.

### Anti-patterns that sink the loop

Scoring with anything but `parity.sh` · cropping and scoring a component by hand instead of `component_gate.py` · reporting a score without its controls · capturing at DPR 2 · diffing before the layout ledger · reading the diff image before `spec_conform.py` · discovering in Step 7 that a component was built from the screenshot (a Step 5 failure: fix against its spec, re-run its gates) · gating the re-diff on `src/components/` only · chasing a typography delta whose font is a recorded ceiling · skipping the determinism pass on either side · never opening the side-by-side · marking functional deltas "minor" · building a new component where a variant was missing · fixing the homepage and assuming the rest inherit · skipping mobile or nav-state diffs · claiming a pass the ledger does not support · chasing points past PARITY_TARGET.

---

## Step 8 — Validate, push, report

Commit first: `git commit -m "feat: site-copy complete pre-push" -- <owned paths>` (a single-agent run may stage everything; a fleet never does). Then `npm run code:fix && npx canvas validate` must succeed for every component, page template and page (`nebula-component-validation` for this directory).

### Prepare to push to Source

Workbench-only image paths do not exist on Drupal. **Before pushing components, swap every local `/media/...` address in `src/components/` back to a hosted address.** Check both places:

- `component.yml` prop `examples` (the component preview images).
- `index.jsx` defaults and fallbacks, such as header logos.

Use the image's original source URL, or a `https://placehold.co/<width>x<height>/png` placeholder for a preview example. For an image the component renders by default, use the address of the copy uploaded to Source. This check must print nothing before you push:

```bash
grep -rnE "(^|[\"' (:])/media/" src/components/
```

### Acquia Source (remote = source)

The CLI contract is narrow on purpose.

**Allowed:** `npx canvas push --yes --no-pages --no-content-templates --no-page-templates` (components only: all three are on unless switched off; before CLI 0.24 leave out `--no-page-templates`, and if `canvas.brand-kit.json` exists add `--no-include-brand-kit`) · the same command without `--no-content-templates`, once, only if the user agreed to it in Step 0.5 and `content-templates/` holds nothing but this build's templates · the page push from the folder `scripts/stage_pages.py` prepares, only as described in [references/push-pages.md](references/push-pages.md) · one page template push, only as described in [references/page-templates.md](references/page-templates.md) and only if the user agreed · `npx canvas validate` · `npx canvas agents-context` (reads from Source, writes only `.agents/`) · `npx canvas login`.
**Forbidden:** a plain `canvas push` (it includes pages and page templates, and **deletes every page template on the site that has no local file**) · pushing pages from the project folder (their files have no page ids and no media ids: duplicates and empty images) · `canvas reconcile-media` while Source MCP works · `canvas pull` with uncommitted work (deletes local components, reverts `global.css`).

1. Push components; retry dependency-order failures per `canvas-component-push`. **The push deletes site components that are missing from `src/components/`.** Unless the user said the site is only for this build, run the first push without `--yes` in a terminal that can answer its question and read the Plan: at any `delete` line you did not intend, answer no and ask. So never thin out `src/components/` just before a push; report which library components the pages use and which are new.
2. Menus exist and are published from Step 4b; every image has a MID in `recon/media-target-ids.json` from Step 4.
3. **Page template**, per [references/page-templates.md](references/page-templates.md). One family: read the site's default template with `get_page_variant_layout`, save it to `recon/page-variant-before.json`, ask before replacing anything someone built, then `set_page_variant_layout` and publish. Several families: the templates are created in the Canvas editor or by one agreed push; the page push then gives each page the template it names.
4. **Pages**, per [references/push-pages.md](references/push-pages.md): `python3 scripts/stage_pages.py pages --only <slug>` for one page with many images, the push it prints **without `--yes`**, and a look at it in the Canvas editor; then the rest, `stage_pages.py collect`, and retries one page at a time after looking for orphans on the site. Set videos through MCP, then `publish_canvas_page` for every page and `set_homepage`. With a CLI older than 0.26 or no CLI credentials, assemble the pages through MCP, per the same file.
5. **A later page push goes live at once on published pages, replaces what editors changed, and resets videos.** After the handover, change pages through MCP or Canvas; ask before pushing one again. A components-only push leaves pages alone.
6. `pages/*.json` and `page-templates/*.json` remain the Workbench preview and the local source of truth; site ids stay in `recon/`.
7. **Translations (multilingual only), after everything above is published and no original will change again**: load the Canvas page, page variant and content template translations with `scripts/translate_forms.js` (menus and nodes too if anything was added since Step 4d), run `scripts/i18n_check.py` (all kinds, pages included), then read every page in each language and try the language switcher. A page or prop edited after this needs its translation redone.

A self-hosted Drupal Canvas that is not Acquia Source is outside this skill's push contract; if the user names one, stop and agree the sync commands with them before running any.

If the user did not explicitly ask for a push, stop and ask before any sync command.

### Report

Run `scripts/build_dashboard.py` once more, so the dashboard matches the final ledger, and put the path to `recon/ui/dashboard.html` in the report and in your final message.

Write `SITE_COPY_REPORT.md`. The pages table is **generated from the ledger**, never hand-assembled:

```bash
jq -r '.ceilings as $c | to_entries[] | select(.value | type == "array" and length > 0) | select(.key != "knownCeilings") | .key as $k | .value | group_by(.width)[] | [$k, last.width, last.parity, last.target, last.blank, last.self, last.heightDeltaPct, length, (($c["\($k)@\(last.width)"] // $c[$k]).reason // "")] | @tsv' recon/parity.json
```

Sections: project shape and target · ceiling · pages (parity, blank floor, margin, height delta, passes; every viewport with its target) · components (common / shared / unique; `N from library (restyled) / N new`; `scc --by-file src/components/`; the gate table from `scripts/component_gate.py status`, accepted ones with their reason) · tokens · media (downloaded, uploaded, MIDs) · navigation and menus (items, states resolved, menus published and serving) · content types · languages (per language: items translated, from the live site or machine-translated, left in the original, not reviewed by a native speaker) · pages and page templates on Source (published, uuids on record, videos set, pages that still need their template picked) · pages below PARITY_TARGET with the reason. If any page view is neither `PASS` nor `STOP`, the skill is not done: run `scripts/diff_pass.sh` again, which re-checks only those.

---

## Definition of done

- `recon/project.json` written before any authoring; push contract, screen sizes and match targets confirmed by the user (`recon/viewports.json`).
- Git clean, commits at every batch boundary, nothing uncommitted at any sync command.
- `recon/languages.json` records the user's answer. Multilingual: every node, page, menu link and media item is translated and published, `scripts/i18n_check.py` exits 0, and each page was read in each language.
- `scripts/selftest.sh` passed; ceiling recorded; every page in `recon/pages.json` ends `PASS` or `STOP` at every viewport; `diff_pass.sh all --all` ran last, once.
- *Figma:* `scripts/figma_ref.py status` exits 0; page views with no frame were checked by eye and are listed in the report. The items below about live specs, the census and the ceiling do not apply.
- Every page has a Step 1.5 spec at every viewport; every catalog entry has Spec lines read from it; every component the pages use is `PASS`, `COVERED` or `ACCEPTED` in `recon/components.json` (`scripts/component_gate.py status` exits 0).
- Runs over 3 pages: `recon/census.json` and `recon/bands.json` exist and the component wave preceded page assembly; chrome families were clustered on measurements; the navigation gate (≤ 2 nav components) and `path_contract.py` pass; every page's `recon/diffs/<slug>.md` carries a written read-out of its full-resolution side-by-side; hand-written prose rules pass `prose_verify.py`.
- Navigation implements every interaction the live site has; navigation and footer read `main-nav` / `footer-nav` by `menuMachineName`; chrome lives in `page-templates/`, one per chrome family with one default, and pages contain none of it; on Source it was seen on two pages logged out.
- Every component validates clean; all content prop-driven; all design token-driven with every token traceable to `recon/tokens.json`; no content-carrying `examples`.
- Source: components pushed via the narrow CLI contract; pages pushed from the staged folder, every one with a uuid in `recon/source-pages.json` (`stage_pages.py status` exits 0), published and opened logged out; menus created before components; content-type bundles exist with published nodes, a deployed field-bound content template and a list component each, and `scripts/content_api_check.py` exits 0 for every bundle.
- The report reflects the ledger, including the blank floors and any known ceilings.

---

## Trigger phrases

"Copy [url] into Workbench" · "Recreate [url] in Source" · "Site copy of [url]" · "Rebuild [url] as Source components" · "Clone [url] into Workbench" · "Match [url]'s design in Source" · "Import all blog posts / case studies from [url] into Source" · "Migrate [url]'s content into Drupal content types" · "Turn this Figma design into a Source site" · any request to recreate a live URL's design as Source components or to bring its repeatable content into Drupal content types rendered via SWR.
