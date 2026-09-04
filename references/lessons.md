# Lessons from past runs

Every entry is tagged. **`[rule]`** held on every run it was tested on and is
safe to obey blindly. **`[observed — verify]`** was true on one site or one
install; measure before you act on it. **Where a lesson and a measurement
disagree, the measurement wins.** Report the contradiction rather than silently
following either. On one run an "observed" lesson (drop the Word-paste Calibri,
it renders as Open Sans) was propagated into three agent briefs as a rule; the
body genuinely rendered at Calibri 11pt, stripping it cost 30 parity points and
a +7.5% height error, and an agent caught it only by measuring.

## Measurement

- `[rule]` **Build from measurements, not pictures.** The 65–88% plateau was a
  build-input problem, not a diff-loop problem. `spec_extract.js` reads the
  numbers; `tokens_histogram.py` counts them; `fingerprint.py` finds repeats
  without trusting class names; `spec_conform.py` proves a component matches
  before it replicates. Screenshots are for understanding the design and for the
  final pixel gate, never the source of a number.
- `[rule]` **One scorer.** `scripts/parity.sh` is the score, the blank control,
  the self control, the ceiling and the component gate. odiff's changed-pixel
  count is not a similarity measure at any setting: with `--antialiasing` it
  reported zero differing pixels between a full page and a blank rectangle.
- `[rule]` **Crop to the shorter, never pad.** Padding scores missing content as
  agreement: a 100% blank page scored 55.88 and scored identically at 60/40/20/10%
  of live height. Height delta is its own gated number.
- `[rule]` **The blank floor is arithmetic, not a bound.** 6 on a stark page,
  33–40 on a light photo-heavy one. Gate on `self > 99.9` and
  `score − blank ≥ 10`; record the floor beside every score.
- `[rule]` **Calibrate the ceiling before any diff.** Live-vs-live under the
  identical contract. 99.96 proved an 86 was a real gap and justified the work
  that took 10 of 13 pages to 99+. A ceiling below the target means the target
  moves or the capture gets fixed, before any pass is spent.
- `[rule]` **Ink box vs line box.** `spec_extract.js` reports a text node's ink
  rect for inline text and the line box for a block, so both specs can show the
  same `y` while glyphs sit 7px apart. Three fixes against element boxes moved
  the score by ~0; aligning ink moved a band 41→48 and a page 61→100.
  `scripts/ink.py` first. A diff mask of edge-outlined glyphs is an offset, not
  a styling bug.
- `[rule]` **Width is not "pin the viewport".** Scrollbars make 1440 render at
  1425 on scrolling pages only; `--full` follows `scrollWidth`. `capture.sh`
  sets viewport = target + scrollbar, forces `html{overflow-y:scroll}`, asserts
  `clientWidth`, crops. Both sides run the same script or the diff measures the
  capture.
- `[rule]` **DPR 1, asserted.** A Retina session yields 2880px; the normalize
  then discards the right half and every score after it is fiction.
- `[rule]` **A capture at exactly viewport height means the page did not
  render.** An invalid JSX comment produced an empty page and the only signal
  was a 1440×900 PNG. `capture.sh --wb` fails on it.
- `[rule]` **Determinism on both sides.** Cookie banners, animation frames,
  carousels and FOUT read as deltas and burn passes on phantoms.
- `[rule]` **Layout ledger before pixels.** One section 40px taller shifts
  everything below it; the full-page diff then reports every lower band dirty.
  Fix the first `spec_conform.py --sections-only` finding, re-measure, then read
  bands.
- `[rule]` **Coupled fixes probe together.** Correcting prose margins alone
  dropped `disclaimer` 87.6→83.8 because the drift had been masking a re-wrap.
  When two deltas act on the same axis, inject both at capture time and report
  the joint delta; a solo probe can show a regression for a correct fix.
