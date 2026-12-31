# Translations (multilingual sites only)

Read this when `recon/languages.json` says `multilingual: true`. It covers Step
4d (translate the incoming content), the component rules that make it show, and
the Step 8 load and checks.

Tags as in `lessons.md`. Most of this comes from one run (English → French on
one Source install, 300 nodes, 19 pages), so treat `[observed — verify]` lines
as things to check, not facts.

## The order, and why

1. **Finish the original first.** Nodes, pages and menus are on Source,
   published, with rich text in its final text format.
2. **Translate** locally, into a translation memory.
3. **Load** onto Source: nodes, media, menus, pages, page variants.
4. **Check** with `i18n_check.py` and a browser sweep.

`[rule]` Updating a published translation changes the text only. A rich-text
field translated while the original had no format (or the wrong one) stays that
way and shows raw HTML tags; repairing the original afterwards does not fix it.
If it has already happened, fall back to the raw value in the component when
`format` is empty.

Translating (2) can start as soon as content is harvested. Loading (3) waits
for (1).

## Before anything is loaded

- The site honours the language parameter:
  `python3 scripts/i18n_check.py --site <source-public-url> --preflight`. It
  asks for a made-up language; a site that supports the parameter answers 422.
  Two of four sites checked answered 200 and served the original. **Stop
  there**: lists and menus would stay in the original, and an API edit or delete
  meant for a translation would hit the original entry.
- The primary language in `recon/languages.json` is Source's default language.
- Each other language is added on Source and content translation is on for the
  node types, menu links, media, Canvas pages and page variants. Check that
  `/admin/translations?entity_type=node&langcode=<code>` lists translate links.
  If not, ask the user to turn it on; language settings are theirs to change.
  `[observed — verify]`
- Rich text on the originals uses `canvas_html_block`, or Source prints the
  tags. `[observed — verify]`

## What to translate

| Content | Where it is translated |
|---|---|
| node titles, fields, body | translation form, `entity_type=node` |
| media names and alt text | `entity_type=media` |
| menu link titles | `entity_type=menu_link_content` |
| page titles and component props | `entity_type=canvas_page` |
| header, footer, template text | `page_variant`, `content_template` (some have nothing to translate) |
| words written into components (labels, dates, breadcrumbs, "Search") | `src/lib/i18n.js`, below |
| taxonomy terms | `entity_type=taxonomy_term`; if those screens fail (503 on one install), put the names in `i18n.js` `[observed — verify]` |
| text inside images | not translatable: list it in the report |

Keep people, company, product and event names. Text already in the target
language stays as it is; source sites often mix languages.

## Translating the incoming content (Step 4d)

Write `recon/i18n/<code>/STYLE.md` first: register (formal or not), typography
and number and date conventions, what stays untranslated, and a glossary built
from the navigation labels, content-type names and repeated calls to action, so
that every translator uses the same words.

**Source `live`** (the site publishes this language itself): use its text
first. Pair pages by the `hreflang` link on each page, never by slug guesswork.
List its URLs without touching the primary inventory:

```bash
python3 scripts/sitemap.py <url> --locale fr --all --out recon/i18n/fr
```

Dump them with `scripts/dump_bundle.sh i18n/fr/<bundle> <urls-file>` (paced, one at a time, same stop rule and
cooldown as any live page; running it again resumes), extract with `python3 scripts/extract_blog.py i18n/fr/<bundle>`,
and add `original → their translation` pairs to the memory. Translate only what has no pair, and count both in the report.

**Translate the rest** from the harvested records and page specs, not from
Source screens. Split the strings into chunks and give each chunk to an agent
with `STYLE.md`; this is local work, so it can run in parallel. Each returns
`{"original": "translation"}`. Merge into `recon/i18n/<code>/tm.json`.

- Keys are the exact original strings (rich text with its tags; whitespace
  differences are ignored).
- Keep every HTML tag. Rewrite internal links to the language's prefix.
- Do not shorten: check that no sentence was dropped. But short UI strings in
  fixed boxes (search hints, buttons) can clip; pick the shorter wording there.
- Where grammar needs a gender the original does not give (job titles), do not
  guess silently: list those in the report.

## Loading onto Source (translation forms)

The user signs in to Source in the browser pane. Run all of
`scripts/translate_forms.js` in that tab, then:

```js
sitecopyI18n.picker();            // then upload recon/i18n/fr/tm.json to #sitecopy-tm
await sitecopyI18n.loadFile();
const items = await sitecopyI18n.list('node', 'fr');
sitecopyI18n.run(items.map((i) => i.href), { dry: true });
sitecopyI18n.state();             // until running is false
sitecopyI18n.missing(0, 50);      // strings the memory lacks
```

Translate what is missing, merge, upload again, and repeat the dry run until
nothing is missing and there are no problems. **Publish one item first** and
read it on the site; then run without `dry`. Do each entity type in turn.

