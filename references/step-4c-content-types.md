# Step 4c — Content types: model dynamic content as Drupal entities

This is the workflow companion to **Step 4c** referenced from SKILL.md. Open it whenever the user wants to migrate dynamic/repeatable content (blog posts, news articles, case studies, products, team bios, knowledge-base entries) from a source site into Drupal content types so editors can manage instances in the admin UI and one set of components renders every node.

Pair this file with [content-type-migration.md](content-type-migration.md), which holds the deep code samples (full scrape script, components, content template) and the cross-referenced failure-mode log.

---

## Why this step exists

Some pages on a source site are **content**, not chrome. Blog posts, news articles, case studies, product pages, team bios, knowledge-base entries — pages where each instance shares one layout but the body changes. Treating those as static page JSON files defeats CMS editability: every typo fix needs a developer. Treating them as Drupal **content types** with **nodes** lets editors manage them in the admin UI, and one content template renders every instance, with its fields bound to component props.

This step is where the skill graduates from "visual clone" to "real CMS site." **Do not run it for every page.** Most marketing pages (home, pricing, about) are one-of-a-kind and belong in `pages/*.json`. Only repeatable, list-rendered content goes here.

---

## When to use it — ask the user

Before writing any schema, list the page types you discovered in Step 1 and **ask the user which ones should become content types**. The user is the authority on editorial workflow.

Phrase it like:

> I found these page types on the site:
> - 17 blog posts at `/blog/<slug>` — same template, different bodies → likely content type
> - 8 case studies at `/case-studies/<slug>` — same template → likely content type
> - 4 product pages at `/products/<slug>` — same template → maybe content type
> - Home, About, Pricing, Contact → one-off, stay as static pages
>
> Which of these should be Drupal content types so editors can manage them in the admin UI? Anything I missed?

Capture the user's answer in `./recon/content-types.json` as the source of truth:

```json
[
  {"bundle": "blog_post", "label": "Blog Post", "urlPattern": "/blog/<slug>", "exampleUrls": [...]},
  {"bundle": "case_study", "label": "Case Study", "urlPattern": "/case-studies/<slug>", "exampleUrls": [...]}
]
```

---

## The workflow (per content type)

Multilingual site (`recon/languages.json`): every bundle's content is also translated (Step 4d, [translation.md](translation.md)), and its component fetches in the page's language.

For every entry in `recon/content-types.json`, run this loop. Steps 1–3 are setup-once; steps 4–6 are per-node.

### 1. Analyze the page structure → field list

Open 2–3 example pages from the bundle's `exampleUrls`. Walk each one top to bottom and list every distinct content slot. Common shape:

| Slot                | Field type        | Why                                            |
|---------------------|-------------------|------------------------------------------------|
| Title (H1)          | built-in `title`  | every node has one                             |
| Deck / subtitle     | `string` (≤512)   | one-line lead under the H1                     |
| Hero image          | entity_reference → media:image | large image at top, swappable      |
| Body (rich HTML)    | built-in `body`   | the article — paragraphs, H2s, inline imgs    |
| Author name         | `string`          | byline                                         |
| Author bio          | `string_long`     | paragraph about the author                     |
| Author photo        | entity_reference → media:image | headshot                            |
| Published date      | `datetime`        | sortable, displayable                          |
| Category            | `list_string`     | taxonomy-lite — the site's own category set   |
| Tags                | entity_reference → taxonomy_term | optional, for filtering          |

Save the analysis to `./recon/content-types/<bundle>/fields.json`. Adding fields later costs migrations and re-imports — get this right up front by inspecting at least three example pages, including edge cases (long titles, multiple images, no author).

### 2. Create the content type + fields via Source MCP