- `[rule]` **Non-destructive probe before a component edit.** Inject the
  candidate CSS at capture time, re-score, report the delta ("practices
  81.43→99.77 with `.prose > p{margin-top:0}`"). Predictions matched shipped
  scores to two decimals. It converts "I think this is the cause" into a number.
- `[rule]` **Re-diff only what changed**, gated by `git diff` against the last
  pass tag and `catalog.json` consumers; global files (tokens, `global.css`,
  fonts, typography config) trigger a full re-diff. One full re-verification at
  the end.
- `[rule]` **Never suppress stderr on a diagnostic.** A `yq` failure hidden
  behind `2>/dev/null` was read as "no props".
- `[rule]` **Do not narrate beyond the evidence.** "Colour, type and spacing are
  close" requires the render assertions and the side-by-side. A score alone
  supports only the score.
- `[observed — verify]` **`fingerprint.py` under-resolves on deeply nested CMS
  markup.** On a 13-page Drupal site it proposed 5–6 groups for a 16-component
  catalog. Reconcile against screenshots harder on that kind of markup.
- `[observed — verify]` **Depth-capped specs hide link colours.** A heading's
  computed colour is not its `<a>`'s colour. A colour table derived from h2/h3
  nodes was wrong; a pixel sample corrected it.

## Tokens and typography

- `[rule]` **`cn()` is tailwind-merge and it treats unknown `text-<word>` as a
  colour.** `cn('text-body','text-primary-500')` drops one silently. Consume size
  tokens as `text-[length:var(--text-x)]` with `leading-[var(--text-x--line-height)]`,
  never as `text-x`. Never give a colour token and a size token the same name.
  Three builders hit this independently; one shipped an orange button in grey.
- `[rule]` **Reset the three `@tailwindcss/typography` defaults that fight
  measured values**: `prose-p:mt-0`, `prose-li:pl-0`,
  `[--tw-prose-bullets:var(--color-ink)]`. Worth 20–40 points per prose page.
  If a prose page's height delta is positive and grows with paragraph count, it
  is the plugin's margins, not your spacing.
- `[rule]` **The font `@import` is the first line of `global.css`.** CSS drops
  any `@import` after a non-import at-rule, and Tailwind 4's `@plugin` is one.
  Verify with `document.fonts` inside the preview, not by reading the file.
- `[rule]` **Fonts are a Step 1 problem.** `css_extract.js` finds every
  `@font-face` source before a component exists; fetch what can be fetched,
  declare the rest a known ceiling, never burn a diff pass on it.
- `[rule]` **Do not round the measured scale.** A 56px rhythm is 56, not 48 or 64.

## Components and pages

- `[rule]` **Class names are not structure.** Tailwind, CSS Modules and
  styled-components emit one unique class set per element; fingerprint by
  computed layout and role sequence.
- `[rule]` **Prop ID = camelCase(title).** No parentheticals, units or
  descriptors in titles. Fixing 16 files later costs an hour.
- `[rule]` **`npm run code:fix` before `npx canvas validate`.** Validate assumes
  lint-clean.
- `[rule]` **Component `examples` become live site content on Source.** Canvas
  backfills any absent prop from `examples[0]`; an explicit `""` is stored by
  dropping the prop, so it comes back on the next write and per-instance
  clearing cannot converge. Remove examples from content-carrying props; keep
  them only for labels correct everywhere (`vCard`, `Search`, `« First`) and for
  `required:` props, which are always set. 52 examples removed across 14
  components; a 34-page sweep then showed zero placeholder strings.
- `[rule]` **Image URL scope.** Page JSON and `mocks.json`: local `/media/...`
  in the `{src, alt, width, height}` object form (`canvas validate` rejects a
  bare MID there). `component.yml` `examples` for image props: a fully-qualified
  URL is *required* by Canvas's own lint (`placehold.co/<w>x<h>` at the real
  aspect). Source MCP page assembly: the scalar MID.
- `[rule]` **Page-spec `elements` is order-sensitive.** A parent must precede
  any child it references from a slot or validation fails with
  `references unknown or out-of-order parent`. Build with `pagelib.node()/emit()`.
- `[rule]` **Chrome lives in `regions/`**, once, when the project has a
  `regionsDir` and `layout.jsx` renders `<Region>`. Inlining nav and footer into
  every page makes a one-line nav fix a 13-file edit.
- `[rule]` **Navigation is its own first-class component**, never folded into a
  "header" wrapper; dropdown, megamenu, mobile and sticky states are diffed
  separately.
- `[rule]` **`sortMenu` returns a tree.** Parents carry `_hasSubmenu` and
  `_children`. Mapping every entry to `kind:'link'` collapses every megamenu and
  the user reports "dropdowns don't work". Walk the tree.
- `[rule]` **Build menus before the components that consume them.** Otherwise
  the preview renders the fallback for the whole diff loop and JSON:API wiring
  is untested until production.
- `[rule]` **Megamenu hover-gap is structural.** Absolutely-positioned children
  don't trigger the React parent's `onMouseEnter`; put the gap inside the panel
  wrapper as transparent padding and clear the close timer on panel enter.
  Longer timeouts mask the bug.
- `[rule]` **`contentMediaType: application/json` is rejected on push**
  (`The value you selected is not a valid choice`). Only `text/html` is accepted;
  local validate does not catch it. Omit it for JSON-shaped strings.