The helper refuses to publish an item with a missing string, a changed set of
HTML tags, a literal `∅`, or markup whose original has the wrong text format.
`run(paths, { keep: ['Wine Paris'] })` copies strings that stay as they are.

- `[rule]` The form shows an unset value as `∅` and saves it literally if sent.
  It must be submitted empty.
- `[rule]` An empty prop stays empty in the translation, even where the English
  showed a component default. Write defaults as `value || 'default'`, not as a
  parameter default, so an empty string still gets one.
- `[observed — verify]` A publish counts only when the page answers "has been
  accepted". Failed or half-finished runs leave draft translation jobs behind.
- Tool calls time out around 45 seconds: always `run()` and poll.

## Components: language-aware from the first build

Source translates content. It cannot translate what the component writes
itself, and JSON:API keeps returning the original unless asked.

`src/lib/i18n.js` (adapt the dictionary; one entry per language):

```js
// Pages under /<code> carry <html lang="<code>">. Canvas components render in
// the browser only, so it is safe to read.
export const PRIMARY = 'en';
export const CODES = ['fr'];
const DICT = { fr: { Home: 'Accueil', Search: 'Rechercher' } };

export const language = () => {
  if (typeof document === 'undefined') return PRIMARY;
  const code = document.documentElement.lang.split('-')[0].toLowerCase();
  return CODES.includes(code) ? code : PRIMARY;
};
export const t = (text) => DICT[language()]?.[text] ?? text;

// Dates and month names come from the browser. Some languages have their own
// customs it does not apply (French "1er"): handle those here.
export const formatDate = (iso, options) =>
  new Intl.DateTimeFormat(language(), {
    timeZone: 'UTC',
    ...(options || { day: 'numeric', month: 'long', year: 'numeric' }),
  }).format(new Date(iso));

// Keeps internal links in the reader's language. Add other internal prefixes
// only after checking that they resolve on Source.
export const localHref = (href) => {
  const code = language();
  if (code === PRIMARY || typeof href !== 'string') return href;
  return href
    .replace(new RegExp(`^(?:/${code})?/${PRIMARY}(?=/|\\?|#|$)`), `/${code}`)
    .replace(/^\/node\//, `/${code}/node/`)
    .replace(/^\/$/, `/${code}`);
};

// The same page in another language, for the language switcher. If the primary
// pages have their own prefix (/en/...), add it back for PRIMARY.
export const switchHref = (path, to) => {
  const rest =
    path.replace(new RegExp(`^/(${[PRIMARY, ...CODES].join('|')})(?=/|$)`), '') ||
    '/';
  if (to === PRIMARY) return rest;
  return `/${to}${rest === '/' ? '' : rest}`;
};
```

In every component:

- Every word written in the component goes through `t()`, including
  `aria-label`s, placeholders, empty states and fallback menu labels.
- Every internal `href` goes through `localHref()`, including links inside
  content.
- Every date and month list goes through `formatDate()`.
- Every JSON:API request asks for the language when it is not the primary:

  ```js
  if (language() !== PRIMARY) {
    params.addCustomParam({ langCode: language(), includeFallback: '1' });
  }
  ```

  `[observed — verify]` `/fr/api/...` alone returned English. Menus take the
  same parameter: `menu_items/main-nav?langCode=fr` returned all 27 items in
  French. `src/lib/content.js` ([content-type-migration.md](content-type-migration.md))
  already does this for lists.
- Fields bound by a content template need none of this: the French page gets the
  French values.
- Link to a fetched node through `nodeHref()` (`src/lib/content.js`). A
  translated alias comes back without its `/fr` prefix and is a 404 as it is.
- Sort paged requests (`title,created` worked; `drupal_internal__nid` was
  refused). Without a sort, pages repeat and drop nodes.
- The navigation has a language switcher that opens the same page.
- Translated text is often longer (French by 15–20%). Look at the header,
  buttons and cards at every viewport.

Right-to-left languages need `dir="rtl"` and mirrored layout. Nothing here
covers that; tell the user before building.

## Checks (Step 8)

```bash
python3 scripts/i18n_check.py --site <source-public-url> --bundles article,event
```

It fails on untranslated nodes, pages, menu links and images that have alt
text, and on wrong text formats, escaped tags and literal `∅`. Read its warnings
(strings identical to the original). An alt text that is only a name needs no
translation: map it to itself in `tm.json` and the check accepts it. `--kinds node,media,menu` limits it: use
that in Step 4d, before the pages exist.

Then open every page in the other language and read it; a script cannot see
clipped text or a label that never went through `t()`. To sweep for raw tags and
`∅` across pages, load each path in an iframe in a Source tab and search its
`innerText`. Click the language switcher both ways, and one link of each kind.

The parity score is measured in the primary language only. Say so in the report.

## Report

Languages; for each: items translated by entity type, strings from the live
site versus machine-translated, strings left in the original and why, gender or
terminology guesses, orphan draft jobs, images with text, and **that no native
speaker has reviewed it** unless one has.
