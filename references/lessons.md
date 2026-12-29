# Lessons from past runs

Every entry is tagged. **`[rule]`** held on every run it was tested on and is
safe to obey blindly. **`[observed — verify]`** was true on one site or one
install; measure before you act on it. **Where a lesson and a measurement
disagree, the measurement wins.** Report the contradiction rather than silently
following either. On one run an "observed" lesson (drop the Word-paste Calibri,
it renders as Open Sans) was propagated into three agent briefs as a rule; the
body genuinely rendered at Calibri 11pt, stripping it cost 30 parity points and
a +7.5% height error, and an agent caught it only by measuring.

## Live site

- `[rule]` **Pace every live request; stop at the first refusal.** 5 parallel
  requests against a WordPress site with Wordfence got the IP dropped for the
  rest of the session. `live.sh`, `fetch_list.py`, `sitemap.py` and
  `dump_bundle.sh` enforce it, and share one cooldown.
- `[rule]` **A sitemap URL is not proof of a page.** The same site listed 156
  event URLs; the ones opened returned 404 because events link to external
  sites. `sitemap.py` samples each group before a detail page is planned.
- `[observed — verify]` **`content-visibility: auto` sections measure 0px**
  until scrolled near (WP Rocket lazy render), and the page grows as they wake, so
  a scroll pass planned from the first height stops short and the lower sections
  stay at 0. `scrollthrough.js` uncovers them and re-reads the height.

## Capture

Each of these made a live page differ from itself or from its spec. Both sides
get the same treatment, so the build has to show the resting state.

- `[rule]` **Carousels are held on the first slide** (Splide and slick), after a
  `resize` event so they measure the final width. Build the first slide as the
  visible one.
- `[rule]` **A page that will not scroll fails the capture** (`SCROLL-BLOCKED`).
  A smooth-scroll script or modal is holding it, so lazy sections never loaded.
- `[observed — verify]` **The first full-page screenshot can leave large
  off-screen images unpainted.** `capture.sh` shoots twice and keeps the second.
- `[observed — verify]` **Number counters run for about a second** once scrolled
  into view; `scrollthrough.js` waits them out.
- `[observed — verify]` **A light/dark switch added by delayed scripts** appears
  on some loads only. `.dark-light-mode` is hidden; add the site's own class if it
  differs, and ask before dropping dark mode from the copy.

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
- `[rule]` **Width is not "pin the viewport".** Scrollbars narrow scrolling pages
  only, and `--full` drops the scrollbar and lays the page out again wider.
  `capture.sh` hides the scrollbar, sets viewport = target, asserts
  `clientWidth`, crops. Both sides run the same script or the diff measures the
  capture.
- `[rule]` **Capture a tablet size.** A 13-page run scored only 1440 and 375.
  Reviewers then checked the widths between by hand: 15 findings, 9 of them
  major, and single checks that ran for up to 17 minutes. Capturing 768 with the
  rest costs about 3 seconds a page and finds the same class of fault at once.
- `[rule]` **Stop when the views pass.** On the same run 25 of 26 page views met
  97 on the first scored pass. The next 100 minutes of re-scoring and review
  moved no page by more than 0.4, except one real fix on one mobile view.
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
- `[rule]` **Look first, then measure.** The DPR-1 capture is the measurement
  input and is too coarse to review at thumbnail size, so the loop optimised a
  number it could see precisely and rarely looked at the page. A card variant
  that never read its `body` prop shipped a 1584px band with 1384px of content
  missing; the score could not see it. Open the full-resolution side-by-side
  first and write what you see; `content_check.py` catches the never-rendered
  prop mechanically.
- `[rule]` **Per-page ceilings and the plateau rule are mechanical.** A page
  capped by an unobtainable asset gets `ledger.py ceiling <slug>@<width>` the moment
  the cap is known; two passes under 0.5 improvement stop the page. One
  homepage burned 36 passes to finish at 78 under a Typekit font nobody recorded.
- `[rule]` **Pin ink polarity once per site.** Auto-detection against the 128
  cutoff flipped between passes on a site whose page mean sat at 128, making
  scores non-comparable until `INK=dark` was forced. `ceiling.sh` records it;
  `measure.sh` reads it.
- `[rule]` **Coupled fixes probe together.** Correcting prose margins alone
  dropped `disclaimer` 87.6→83.8 because the drift had been masking a re-wrap.
  When two deltas act on the same axis, inject both at capture time and report
  the joint delta; a solo probe can show a regression for a correct fix.
