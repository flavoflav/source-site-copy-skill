# Building from a Figma design

Read this in Step 0.5 when the source is a `figma.com/design/` link, not a live
site. The frames take the place of the live captures. Steps 2 to 8 then run as
written, except for the differences below. One run has one reference: Figma or a
live site, never both.

## Before the questions

1. **Connect.** The Figma MCP tools are `whoami`, `create_session`, `get_metadata`, `get_design_context`, `get_variable_defs`, `get_screenshot`; the prefix varies, so match on the bare name. If they are absent, stop and ask the user to connect the Figma MCP server. Run `whoami`: a View or Collab seat, or a free plan, gets about 20 reads a month, which will not cover a site. Tell the user before spending them.
2. **Find the frames.** `get_metadata` on the link lists the frames with their ids, names and sizes. If the link has no `node-id`, call it without one to list the pages first. Read each frame **once** and save what you need under `recon/figma/`; reads are limited.
3. **Match frames to pages and screen sizes**, and show the user the table: page, path, desktop frame, tablet frame, mobile frame. Ask about anything you had to guess: two versions of one page, a frame named "Copy 2", component sheets that are not pages. Every page needs a desktop frame.

Record `"reference": "figma"` and the file link in `recon/project.json`.

## What changes in the questions (Step 0.5)

- **Skip** `sitemap.py` and `languages.py detect`. Write `recon/pages.json` by hand: `[{"slug": "home", "url": "/", "title": "Home", "group": 1}]`, where `url` is the path the page will have. Still ask whether the site needs more than one language.
- **Screen sizes are the frame widths**, not a free choice: `python3 scripts/viewports.py init --set desktop=1440x900:90 --set mobile=390x844:80`. All three names always exist. Where the design has no frame for a size, that size is built and checked by eye, not scored.
- **Targets.** Suggest 90 at desktop and 80 for the others, and say that they are starting points. Figma draws text differently from a browser, so a correct build does not reach the 99 a live site can, and there is no ceiling to measure. When the first page is finished and looks right side by side, tell the user its score and agree the target for the rest.
- **Content types.** Ask from the design: repeated cards that lead to a detail page (news, team, products) are candidates.
- **Content and links.** Ask whether the copy and photos are final. Placeholder text and stock pictures go in as they are and are listed in the report. Ask where links and buttons go when the design does not say.

## Step 1: read the frames instead of capturing

Do not run `nav_capture.sh`, `capture_all.sh` without `--wb`, or `recon_derive.sh`. The Live-site etiquette section does not apply.

For each frame:

1. `get_design_context`, following Figma's own `figma-design-to-code` guidance if it is installed. If the answer is only an outline, call it again on each section. Save the measurements, text and asset links in `recon/figma/<slug>.<viewport>.md`. The code it returns is **input, never the component API**.
2. Write the visible text to `recon/figma/<slug>.<viewport>.txt`, one line per text layer or paragraph, exactly as drawn. This is what catches a missing section later.
3. `get_screenshot` with `maxDimension` at least the longer side of the frame, so it comes back at full size. Download it to `recon/figma/<slug>.<viewport>.png`.
4. Download the assets at once, because the links expire. Then check and convert them as in Step 4.
5. Register the frame:

```bash
python3 scripts/figma_ref.py add home desktop recon/figma/home.desktop.png --node 12:345 \
  --text recon/figma/home.desktop.txt --bands 6 --images 9 --font Inter
```

`python3 scripts/figma_ref.py status` lists the frames and the page views without one. It exits 0 when every page has a desktop frame.

**Navigation.** Write `recon/nav.json` and `recon/footer-nav.json` from the header and footer frames, with `menuMachineName` `main-nav` and `footer-nav`. Look for frames that show an open menu or the mobile drawer. If there are none, build a plain accessible dropdown and drawer, and tell the user they were not designed.

## Steps 2 to 6: where the numbers come from

- **Catalog.** Figma components and their variants are the first proposal; `canvas-design-decomposition` still decides. Spec lines come from `recon/figma/`, not `recon/spec/`. `regions` in `recon/catalog.json` is the section's y-span in the desktop frame, and the component gate needs it. There is no census: compare the header and footer frames across pages yourself.
- **Tokens.** `get_variable_defs` gives names and values. Keep the designer's names where they fit the token files. A value with no variable that appears many times becomes a token; ask about near-duplicates instead of picking one.
- **Fonts.** Figma does not supply font files. Use a freely licensed web font as it is; ask for the files of a licensed one, and record a missing font as a ceiling.
- **Layout.** Turn auto layout into flex and grid. Never copy absolute positions. Between the drawn widths, content reflows; it does not scale.
- **What a frame cannot show**, so decide it and list it in the report: hover and focus styles, open menus, form errors, long text, the sizes with no frame. Text contrast and heading order may also need fixing; tell the user when you change a drawn colour.
- **Component gate.** `python3 scripts/component_gate.py <component> <slug> --wb-section M` compares pictures only, because a frame has no DOM. Without `--wb-section` it lists the build's sections.

## Step 7: compare with the frames

`scripts/diff_pass.sh` runs as usual: same scorer, same gates for missing text and images. The differences:

- `ceiling.sh` and `spec_conform.py` do not apply. Diagnose from the side-by-side and `recon/figma/<slug>.<viewport>.md`.
- Page views without a frame are named as `NO FRAME` and not scored. Open each one in Workbench, look at it from top to bottom, and write what you saw in `recon/diffs/<slug>.md`.
- A photo built as a CSS background is not counted as an image: `ledger.py skip-images <slug> <n> "background"`.
- A low score with nothing visibly wrong is usually text rendering. Look at the side-by-side, then record a ceiling with that reason. Never shift spacing to gain points.

## Report

Say that the reference was Figma, and add: the frame used for each page view, the views with no frame, everything you decided because the design did not show it, placeholder copy and pictures still in place, and missing fonts. Every page view with a frame ends `PASS` or `STOP`.
