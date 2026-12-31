# site-copy

> Copy a live website into Acquia Source Workbench as native components, pages, menus, and media — matched to a measured target you set for desktop, tablet and mobile, with editor-ready CMS wiring.

`site-copy` is a procedural skill for Claude that turns "copy this URL into Source" into a deterministic, eight-step pipeline. The output isn't a snapshot or an export — it's real Source artifacts that an editor can immediately log in and modify.

Three names, three things: **Nebula** is the scaffolding script and the local project directory it creates (site-copy runs from inside it); **Workbench** is that directory's local preview server; **Canvas** is the visual editor inside Source, whose code components and page layouts are what gets built; **Source** is Acquia Source, the remote CMS and the only push target. The skill records two flags in `recon/project.json`: whether the project has `regions/`, and whether the target is Source or Workbench-only.

---

## What it produces

When the skill finishes a clean run on an Acquia Source Canvas project:

**On disk:**

- `recon/` — full reconnaissance archive (per-page JSON, desktop, tablet and mobile screenshots, navigationdesktop and mobile screenshots, navigation interaction-state screenshots, component catalog, design tokens, media manifest, MID mapping, menu mapping, per-page diff files)
- `public/media/` — every downloaded image, validated
- `src/components/<name>/` — every component with `component.yml` and implementation, lint-clean and validated
- `pages/*.json` — Workbench preview specs
- `SITE_COPY_REPORT.md` — per-page parity table, component counts, push log

**On Source:**

- Components pushed and validated
- `main-nav` and `footer-nav` menus created and published, serving via JSON:API
- Canvas pages pushed with the CLI from a staged copy, with components in the right order, images linked to the Source media library, and `menuMachineName` bindings wiring navigation and footer to the live menus
- Published pages, ready to serve

Editors can log in, edit a menu item, swap an image, change body copy, and see it reflected immediately. Nothing is hardcoded into static HTML.

---

## Building from Figma

Give the skill a Figma link instead of a website address:

> Use the site-copy skill and the connected Figma MCP server to turn this Figma design into an Acquia Source site: [your Figma link]. Build it locally first.

The frames take the place of the live screenshots, so the build is scored against the design, and missing text or images still fail. Two things differ from a live site: targets start lower (90 at desktop), because Figma draws text differently from a browser, and screen sizes without a frame are checked by eye. Details are in `references/figma.md`.

---

## Installation

`site-copy` is meant to be run from inside a **Nebula-created local project directory**. The Nebula project scaffolding ships with every dependent Acquia Source authoring skill (`canvas-design-decomposition`, the full `canvas-component-*` suite, `acquia-source-canvas-pages`, the `nebula-*` skills, etc.) already installed — so the only thing you need to add is the three `.skill` bundles from this repo:

```bash
# From inside your Nebula-created project directory
unzip -d ~/.claude/skills/ site-copy.skill
unzip -d ~/.claude/skills/ agent-browser.skill
unzip -d ~/.claude/skills/ local-power-tools.skill

# Verify
ls ~/.claude/skills/site-copy/SKILL.md \
   ~/.claude/skills/agent-browser/SKILL.md \
   ~/.claude/skills/local-power-tools/SKILL.md
```

All three are mandatory. `site-copy` halts at Step 0 if either of the other two is missing.

If you're running outside a Nebula-created directory and Step 0 reports a missing sub-skill, install that skill from the Acquia Source skill library before retrying.

### Install the underlying CLIs

`agent-browser` is a Node binary; `local-power-tools` is a curated set of CLIs and libraries (`ast-grep`, `difft`, `sd`, `comby`, `scc`, `yq`, `shellcheck`, `hyperfine`, `watchexec`, `vips`, `odiff`, `aria2c`, `htmlq`, `exiftool`, `biome`, `beautifulsoup4`). The repo ships a universal installer that handles all of them:

```bash
./local-power-tools-install.sh             # install everything that's missing
./local-power-tools-install.sh --list      # show every tool and its current status
./local-power-tools-install.sh --dry-run   # print the commands without running them
./local-power-tools-install.sh --help      # all flags (--only, --skip, --yes, --no-agent-browser)
```

