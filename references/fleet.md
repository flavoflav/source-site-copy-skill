# Running site-copy with a fleet

A fleet is the lead (the main session) plus several background agents that build components and pages in parallel in
one tree. It cuts wall-clock time roughly in half on a 5-page site, and it loses work the moment two agents touch the
same file, so the whole design is **explicit ownership, a written contract, and a hand-back protocol**.

Use a fleet when the Step 2 catalog has more than ~8 components or more than ~3 pages to diff. Below that, one agent
is faster than the coordination.

## The lead's sequence

1. **Finish Steps 0.5–4 yourself, single-agent.** Capture, derive, tokens, fonts, media and menus are shared inputs;
   every agent reads them, none may write them. The fleet starts after `recon/` and `src/global.css` exist and the
   ceiling (Step 7 pre-flight) is recorded.
2. **Start Workbench once** on a free port. Agents never start their own and never touch another project's server.
3. **Write `recon/BRIEF.md`** from the template below. It is the contract; the prompts only point at it.
   Then make its ownership table binding, one line per role, and check that both guards are in place:

   ```bash
   python3 scripts/guard.py owners header 'src/components/navigation/**'
   python3 scripts/guard.py owners hero 'src/components/hero*/**' pages/home.json scripts/build_home.py
   python3 scripts/guard.py status
   ```

   From the first of these a fleet is on: every commit names its role (`SITECOPY_ROLE=<role> git commit ... -- <paths>`),
   the commit hook refuses a path outside that role, and the lead owns whatever no role claims. A role always owns
   its own `recon/handback/<role>.json`.
4. **Spawn every agent in ONE message** (`Agent`, `run_in_background: true`), each prompt = the preamble below + its
   role section, with `<project>`, `<port>` and `<scratch>` filled in.
5. **On each hand-back:** `python3 scripts/handback.py merge` lists every finding by file, most reported first.
   Apply the lead-owned ones (see the protocol), commit as `SITECOPY_ROLE=lead`, then `SendMessage` every
   still-running agent.
6. **Second pass, the lead's:** when `scripts/diff_pass.sh desktop` prints 0 left, run `scripts/diff_pass.sh tablet,mobile`.
   Group the failures by component and send each group to that component's owner; page agents do not start it.
7. **Last:** `scripts/diff_pass.sh all --all`, once, and `python3 scripts/component_gate.py status`, then
   `SITE_COPY_REPORT.md`. The final re-diff is the lead's; an agent's own numbers are not the report. When the last
   agent has handed back: `python3 scripts/guard.py owners --clear`.

## Deriving the roles from the catalog

Roles come from `recon/components.md` and `recon/bands.json`, not from a fixed list.

| role | owns | notes |
|---|---|---|
| **frame** | page-stack/container, main wrapper, footer, the page templates | **Goes first**: every page depends on the container. Commit it the moment it lints. |
| **header** | the one navigation component and every nav state | Usually the critical path (hover, dropdowns, mobile sheet, scroll state). Split it from the frame agent so it starts immediately. |
| **component family `<name>`** | a coherent group (hero + tiles, media cards + grid, list + row) | Group by shared props and by which page uses them, not by count. |
| **page `<slug>`** | `pages/<slug>.json`, `recon/diffs/<slug>*`, its build script | Often folded into the family agent that owns most of that page's components. |
| **lead** | `src/global.css`, fonts, `src/lib/**`, the brief, the catalog, the report | Nobody else writes these. |

Rules for cutting the roles:

- **Shared primitives are built first by exactly one owner** and committed before dependants lean on them (the
  container, a toggle/pill bar, a card used by two pages). Put the dependency in the brief.
- **Balance by expected time, not component count.** A navigation with six interaction states outweighs ten static
  sections. If one role is more than ~1.5× the others, split it.
- **One component, one owner.** A component used by two pages belongs to one agent; the other page agent consumes it
  and reports needs.

