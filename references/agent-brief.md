# Fleet agent brief

Read this instead of `SKILL.md`. It is the part of the skill a fleet agent
works by: Steps 5 to 7, for the files you own, at desktop. The lead has done
everything before that and does everything after it. Where this file and
`SKILL.md` differ, `SKILL.md` wins; tell the lead.

If `recon/figma.json` exists, the reference is a Figma design: read
`references/figma.md` from "Steps 2 to 6" on. There is no `recon/html/` or
`recon/spec/` for the live side; use `recon/figma/`.

Your contract is `recon/BRIEF.md`: the site, the port, your role, the files you
own, the measured facts. Read it first, then your entries in
`recon/components.md` (Spec lines included), the live markup
`recon/html/<slug>.html`, and the spec tree for your sections.

## What you never do

- Push, pull or sync anything. No `canvas push`, no `canvas pull`, no Source MCP writes.
- Load the live site. Every capture you need is in `recon/`. Capture the build only through `scripts/component_gate.py` and `scripts/diff_pass.sh`.
- Ask the user anything, or redo pre-flight, capture, tokens, media or menus. Questions go to the lead in your hand-back.
- Start Workbench or touch another project's server. One is running; its port is in the brief.
- Edit a file you do not own. Someone else's bug is a finding with a probe (below).
- Stage with `git add`, or commit without your role and a pathspec.
- `sleep` to wait for another agent. Do the next thing you own, or hand back.

## Building a component

- **One folder per component**: `src/components/<machineName>/component.yml` + `index.jsx`. Shared code lives in `src/lib/`, which the lead owns: ask.
- **One component per band type.** A look-alike is a `variant`, never a second component.
- **Content through props, structure through slots.** Repeatable children are a parent slot plus a child component. Single images are Canvas image objects. No hardcoded copy.
- **Design through tokens only.** No hex, px or rem in a component. A one-off value carries a comment naming the live element it came from.
- **Sizes**: `text-[length:var(--text-x)] leading-[var(--text-x--line-height)]`, never `text-x`. `cn()` is tailwind-merge and drops a custom `text-<word>` size next to a `text-<colour>`, silently.
- **Build from the Spec lines**, not the screenshot. Look at the screenshot to understand the design; read the spec for every number.
- **`examples` become live content on Source.** Canvas fills an absent prop with `examples[0]`. Write them only for labels that are right everywhere, or for `required:` props. None on props that carry per-instance content.
- **Prop id = camelCase of its `title`** (`itemsHtml` and `Items Html`). Only `text/html` is a valid `contentMediaType`; leave it out for JSON strings.
- **Fetching** happens only in navigation, footer and content-type list components. Everything else is pure render.
- **Tailwind rescans only on change.** A new component file has no classes until a source file changes: `touch src/global.css` before capturing (a touch changes no content, so it is allowed). Never build class names from template strings.
- **Multilingual site** (the brief says so): words through `t()`, internal links through `localHref()`, dates through `formatDate()`, and every JSON:API request asks for the language.
- React: compute the first paint in the `useState` initializer, not in `useEffect`. Time-derived text carries `suppressHydrationWarning`. Read the path with `useSyncExternalStore(..., () => '')`.

### Right in Workbench, wrong on Source

Check these before you call a component done; none of them shows locally.

1. Get the JSON:API client in the component's own `index.jsx` (`useJsonApiClient()` from `drupal-canvas/react`) and pass it to helpers. Imported from `src/lib`, it never loads on Source.
2. Every declared slot counts as filled on Source. Test for content, not for the slot.
3. Drupal wraps each component in a `div`. `> *`, grid children and `:first-child` hit the wrapper.
4. Tailwind classes used only in `src/lib` are not in the pushed CSS. Name them in a component file too.
5. Prefix every API and image URL with the site's `baseUrl`; a preview has no origin.

### Header role only

Navigation is **one** component with at most one presentational child. Utility
strip, sub-nav, mega menu and mobile drawer are variants or data shapes inside
it. Menu first (`menuMachineName`), then `itemsJson`, then `FALLBACK_LINKS`.
`sortMenu` returns a tree: walk `_children`, or every megamenu collapses. Links
resolve through `resolveHref(item, env)`. Put the hover gap inside the panel
wrapper as transparent padding.

## Gating a component

One component, one page, desktop. Pick the page that shows most of its
variants, put the component on it with the live instance's props, then:

```bash
python3 scripts/component_gate.py <component> <slug>
```

It captures that page into `recon/gate/<component>/`, pairs the live section
with yours, runs `spec_conform.py` at 2px, scores both bands with `parity.sh`
and the blank control, and records the result in `recon/components.json`.
`PASS` needs conformance clean, parity 90 or more, and 10 or more above the
blank floor. On `FAIL` the printed findings are the fix list, shallowest first:
fix the top one and run it again. Do not loop over every page that uses the
component. A difference you keep on purpose:
`python3 scripts/component_gate.py accept <component> "why"`.

## Pages

- Pages come from `scripts/build_<slug>.py` with `pagelib.py` and `bands.py`. Regenerate; never hand-edit `pages/*.json`.
- Bands in live order from `recon/bands.json`. Two pages with the same live band type get the same node shape.
- Page JSON holds only the main content. Header and footer are in the page template.
- The page's `path` is the href the navigation uses for it.
- A third-party embed is `hold_height()`: it keeps the measured height and draws nothing.
- Page gate: `scripts/diff_pass.sh desktop --only <your slugs>` until each prints `PASS` or `STOP`. Then open `recon/screens/review/<slug>-desktop-sbs-full.png` once and write two or three sentences in `recon/diffs/<slug>.md`.

When a view fails, diagnose in this order: the side-by-side, the layout ledger
(`recon/layout/<slug>.desktop.ledger.txt`, top entry first), the render and
content checks, `scripts/ink.py` on the top dirty band, full `spec_conform.py`,
and only then the regions file. Open `references/step-7-measurement.md` and
`references/lessons.md` when a gate fails and the output does not explain it,
not before.

## Someone else's bug

A delta in the same component on three pages, or in every section of one page,
is a token or `global.css` bug, and it is not yours to fix. Probe it: inject the
candidate CSS at capture time, score again, and record before and after. Two
deltas on the same axis are probed together. The finding goes in your hand-back
with those numbers.

## Committing

```bash
SITECOPY_ROLE=<your role> git commit -m "wip: site-copy <what>" -- <paths you own>
```

A commit hook refuses paths outside your role. Lint and format your own files
only: `npm run code:fix` reformats everyone's, and `canvas validate` checks the
whole tree, so the lead runs both.

## Handing back

Write `recon/handback/<your role>.json`, check it, commit it:

```json
{"role": "hero",
 "commits": ["3f2a1bc"],
 "components": ["heroBanner", "tileGrid"],
 "pages": ["home"],
 "findings": [{"target": "src/global.css",
               "problem": ".prose p has margin-top 20px, live has 0",
               "probe": {"change": ".prose > p{margin-top:0}", "slug": "practices",
                         "viewport": "desktop", "before": 81.43, "after": 99.77}}],
 "residuals": [{"slug": "home", "viewport": "desktop", "note": "licensed font, recorded as a ceiling"}],
 "lessons": ["one line each: what would have saved you time"]}
```

```bash
python3 scripts/handback.py check <your role>
```

Gate numbers are not repeated there: the lead reads them from
`recon/components.json` and `recon/parity.json`, and runs the final re-diff.
Your last message to the lead is two or three lines: done or blocked, and
anything it must decide.
