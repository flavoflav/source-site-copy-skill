# Operator UI

UI for the person running site-copy. It presents choices and results. It never
changes a gate, a score, or what needs approval.

Use the richest surface the client has, and drop a level when it isn't there:

| Surface | Use for | Fallback |
|---|---|---|
| Question tool (`AskUserQuestion`) | the language questions, the Step 0.5 round, the push question | plain-text question, then wait |
| Inline widget tool | a form when the choices don't fit the question tool, per-pass summary | a Markdown table |
| `recon/ui/dashboard.html` | reviewing scores and screenshots | `recon/screens/review/*-sbs-full.png` |

## Checkpoints

Step 0.5 asks about languages first, on its own (is the site multilingual, then
which languages), then **one round of questions**. Keep that to one: push contract, content
types, component library and viewport targets go out together (four is the question tool's limit). If there are more repeated prefixes
than the question tool can hold, send all four as one widget form instead.

In a form, give each prefix a row with its count and an example URL, and a
"content type" or "static page" toggle. Start every toggle unset, because the
choice is the user's. The submit button sends the selections back as a chat
message (`sendPrompt` in widget clients). Write `recon/content-types.json`,
`recon/component-library.json` and `recon/viewports.json` (`viewports.py init`) only from that message or a typed answer.

The push question in Step 8 names the target host. A checkpoint is answered only
by the user's reply: a rendered widget, a default, or silence is not an answer.

## Dashboard

`scripts/diff_pass.sh` rebuilds it after every pass. To rebuild it alone:

```bash
python3 scripts/build_dashboard.py .
```

It writes `recon/ui/dashboard.html` from `recon/parity.json` and the screenshots:
one row per page and viewport with its own target, worst first, with side-by-side, overlay and diff-mask
views and any recorded page ceiling. Give the user the file path.

Read the status column literally. "Gates met" is everything a script can check. Whether
someone opened the side-by-side is not in the ledger. A down arrow means the latest score is more than a point under
the best one recorded: find out why before the next fix.

After the script runs, say in one or two lines what changed since the last pass.
A summary widget is optional and must take its numbers from the ledger.

## Sharing

The dashboard is a local file holding screenshots of someone else's site. Publish
or send it anywhere only when the user asks.