The installer auto-detects your platform — macOS (Homebrew), Debian/Ubuntu (apt), Fedora/RHEL (dnf), Arch (pacman) — and falls back to `cargo` or `npm` for tools that aren't packaged everywhere. Tools already on `PATH` are skipped. After installing `agent-browser`, it runs `agent-browser install` once to fetch a Chrome-for-Testing build.

#### Full list of what the installer covers

|  # | Tool          | macOS (brew) | Debian/Ubuntu (apt)      | Fedora/RHEL (dnf)      | Arch (pacman)         | Fallback                       |
|---:|---------------|--------------|--------------------------|------------------------|-----------------------|--------------------------------|
|  1 | ast-grep      | ast-grep     | —                        | —                      | ast-grep              | `cargo install ast-grep`       |
|  2 | difft         | difftastic   | difftastic               | difftastic             | difftastic            | `cargo install difftastic`     |
|  3 | sd            | sd           | sd                       | —                      | sd                    | `cargo install sd`             |
|  4 | comby         | comby        | —                        | —                      | —                     | manual binary release          |
|  5 | scc           | scc          | —                        | —                      | scc                   | `go install …/scc/v3@latest`   |
|  6 | yq            | yq           | yq                       | yq                     | go-yq                 | binary release                 |
|  7 | shellcheck    | shellcheck   | shellcheck               | ShellCheck             | shellcheck            | manual                         |
|  8 | hyperfine     | hyperfine    | hyperfine                | hyperfine              | hyperfine             | `cargo install hyperfine`      |
|  9 | watchexec     | watchexec    | watchexec                | —                      | watchexec             | `cargo install watchexec-cli`  |
| 10 | vips          | vips         | libvips-tools            | vips-tools             | libvips               | manual                         |
| 11 | ffmpeg        | ffmpeg       | ffmpeg                   | ffmpeg                 | ffmpeg                | manual                         |
| 12 | odiff         | odiff-bin    | —                        | —                      | —                     | `npm i -g odiff-bin`           |
| 13 | aria2c        | aria2        | aria2                    | aria2                  | aria2                 | manual                         |
| 14 | yt-dlp        | yt-dlp       | yt-dlp                   | yt-dlp                 | yt-dlp                | binary release                 |
| 15 | htmlq         | htmlq        | —                        | —                      | —                     | `cargo install htmlq`          |
| 16 | exiftool      | exiftool     | libimage-exiftool-perl   | perl-Image-ExifTool    | perl-image-exiftool   | manual                         |
| 17 | biome         | biome        | —                        | —                      | —                     | `npm i -g @biomejs/biome`      |
| 18 | bs4 (beautifulsoup4) | —     | python3-bs4              | python3-beautifulsoup4 | python-beautifulsoup4 | `python3 -m pip install --user beautifulsoup4` |
| 19 | agent-browser | —            | —                        | —                      | —                     | `npm i -g agent-browser` + `agent-browser install` |

A `—` means there's no native package on that platform; the installer uses the fallback in the last column. Run `./local-power-tools-install.sh --list` to see the exact command the installer would run on your machine for each tool.

**`bs4` (beautifulsoup4)** is the one Python library in the set — it has no binary, so the installer detects it by `python3 -c 'import bs4'` instead of `PATH`, and `--only`/`--skip` match it as `bs4`. It complements `htmlq`: `htmlq` for one-line CSS-selector extraction, `bs4` for HTML work that needs real logic (tree traversal, rewriting markup, tolerating malformed HTML).

**`ffmpeg` + `yt-dlp`** are the video pipeline. They don't discover videos themselves — `agent-browser` does that by executing the page's JavaScript and reading the resolved `<video>` `currentSrc` / `<source>` URLs (modern marketing pages render video tags in JS, so static HTML scrapes find nothing). Once `agent-browser` hands over a real video or HLS/DASH manifest URL, `yt-dlp` downloads it (handling adaptive bitrate and retries), `ffprobe` (ships with `ffmpeg`) returns structured metadata for the Source `media:video` bundle decision, and `ffmpeg` extracts a poster frame when the page didn't declare one. This pipeline is wired into the skill's Step 4 ("Videos").

---

## Prerequisites

The skill checks for each of these and stops if any are missing.

### Required