- `[rule]` **Hero may be a `<video>`.** Use `video.poster` when no `<img>` shows.
- `[observed — verify]` **Harness chrome is not site styling.** Canvas Workbench
  injects `style="padding:1rem"` on `<main>` (sections measured 1408, not 1440)
  and serves the SPA shell with HTTP 200 for every `/media/...` path. Neutralise
  in the capture (`flatten_iframe.js`), verify assets by content-type and byte
  count, never compensate in layout code.

## Acquia Source

- `[rule]` **`canvas pull` is destructive.** It deletes local components that
  don't exist remotely and reverts `global.css` and `pages/*.json`. Never on
  uncommitted work; never as a diagnostic.
- `[rule]` **Commit before every sync command.**
- `[rule]` **Pages don't CLI-sync to Source.** `canvas push --include-pages`
  returns `elements.<uuid>.type: Invalid input`. Components via CLI; pages via
  Source MCP (`create_canvas_page` → `batch_add_components_to_page` →
  `publish_canvas_page`). Component IDs are `js.`-prefixed; image props take a
  scalar MID.
- `[rule]` **The CLI media-upload endpoint 503s in bursts on Source for every
  source format**, including `data:` URLs. Never `canvas reconcile-media` or
  `--include-pages` against Source. Media goes through `create_media` + signed
  PUT, referenced by MID.
- `[rule]` **After any push that touches pages, image props need a second MCP
  pass** (`update_component_props` with the scalar MID): the push resets them
  to the local object form, which Source renders as `null`. 25 props needed it
  on one run.
- `[observed — verify]` **Region drafts cannot be published through MCP.**
  `set_page_region_layout` writes a draft; publishing needs `publish_auto_saves`
  with a `data_hash` from the `canvas://auto-saves` resource, and the server
  reported no resource support. The header logo needed the Drupal admin UI.
- `[rule]` **Source rejects SVG** on media:image. Convert to PNG.
- `[observed — verify]` **media:image often rejects webp** despite the schema
  listing it. Convert to jpg before `create_media`.
- `[rule]` **Source MCP tokens expire after ~15 min.** Prefer batch tools; save
  MID and page maps to disk after every batch; when it expires, stop and ask the
  user to re-auth (a harness action you cannot trigger).
- `[rule]` **MCP can be bound to the wrong Source.** `list_entities` returning a
  `canonicalUrl` on another host is the tell. Re-auth before any write.
- `[observed — verify]` **Workflow ID is install-specific.** `create_content_type`
  rejects `editorial` on installs that named theirs otherwise. Read it from
  `/admin/config/workflow/workflows/manage/<id>` or ask.
- `[rule]` **JSON:API on Canvas is `/api/`, not `/jsonapi/`.** Read the prefix
  from `drupalSettings.canvasData.v0.jsonapiSettings.apiPrefix`.
- `[observed — verify]` **Most `?include=` paths 400; `filter[path.alias]` 503s.**
  Fetch the bare collection, match client-side, fetch media per UUID.
- `[observed — verify]` **`JsonApiClient` swallowed errors** (`getResourceByPath`
  returned HTML). Plain `fetch()` with explicit status handling diagnoses faster.
- `[rule]` **Srcdoc iframes have no usable origin.** Prefix every API and image
  URL with `drupalSettings.canvasData.v0.baseUrl`; relative URLs route through
  `/canvas/template/.../component/null/...` and 303 to nowhere.
- `[rule]` **Canvas `<Image>`/`<FormattedText>` require `?alternateWidths=`.**
  Render node heroes as CSS `background-image` and body HTML via
  `dangerouslySetInnerHTML` wrapped in `prose`.
- `[rule]` **Translate `public://` → `/sites/default/files/`** (and `private://`
  → `/system/files/`) before building absolute URLs.
- `[rule]` **Typed fields arrive as `{value}`.** Unwrap before label lookup or
  `[OBJECT OBJECT]` renders.
- `[rule]` **Be forgiving about the slug prop.** Editors bind it to Title, Path
  or NID; match `path.alias` → title → NID → `endsWith('/slug')`.
- `[rule]` **Content templates can't be CLI-pushed to Source** (`page_template:administer`
  rejects client-credentials OAuth). Admin UI or a user-delegated token; keep
  the JSON file as source of truth.
- `[rule]` **Content types are not for every page.** Repeatable list content
  only, and the user decides which.

## Running with a fleet

- `[rule]` **Single-writer files:** `src/global.css`, `src/layout.jsx`,
  `regions/*.json`, every `src/components/*`. **Per-agent files:** `pages/*.json`
  for the pages that agent owns. A component fix noticed by a page agent is
  reported to the orchestrator with its probe delta, not applied.
- `[rule]` **`measure.sh` is safe under concurrency** (mkdir lock, per-process
  temp files). An earlier version shared `/tmp/parity.json` and silently lost
  whole passes.