- `[rule]` **Non-destructive probe before a component edit.** Inject the
  candidate CSS at capture time, re-score, report the delta ("practices
  81.43→99.77 with `.prose > p{margin-top:0}`"). Predictions matched shipped
  scores to two decimals. It converts "I think this is the cause" into a number.
- `[rule]` **Re-check only what changed.** `diff_pass.sh` skips a finished view
  until its page spec, a component it uses, a shared file or its live capture
  changes. One full `all --all` run at the end.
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

- `[rule]` **`@tailwindcss/typography` is conditional on the host resolving
  plugins.** Workbench builds the global stylesheet through its own
  Tailwind instance and emitted zero `.prose` rules with the plugin installed
  (verified with both `@plugin` quoting styles). Count `.prose` rules in the
  rendered preview's stylesheets; at zero, hand-write `.prose` and verify each
  declaration with `prose_verify.py`.
- `[rule]` **When live computes `normal`, ship `normal`.** A 21px `li`
  line-height measured from one link-bearing row was wrong for every plain row
  (17 points desktop, 30 mobile on a 47-row page). A fixed length derived from
  one sample is a trap.
- `[rule]` **Preflight is not the live baseline.** Deleting a rule does not
  restore the UA default; restate it. Known collisions: list `margin/padding`,
  `img { max-width: 100% }`, `* { border-style: solid }`.
- `[rule]` **The spacer scale is the measured band-gap histogram.** A tidy
  16/32/64/96/128 scale rounded a 60px CMS rhythm to 64 and drifted 44px into
  the footer across one page.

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
  aspect). Staged for a push: the same form plus `_provenance`. Source MCP page
  assembly: the scalar MID.
- `[rule]` **Page-spec `elements` is order-sensitive.** A parent must precede
  any child it references from a slot or validation fails with
  `references unknown or out-of-order parent`. Build with `pagelib.node()/emit()`.
- `[rule]` **Chrome lives in `page-templates/`**, once per chrome family
  ([page-templates.md](page-templates.md)). Regions ended with CLI 0.24.
  Inlining nav and footer into every page makes a one-line nav fix a 13-file
  edit.
- `[rule]` **Navigation is ONE component**, never decomposed into
  header/link-list/nav-item/sub-nav/mega-menu siblings, whatever the generic
  decomposition skills say. Seven nav components on one run cost 23% of all
  commits, every bug a seam between them: a caret reserved only when a slot was
  filled (60px of row width), a gutter counted twice (row shifted 60px), an
  `expanded` flag that three components had to pass through. Gate: at most two
  nav-ish component folders.
- `[rule]` **Chrome is clustered on measurements, not class names.** Two
  footers under one shared footer class name: 833px vs 261px. Shipping the wrong one
  added +576px desktop to every page of a family. `classify.py` clusters on
  measured header/footer height; each family is one page template, written
  before the first page is built.
- `[rule]` **Census before pages, components before pages.** Cross-page
  template classification plus a shared band catalogue with a proven reference
  implementation halved passes per page (17.0 → 8.4). One band key, N content
  sets, never N designs.
- `[rule]` **The page's `path` is the href the nav uses for it.** `/about-us`
  vs `/about` was found after the page was built; `path_contract.py` fails it
  before.
- `[observed — verify]` **Hero sources are read from the whole document** (new, not yet proven on a run)**.** `recon/html`
  holds `<main>` only, and a CMS often puts the hero band outside it, where the
  census never saw its `<picture>`. `raw_extract.js` now lists every
  `<picture>` and `classify.py` reads that list first.
- `[rule]` **The runtime `img.src` inside `<picture>` is the mobile crop.** The
  desktop banner lives only in `<source srcset>`; 100% wrong-hero rate on one
  run. Both derivatives as separate props, names pinned, aspect asserted with
  exiftool before the prop is written.
- `[rule]` **Third-party embeds hold their measured height and draw nothing.**
  A fabricated substitute probed worse than white. When the height differs by
  breakpoint, a `placeholder` with responsive heights.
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
- `[observed — verify]` **Harness chrome is not site styling.** Workbench
  injects `style="padding:1rem"` on `<main>` (sections measured 1408, not 1440)
  and serves the SPA shell with HTTP 200 for every `/media/...` path. Neutralise
  in the capture (`flatten_iframe.js`), verify assets by content-type and byte
  count, never compensate in layout code.

