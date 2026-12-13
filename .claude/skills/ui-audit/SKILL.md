---
name: ui-audit
description: Use after changing anything in src/oracle/web/static (layout, CSS, a new control or view) and before calling dashboard work done. Runs the layout audit over every dashboard view at two widths and lists clipped text, cut-off placeholders, mismatched control heights, page overflow, raw null/undefined values, SVG labels spilling out of their boxes and JS errors.
---

# UI audit

`tests/ui/audit.mjs` opens every dashboard view in headless Chrome at 1700px and 1280px, runs the checks in `tests/ui/checks.js` and exits 1 on any finding.

```sh
node tests/ui/audit.mjs http://127.0.0.1:8000 [--shots <dir>]
```

- The server must already be running (see `src/oracle/web/AGENTS.md`). Restart it after Python changes; static files reload on their own.
- `CHROME` names the browser (default: the newest Playwright Chromium in `~/.cache/ms-playwright`). `CHROME_LIBS` is added to `LD_LIBRARY_PATH` where Chrome's system libraries are missing.
- `--shots` saves one screenshot per view and width. Look at them: the audit catches measurable defects, not taste.

## Fixing findings

- `placeholder-cut`: shorten the placeholder or widen the input.
- `control-heights`: controls in one row share the 32px height. Use a plain `button` or `.btn`, not `.btn-sm`, next to inputs and selects.
- `text-clipped`: an ellipsis is fine when the element or a near ancestor has a `title` with the full text. Otherwise make room.
- `raw-value`: usually `replaceChildren(..., null)`, which renders the text "null". `h()` drops null children; `replaceChildren` does not.
- `svg-text-overflow`: a label is longer than the rect beside it in the same group. Shorten it or size the rect from the text.
- `empty-view` or a `js-error`: the view did not render. Run `node --check` on the changed file.

To add a view, append it to `views()` in `audit.mjs`. To add a check, add it to `checks.js` and make sure it fails on a known bad page first. An element opts out of one check with `data-ui-allow="<check>"`; use it only for deliberate designs.