The workflow ID is install-specific (it's NOT `editorial` or `default` on every install). Read it from the admin UI at `/admin/config/workflow/workflows` or ask the user — the URL contains the machine name (`…/workflows/manage/<machine_name>`).

```
create_content_type(
  machine_name="blog_post",
  label="Blog Post",
  workflow="<install_workflow>",        # read from /admin/config/workflow/workflows; never assume "editorial"
  options={create_body_field: true, help: "Editorial article."}
)
```

Then add every non-built-in field in **one** `batch_add_fields_to_content_type` call so storage is created in order. For entity_reference to media:

```yaml
- field_name: hero_image
  field_type: entity_reference
  label: Hero Image
  storage_settings: { target_type: media }
  field_settings:
    handler: default:media
    handler_settings:
      target_bundles: { image: image }
```

For list_string enums (categories), put the machine→label map in `storage_settings.allowed_values`:

```yaml
- field_name: category
  field_type: list_string
  label: Category
  storage_settings:
    allowed_values:
      category_a: "Category A"
      category_b: "Category B"
```

Verify by reading the schema back: `ReadMcpResourceTool(server="<the Source MCP server>", uri="drupal://content-types/<bundle>") — if the server reports no resource support, verify with `list_entities` on a test node instead` — confirm every field you added is in `properties`.

### 3. Scrape content + images for every URL

Do this in **two stages** (full scripts in [content-type-migration.md](content-type-migration.md#scrape-pipeline)): a browser stage, `scripts/dump_bundle.sh <bundle> <urls-file>`, that renders each URL and dumps the resolved HTML to `./recon/<bundle>/html/<slug>.html`, then a **BeautifulSoup extraction stage** (`scripts/extract_<bundle>.py`) that parses that HTML into the structured fields below. Keep extraction in bs4, not in the browser — it tolerates malformed markup, and you can re-tune a selector and re-run across the whole corpus offline without re-scraping. The fields to extract:
- `title` (H1)
- `subtitle` (the deck — usually a P sibling of H1)
- `hero` (first significant img inside `article` or `main` with naturalWidth ≥ 600)
- `author` (a block titled "About the author" or similar — usually contains a heading + bio paragraph + headshot)
- `publishedDate` (a `<time>` element, or first `Month DD, YYYY` regex match)
- `bodyHtml` (the inner HTML of the largest container with ≥2 `<p>` and ≥1 `<h2>`)
- `inlineImages` (all `<img>` inside the body for follow-up upload if you want them on Source too)
- `category` (breadcrumb or section label from the index page)

The bs4 stage writes each post to `./recon/<bundle>/raw/<slug>.json`. `dump_bundle.sh` loads one page at a time through `live.sh` (it is the longest crawl of the live site in this skill, so it shares the spacing, the stop rule and the cooldown of every other live request, and running it again resumes) — the index alone has all the URLs to walk — then run the single bs4 pass over the dumped HTML. Do not write another crawler for this.

The full two-stage pipeline (browser dump + the BeautifulSoup extractor with the subtitle/hero/body/author heuristics) is in [content-type-migration.md](content-type-migration.md#scrape-pipeline).

### 4. Upload hero + author photos via Source MCP

The bundle's allowed extensions vary by install. Many Source Drupal sites restrict media:image to **jpg/png/gif only** — **webp is rejected on push** despite the schema implying it's accepted. Download images as jpg (Contentful supports `?fm=jpg`; other CDNs respond to `Accept: image/jpeg`). After download, validate the real format with `exiftool -FileType -T <dir>/*` — an `HTML`/`TXT` FileType is an error page, and a non-JPEG FileType behind a `.jpg` extension gets converted with `vips copy in out.jpg[Q=85]` before upload.

For each validated file:

```
create_media(
  bundle="image",
  name="Blog hero — <post title>",
  filename="<slug>.jpg",
  metadata={alt: "<post title or hero alt>"}
)
# returns {mid, upload_url}

curl -X PUT "<upload_url>" -H "Content-Type: application/octet-stream" --data-binary @<localpath>
```

Save the slug→MID map to `./recon/<bundle>/media-target-ids.json` after every batch — Source MCP tokens expire after ~15 min, and you must be able to resume without re-uploading. Parallelize: 10–15 `create_media` calls in flight at once, then parallel `curl` PUTs.

Full download + upload pipeline code in [content-type-migration.md](content-type-migration.md#media-upload-pipeline).

### 5. Import nodes via `batch_create_nodes`

Build one node payload per scraped post:

```js
{
  title: data.title,
  moderation_state: 'published',
  body: { value: cleanedBodyHtml, format: 'canvas_html_block' },   // the format the schema lists; another one can print the tags
  subtitle: data.subtitle,
  author_name: data.author?.name,
  category: data.categoryKey,
  hero_image: { target_id: heroMid },     // entity reference: { target_id }
  published_date: '2024-12-17',           // YYYY-MM-DD for datetime(date) fields
  path: { alias: `/blog/${slug}` },
}
```

Drop null/empty fields rather than sending nulls — JSON:API can reject empty entity references.

Split into batches of ~8 if a single request would exceed reasonable payload size, and call `batch_create_nodes` once per batch:

```
batch_create_nodes(bundle="blog_post", nodes=[...], options={return_details: false})
```

Each batch returns total/successful/failed counts. On failure, the response details which node's which field failed — fix and retry that batch.

Count them **as a visitor**, not with `list_entities`: that call is signed in, so it also counts nodes nobody else can see.

```bash
python3 scripts/content_api_check.py --site <source-public-url> --bundle blog_post --expected <nodes sent>
```

Never set an imported node back to `draft` afterwards; later API edits to it are then refused.

Full node-builder script in [content-type-migration.md](content-type-migration.md#node-import-pipeline).

### 6. Build the node page parts and one list component

The node's own fields arrive as **props**, bound by the content template (step 7). Only *other* nodes (an index page, related items) are fetched. Full annotated code: [content-type-migration.md](content-type-migration.md#node-page-and-list-components-annotated). The high points:

- **Split the node page**: `post_header` (title, date, author, image as props), the catalogue's `rich_text` for the body, `post_list` for related items. No `slug` prop and no lookup of the page's own node: text fetched in the browser is missing from the HTML Source serves (about 10% of body text present, against 100% when bound).
- **One helper builds every request**, `src/lib/content.js`. It asks for only the fields a card shows, brings images along with `include=<field>.media_image`, follows `links.next` past the 50-row limit, and adds the language. Hooks (`useJsonApiClient`, `useSiteContext`) are called in the component's own `index.jsx`.
- **Run the exact request once with `curl` before writing the render code**, and take field names from the answer. A 400 names the valid ones.
- **Images use `<Image>` with the stored alt text**, never the post title. Fetched image URLs get the site's `baseUrl` in front, because Workbench previews have no origin.
- **Body HTML: `processed`, through `dangerouslySetInnerHTML`, inside `prose`** (mandatory per Step 3). `<FormattedText>` re-processes the images in it.
- **Selection lists arrive as `[{value, label}]`**. Use `labelsOf()`; otherwise `[OBJECT OBJECT]` renders.

Needs `drupal-canvas` 0.7.1 or later.

### 7. Bind the fields in a content template (required)

`content-templates/node.<bundle>.full.json` places those components and binds each prop to a field. Run `npx canvas agents-context content-templates` and copy the expressions from `.agents/drupal-canvas/prop-sources.json`; do not compose them by hand. Worked example: [content-type-migration.md](content-type-migration.md#content-template-field-bindings).

Deploying, if the user agreed to it in Step 0.5: check that the OAuth client has the `canvas:content_template` scope, try the CLI push once, and fall back to the admin UI (Structure → Canvas → Content templates). It has worked on one install and been refused on another. The JSON file is validated by `npx canvas validate` and committed either way.

---

## Verification (mandatory before Step 5)

- Every entry in `recon/content-types.json` has a matching content type on Source — verify via `ReadMcpResourceTool `drupal://content-types/<bundle>` (or `list_entities` if resources are unsupported)`.
- Every URL in the bundle's scrape inputs has a published node that a visitor can read — `content_api_check.py` below counts them. `list_entities` is signed in and also counts nodes nobody else can see.
- Every node has a path alias matching its source URL (`/blog/<slug>` etc.).
- Every node's hero_image (and author_photo, if scraped) is a `{target_id: <mid>}` referencing a real media entity — verify a sample via `list_entities(entity_type="media", filters={drupal_internal__mid: <mid>})`.
- `python3 scripts/content_api_check.py` exits 0 for every bundle (visitor's view: count, aliases, images, body text in the served HTML).
- The content template is deployed, and one node per bundle was opened logged out and read.

If a node is missing or a field is empty, fix it now. Nodes have aliases; aliases are stable URLs editors and customers will share. Backfilling later breaks shared links.

---

## See also

- [content-type-migration.md](content-type-migration.md) — full code samples (scrape script, components, content template, upload pipeline) and the field-tested failure-mode log
- [lessons.md](lessons.md) — every gotcha from past runs, tagged `[rule]` or `[observed — verify]`