## Acquia Source

- `[rule]` **Menu links bind to the entity, not the alias.** `internal:/path`
  stores the alias and breaks when an editor changes it. Create the page
  shells first, then `entity:<type>/<id>`; `internal:` only for targets with no
  entity in the build.
- `[rule]` **`canvas pull` is destructive.** It deletes local components that
  don't exist remotely and reverts `global.css` and `pages/*.json`. Never on
  uncommitted work; never as a diagnostic.
- `[rule]` **Commit before every sync command.**
- `[rule]` **Pages go to Source with the CLI, from a staged copy**
  ([push-pages.md](push-pages.md)). The earlier ban came from faults in the page
  files: `elements.<uuid>.type: Invalid input` is a component the project does
  not have, a missing `uuid` creates the page again, and the path `/` answers 503
  and leaves an orphan at every try. 95 pages on four Source sites went up this
  way with CLI 0.26.2 and 0.29.
- `[rule]` **Never publish over an empty draft.** `create_canvas_page` leaves one
  behind; pages that the CLI creates have none. Do not mix the two routes on one
  page.
- `[rule]` **Media goes through `create_media` + signed PUT**, referenced by
  MID. `canvas reconcile-media` fails on some images at every run (503,
  deadlock), refuses WebP, SVG and local addresses, and uploads an image once per
  page; only for a run without Source MCP.
- `[rule]` **A pushed image needs `_provenance.<prop>.target_id`.** Without it
  the push stores the local object form, which Source renders as `null`: 25 props
  on one run. Videos have no such form: set them through MCP after every push.
- `[observed — verify]` **Page template drafts may need the Canvas editor to
  publish.** `publish_auto_saves` wants a `data_hash` from `canvas://auto-saves`,
  and the servers seen so far report no resource support.
- `[rule]` **A plain `canvas push` deletes.** Site components missing locally go,
  in every CLI version checked; from 0.24, page templates with no local file go
  too, and the local default becomes the site's. Set `sync.pageTemplates` to
  `false`, pass `--no-page-templates`, and read the Plan before the first push to
  a site that is not only for this build.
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
- `[rule]` **The JSON:API prefix varies by site** (`/api/` and `/jsonapi/` both seen). Read the prefix
  from `drupalSettings.canvasData.v0.jsonapiSettings.apiPrefix`.
- `[rule]` **`include=<field>.media_image` works; `field_media_image` is a 400.**
  This entry used to ban `include` altogether, from that one wrong name. Read
  the 400's `detail`, which lists the valid names, and record it with the lesson.
- `[rule]` **A collection answers at most 50 rows.** Follow `links.next`; a short
  page is not the last one. Six of ten bundles checked were longer than 50.
- `[rule]` **`filter[path.alias]` 503s.** Do not look a node up by address: bind
  its fields to props in the content template.
- `[observed — verify]` **`created`/`changed` filter by UNIX timestamp, custom
  date fields by ISO date.** The wrong one matches everything, silently.
- `[observed — verify]` **`JsonApiClient` swallowed errors** (`getResourceByPath`
  returned HTML). Plain `fetch()` with explicit status handling diagnoses faster.
- `[rule]` **Srcdoc iframes have no usable origin.** Prefix every API and image
  URL with `drupalSettings.canvasData.v0.baseUrl`; relative URLs route through
  `/canvas/template/.../component/null/...` and 303 to nowhere.
- `[rule]` **Body HTML goes through `dangerouslySetInnerHTML` in `prose`**, not
  `<FormattedText>`. `<Image>` takes plain URLs from `drupal-canvas` 0.7.1; older
  versions demand `?alternateWidths=`, so upgrade.
- `[rule]` **Translate `public://` → `/sites/default/files/`** (and `private://`
  → `/system/files/`) before building absolute URLs.
- `[rule]` **Selection lists arrive as `[{value, label}]`.** Show `label`, or
  `[OBJECT OBJECT]` renders.
- `[rule]` **Bind a node page's fields; never fetch them by slug.** Body text
  found in the served HTML: 150 of 150 samples bound, about 10% fetched.
- `[observed — verify]` **CLI push of content templates depends on the site.** It
  needs the `canvas:content_template` scope; one run succeeded, one was refused.
  Try once, then the admin UI. Keep the JSON file as source of truth.
