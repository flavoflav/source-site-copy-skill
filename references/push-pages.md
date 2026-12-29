# Pushing pages to Source with the CLI

Read this at Step 4b (page shells) and Step 8 (pages). It replaces the older
rule "pages never go through the CLI", also where an older copy of another skill
still states it. Tags as in `lessons.md`.

Between September and December 2026, four builds put 95 pages on Source sites
this way (CLI 0.26.2 and 0.29, 70 pages in the largest). Each old reason
for the ban had a cause that can be removed:

| What went wrong | Cause | Now |
|---|---|---|
| `elements.<id>.type: Invalid input` | the page uses a component that is not in `src/components`, or a type without `js.` | `stage_pages.py` refuses the page |
| images empty after a push | the page file had no `_provenance` with the media id | `stage_pages.py` adds it |
| the same page several times on the site | the page file had no `uuid`, so the push created it again | ids live in `recon/source-pages.json` and are filled in |
| one page answers 503 at every try, and each try leaves an orphan | its path is `/` | `stage_pages.py` refuses it: use `/home`, then `set_homepage` |
| random failures, `1213 Deadlock`, 503 on some pages | the CLI writes ten at a time and the site's database gives up on some | retry only the missing ones, see below |

## Which route

| | Use |
|---|---|
| CLI 0.26 or later, credentials in `.env` | **CLI**, this file |
| older CLI, or no CLI credentials | Source MCP (last section) |
| one change on a page that is already there | Source MCP (`update_component_props`) |

Media still goes up with `create_media` in Step 4: one upload per image, and the
ids land in `recon/media-target-ids.json`, where `stage_pages.py` reads them.

## Step 4b: page shells

The menus need pages to link to. Create them empty:

```bash
python3 scripts/stage_pages.py shells
```

It needs a draft `pages/<slug>.json` with `title` and `path` for each page (the
elements may still be empty) and prints the push command. Run that, then:

```bash
python3 scripts/stage_pages.py collect
```

`recon/source-pages.json` now has each page's `uuid`. Add the numeric `id` from
`list_entities(entity_type="canvas_page")`, matched on `uuid`, for the menu links.

- This push holds no components, so it cannot change or delete any. The Plan
  must list pages and nothing else.
- `[rule]` **Do not make shells with `create_canvas_page` on this route.** It
  also leaves an empty unpublished draft, and publishing the page later can put
  that draft over the pushed content. If a page was made that way, fill it
  through MCP, or remove its draft with `discard_auto_saves` before the push.
- `[observed — verify]` A shell push was tested against a local stand-in for the
  Source API, not yet against a real site. Push one shell first
  (`--only <slug>`) and look at it.
- The path is final here. The CLI refuses to change the path of a page that
  exists; do that in the Canvas editor and in the build script.

## Step 8: the pages

1. Everything a page names must be on the site: components pushed, media
   uploaded, and the page templates of pages with a `pageVariant`.
2. **One page first**, the one with the most images:

   ```bash
   python3 scripts/stage_pages.py pages --only <slug>
   ```

   Run the printed command **without `--yes`** and read the Plan: this push sends
   all components and the CSS again, so it deletes site components the project
   lacks. Open the page in the Canvas editor: every component there, every image
   showing.
3. The rest: `stage_pages.py pages`, push, `stage_pages.py collect`. `collect`
   names pages that were not created. It only knows ids, so for updates read the
   push's own last lines: a component that fails stops the push before any page.
4. **Retry.** Look for the missing pages on the site first (`list_entities`): an
   orphan without an address is deleted by the user, not pushed over. Then
   `stage_pages.py pages --only <slug>`, one page at a time. A page that fails
   three times has a real fault: compare it with one that worked.
5. **Videos** cannot be sent by the CLI. `stage_pages.py` lists them: set each
   with `update_component_props` and the video's media id, then publish. Every
   later push of that page resets it.
6. **Publish**: new pages arrive unpublished. `publish_canvas_page` for each,
   then `set_homepage`. Open every page logged out.

## Pushing again later

- `[observed — verify]` **A push to a published page is live at once.** There is
  no draft to review. Seen on one site.
- `[rule]` **A push replaces the whole page**, with anything an editor changed
  since. Once editors have started, change pages in Canvas or through MCP. Ask
  before pushing a page that was handed over.
- The page template is replaced too: a page file without `pageVariant` puts the
  page back on the site's default.
- A page missing from the staged folder is left alone; page pushes never delete
  pages.
- Translations of a pushed page have to be checked again
  ([translation.md](translation.md)).

## If Source MCP is not available: `reconcile-media`

`npx canvas reconcile-media` uploads the images named in page files. It worked on
at least two of the builds above, after these were dealt with: only JPG, PNG and GIF are
accepted; it refuses local addresses, so a file must be public or a `data:` URL;
it uploads an image again for every page that uses it; deadlocks and 503s hit
some images, and running it again continues where it stopped. Use it on a copy of
the project, only if the user agreed, and save the ids to
`recon/media-target-ids.json`.

## The MCP route

Per page: a shell from `create_canvas_page` (Step 4b), then **one
`batch_add_components_to_page`** with the full element array in order (12× fewer
round trips against a token that lasts 15 minutes). `component_id` is the
`js.`-prefixed machine name; props go in the same call; image props take the
**scalar MID**; JSON-string props with image URLs are rewritten to
`/media/<mid>`; slots use `temp_id` on the parent and `parent_instance_id` +
`slot` on children, parent first. Batches are all-or-nothing: fix every flagged
prop and retry the batch. Then `publish_canvas_page(page_id)`. Save
`recon/source-pages.json` after each page. MCP cannot choose a page's template:
the user does that in the Canvas editor.
