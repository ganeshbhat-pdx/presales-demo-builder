# Subagent brief: screen and overlay inventory from the prototype

Use when the prototype file is long. Start one Agent (general-purpose, no model override) with the
text below, filling in the two paths. Check what comes back against the screenshots in
`05_BRD/shots/` before using it; the subagent can misread code.

---

Read the single-file HTML prototype at `<full path to the prototype>` and the model of its roles,
screens and scenes at `<project>/05_BRD/build/demo-model.json`. Do not edit anything. Do not run a
browser. Return JSON only, under about 1,500 words, with this shape:

```json
{ "screens": [{ "id": "", "title": "", "roles": [], "onScreen": "", "states": "",
                "opens": [], "enforces": "", "complexity": "", "size": "S|M|L" }],
  "overlays": [{ "name": "", "type": "Modal|Drawer|Popover|Toast|Full screen|Menu",
                 "from": ["screen id"], "shell": false, "behaviour": "" }],
  "notes": ["anything that looked unfinished, inconsistent or contradicts its own rules"] }
```

For every screen in `DEMO.screens`:
- `onScreen`: the regions and controls actually rendered, in reading order, in plain words.
- `states`: every variant the code renders: empty, loading, error, blocked, read-only, and what changes
  per role (look at `can(...)` checks and role conditions).
- `opens`: every modal, drawer, popover, toast, confirmation or full-screen view this screen itself can
  open. Overlays the app shell opens on every screen (a command palette, the persona menu) are not a
  screen's own: list them once in `overlays` with `"shell": true` and `from` naming the screens that have
  them, and leave them out of each screen's `opens`.
- Every dialog a scene shows open (`demo-model.json` `scenes[].dialog`, recorded when the scenes were
  replayed) must be one of the `overlays`, with that scene's screen in its `from`: the BRD build fails
  otherwise.
- `enforces`: the validation messages and rule checks this screen applies, in plain words.
- `complexity` and `size`: what makes the screen more than a list and a form; S, M or L relative to
  the other screens.

Rules: describe only what the code does, not what it should do. Plain sentences, Australian English, no
em or en dashes, no estimates in days or dollars. Describe people by role; the persona names in the
prototype are fictional and must not be copied into the answer. Ignore the opening page, the persona
switcher, the For PDX briefing and anything marked as presenter-only: they are scaffolding.