1. **A Canvas or Nebula project** to work in (existing or freshly scaffolded — the skill won't initialize from nothing).
2. **A clean git working tree.** The skill commits after every batch and refuses to start on dirty state. This is its only recovery path from a destructive sync command.
3. **Source MCP connected** with these seven tools available: `create_media`, `create_canvas_page`, `batch_add_components_to_page`, `publish_canvas_page`, `create_menu`, `create_menu_item`, `publish_auto_saves`. Required for any Acquia Source target: media, menus and publishing depend on it.
4. **Run from inside a Nebula-created local project directory** — the dependent Acquia Source authoring skills ship with that scaffolding. If you're not in a Nebula project, see [Installation](#installation) for the manual fallback.
5. **The live site URL**, publicly accessible or accessible from wherever `agent-browser` is running. **Or a Figma design link**, with the Figma MCP server connected and a Full or Dev seat on a paid Figma plan. See [Building from Figma](#building-from-figma).

### Highly recommended local tools

Two skills + their underlying CLIs make the skill dramatically faster and more reliable. Install these into your local environment **before** running `site-copy` on a real engagement.

#### `agent-browser`

The skill's primary browser-automation driver. Used in Step 1 (capture) and Step 7 (visual diff loop) for navigating the live site, taking full-page screenshots at desktop, tablet and mobile widthsfull-page screenshots at desktop and mobile widths, extracting computed styles, capturing navigation interaction states, and running pixel-diffs between the Workbench build and live.

This is the **preferred** browser automation tool for `site-copy` — not the Claude in Chrome extension. The daemon-backed CLI is faster across multi-step workflows because the browser stays open between commands, and build-side captures parallelize cleanly (three `--session` browsers in parallel cuts capture time by ~60% on a 10-page site). The live site gets one paced session.

Without `agent-browser`, the capture step degrades sharply — the skill falls back to less reliable scraping methods that miss megamenu hover states, sticky-scroll transitions, and mobile drawer content.

#### `local-power-tools`

A curated toolbox of fast, structured CLI replacements for common Unix defaults. Several are load-bearing for `site-copy`:

| Tool | Used for | Step |
|------|----------|------|
| **`htmlq`** | One-line CSS-selector extraction from captured HTML (link lists, quick checks) | Steps 1–2 |
| **`bs4`** (beautifulsoup4) | Structural decomposition signatures; content-field extraction for content types | Steps 2, 4c |
| **`aria2c`** | Parallel downloads from hosts you control; live-site downloads go through `scripts/fetch_list.py`, which hands them to `aria2c` only under `SITECOPY_FAST=1` | Steps 4, 4c |
| **`exiftool`** | Pre-upload validation: real format + dimensions, catches HTML-error-page downloads | Steps 4, 4c |
| **`vips`** | Image conversion, resizing, format swaps — **especially SVG → PNG** since Source rejects `image/svg+xml`, and webp/avif → jpg for restricted media bundles | Steps 4, 4c |
| **`yt-dlp`** + **`ffmpeg`**/`ffprobe` | Video download (URL discovered by agent-browser), bundle metadata, poster extraction | Step 4 |
| **`yq`** | `component.yml` prop ID ↔ title lint check across the component tree | Step 5 |
| **`ast-grep`** | Structural code search and refactor when fixing prop-naming or token-consumption issues across many components | Steps 5, 7 |
| **`sd`** | Literal/regex find-and-replace when rewriting image URLs to MID form in page JSON | Step 6 |
| **`odiff`** | Pixel-level screenshot comparison with measured parity score and diff image output — runs **before** any eyeballing, every pass | Step 7 |
| **`difft`** (difftastic) | Syntax-aware diffs when reviewing component changes between diff-loop passes | Step 7 |
| **`scc`** | Counting components, lines of code, complexity at the end of a run | Step 8 (report) |
| **`shellcheck`** | Lint every shell script the skill authors, before first run | all |
| **`hyperfine`** | Benchmarking the capture step on larger sites *(optional)* | Step 1 |
| **`watchexec`** | Auto re-run `code:fix` + `canvas validate` during fix passes *(optional)* | Steps 5, 7 |

The Step 7 diff loop in particular benefits from `odiff` — it produces a numeric parity score and a visual diff image, which is much more honest than eyeballing side-by-side screenshots.

Install both via their respective project READMEs. The `site-copy` skill detects which tools are present and adjusts its commands accordingly.

---

## Usage

On a Canvas or Nebula project with a clean git tree and Source MCP connected, ask Claude to copy a specific URL into Workbench:

```
Copy https://example.com into Workbench
```

Or any of:

```
Recreate https://example.com in Source
Clone https://example.com for Canvas
Rebuild https://example.com as Source components
Match https://example.com's design in Source
```

The skill triggers on phrases naming a URL and a Source-side build target. You don't need to invoke it by name.

---

## How it works

Eight numbered steps plus two preflight gates. Each step writes its output to disk so the next step can read from it — which means crashes and token expiries don't lose more than the current step's work.

### Step 0 — Identity check and lazy sub-skill loading

The skill confirms it is inside a Nebula project (otherwise it stops and asks you to scaffold one), records the header/footer mechanism (`page-templates/`) and Source-vs-Workbench-only flags, then loads sub-skills only at the step that first needs them. The remote flag determines the push contract in Step 8. Step 0.5 copies the skill's `scripts/` into the project and runs `scripts/selftest.sh`, which lints every script and proves the scorer on known-answer images before any capture.

### Step 0.5 — Preflight

Four checks that take seconds and prevent the most expensive failure modes:

- Git status is clean
- Commit checkpoints will fire after every batch
- The push contract is stated to you out loud
- Source MCP connectivity is verified

If any check fails, the skill stops and asks.

**Languages come first.** The skill asks whether the site is multilingual and, if so, which languages are used. For a multilingual site it translates the incoming content as part of the migration (using the live site's own translation where there is one, if you choose), builds components that follow the page's language, and loads the translations into Source's translation forms. See `references/translation.md`.

### Step 1 — Capture

For each page reachable from the primary navigation (capped at 12), `agent-browser` captures everything needed in one pass: images and natural dimensions, hero `<video>` posters as fallback, computed styles for tokens, content text, and navigation structure. Every page gets a full-page screenshot at all three sizes (default 1440, 768 and 375px).Full-page screenshot at 1440px desktop, plus 375px mobile for the homepage and 2–3 representative pages.

Parallelizes across multiple `agent-browser` sessions for larger sites.

**Output:** `recon/raw/<slug>.json` per page, plus screenshots.

### Step 1a — Navigations (main + footer)

Navigation gets captured separately because static DOM scrapes miss interaction state. For each nav root that opens a panel, the skill hovers it, waits 400ms for animations, screenshots the open state, and snapshots the panel DOM. Same treatment for mobile drawer (closed and open) and sticky behavior at 600px scroll.

For the footer: column headings as top-level menu items, links as children, legal/social/newsletter as separate chrome.

**Output:** `recon/nav.json`, `recon/footer-nav.json`, interaction-state screenshots. These drive both the navigation/footer components in Step 5 and the Drupal menus in Step 4b.

### Step 2 — Decompose

Walks the screenshots and identifies components, classifying each as Common (every page), Shared (2+ pages), or Unique (<25% of pages). The most important rule: **if two blocks look similar, treat them as one component with variants, not two components.**

**Output:** `recon/components.md`.

### Step 3 — Tokens

Computed styles from Step 1 get distilled into `recon/tokens.json` — colors, fonts, sizes, spacing, radii, shadows — and translated into the project's token files. Every component built afterward consumes these tokens. No hardcoded hex, px, or rem values.

### Step 4 — Images: scan → download → upload via Source MCP

Source's CLI media-upload endpoint is unreliable at scale. The skill never uses it. Instead:

1. **Scan** — consolidate per-page image inventory into `recon/media.json`, tagged by role.
2. **Download** — pull every asset to `public/media/<role>/`, validate each (size, magic bytes, not an HTML error page). `vips` handles SVG → PNG/WebP/AVIF conversion since Source rejects SVG.
3. **Upload via Source MCP** — for every validated file, `create_media` (returns target_id MID + signed upload URL), `curl -X PUT` the bytes, save mapping to `recon/media-target-ids.json` after every batch.

After this step, every image has a Source MID on record. A grep-based sanity check verifies no `https://`, `data:`, or placeholder URLs remain in page JSON.

### Step 4b — Menus on Source (before components)

Build menus before components that consume them. Otherwise the dev/preview loop renders fallback content the entire diff loop and you can't tell whether production wiring works until ship.

- `create_menu` for `main-nav` and `footer-nav`
- `create_menu_item` for each top-level entry, capturing UUIDs
- `create_menu_item` for children, referencing parents by `menu_link_content:<parent-uuid>`
- Single `publish_auto_saves` call to publish the batch

**Output:** `recon/menus.json`, published menu_link_content entities on Source. Verified by hitting `/jsonapi/menu_items/main-nav` and confirming a populated linkset.

### Step 5 — Build components

Fixed build order: navigation → footer → other common → shared → unique. Every component takes all content via props and all design via tokens.

The navigation component uses a three-source pattern with strict priority:

1. **Drupal menu** by `menuMachineName` — production source, read via `useSWR + useJsonApiClient().getResource + sortMenu`
2. **`itemsJson` prop** — optional, carries structure (icons, column blurbs) Drupal's menu model can't represent
3. **`FALLBACK_LINKS` constant** — keeps Workbench previews from going blank

After each batch, `npm run code:fix && npx canvas validate`. Errors get fixed immediately. The skill doesn't advance to Step 6 until everything passes clean.

Each component is gated once, on the page that shows most of its variants, before it is used anywhere else: `scripts/component_gate.py <component> <slug>` captures that page, checks the component's measured numbers against the live section, scores the two bands with the same scorer as Step 7, and records the result in `recon/components.json`. `scripts/component_gate.py status` shows what is still ungated.

### Step 6 — Assemble pages

Each page gets a JSON file: content components in live-site order. Navigation and footer are in the page template, not in the page. Images keep their local path; their MIDs are added from `recon/media-target-ids.json` when the pages are staged for the push.

Pages and page templates are generated with the shipped `scripts/pagelib.py`, whose `node()`/`emit()` helpers enforce the parent-before-child element order Canvas validation requires. Chrome (navigation, footer) is authored once in `page-templates/`, one template per distinct header and footer.

### Step 7 — Visual diff loop

This is where parity gets won. The score is `scripts/parity.sh` (content-masked, with blank and self controls and a per-site reproducibility ceiling); `scripts/measure.sh` runs the whole per-page pipeline.

For each page: full-page Workbench screenshot at 1440px first, then 768px and 375px, screenshots of every nav interaction state, side-by-side with the matching live screenshots. `parity.sh` gives the score and `odiff` marks where the pages differ; the skill looks at each side-by-side once and writes what it sees into `recon/diffs/<slug>.md`.

Each delta gets classified: component bug (fixes every page) or page bug (this page only). Apply fixes, re-screenshot, re-score.

The skill asks for a target per screen size before it starts (default: desktop 99, tablet and mobile 80). It finishes desktop on every page first, then does tablet and mobile. A page is done at a size when it meets that target and nothing is missing: text, images and height are checked separately and do not relax with the target.

### Step 8 — Validate, push, report

After commit, validate everything (`npx canvas validate` must show `succeeded` for every component and page) and push by contract.

**On Acquia Source:**

- **Components** push via `npx canvas push --yes --no-pages --no-content-templates --no-page-templates`
- **Pages** push from a folder prepared by `scripts/stage_pages.py`, which fills in page ids and media ids; one page first, then the rest. New pages arrive unpublished; `publish_canvas_page` makes them live. See `references/push-pages.md`
- **Older CLI (before 0.26)**: pages assemble via Source MCP, `create_canvas_page` → `batch_add_components_to_page` → `publish_canvas_page`
- **Header and footer** go into the site's default page template via Source MCP (`set_page_variant_layout`)

**Forbidden on Source:** a plain `canvas push` (it includes pages and page templates, and deletes templates and components the project lacks), pushing pages from the project folder instead of the staged copy, `canvas pull` with uncommitted local work.

**On local-only Canvas:** `npx canvas push --yes` for both components and pages, `canvas reconcile-media` for media if needed.

Final output: `SITE_COPY_REPORT.md` — per-page parity table, component breakdown, token counts, media counts, navigation summary, push log with timestamps. If any page misses its target at any screen size without a recorded reason, the skill is not done and loops back to Step 7.

---

## Guards and fleets

**Guards.** With your yes at the push-contract question, the skill installs two guards in the project (`scripts/guard.py`): a git pre-commit hook and a Claude Code command hook. They refuse `canvas pull`, a push that would send pages from the project folder, and, while several agents work one tree, any commit outside the committing agent's own files. `python3 scripts/guard.py status` shows them; `python3 scripts/guard.py uninstall` removes both and puts a previous pre-commit hook back.

**Fleets.** On larger sites the skill runs several agents in one tree. Each works from `references/agent-brief.md` rather than the whole skill, commits under its role, and hands back `recon/handback/<role>.json`, which the lead merges with `scripts/handback.py merge`. `.claude/workflows/site-copy-fleet.js` in this repo is an optional Claude Code workflow for that part (Steps 5 to 7, desktop pass). It is not in the `.skill` package: copy it into `.claude/workflows/` in the project where you run Claude Code.

## What to expect during a run

**Time.** A normal 8–10 page marketing site takes at least 45 minutes, sometimes longer depending on the site design. The Step 7 diff loop is the longest phase; most pages need at least two passes to clear the bar.

**Conversation.** The skill pauses and asks at specific gates: confirming the push contract, confirming the project shape and the content-type choices (one batched question), asking you to start the MCP server if disconnected, asking how to handle SVGs, asking permission before any sync command. You don't need to babysit, but be reachable.

**MCP token expiry.** Source MCP tokens expire after ~15 minutes of activity. The skill persists progress to disk after every batch and survives this — but only you can re-auth when it happens. The skill will stop and ask.

**The diff loop is honest.** If the skill says a page is at 87%, it's at 87%. The scores, and the checks for missing text and images, are all in `recon/parity.json`. To ship at a different bar, say so when it asks for the targets.The rubric is strict and the diff file is the evidence. To ship at a different bar, tell the skill up front and it'll shorten the loop accordingly.

---

## Scope limits

A few things the skill doesn't currently handle well:

- **Custom scroll-driven animations, WebGL heroes, complex video orchestration** — the recon step captures what `agent-browser` can capture; bespoke choreography may need manual authoring.
- **Authentication-gated content** — set up an authenticated browser session in advance and point `agent-browser` at it.
- **Sites that change between captures** — capture once and treat that snapshot as source of truth for the run.
- **Sites larger than 12 pages** — that's the default discovery cap. Run in batches or extend the cap explicitly.

---

## FAQ

**Will it overwrite work in my existing project?**
Only if your git tree is dirty when it starts, and it refuses to start in that state. On a clean tree, it commits after every batch — worst case is `git reset` back to a known state.

**Can I run it without Source MCP?**
Against a local-only Canvas project, yes. Against Acquia Source, no. The CLI media-upload endpoint isn't reliable enough as the primary path, and pages don't CLI-sync to Source at all.

**Can I run just part of it?**
Yes. Artifacts at each step persist to disk, so you can start at Step 1 and stop after Step 7 without pushing, or skip recon and use existing `recon/` files. The skill is resumable.

**What if 92% is close enough?**
Talk to the skill about it. The targets are asked for at the start and stored in `recon/viewports.json`; change a number there and the affected pages are checked again.

**How is this different from a manual site copy?**
The mechanical parts are similar. The difference is the contracts that make a Source-side copy actually ship: menus before components, MCP for media, menus and publishing, components and pages via CLI from a staged copy that carries page and media ids, dual-source navigation wiring. Those are what partners most often get wrong on a first engagement.

---

## Trigger phrases

- "Copy [url] into Workbench"
- "Recreate [url] in Source"
- "Site copy of [url]"
- "Rebuild [url] as Source components"
- "Clone [url] into Workbench"
- "Match [url]'s design in Source"
- Any request to recreate, clone, or visually match a live URL's design as Source components

---

## Feedback

Rough edges found on real engagements are the most valuable input for the next version of this skill. If you hit something it doesn't handle well — or handles surprisingly well — capture the case and pass it along.