## `recon/BRIEF.md` template

```markdown
# Site-copy brief — <site>

Scope and target: pages <list>; sizes and targets in `recon/viewports.json`: <desktop 1440 ≥ 99, tablet 768 ≥ 80, mobile 375 ≥ 80>; ceiling <n>.
Your pass is desktop only. The lead runs tablet and mobile once every page is done at desktop, and sends you what fails.

## Environment
- Workbench: http://localhost:<port> — already running; never start another. Page preview `/page/<slug>`
  (harness iframe → capture with `--harness`). Component ids: from the preview manifest.
- How chrome renders in THIS toolchain (`page-templates/`, or `regions/` before CLI 0.24) and which template each page uses.
- Tailwind rescans only on change: a new component file gets no classes until a source file changes
  (`touch src/global.css`) before capturing. Never build class names from template strings.
- agent-browser: unique session names (`<prefix>-<role>-*`); `close` before first use (a daemon keeps the cwd it was
  started in). Long evals time the daemon out: run async, poll a global.
- Scratch: your own subfolder `<scratch>/<role>/`; shared names get overwritten by other agents.
- Extracted hidden data (tabs, schedules, lists) and where it lives in `recon/`.

## Measured facts
Chrome heights, page frame (container, padding, gaps), tokens and type roles (consume sizes as
`text-[length:var(--text-x)] leading-[var(--text-x--line-height)]`), fonts, base rules on top of the reset, and the
image paint traps (which `<picture>` source live actually paints).

## Components and ownership
| owner | components | pages / other |
|---|---|---|
| frame | … | … |
| header | … | … |
| <family> | … | `pages/<slug>.json`, build script |
| lead | `src/global.css`, fonts, `src/lib/**`, brief, catalog, report | |

Dependencies: <which component needs which, and who commits it first>.

## Rules and gates
- Read first: this brief, your `recon/components.md` entries (Spec lines included), the live markup
  `recon/html/<slug>.html`, and the spec tree for your sections.
- Content via props, repeatables via slot + child, design via tokens. Shared helpers live in `src/lib/` (ask the lead).
- Pages come from `scripts/build_<slug>.py`; regenerate, never hand-edit `pages/*.json`.
- Component gate: `python3 scripts/component_gate.py <component> <slug>` on ONE page (the one showing most of its
  variants) until it prints PASS. It captures, pairs, conforms and scores in a folder of its own. Do not loop over
  every page that uses the component, and do not crop or score by hand.
- Lint and format your own files only. `canvas validate` checks the whole tree: the lead runs it once per batch.
- Never `sleep` to wait for another agent; do the next thing you own or report.
- Capture the build only through `component_gate.py`, `diff_pass.sh` or `capture_all.sh`. They load desktop first where a page uses srcset; a mobile-only
  session paints smaller images than the reference and costs points that are not real.
- Page gate: `scripts/diff_pass.sh desktop --only <your slugs>` until each prints PASS or STOP; then open the
  full-resolution side-by-side once and write `recon/diffs/<slug>.md`.
- Someone else's bug → a finding with a probe in your hand-back, `recon/handback/<role>.json`; do not edit their file.
- Commit as `SITECOPY_ROLE=<role> git commit -m "..." -- <paths you own>`; the commit hook refuses anything else.
  Never `git add -A`; never `checkout`/`reset` a file you do not own. `npm run code:fix`
  reformats everyone's files — run prettier/eslint on your own paths.
- Hand back `recon/handback/<role>.json` and check it with `python3 scripts/handback.py check <role>`: commits,
  components, pages, findings with before → after probes, residuals, lessons. Gate numbers are not repeated there:
  they are in `recon/components.json` and `recon/parity.json`, and the lead runs the other sizes.
```

## Agent prompt preamble (all roles)

> You are the **<role> agent** in a site-copy fleet rebuilding <site-url> as Drupal Canvas code components in a local
> project. Working directory: `<project>`. Workbench is already running at http://localhost:`<port>` — do not start
> another, and never touch other projects' servers or directories.
> First read in full: `recon/BRIEF.md` (your contract), your entries in `recon/components.md`, the live markup
> `recon/html/<slug>.html`, the spec tree for your sections (every viewport), `recon/media.json` and the
> screenshots. Then read the site-copy skill's `references/agent-brief.md` in full: it is how you build, gate,
> commit and hand back, and what you never do. Do not read the skill's `SKILL.md`; the steps that are not in the
> brief are the lead's. Read the Canvas component/page skills before writing code.
> Build against the measured spec, not by copying a reference build and not from the screenshot.
> agent-browser session names prefixed `<prefix>-<role>`; scratch files in `<scratch>/<role>/`.
> Your role is `<role>`: commit as `SITECOPY_ROLE=<role> git commit -m "..." -- <paths you own>`.
> Type roles: write `text-[length:var(--text-x)] leading-[var(--text-x--line-height)]` plus weight/tracking —
> `cn()` (tailwind-merge) silently drops a custom `text-<word>` size next to a `text-<colour>`.
> Gate a component with `scripts/component_gate.py`; capture the build only through it, `scripts/diff_pass.sh` or
> `scripts/capture_all.sh`.
> Setting state synchronously in `useEffect` fails lint: compute the first paint in the `useState` initializer.
> Time-derived text (countdowns, "ago") must carry `suppressHydrationWarning` and resync after mount, because the
> components may later render under SSR. Read the current path with `useSyncExternalStore(..., () => '')`, never
> `useState(currentPath)` or `typeof window` branches.
> The Bash tool may be zsh (no word-splitting of `$var`); pipe agent-browser evals via `--stdin`.
> When done or blocked: write `recon/handback/<role>.json`, run `python3 scripts/handback.py check <role>`, commit it,
> and say in two or three lines whether you are done and what the lead must decide.

Then append the role section: the components it owns, in build order (shared primitive first), the gates it must pass,
and any interaction states to capture. For the header role, list every nav state and require a live reference
screenshot for each (recapture overlay-free; consent banners and splash screens blank the first capture).

## The hand-back protocol

This is what keeps a fleet from compounding errors.

1. **Agents report global bugs; they never fix them.** An agent that finds a component or global-CSS bug
   records it in `recon/handback/<role>.json` **with a probe**: inject the candidate CSS at capture time, re-score, report
   before → after. `scripts/handback.py check` refuses a finding without one, and `merge` groups them by file. The probe is what makes the report actionable; two agents independently probing the same wrong
   rule and handing back numbers is how a 17-point global fix lands once instead of per page.
2. **The lead applies the fix with the probe numbers, commits it, then messages every running agent**: "global fix
   landed in `<commit>`; every score you took before it is void; re-measure." A score taken against a stale global
   is a false pass or a false fail.
3. **Fix globally before locally.** A delta in the same component on 3+ pages, or in every section of one page, is a
   token or `global.css` bug.
4. **Shared scratch collisions produce false passes.** Per-agent scratch folders and session names; a reused screenshot
   name once scored a false 100.0.
5. **Trust the lead's re-diff, not the agent's report.** The agent's last pass ran before other agents' fixes landed.

## Timing, for planning

In a rehearsed 5-page, 14-component fleet the header agent was the critical path at about 12 minutes; the other four
finished in 7–8. Splitting header from frame cut the critical path from ~21 minutes to ~12. Expect kickoff (capture,
derive, tokens, fonts, media) to take longer than any single agent. Budget the lead's time for hand-backs and the
final re-diff; they are not free.

A 13-page, 38-component run with six agents: 23 minutes to capture and prepare, 33 to build components, 19 to a first
full scored pass, then 100 minutes of review rounds and re-scoring of pages that had already met the bar. The two passes,
the skipping of finished views and the single review round exist to cut that last part.
