# Page templates: the header and footer around every page

Read this in Step 6, before the first template is written, and again in Step 8
before anything is pushed. Tags as in `lessons.md`.

A **page template** (Drupal calls it a page variant) is the full-page tree
around the content: navigation, the place where the page goes, footer. It
replaced theme regions in Canvas CLI 0.24 and the Canvas module 1.11. Newer
CLIs neither push, pull nor validate `regions/`, and `src/layout.jsx` is no
longer used, so chrome left there never reaches a page.

Not the same thing as a **content template** (`content-templates/`), which lays
out the fields of one content type. A node page has both: the content template
fills the page, the page template goes around it.

## The files

One JSON file per template in `page-templates/`. The file name is its id:
lowercase letters, digits and underscores. Generate them with
`scripts/build_chrome.py`, never by hand:

```python
import sys

sys.path.insert(0, 'scripts')
from pagelib import node, page_content, write_page_template

nav = node('navigation', {'menuMachineName': 'main-nav'})
footer = node('footer', {'menuMachineName': 'footer-nav'})
main = node('site_main', slots={'content': [page_content()]})

write_page_template('page-templates/default.json', 'Default', [nav, main, footer], default=True)
```

It writes:

```json
{
  "label": "Default",
  "status": true,
  "default": true,
  "elements": {
    "<id>": { "type": "js.navigation", "props": { "menuMachineName": "main-nav" } },
    "<id>": { "type": "js.site_main", "slots": { "content": ["<id>"] } },
    "<id>": { "type": "marker.page_content" },
    "<id>": { "type": "js.footer", "props": { "menuMachineName": "footer-nav" } }
  }
}
```

- `[rule]` **`marker.page_content` appears exactly once**, at the root or in a
  slot. It takes no props.
- `[rule]` **One template has `default: true`.** Every page that names no other
  template uses it.
- `[rule]` **Page JSON holds only the main content.** Navigation or a footer in
  `pages/*.json` then shows twice.
- `[observed — verify]` **The page needs its own `<main>`.** None of three
  Source sites checked had one in the served page. `site_main` is a small
  component with one `content` slot that renders `<main id="content">{content}</main>`
  and nothing else. If the pages' own components already render a `<main>`,
  put `page_content()` at the root instead.
- Things that sit on every page (floating buttons, newsletter band, back-to-top)
  belong here too, after `main`.
- Images follow the same rule as in pages: the local object form in the file, a
  media id on Source.

## More than one header or footer

When the census finds several chrome families, write **one template per
family**. The largest family gets `default: true`. A page in another family
names its template:

```python
write_page_template('page-templates/bare.json', 'Bare', [page_content()])
write_page('pages/quote.json', 'Quote', '/quote', nodes, page_variant='bare')
```

That writes `"pageVariant": "bare"`. Content templates accept `pageVariant` too,
so a content type can have its own chrome. Families that differ only in a detail
(a sub-navigation, a colour) are one component with a prop, in two templates.

Do not put the header and footer into every page spec. Earlier versions of this
skill did, because regions could not vary by page; templates can.

`npx canvas validate` checks the marker and the default. It checks `pageVariant`
names only when it is signed in to the site; `next_pages.py` checks them always.
Workbench shows each page inside its template, and each template alone at
`/page-template/<id>`.

## Getting them onto Source

### First, protect the site

`[rule]` **A push that includes page templates deletes every page template on
the site that has no local file**, and makes the local `default: true` one the
site's default. From CLI 0.24 that is what a plain `canvas push` does. Switch it
off in `canvas.config.json` at Step 0.5, whatever happens later:

```json
{ "pageTemplatesDir": "page-templates", "sync": { "pages": false, "pageTemplates": false } }
```

Merge that into the file; keep its other keys. (`pages` is off for its own reason:
[push-pages.md](push-pages.md).) Workbench and `canvas validate`
still use the templates.

### One family: fill the site's default template through MCP

This needs no push and deletes nothing.

1. Find the default template's id: `canvas://page-variants` if the server
   supports resources, otherwise try `get_page_variant_layout` with
   `astral_default` and `default`, or ask the user to read it in the Canvas
   editor.
2. `get_page_variant_layout(variant_id)` and **save the answer** to
   `recon/page-variant-before.json`. It is the way back.
3. If it already holds more than the page-content marker, someone built it. Show
   the user what is there and ask before replacing it.
4. `set_page_variant_layout` with the same structure and your components in it:
   keep the existing `marker.page_content` entry, give the others the
   `js.`-prefixed `componentId`, `parent` and `slot`, and `index` in order. In
   this format an image prop is `{"target_id": <mid>}`, not the bare number used
   by `batch_add_components_to_page`.
5. Publish with `publish_auto_saves`. It wants the `data_hash` from
   `canvas://auto-saves`; without resource support, publish from **Review
   changes** in the Canvas editor.
6. Open two pages logged out.

`[observed — verify]` Reading a layout this way was checked on one site. Writing
one was not.

### Several families: one push, or the Canvas editor

MCP cannot create a template. Either the user creates the templates in the Canvas editor and you fill
them as above, or, **only if the user agreed to a template push**:

1. Commit. Then find out what is on the site without touching this checkout
   (`canvas pull` deletes local components):

   ```bash
   git worktree add ../template-check HEAD
   ```

   In that folder, run `npm install`, copy the `.env` in, set
   `sync.pageTemplates` to `true` and run
   `npx canvas pull --yes --no-pages --no-content-templates`. Copy every
   `page-templates/*.json` that this checkout lacks into it, with
   `"default": false`, and commit. Remove the extra worktree afterwards: it holds
   a copy of the `.env`.
2. `[rule]` If the pull **skips** a template (one converted from the theme,
   usually `theme_<name>`), stop. It cannot have a local file, so the push would
   delete it. Use the editor.
3. Give every image in the templates its media id, next to `props`:
   `"_provenance": {"<prop>": {"target_id": <mid>}}`. The push refuses external
   addresses and sends a bare local path as an empty image.
4. Set `sync.pageTemplates` to `true`, run
   `npx canvas push --no-pages --no-content-templates` **without `--yes`**, and
   read the Plan it prints. Any `delete` line: answer no and ask the user.
5. Set `sync.pageTemplates` back to `false` and commit.
6. Now push the pages ([push-pages.md](push-pages.md)): each page file's
   `pageVariant` sets its template. On the MCP route the user picks the template in
   each page's settings in the Canvas editor; list those pages in the report.

## Older projects (CLI 0.23 or older, `regions/` in use)

Check with `npx canvas --version`. Recommend upgrading before the build starts,
and ask: it changes `package.json`. To upgrade, move the header and footer into
`page-templates/default.json`, delete `regions/`, and remove `regionsDir`,
`layoutPath` and `sync.regions` from `canvas.config.json`.

If the user declines, or the site's Canvas module is older than 1.11 (the CLI
says so when it connects), keep `regions/header.json`, `regions/footer.json` and
the `<Region>` calls in `layout.jsx`, written with `pagelib.write_region()`, and
follow `canvas-regions`. Regions are the same on every page, so with several
chrome families the header and footer go into each page spec there. On Source,
the region is edited in the Canvas editor.
