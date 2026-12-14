# Operator UI

UI for the person running site-copy. It presents choices and results. It never
changes a gate, a score, or what needs approval.

Use the richest surface the client has, and drop a level when it isn't there:

| Surface | Use for | Fallback |
|---|---|---|
| Question tool (`AskUserQuestion`) | the Step 0.5 round, the push question | plain-text question, then wait |
| Inline widget tool | a form when the choices don't fit the question tool, per-pass summary | a Markdown table |
| `recon/ui/dashboard.html` | reviewing scores and screenshots | `recon/screens/review/*-sbs-full.png` |

## Checkpoints

Step 0.5 asks **one round of questions**. Keep it to one: push contract, content
types and component library go out together. If there are more repeated prefixes
than the question tool can hold, send all three as one widget form instead.

In a form, give each prefix a row with its count and an example URL, and a
"content type" or "static page" toggle. Start every toggle unset, because the
choice is the user's. The submit button sends the selections back as a chat
message (`sendPrompt` in widget clients). Write `recon/content-types.json` and
`recon/component-library.json` only from that message or a typed answer.

The push question in Step 8 names the target host. A checkpoint is answered only
by the user's reply: a rendered widget, a default, or silence is not an answer.

## Dashboard

After each Step 7 measurement pass, and before the Step 8 report:

```bash
python3 scripts/build_dashboard.py . --target 97
```

It writes `recon/ui/dashboard.html` from `recon/parity.json` and the screenshots:
one row per page and width, worst first, with side-by-side, overlay and diff-mask
views and any recorded page ceiling. Give the user the file path. In a fleet,
only the lead runs it.

Read the status column literally. "Score + height met" covers gates 1 to 3 of the
six. Layout ledger, render assertions, side-by-side review and functional deltas
are still yours. A down arrow means the latest score is more than a point under
the best one recorded: find out why before the next fix.

After the script runs, say in one or two lines what changed since the last pass.
A summary widget is optional and must take its numbers from the ledger.

## Sharing

The dashboard is a local file holding screenshots of someone else's site. Publish
or send it anywhere only when the user asks.
