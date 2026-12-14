#!/usr/bin/env python3
"""build_dashboard.py [project_dir] [--target 97]

Writes recon/ui/dashboard.html from recon/parity.json and the screenshots on disk.
Read-only over the run: it reports the ledger and never re-scores anything.
"""
import argparse
import json
import os
from pathlib import Path

WIDTHS = {1440: ("desktop", "desktop", "wb"), 375: ("mobile", "mobile", "wb-mobile")}


def load(path, default):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return default


def verdict(entry, target):
    """Score and height gates only. The functional checklist is not in the ledger."""
    score, blank, self_ = (entry.get(k) for k in ("parity", "blank", "self"))
    if score is None or blank is None or self_ is None or self_ <= 99.9 or score - blank < 10:
        return "void"
    height = entry.get("heightDeltaPct")
    if height is None or abs(height) > 10:
        return "height"
    return "met" if score >= target else "below"


def first_existing(recon, out_dir, *names):
    for name in names:
        path = recon / name
        if path.is_file():
            # mtime query so a reload after a new pass never shows a cached image
            return f"{os.path.relpath(path, out_dir)}?v={int(path.stat().st_mtime)}"
    return None


def collect(recon, out_dir, target):
    ledger = load(recon / "parity.json", {})
    slugs = [p["slug"] for p in load(recon / "pages.json", []) if "slug" in p]
    # Page entries are lists; _ceiling, ceilings and knownCeilings are not pages.
    slugs += [
        k for k, v in ledger.items()
        if k not in slugs and k != "knownCeilings" and not k.startswith("_") and isinstance(v, list)
    ]

    page_ceilings = ledger.get("ceilings") or {}
    rows = []
    for slug in slugs:
        entries = [e for e in ledger.get(slug, []) if isinstance(e, dict)]
        for width, (bp, live_dir, build_dir) in WIDTHS.items():
            # Ledger order is chronological; pass numbers are not always monotonic.
            history = [e for e in entries if e.get("width", 1440) == width]
            live = first_existing(recon, out_dir, f"screens/{live_dir}/{slug}.png")
            build = first_existing(recon, out_dir, f"screens/{build_dir}/{slug}.png")
            if not history and not live:
                continue
            latest = history[-1] if history else None
            valid = [e["parity"] for e in history if verdict(e, target) != "void"]
            rows.append({
                "slug": slug,
                "width": width,
                "status": verdict(latest, target) if latest else "unmeasured",
                "cap": page_ceilings.get(slug),
                "score": latest.get("parity") if latest else None,
                "best": max(valid) if valid else None,
                "blank": latest.get("blank") if latest else None,
                "height": latest.get("heightDeltaPct") if latest else None,
                "pass": latest.get("pass") if latest else None,
                "ts": latest.get("ts") if latest else None,
                "history": [e.get("parity") for e in history],
                "live": live,
                "build": build,
                "diff": first_existing(recon, out_dir, f"diffs/{slug}-{bp}-diff.png",
                                       *([f"diffs/{slug}-diff.png"] if width == 1440 else [])),
            })
    ceiling = ledger.get("_ceiling") or {}
    return {"target": target, "ceiling": ceiling.get("parity"), "rows": rows}


PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Site copy parity</title>
<style>
:root{--bg:#fff;--fg:#1a1a1a;--dim:#666;--line:#ddd;--sel:#eef3ff;--ok:#146c2e;--bad:#a4262c;--warn:#8a5a00}
@media(prefers-color-scheme:dark){:root{--bg:#161616;--fg:#eee;--dim:#aaa;--line:#383838;--sel:#24304a;--ok:#5fd07f;--bad:#ff8a8f;--warn:#f0b64a}}
*{box-sizing:border-box}
body{margin:0;padding:16px;background:var(--bg);color:var(--fg);font:14px/1.45 system-ui,sans-serif}
h1{font-size:18px;margin:0 0 4px}
p{margin:0 0 12px;color:var(--dim)}
.table{overflow-x:auto}
table{border-collapse:collapse;width:100%}
th,td{text-align:left;padding:6px 10px;border-bottom:1px solid var(--line);white-space:nowrap}
td.n{text-align:right;font-variant-numeric:tabular-nums}
tr[aria-selected=true]{background:var(--sel)}
button{font:inherit;color:inherit;background:none;border:1px solid var(--line);border-radius:4px;padding:3px 10px;cursor:pointer}
button[aria-pressed=true]{background:var(--sel)}
td button{border:0;padding:0;text-decoration:underline}
.met{color:var(--ok)}.below,.height{color:var(--bad)}.void,.unmeasured{color:var(--warn)}
.tools{display:flex;gap:8px;align-items:center;margin:16px 0 8px;flex-wrap:wrap}
#view{height:80vh;overflow:auto;border:1px solid var(--line)}
.side{display:grid;grid-template-columns:1fr 1fr;gap:8px;align-items:start}
figure{margin:0}
figcaption{position:sticky;top:0;background:var(--bg);padding:4px 8px;border-bottom:1px solid var(--line);z-index:1}
img{display:block;width:100%}
.over{position:relative;margin:0 auto}
.over img+img{position:absolute;top:0;left:0}
svg{vertical-align:middle}
</style>
</head>
<body>
<h1>Site copy parity</h1>
<p id="summary"></p>
<div class="table"><table>
<thead><tr><th>Page</th><th>Width</th><th>Status</th><th>Latest</th><th>Best</th><th>Blank floor</th><th>Height &Delta;</th><th>Pass</th><th>Trend</th></tr></thead>
<tbody id="rows"></tbody>
</table></div>
<div class="tools">
  <strong id="current"></strong>
  <button data-mode="side">Side by side</button>
  <button data-mode="over">Overlay</button>
  <button data-mode="diff">Diff mask</button>
  <label id="fade" hidden>Build opacity <input type="range" min="0" max="100" value="50"></label>
</div>
<div id="view"></div>
<script id="data" type="application/json">__DATA__</script>
<script>
const D = JSON.parse(document.getElementById('data').textContent);
const $ = s => document.querySelector(s);
const el = (tag, props = {}, ...kids) => { const n = Object.assign(document.createElement(tag), props); n.append(...kids); return n; };
const LABEL = {met:'score + height met', below:'below target', height:'height off', void:'void: controls failed', unmeasured:'not measured'};
const ORDER = {void:0, height:1, below:2, unmeasured:3, met:4};
const rows = D.rows.slice().sort((a, b) => ORDER[a.status] - ORDER[b.status] || (a.score ?? 0) - (b.score ?? 0));
let selected = 0, mode = 'side';

const met = rows.filter(r => r.status === 'met').length;
$('#summary').textContent = `${met} of ${rows.length} page/width pairs meet the ${D.target}% score and height gates. `
  + `Capture ceiling: ${D.ceiling ?? 'not recorded'}. The functional checklist is not in the ledger, so this is not a pass report.`;

const num = v => el('td', {className:'n', textContent: v ?? '–'});
function spark(values) {
  const td = el('td');
  if (values.length < 2) return td;
  const pts = values.map((v, i) => `${(i / (values.length - 1) * 78 + 1).toFixed(1)},${(23 - (v ?? 0) * .22).toFixed(1)}`).join(' ');
  td.innerHTML = `<svg width="80" height="24" role="img" aria-label="score history"><polyline points="${pts}" fill="none" stroke="currentColor"/></svg>`;
  return td;
}

rows.forEach((r, i) => {
  const name = el('button', {textContent: r.slug, onclick: () => { selected = i; show(); }});
  const drop = r.best != null && r.score != null && r.best - r.score > 1;
  const latest = num(r.score);
  if (drop) { latest.className = 'n below'; latest.title = 'Below the best recorded score'; latest.textContent += ' ▼'; }
  $('#rows').append(el('tr', {}, el('td', {}, name), num(r.width),
    el('td', {className: r.status, title: r.cap?.reason ?? '',
      textContent: LABEL[r.status] + (r.cap ? ` (page ceiling ${r.cap.value})` : '')}),
    latest, num(r.best), num(r.blank), num(r.height == null ? null : r.height + '%'), num(r.pass), spark(r.history)));
});

const shot = (src, label) => el('figure', {}, el('figcaption', {textContent: label}),
  src ? el('img', {src, alt: label}) : el('p', {textContent: 'No screenshot on disk.'}));

function show() {
  const r = rows[selected];
  if (!r) return;
  [...$('#rows').children].forEach((tr, i) => tr.setAttribute('aria-selected', i === selected));
  document.querySelectorAll('[data-mode]').forEach(b => b.setAttribute('aria-pressed', b.dataset.mode === mode));
  $('#current').textContent = `${r.slug} @ ${r.width}`;
  $('#fade').hidden = mode !== 'over';
  const view = $('#view');
  view.replaceChildren();
  if (mode === 'side') view.append(el('div', {className:'side'}, shot(r.live, 'Live'), shot(r.build, 'Build')));
  else if (mode === 'diff') view.append(shot(r.diff, 'Changed pixels'));
  else if (r.live && r.build) {
    const top = el('img', {src: r.build, alt: 'Build'});
    top.style.opacity = $('#fade input').value / 100;
    const box = el('div', {className:'over'}, el('img', {src: r.live, alt: 'Live'}), top);
    box.style.maxWidth = r.width + 'px';
    view.append(box);
  } else view.append(el('p', {textContent: 'Overlay needs both screenshots.'}));
}

document.querySelectorAll('[data-mode]').forEach(b => b.onclick = () => { mode = b.dataset.mode; show(); });
$('#fade input').oninput = e => { const top = $('.over img+img'); if (top) top.style.opacity = e.target.value / 100; };
show();
</script>
</body>
</html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", nargs="?", default=".")
    parser.add_argument("--target", type=float, default=97.0)
    args = parser.parse_args()

    recon = Path(args.project).resolve() / "recon"
    if not (recon / "parity.json").is_file():
        raise SystemExit(f"no ledger at {recon / 'parity.json'}; run Step 7 first")
    out_dir = recon / "ui"
    out_dir.mkdir(exist_ok=True)

    data = collect(recon, out_dir, args.target)
    out = out_dir / "dashboard.html"
    out.write_text(PAGE.replace("__DATA__", json.dumps(data).replace("<", "\\u003c")))

    counts = {}
    for row in data["rows"]:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    print(f"{out}  {len(data['rows'])} rows  {counts}")


if __name__ == "__main__":
    main()
