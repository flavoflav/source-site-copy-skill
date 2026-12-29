# Content-Type Migration Playbook

This is the deep companion to **Step 4c** in SKILL.md. Open it when you're migrating dynamic content (blog posts, articles, case studies, products, team bios, knowledge base entries) from a source site into Drupal content types on Acquia Source with node pages whose fields are bound to component props, and list components that fetch other nodes via JSON:API + SWR.

The high-level workflow lives in SKILL.md Step 4c. This file is for the code patterns and the long tail of gotchas — read it before writing the components or the import pipeline. It assumes you've already decided WHICH bundles to create (with the user) and captured them in `recon/content-types.json`.

---

## Table of contents

1. [Field type cheat sheet](#field-type-cheat-sheet)
2. [Schema verification](#schema-verification)
3. [Scrape pipeline](#scrape-pipeline)
4. [Media upload pipeline](#media-upload-pipeline)
5. [Node import pipeline](#node-import-pipeline)
6. [Node page and list components (annotated)](#node-page-and-list-components-annotated)
7. [Content template (field bindings)](#content-template-field-bindings)
8. [Verification checklist](#verification-checklist)
9. [Failure modes — what we hit and what worked](#failure-modes--what-we-hit-and-what-worked)

---

## Field type cheat sheet

For the Source MCP `add_field_to_content_type` / `batch_add_fields_to_content_type` tools:

| Need                       | `field_type`        | Key settings                                                                 |
|----------------------------|---------------------|------------------------------------------------------------------------------|
| Short plain text (≤255)    | `string`            | `storage_settings.max_length: 255` (default)                                 |
| Longer plain text (≤512)   | `string`            | `storage_settings.max_length: 512`                                           |
| Plain-text paragraph       | `string_long`       | (no length cap; not formatted)                                               |
| Rich body HTML             | (built-in `body`)   | Pass `options.create_body_field: true` to `create_content_type`              |
| Date only                  | `datetime`          | `storage_settings.datetime_type: date`                                       |
| Date + time                | `datetime`          | `storage_settings.datetime_type: datetime`                                   |
| Enum / select              | `list_string`       | `storage_settings.allowed_values: { machine_name: "Label", ... }`            |
| Media reference (single)   | `entity_reference`  | `target_type: media`, handler `default:media`, `target_bundles: { image: image }` |
| Multi-value tag/term       | `entity_reference`  | `target_type: taxonomy_term`, `cardinality: -1`                              |
| Yes / no                   | `boolean`           | arrives as `true` / `false`                                                  |
| Whole number / decimal     | `integer` / `decimal` | decimals arrive as **strings**: convert before arithmetic                  |
| Email                      | `email`             | validated by Drupal                                                          |
| URL                        | `string` (or `link`)| `link` field type has built-in URL validation if available on this install   |

How values come back from JSON:API: any field can be `null`; a multi-value field is an array; `list_string` is `[{value, label}]` even with one value; date + time is UTC. `labelsOf()` below handles the list shapes.

For prop IDs in `component.yml`: prop ID = `camelCase(title)`. Lint will fail if mismatched. So `Author Photo` → `authorPhoto`, not `author_photo`.

---

## Schema verification

After every `create_content_type` / `batch_add_fields_to_content_type`, read the schema back to confirm everything landed:

```
ReadMcpResourceTool(server="<the Source MCP server>", uri="drupal://content-types/<bundle>") — if the server reports no resource support, verify with `list_entities` on a test node instead
```

Look for each field you intended to add in the `properties` object. The `body` field has `format: enum` listing the allowed text formats (e.g. `filtered_html`, `plain_text`) — use whichever value JSON:API will accept for the install. Prefer `canvas_html_block` where it is listed: on one install other formats printed the HTML tags on Source (`filtered_html` in the examples below is the fallback). Multilingual copies also need the language parameter on every fetch; see [translation.md](translation.md).

If a field is missing or has the wrong type, re-call `add_field_to_content_type` or `update_field_config` to fix it before importing nodes. Re-imports are cheap; data migrations after the fact are not.

---

## Scrape pipeline

Run this in **two stages**, and keep them separate — it is the difference between content that lands cleanly in structured fields and content that arrives as mangled HTML.

- **Stage 1 — render & dump (browser).** A headless browser is required *only* for what a browser uniquely does: execute the page's JS, trigger lazy-loads, resolve relative URLs to absolute, and read each image's *rendered* `naturalWidth`/`Height`. Its output is not structured fields — it is the resolved article HTML, stamped with those rendered dimensions, written to disk.
- **Stage 2 — extract (Python + BeautifulSoup).** All field extraction — title, subtitle, hero, body-container detection, body-HTML cleaning, inline images, date, author — happens here, over the saved HTML. `beautifulsoup4` is the sanctioned tool for this (see the `local-power-tools` skill: htmlq for one-line selects, **bs4 when the HTML work needs real logic** — tree traversal, restructuring, tolerating malformed markup). This is exactly that case.

**Why split it.** Doing extraction in `page.evaluate` couples every heuristic to a live network round-trip: to fix one wrong subtitle you re-scrape all N posts, and you can't unit-test DOM code in isolation. With bs4 the extraction runs offline against cached HTML, so you iterate on a selector in seconds, re-run across the whole corpus for free, and diff the JSON output — which is what "accurately move content into content types" actually requires. The browser stage stays tiny and almost never needs to change.

### Stage 1 — render & dump HTML

```js
// scripts/dump-<bundle>-html.mjs — render each URL, resolve URLs, stamp rendered
// image dimensions, and write the article HTML. NO field extraction here.
import { chromium } from 'playwright';
import { existsSync, mkdirSync, writeFileSync } from 'node:fs';

const OUT = `recon/${process.env.BUNDLE || 'blog'}/html`;   // one dump dir per bundle
mkdirSync(OUT, { recursive: true });

async function dump(browser, url) {
  const slug = url.replace(/\/$/, '').split('/').pop();
  const page = await browser.newPage({ viewport: { width: 1280, height: 1200 } });
  try {
    const res = await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 60000 });
    if (res && !res.ok()) return { slug, ok: false, status: res.status(), error: `HTTP ${res.status()}` };
    await page.waitForLoadState('load', { timeout: 60000 }).catch(() => {});
    // Force lazy images to load + scroll the page so body imgs paint.
    await page.evaluate(() => {
      document.querySelectorAll('img[loading="lazy"]').forEach((i) => (i.loading = 'eager'));
    });
    for (let y = 0; y < 8; y++) {
      await page.evaluate((s) => window.scrollTo(0, s), y * 800);
      await page.waitForTimeout(150);
    }

    // The browser's only job: resolve URLs to absolute, stamp each <img> with its
    // rendered naturalWidth/Height (bs4 can't compute these), tag the root with the
    // source URL, and hand back the article HTML. Field extraction is Stage 2.
    const html = await page.evaluate(() => {
      const abs = (u) => { try { return new URL(u, location.href).href; } catch { return u; } };
      document.querySelectorAll('img').forEach((img) => {
        const src = abs(img.currentSrc || img.src);
        if (src) img.setAttribute('src', src);
        img.setAttribute('data-nw', String(img.naturalWidth || 0));
        img.setAttribute('data-nh', String(img.naturalHeight || 0));
        img.removeAttribute('srcset');
        img.removeAttribute('sizes');
      });
      document.querySelectorAll('a[href]').forEach((a) => a.setAttribute('href', abs(a.getAttribute('href'))));
      const scope = document.querySelector('article') || document.querySelector('main') || document.body;
      scope.setAttribute('data-src-url', location.href);
      return scope.outerHTML;
    });

    writeFileSync(`${OUT}/${slug}.html`, html);
    return { slug, ok: true };
  } catch (err) {
    return { slug, ok: false, error: err.message };
  } finally {
    await page.close();
  }
}

const urls = process.argv.slice(2);
const browser = await chromium.launch({ headless: true });
// One page at a time, 5 s apart: this walks every node on the live site, and a
// faster crawl gets the IP blocked. Dumped pages are skipped, so a re-run resumes.
const DELAY = Number(process.env.LIVE_DELAY ?? 5) * 1000;
let misses = 0;
for (const u of urls) {
  if (existsSync(`${OUT}/${u.replace(/\/$/, '').split('/').pop()}.html`)) continue;
  const r = await dump(browser, u);
  console.log(r.ok ? 'OK' : 'ERR', r.slug, r.error || '');
  misses = r.ok || [404, 410].includes(r.status) ? 0 : misses + 1;
  if ([429, 503].includes(r.status) || misses >= 3) {
    console.error('STOP: the live site is refusing requests. Wait, then re-run to resume.');
    process.exitCode = 75; break;
  }
  await new Promise((ok) => setTimeout(ok, DELAY));
}
await browser.close();
```

Call with the list of URLs as args, or refactor to read from `recon/<bundle>/index.json`. This writes `recon/<bundle>/html/<slug>.html` per node — resolved, dimension-stamped, ready for Stage 2.

### Stage 2 — extract fields with BeautifulSoup

Parse the dumped HTML into the exact JSON shape the node-import pipeline (below) and the React template consume. Every heuristic lives here, in Python, where it is tolerant of broken markup, testable, and re-runnable offline.

> **Ships as [`scripts/extract_blog.py`](../scripts/extract_blog.py).**
> Stage 2 of the two-stage scrape: the browser dumps resolved HTML, then this
> BeautifulSoup pass turns each dump into one structured JSON per post. Offline,
> re-runnable and testable — which is why the extraction is a separate stage
> from the capture rather than one big browser eval.

Run: `python3 scripts/extract_blog.py <bundle>`. Output is one `recon/<bundle>/raw/<slug>.json` per node — identical shape to what the node-import pipeline expects.

**The extraction will still miss things** — subtitle and author detection are heuristic. But because it's bs4 over cached HTML, refining is cheap: open the one `<slug>.html` that came out wrong, adjust the selector, and re-run `extract_blog.py` across the whole corpus in seconds with no re-scrape. For production, add bundle-specific selectors (the site's real classes) at the top of each `extract` step and prefer them, falling back to these generic heuristics. **Spot-check every field of 3–5 posts against the live pages before the node import** — structured content is only as good as this stage.

---

## Media upload pipeline

`media:image` accepts only **jpg/png/gif** on most Source installs — convert webp/avif at download time. For Contentful CDNs, append `?fm=jpg&w=1600&q=85` so the CDN converts for you. For other CDNs, request `Accept: image/jpeg` or convert locally with `vips` (per `local-power-tools` — not sharp/ffmpeg).

Download all heroes in one paced, resumable `fetch_list.py` run. Build the input file from the extracted JSON, fetch, then validate the whole directory with one `exiftool` batch:

```bash
# Input file: URL line + out= line per hero. CDNs that take a format param can
# convert for you (Contentful `?fm=jpg`, Cloudinary `f_jpg`, imgix `fm=jpg`);
# everything else is converted locally with vips after download.
python3 - <<'PY' > /tmp/hero-urls.txt
import json, pathlib
from urllib.parse import urlsplit, urlencode, parse_qsl, urlunsplit
for f in sorted(pathlib.Path('recon/<bundle>/raw').glob('*.json')):
    d = json.loads(f.read_text())
    src = (d.get('hero') or {}).get('src')
    if not src: continue
    u = urlsplit(src)
    if 'ctfassets.net' in u.netloc:
        q = dict(parse_qsl(u.query)); q.update(fm='jpg', w='1600', q='85')
        src = urlunsplit(u._replace(query=urlencode(q)))
    print(src); print(f"  out={d['slug']}.jpg")
PY
python3 scripts/fetch_list.py /tmp/hero-urls.txt -d public/media/blog/hero

# Validate the real format before upload; convert anything that isn't actually jpg.
exiftool -FileType -ImageWidth -ImageHeight -T public/media/blog/hero/*.jpg
for f in public/media/blog/hero/*.jpg; do
  [ "$(exiftool -s3 -FileType "$f")" = "JPEG" ] || vips copy "$f" "${f%.jpg}-conv.jpg[Q=85]"
done
```

A `FileType` of `HTML`/`TXT` is a failed download hiding behind a `.jpg` extension — re-fetch or log it; never upload it.

Then in your conversation, batch the `create_media` MCP calls (10–15 in parallel), capture each returned `{mid, upload_url}`, and PUT the bytes 10-way parallel (uploads go to Source, not the live site, so parallel is fine):

```bash
# /tmp/blog-uploads.tsv: mid<TAB>slug<TAB>upload_url per line
xargs -P 10 -n 3 sh -c 'curl -sS -X PUT "$2" -H "Content-Type: application/octet-stream" \
  --data-binary "@public/media/blog/hero/$1.jpg" -o /tmp/up-$0.json -w "%{http_code} $1\n"' \
  < /tmp/blog-uploads.tsv
```

Save the slug→MID map to `recon/<bundle>/media-target-ids.json` **after every batch** — MCP tokens expire after ~15 min and you must be able to resume without replaying uploads.

For inline body images: same pattern, optional. The Workshop didn't migrate inline body images and accepted that body HTML keeps its original CDN URLs — Drupal's filtered_html format renders external `<img>` tags fine. Migrate them only if the source CDN is going away or you need every asset on Source.

---

## Node import pipeline

Generate a node payload per scraped post. Key rules:

- **Drop null/empty fields** rather than passing `null`. JSON:API rejects empty entity references and complains about empty strings on required-ish fields.
- **Date format** for `datetime_type: date` is `YYYY-MM-DD`. For `datetime`, ISO 8601.
- **Entity references** use `{target_id: <mid>}` for single-value, `[{target_id: <mid>}, ...]` for multi-value.
- **Never set an imported node back to `draft`.** Once a live node has a draft revision, later API and MCP edits to it are refused until someone resolves it in the admin UI.
- **`moderation_state: 'published'`** to publish on create; omit (or set `'draft'`) to keep unpublished.
- **`path: { alias: '/<bundle>/<slug>' }`** to set the URL alias.

```js
// scripts/build-import-payload.mjs
import { readdirSync, readFileSync, writeFileSync } from 'node:fs';

const BUNDLE = process.env.BUNDLE || 'blog';
const HERO_MIDS = JSON.parse(readFileSync(`recon/${BUNDLE}/media-target-ids.json`));
const CATEGORY = JSON.parse(readFileSync(`recon/${BUNDLE}/category-map.json`));
const MONTHS = { January: '01', February: '02', March: '03', April: '04', May: '05', June: '06', July: '07', August: '08', September: '09', October: '10', November: '11', December: '12' };

function parseDate(s) {
  if (!s) return null;
  if (/^\d{4}-\d{2}-\d{2}/.test(s)) return s.slice(0, 10);
  const m = s.match(/(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2}),\s+(\d{4})/);
  return m ? `${m[3]}-${MONTHS[m[1]]}-${m[2].padStart(2, '0')}` : null;
}

const nodes = [];
for (const f of readdirSync(`recon/${BUNDLE}/raw`).filter((f) => f.endsWith('.json'))) {
  const d = JSON.parse(readFileSync(`recon/${BUNDLE}/raw/${f}`));
  const node = {
    title: d.title,
    moderation_state: 'published',
    body: { value: d.bodyHtml, format: 'filtered_html' },
    category: CATEGORY[d.slug],
    path: { alias: `/blog/${d.slug}` },
  };
  if (d.subtitle) node.subtitle = d.subtitle;
  if (d.author?.name) node.author_name = d.author.name;
  if (d.author?.bio) node.author_bio = d.author.bio;
  if (HERO_MIDS[d.slug]) node.hero_image = { target_id: HERO_MIDS[d.slug] };
  const pd = parseDate(d.publishedDate);
  if (pd) node.published_date = pd;
  nodes.push(node);
}
writeFileSync(`recon/${BUNDLE}/import-payload.json`, JSON.stringify(nodes, null, 2));
console.log(`Built ${nodes.length} node payloads`);
```

Then in your conversation, call `batch_create_nodes` in chunks of ~8 nodes each. The whole-batch payload can grow large (50–150 KB) when body HTML is included — chunks of 8 keep individual tool calls under typical limits while staying efficient.

```
batch_create_nodes(bundle="blog_post", nodes=[<first 8>], options={return_details: false})
batch_create_nodes(bundle="blog_post", nodes=[<next 8>], options={return_details: false})
```

If a batch returns `failed > 0`, the response details the failing nodes' violations. Fix and retry that batch.

---

## Node page and list components (annotated)

Two different jobs, two different data paths:

| What | Where the data comes from |
|---|---|
| The node's **own page** | Fields **bound to props** by the content template. No request. |
| **Other** nodes (index, related items) | JSON:API, through the one helper below. |

Never pass a `slug` and look the page's own node up. Measured on three Source
sites: with bound fields, 150 of 150 body-text samples were in the HTML Source
serves; with the body fetched in the browser, about 10% were. Search engines and
AI crawlers that do not run JavaScript see only the first kind. Bound fields
also arrive in the page's language with no extra code. (The bound text sits in
the component's encoded `props`, not as rendered paragraphs.)

Needs `drupal-canvas` 0.7.1 or later: it has `drupal-canvas/react`, and its
`<Image>` accepts plain file URLs. Check `package.json` and upgrade an older
project before writing these.

### `src/lib/content.js`: the only place that builds a request

It uses `src/lib/i18n.js` from [translation.md](translation.md). On a
one-language site create that file too, with `CODES = []`.

```js
// src/lib/content.js
import { DrupalJsonApiParams } from 'drupal-jsonapi-params';
import { language, PRIMARY } from '@/lib/i18n';

// query: { fields: { type: [names] }, include: [paths], sort: [[field, dir]] }
export const contentParams = ({ fields = {}, include = [], sort = [], limit = 50 }) => {
  const params = new DrupalJsonApiParams()
    .addFilter('status', '1')
    .addPageLimit(limit); // Source cuts anything above 50 down to 50
  if (include.length) params.addInclude(include);
  Object.entries(fields).forEach(([type, names]) => params.addFields(type, names));
  sort.forEach(([field, direction]) => params.addSort(field, direction));
  if (language() !== PRIMARY) {
    params.addCustomParam({ langCode: language(), includeFallback: '1' });
  }
  return params;
};

// Reads a collection, following links.next until it is gone. A short page is
// not the end: hidden entries shorten pages. `max` stops early.
export const fetchContent = async (client, type, { max = Infinity, ...query }) => {
  const rows = [];
  let queryString = contentParams({ ...query, limit: Math.min(max, 50) }).getQueryString();
  while (queryString && rows.length < max) {
    const { response, json } = await client.getCollection(type, {
      queryString,
      rawResponse: true,
    });
    // rawResponse does not throw on a 4xx. Keep the detail: it names the fix.
    if (!response.ok) {
      const body = await response.json().catch(() => null);
      throw new Error(`${type} ${response.status}: ${body?.errors?.[0]?.detail ?? ''}`);
    }
    rows.push(...json); // relationships are already resolved inline
    const next = (await response.json()).links?.next?.href;
    queryString = next ? new URL(next, 'http://source').search.slice(1) : '';
  }
  return rows.slice(0, max);
};

// Translated aliases come back without their language prefix, and the bare
// alias is a 404. An untranslated node keeps its original address.
export const nodeHref = ({ path }) => {
  if (!path?.alias) return undefined;
  const code = path.langcode;
  return code && code === language() && code !== PRIMARY
    ? `/${code}${path.alias}`
    : path.alias;
};

// Media reference -> image prop. Alt, width and height belong to the reference.
// baseUrl is needed because Workbench previews have no origin of their own.
export const imageOf = (media, baseUrl) => {
  const file = media?.media_image;
  if (!file?.uri?.url) return undefined;
  const { alt, width, height } = file.resourceIdObjMeta ?? {};
  return {
    src: baseUrl ? new URL(file.uri.url, baseUrl).href : file.uri.url,
    alt: alt ?? '',
    width,
    height,
  };
};

// Selection lists arrive as [{ value, label }], terms as { name }; either can
// be empty, single or many. A term missing from `include` has no name: skip it.
export const labelsOf = (value) =>
  [value ?? []]
    .flat()
    .map((v) => (typeof v === 'object' ? (v?.label ?? v?.name ?? v?.value) : v))
    .filter(Boolean);
```

### `post_header`: the node's own fields, as props

Split the page into parts an editor can rearrange: header, `rich_text` (the
body), related items. Reuse the catalogue's `rich_text`; do not write a second.

```jsx
// src/components/post_header/index.jsx
import { formatDate } from '@/lib/i18n';
import { Image } from 'drupal-canvas';

const PostHeader = ({ heading, subtitle, category, publishedDate, author, image }) => (
  <header className="mx-auto max-w-3xl px-6 pt-16 pb-10">
    {category && <p className="text-xs font-semibold tracking-widest text-brand-primary uppercase">{category}</p>}
    <h1 className="mt-4 text-4xl leading-tight font-bold sm:text-5xl">{heading}</h1>
    {subtitle && <p className="mt-5 text-xl leading-relaxed text-ink-muted">{subtitle}</p>}
    {(author || publishedDate) && (
      <p className="mt-8 text-sm text-ink-subtle">
        {[author, publishedDate && formatDate(publishedDate)].filter(Boolean).join(' · ')}
      </p>
    )}
    {image?.src && (
      <Image src={image.src} alt={image.alt ?? ''} width={image.width} height={image.height} className="mt-10 h-auto w-full rounded-lg" />
    )}
  </header>
);

export default PostHeader;
```

```yaml
# src/components/post_header/component.yml
name: Post Header
machineName: post_header
status: true
required: []
props:
  properties:
    heading:
      title: Heading
      type: string
    subtitle:
      title: Subtitle
      type: string
    category:
      title: Category
      type: string
    publishedDate:
      title: Published Date
      type: string
    author:
      title: Author
      type: string
    image:
      title: Image
      type: object
      $ref: json-schema-definitions://canvas.module/image
slots: {}
```

The body goes through `rich_text` as a `contentMediaType: text/html` prop,
rendered with `dangerouslySetInnerHTML` inside `prose`. Bind `processed`, never
`value`: `value` skips the text format.

### `post_list`: other nodes, fetched

One component for the index page and for "related" (`limit: 3` plus
`currentUrl`). Call the hooks in `index.jsx` and hand the client to the helper.

```jsx
// src/components/post_list/index.jsx
import { fetchContent, imageOf, labelsOf, nodeHref } from '@/lib/content';
import { formatDate, language, t } from '@/lib/i18n';
import { Image } from 'drupal-canvas';
import { useJsonApiClient, useSiteContext } from 'drupal-canvas/react';
import useSWR from 'swr';

// Ask only for what a card shows. The relationship itself (hero_image) must be
// in the list, or the link to the image is dropped. The second sort key keeps
// pages stable when dates tie. When category is a taxonomy term, also add
// 'category' to include and 'taxonomy_term--<vocabulary>': ['name'] to fields.
const CARD = {
  fields: {
    'node--blog_post': ['title', 'path', 'published_date', 'category', 'hero_image'],
    'media--image': ['media_image'],
    'file--file': ['uri'],
  },
  include: ['hero_image.media_image'],
  sort: [['published_date', 'DESC'], ['title', 'ASC']],
};

const PostList = ({ heading, limit, currentUrl }) => {
  const client = useJsonApiClient();
  const site = useSiteContext();
  // One extra, in case the current page is among them.
  const max = limit ? limit + 1 : undefined;
  const { data, error } = useSWR(
    client ? ['blog_post-cards', max, language()] : null,
    () => fetchContent(client, 'node--blog_post', { ...CARD, max }),
  );

  if (error) return <p className="px-6 py-16 text-center">{t('These posts could not be loaded.')}</p>;
  if (!data) return <div aria-busy="true" className="min-h-96" />;
  const posts = data.filter((post) => !currentUrl || nodeHref(post) !== currentUrl).slice(0, limit || undefined);
  if (!posts.length) return null;

  return (
    <section className="mx-auto max-w-6xl px-6 py-16">
      {heading && <h2 className="mb-8 text-3xl font-bold">{heading}</h2>}
      <ul className="grid gap-8 md:grid-cols-3">
        {posts.map((post) => {
          const image = imageOf(post.hero_image, site?.baseUrl);
          return (
            <li key={post.id}>
              <a href={nodeHref(post)} className="group block">
                {image && (
                  <Image src={image.src} alt={image.alt} width={image.width} height={image.height} className="aspect-video w-full rounded-lg object-cover" />
                )}
                <p className="mt-4 text-xs uppercase">{labelsOf(post.category).map(t).join(', ')}</p>
                <h3 className="mt-2 text-xl font-semibold group-hover:underline">{post.title}</h3>
                {post.published_date && <p className="mt-2 text-sm">{formatDate(post.published_date)}</p>}
              </a>
            </li>
          );
        })}
      </ul>
    </section>
  );
};

export default PostList;
```

```yaml
# src/components/post_list/component.yml
name: Post List
machineName: post_list
status: true
required: []
props:
  properties:
    heading:
      title: Heading
      type: string
    limit:
      title: Limit
      type: integer
    currentUrl:
      title: Current Url
      type: string
slots: {}
```

Before writing the render code, run the exact request once in a terminal and
read the field names from the answer. A wrong `include` returns a 400 whose
`detail` lists the valid names:

```bash
curl -sg '<source>/api/node/blog_post?include=hero_image.media_image&page[limit]=1' | jq '.errors // .data[0]'
```

---

## Content template (field bindings)

`npx canvas agents-context content-templates` writes
`.agents/drupal-canvas/prop-sources.json`: the valid binding for every prop of
every component, per bundle. Run it after the components are on Source, and copy
expressions from it instead of composing them; the separators are special
characters.

`content-templates/node.<bundle>.full.json`:

```json
{
  "label": "Blog Post — Full content",
  "entityType": "node",
  "bundle": "blog_post",
  "viewMode": "full",
  "elements": {
    "post-header": {
      "type": "js.post_header",
      "props": {
        "heading": {
          "sourceType": "entity-field",
          "expression": "ℹ︎␜entity:node:blog_post␝title␞␟value"
        },
        "subtitle": {
          "sourceType": "entity-field",
          "expression": "ℹ︎␜entity:node:blog_post␝subtitle␞␟value"
        },
        "publishedDate": {
          "sourceType": "entity-field",
          "expression": "ℹ︎␜entity:node:blog_post␝published_date␞␟value"
        },
        "author": {
          "sourceType": "entity-field",
          "expression": "ℹ︎␜entity:node:blog_post␝author_name␞␟value"
        },
        "image": {
          "sourceType": "entity-field",
          "expression": "ℹ︎␜entity:node:blog_post␝hero_image␞␟entity␜␜entity:media:image␝media_image␞␟{src↠src_with_alternate_widths,alt↠alt,width↠width,height↠height}"
        }
      }
    },
    "post-body": {
      "type": "js.rich_text",
      "props": {
        "content": {
          "sourceType": "entity-field",
          "expression": "ℹ︎␜entity:node:blog_post␝body␞␟processed"
        }
      }
    },
    "related-posts": {
      "type": "js.post_list",
      "props": {
        "heading": "Related posts",
        "limit": 3,
        "currentUrl": { "sourceType": "host-entity-url", "absolute": false }
      }
    }
  }
}
```

- **Category.** Binding a `list_string` field's `value` gives the stored key, not
  the label. Model categories as a taxonomy reference and bind the term name
  (`␝category␞␟entity␜␜entity:taxonomy_term␝name␞␟value`), or map the key to a
  label in `post_header`.
- **Required props** of a reused component (`rich_text` often has `width`) need a value here too.
- **Validate** with `npx canvas validate`.
- **Deploying it.** `canvas push` can carry templates when the OAuth client has
  the `canvas:content_template` scope. Results across our runs are mixed: one
  succeeded, one was refused. Check the scope, try **once** with
  the narrow push from Step 8 minus `--no-content-templates`, and
  on `invalid_scope` or "authentication method is not allowed" use the admin UI
  (Structure → Canvas → Content templates). Either way the JSON file stays the
  source of truth.

---

## Verification checklist

Before declaring Step 4c done:

- [ ] `python3 scripts/content_api_check.py --site <source-public-url> --bundle <bundle> --expected <nodes imported>` exits 0 for every bundle. It reads the site **as a visitor**, so it catches what `list_entities` (signed in) cannot: unpublished or hidden nodes, missing aliases, broken image paths, and body text that never reaches the served HTML.
- [ ] Every entry in `recon/content-types.json` is listed by `GET <source>/api`.
- [ ] Every node has a path alias matching its source URL.
- [ ] Every node's image fields are `{target_id: <mid>}` referencing a real media entity with alt text (empty only when decorative).
- [ ] The node page makes **no** request for its own content. `post_list` makes one request per 50 nodes, and none per image. Zero 400/503/HTML responses.
- [ ] Console is clean: no "Responsive image generation failed", no "Unexpected token '<'", no `/canvas/template/.../component/null/...` 303s.
- [ ] The content template validates clean, is deployed, and one node per bundle was opened **logged out**.

---

## Failure modes — what we hit and what worked

A field log of every bug from this session, with the exact symptom and the fix. If you see one of these symptoms on a future run, jump straight to the fix.

### Content type creation

- **`Workflow "editorial" does not exist`**: every Source install names its workflow differently. Read the actual machine name from `/admin/config/workflow/workflows/manage/<id>` in the admin UI or ask the user.
- **`Workflow "<correct_name>" does not exist` despite confirming it in the admin UI**: the MCP is authenticated to a different Source than the one the user is viewing. `list_entities` returning `canonicalUrl` on a different host is the tell. Re-auth via the Source MCP server's re-auth flow (a user action in the harness) and complete the OAuth flow against the right host.

### Media upload

- **`File extension "webp" is not allowed for media type "image"`**: the schema's `supported types` list is install-aspirational; the media:image bundle is often restricted to jpg/png/gif. Convert to jpg before upload (Contentful: `?fm=jpg`; otherwise `vips copy in.webp out.jpg[Q=85]`).
- **`Unsupported image type "image/svg+xml"`**: SVG isn't supported on media:image. Convert to PNG.
- **MCP token expired mid-upload**: tokens expire after ~15 min. Save the slug→MID map after every batch so you can resume. Re-auth and continue from the last saved slug.

### JSON:API fetch

- **`?include=<field>.field_media_image` → 400**: wrong field name, not a platform limit. On Source the file field on image media is `media_image`. `include=<field>.media_image` returned 200 on all 7 bundles tested across 3 sites, also with several includes and with empty ones. The 400's `detail` lists the valid names: read it, and keep it with the lesson. (This entry once said "drop the include", which cost every later build one extra request per image.)
- **Only 50 nodes, or "not found" for older ones**: a collection answers at most 50 rows whatever `page[limit]` says. Follow `links.next` until it is gone.
- **`?filter[path.alias]=...` → 503**: still true on every site tried. You should not need it: the node's own page has its fields bound.
- **`getResourceByPath('/blog/<slug>')` → HTML response, "Unexpected token '<'"**: the router endpoint is not there on every install. Not needed either, for the same reason.
- **Date filters that silently match everything**: `created` and `changed` compare as UNIX timestamps, so an ISO date there matched all 89 posts. Custom date fields are the opposite: they need the ISO date. Compare the count with and without the filter.
- **A node changed but the list did not**: visitor responses are cached by the CDN per exact URL, for up to a year on three of four sites checked. Unknown parameters return 400, so to look past the cache change something harmless, such as the order of `fields`.
- **A French card opens a 404**: translated aliases come back without `/fr`. Link through `nodeHref()`.

### Image rendering

- **"Responsive image generation failed"**: older `drupal-canvas` versions required an `alternateWidths` parameter on every image. From 0.7.1 `<Image>` takes plain URLs, and bound images carry the parameter (`src_with_alternate_widths`). Upgrade; only if you cannot, draw the image as a CSS `background-image` with `role="img"` and the **stored alt text** as `aria-label`.
- **`Request URL: …/canvas/template/<entity>/<bundle>/<view_mode>/<id>/component/null/sites/default/files/...`**: Canvas's template-asset rewriter intercepted a relative URL because the component-instance ID was unknown (`null`). The 303 redirect goes nowhere useful. Fix: always use absolute Source URLs (prepend `drupalSettings.canvasData.v0.baseUrl`).
- **Hero shows as a gray placeholder**: the `heroSrc` is non-null but the URL fails to load. Most often the URL is a `public://` stream URI that needs translation, or the URL is relative and the iframe origin is `about:srcdoc`. Translate stream wrappers and force absolute URLs.
- **`<svg> attribute width: Expected length, "auto"`** errors: these come from the Drupal Gin admin theme SVG icons, not your component. Ignore.

### Body rendering

- **`[OBJECT OBJECT]` shows in the eyebrow / metadata**: a typed field (list_string, datetime) arrived as `{value: "x"}` and was concatenated as a string. Unwrap to `.value` before label lookup or formatting.
- **Body images warn "Responsive image generation failed" 9× per page**: `<FormattedText>` is wrapping inline `<img>` tags. Switch to `dangerouslySetInnerHTML` for the body.

### Content templates

- **`canvas push` with content templates → `invalid_scope` or "The used authentication method is not allowed on this route"**: the OAuth client lacks the `canvas:content_template` scope, or the site refuses client credentials there. Try once, then use the admin UI.
- **"No post found" on a node page**: the component looks its own node up by slug. Bind the fields instead.
- **The field-link chip on an image prop only offers "Alternative text", "Title", "Media"**: stored leaf properties, not the computed file URL. Use `$ref: json-schema-definitions://canvas.module/image` for image props; Canvas resolves the media reference to a full image schema. If the chip still doesn't offer the field, copy the expression from `prop-sources.json`.

### Environment

- **`canvas push` fails with auth error after the workflow works fine in MCP**: `.env`'s `CANVAS_SITE_URL` may be stale. Update it to match the host that returns 2xx in the MCP calls (check `list_entities` canonical URLs for the right host).
- **Component changes don't take effect in Workbench after `canvas push`**: hard-refresh (⌘⇧R / Ctrl+Shift+R). Canvas's component bundle is aggressively cached. If still stale, check Network → Disable cache → reload.