- `[rule]` **`list_entities` is signed in.** It counts nodes visitors cannot see.
  Check imports with `content_api_check.py`.
- `[rule]` **Never set a live node back to draft.** Later API edits are refused.
- `[rule]` **Content types are not for every page.** Repeatable list content
  only, and the user decides which.

## Works in Workbench, breaks on Source

None of these shows in Workbench. Check the first five before the first push.

- `[rule]` **Get the JSON:API client in the component's own `index.jsx`**
  (`useJsonApiClient()` from `drupal-canvas/react`; `new JsonApiClient()` is
  deprecated) and pass it to helpers. Canvas gives a component the site's API
  address only when it sees the import there. From a shared `src/lib` helper it
  silently never loads, and a header with a fallback list looks right while
  ignoring every menu edit. To prove a menu is live, change a title in the
  response and see it on the page.
- `[rule]` **Every declared slot counts as filled on Source.** `header && …` is
  always true there. Test for content, not for the slot.
- `[rule]` **Drupal wraps each component in a `div`.** `> *` selectors, grid
  children and `:first-child` then hit the wrapper.
- `[rule]` **Tailwind classes used only in `src/lib` are not in the pushed CSS.**
  Name them in a component file as well.
- `[rule]` **A theme with its own Tailwind build can override utilities** of the
  same name. Look at one published page before styling is called done.
- `[observed — verify]` **Image paths inside a JSON string prop are not handled
  as media.** They need a hosted URL.
- `[observed — verify]` **Visitor responses are cached per exact URL**: for 15
  minutes in one run, with a one-year CDN lifetime on three of four sites
  checked. How publishing clears it is untested. Before calling a node missing,
  ask with a different address (another order of `fields`; unknown parameters
  are a 400).
- `[observed — verify]` **Parallel page writes deadlock the database.** One page
  at a time; menu items and nodes were fine in batches.

## Translations

Full detail and code: [translation.md](translation.md). From one English →
French run.

- `[rule]` **Ask which languages before building.** Retrofitting `t()`, links,
  dates and the fetch parameter meant editing 26 components.
- `[rule]` **Finish the original, then translate.** A translation update changes
  text only, not the text format.
- `[rule]` **Never submit `∅`.** The form saves the literal symbol.
- `[observed — verify]` **JSON:API needs `langCode` and `includeFallback`**;
  the `/fr/` path alone returned English.
- `[observed — verify]` **Taxonomy translation screens returned 503.** Term
  names went into the components' dictionary.

## Running with a fleet

- `[rule]` **Never `git add -A` with more than one agent on the tree.** The
  index is shared; it swept other agents' in-flight work into the wrong commit
  three times on one run (one instance: −8.6 points, −5.6% height). Commit by
  pathspec: `git commit -m ... -- <owned paths>`.
- `[rule]` **Single-writer files:** `src/global.css`, `canvas.config.json`,
  `page-templates/*.json`, every `src/components/*`. **Per-agent files:** `pages/*.json`
  for the pages that agent owns. A component fix noticed by a page agent is
  reported to the orchestrator with its probe delta, not applied.
- `[rule]` **`measure.sh` is safe under concurrency** (mkdir lock, per-process
  temp files). An earlier version shared `/tmp/parity.json` and silently lost
  whole passes. A pass that cannot get the lock fails and says so; a lock left
  by a killed scorer is taken over after a minute.
- `[observed — verify]` **Ownership is enforced, not asked for** (new, not yet proven on a run)**.** The pathspec rule was
  broken three times on one run while it was only prose. `scripts/guard.py`
  turns the ownership table into `recon/owners.json` and a commit hook: a commit
  names its role and may touch only that role's paths.
- `[observed — verify]` **Gate a component with `component_gate.py`, never by hand** (new, not yet proven on a run)**.** The
  hand-typed crop used fixed `/tmp` names, and a reused screenshot name once
  scored a false 100. The script works in a folder of its own per component and
  records every result in `recon/components.json`.
- `[observed — verify]` **Agents read the agent brief, not the skill** (new, not yet proven on a run)**.** `SKILL.md` holds the
  lead's steps too (pre-flight, capture, push); a builder that reads them spends
  its context on work it must never do. Findings come back as
  `recon/handback/<role>.json`, each with a probe.
