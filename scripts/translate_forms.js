// translate_forms.js - fill and publish Source's translation forms from a
// translation memory ({"original string": "translated string"}).
//
// Run the whole file in a Source admin tab the user is signed in to (browser
// pane javascript tool). It uses that tab's session and nothing else. Calls
// longer than the tool's timeout go through run() and are polled with state().
//
//   sitecopyI18n.picker()                 adds #sitecopy-tm; upload tm.json to it
//   await sitecopyI18n.loadFile()
//   const items = await sitecopyI18n.list('node', 'fr')
//   sitecopyI18n.run(items.map(i => i.href), { dry: true })   // then state()
//   sitecopyI18n.run(items.map(i => i.href))                  // publishes
(() => {
  const EMPTY = '∅';
  // Copied as they are when the memory has no entry: numbers, links, emails.
  const KEEP =
    /^([\d\s.,:/+%€$£-]+|(https?:|mailto:|tel:|entity:|internal:|route:|public:)\S*|[/#]\S*|\S+@\S+\.\S+)$/i;
  const parse = (t) => new DOMParser().parseFromString(t, 'text/html');
  const norm = (s) =>
    String(s ?? '')
      .replace(/\s+/g, ' ')
      .trim();
  const tags = (s) =>
    (String(s).match(/<\/?[a-z][a-z0-9]*/gi) || []).map((t) => t.toLowerCase());
  const messages = (d) =>
    [...d.querySelectorAll('.messages, [data-drupal-messages] [role], [role=alert]')]
      .map((e) => norm(e.textContent))
      .join(' | ');
  const get = async (path) => {
    const r = await fetch(path, { credentials: 'same-origin' });
    return { r, d: parse(await r.text()) };
  };

  let memory = new Map();
  const state = { done: 0, total: 0, running: false, results: [], missing: [] };

  const load = (dictionary) => {
    memory = new Map(
      Object.entries(dictionary).map(([k, v]) => [norm(k), v]),
    );
    return memory.size;
  };

  async function open(path) {
    let { r, d } = await get(path);
    // An accepted item has no form; its message links to the update form.
    const update = [...d.querySelectorAll('.messages a, [role=alert] a')]
      .map((a) => a.getAttribute('href'))
      .find((h) => /\/update(\?|$)/.test(h || ''));
    if (update) ({ r, d } = await get(update));
    const form = [...d.querySelectorAll('form')].find((f) =>
      [...f.elements].some((e) => e.name.includes('[translation]')),
    );
    if (form) return { form };
    return {
      status: r.status,
      error: `no translation form (HTTP ${r.status}) ${messages(d)}`.slice(0, 300),
    };
  }

  // Decides every field of one form without sending anything.
  function plan(form, options) {
    const value = (name) => [...form.elements].find((e) => e.name === name)?.value;
    const body = new FormData(form);
    const missing = [];
    const problems = [];
    let filled = 0;
    for (const key of new Set(body.keys())) {
      const m = key.match(/^(.*)\[translation\](\[value\])?$/);
      if (!m) continue;
      const [, name, rich] = m;
      const source = value(key.replace('[translation]', '[source]')) ?? '';
      const text = norm(source);
      // The form shows an unset value as ∅, and saves ∅ literally if sent.
      if (!text || text === EMPTY) {
        body.set(key, '');
        continue;
      }
      let next = memory.get(text);
      if (next === undefined) {
        if (KEEP.test(text) || options.keep?.includes(text)) next = source;
        else {
          missing.push(source);
          continue;
        }
      }
      if (next.includes(EMPTY)) problems.push(`${name}: translation contains ∅`);
      if (tags(source).join() !== tags(next).join())
        problems.push(`${name}: HTML tags differ from the original`);
      // Updating a translation later does not change its text format, so the
      // original must have the right one before the first publish.
      const want = options.format === undefined ? 'canvas_html_block' : options.format;
      if (rich && want && tags(source).length) {
        const has = value(`${name}[source][format]`);
        if (has !== want)
          problems.push(`${name}: original has format "${has || ''}", not "${want}"`);
        else body.set(`${name}[translation][format]`, want);
      }
      body.set(key, next);
      filled += 1;
    }
    return { body, filled, missing, problems };
  }

  async function publish(path, options = {}) {
    const { form, error, status } = await open(path);
    if (!form) return { path, ok: false, status, error };
    const { body, filled, missing, problems } = plan(form, options);
    const summary = { path, filled, missing, problems };
    if (options.dry) return { ...summary, ok: !missing.length && !problems.length };
    if (missing.length || problems.length) return { ...summary, ok: false };
    body.append('op', 'Publish Translation');
    const r = await fetch(form.getAttribute('action'), {
      method: 'POST',
      body: new URLSearchParams(body),
      credentials: 'same-origin',
    });
    const text = messages(parse(await r.text()));
    const ok = r.ok && /has been accepted/i.test(text);
    return ok
      ? { ...summary, ok }
      : { ...summary, ok, status: r.status, error: text.slice(0, 300) };
  }

  // Every translatable item of one entity type, across the list's pages.
  async function list(type, lang) {
    const found = new Map();
    for (let page = 0; page < 200; page += 1) {
      const { r, d } = await get(
        `/admin/translations?entity_type=${type}&langcode=${lang}&page=${page}`,
      );
      if (!r.ok) throw new Error(`translation list: HTTP ${r.status}`);
      const before = found.size;
      for (const tr of d.querySelectorAll('main table tbody tr')) {
        const href = tr
          .querySelector('a[href*="/admin/translate/"]')
          ?.getAttribute('href');
        if (href)
          found.set(href, {
            href,
            title: norm(tr.cells[0]?.textContent),
            status: norm(tr.cells[1]?.textContent),
          });
      }
      if (found.size === before) break;
    }
    return [...found.values()];
  }

  // One write at a time (parallel writes can deadlock Source); reads in fours.
  function run(paths, options = {}) {
    if (state.running) return 'already running';
    Object.assign(state, {
      done: 0,
      total: paths.length,
      running: true,
      results: [],
      missing: [],
    });
    const queue = [...paths];
    const seen = new Set();
    let refused = 0;
    const worker = async () => {
      while (queue.length && refused < 3) {
        const path = queue.shift();
        let result;
        try {
          result = await publish(path, options);
        } catch (e) {
          result = { path, ok: false, error: String(e) };
        }
        refused = [429, 503].includes(result.status) ? refused + 1 : 0;
        state.results.push(result);
        for (const s of result.missing || []) seen.add(s);
        state.missing = [...seen];
        state.done += 1;
      }
    };
    const workers = options.dry ? 4 : 1;
    Promise.all(Array.from({ length: workers }, worker)).then(() => {
      state.running = false;
    });
    return `started ${paths.length}`;
  }

  const report = () => ({
    done: state.done,
    total: state.total,
    running: state.running,
    ok: state.results.filter((r) => r.ok).length,
    missingStrings: state.missing.length,
    failed: state.results.filter((r) => !r.ok).slice(0, 10),
  });

  const picker = () => {
    const input = document.createElement('input');
    input.type = 'file';
    input.id = 'sitecopy-tm';
    document.body.prepend(input);
    return input.id;
  };
  const loadFile = async () =>
    load(JSON.parse(await document.getElementById('sitecopy-tm').files[0].text()));

  window.sitecopyI18n = {
    load,
    loadFile,
    picker,
    list,
    publish,
    run,
    state: report,
    missing: (from = 0, count = 50) => state.missing.slice(from, from + count),
  };
  return 'sitecopyI18n ready';
})();
