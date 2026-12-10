# Build method: fragments, splices, checks, looking at it

The prototype is one large file. It is never rewritten whole and never hand-edited in place.
Every change is a fragment under `03_Prototype/src/`, spliced in by an anchor that must match
exactly once, after a snapshot, followed by a check that rolls the change back if it fails.

## The tools (all in `_tools/prototype/`)

| Command | Does |
|---|---|
| `python _tools/prototype/splice.py --init` | copy the starter to the deliverable name once; record it in project.json |
| `python _tools/prototype/splice.py --list` | regions and their line numbers |
| `python _tools/prototype/splice.py --extract data --to 03_Prototype/src/data.js` | write a region to a fragment so you can edit it |
| `python _tools/prototype/splice.py --label "new data" --region data --with 03_Prototype/src/data.js` | put the fragment back (markers kept) |
| `python _tools/prototype/splice.py --label "fix title" --find 03_Prototype/src/a.txt --replace 03_Prototype/src/b.txt` | replace one exact piece of text (must occur exactly once) |
| `python _tools/prototype/splice.py --label "round 2" --plan 03_Prototype/src/round-2.json` | several edits at once; any bad anchor means nothing is written |
| `python _tools/prototype/splice.py --label version --stamp` | write project.json `prototype.version` into the file |
| `python _tools/prototype/tokens.py --from 01_Research/palette.json` | colours from the measured palette, with a contrast gate |
| `python _tools/prototype/embed_shot.py "<image>" --id legacy-home` | embed a real legacy screenshot (JPEG or PNG, whichever is smaller) |
| `python _tools/prototype/check_proto.py [--scenes]` | every static check, a headless boot, reqs.json scene coverage; `--scenes` opens every scene |

A plan file is a JSON list: `{"region": "data", "with": "03_Prototype/src/data.js"}`,
`{"find": "exact text", "replace": "new text"}` or `{"find_file": "...", "replace_file": "..."}`.
Short anchors can go inline with `--find-text` and `--replace-text`. Write fragment and plan
files with the Write tool, never with shell heredocs (quotes break) and never through `sed`.

## What happens on every write

1. All anchors are checked first. A missing or repeated anchor writes nothing and says which.
2. The current file is copied to `03_Prototype/snapshots/proto-<n>-before-<label>.html`.
3. The change is written and `check_proto.py` runs (static checks plus a headless boot).
4. If the check fails, the broken version is kept as `proto-<n>-failed-<label>.html` and the
   prototype is restored exactly. Read the failure, fix the fragment, splice again.

To undo a change that passed but was wrong, copy the matching `before` snapshot back over the
prototype (the snapshot is the whole file) and splice again from there.

## Working rhythm

- Extract a region, edit the fragment, splice it back, one region per splice with a short label.
- Prefer region splices for whole sections and find/replace for small fixes.
- After any splice that changes behaviour, run `check_proto.py --scenes` (about 25 seconds).
- Use the browser's console only to measure and explore, never to change the deliverable.
- Keep the fragment files: they are the readable history of the build.

## What check_proto.py proves (and what it does not)

Proves: each script and all scripts together parse (`node --check`; a name declared twice
across scripts is caught), JSON slots are valid, no external URLs, `@import`, `url(//...)`,
`type=module`, import/export or network calls, no em or en dash in any form (the character,
a JavaScript or CSS escape, a named or numeric HTML entity) or in the file name, `window.DEMO` exists, the
three briefing slots exist exactly once with the right tags, the credit line, PROTOTYPE chip
and "All data is fictional" are present outside comments, size under 16 MB, no private name,
the page boots headless with no script errors, every scene in `reqs.json` exists, the text in
every live preview reaches 4.5:1, and the opening claims only what is in `00_Inputs` (every "What
you gave us" card names its file there; the hero's old side is a file there or is marked
illustrative, with a caption that does not claim a screenshot was sent). With `--scenes` it also
opens every scene and every role's home at 375 x 812 and 1440 x 900 and fails any text cell
narrower than its own text (a name squeezed to a few pixels, text spilling over its
neighbours). While the opening still holds the starter's own sample sources (straight after
`--init`), a source missing from 00_Inputs is a warning, so early splices such as `tokens.py` are
not refused; once the sources are edited it fails. It warns while starter content remains, when a build platform is named, and when an
input has no card on the opening.

Does not prove: that it looks right, fits, or tells the story. That is the next section.
Set `DC_CHECK_VERBOSE=1` to list every squeezed text cell it finds.

## Looking at it

Measure first, then look. Preferred, when the QA tools are present:

1. `python _tools/qa/shots.py --hashes` (every role x screen, the opening and every scene)
2. `python _tools/qa/shots.py --probe` measures overflow, clipping, double scrollbars, inner
   scroll, sticky overlap and contrast at every viewport. Fix every defect, run it again. Probe
   the states the walk cannot reach one at a time with `--hash` (each story beat,
   `#/welcome?story=1&beat=<n>&shot=1`, and each opening section, `#/welcome?at=op-sign&shot=1`).
   `python _tools/qa/check_motion.py --gate` checks every duration and every story beat's hold.
3. `python _tools/qa/shots.py --matrix --shot` then read the contact sheets in
   `03_Prototype/qa/sheets/` as a designer would: hierarchy, alignment, empty space, colour
   at about 5%, nothing that reads as presenter wording.

Without the QA tools, take headless screenshots with the shared helper:

```
python -c "import sys; sys.path.insert(0,'_tools'); from common import browser, dcstate; from pathlib import Path; d=dcstate.load('.'); p=Path(d['prototype']['file']); browser.screenshot(browser.file_url(p,'#/board?role=dispatcher&scene=today&shot=1'), '03_Prototype/qa/board-1440.png', 1440, 900, 1, 6000)"
```

Then read the PNG. `browser.screenshot` frames an exact viewport at any width, 375 included
(`..., 375, 812, 1, 6000)`), so phone sizes need no other browser. To read state after the
scripts ran (for example `data-demo-errors` on `<html>`), `browser.dump_dom(url, width, height,
budget_ms)` returns the page's DOM.

### Measuring in a browser

Serve the project with the preview server in `.claude/launch.json` (or
`python -m http.server <port> --bind 127.0.0.1`), open the prototype, set the viewport, then
call `await DEMO.go(hash)` for each role home and scene and measure:
`document.documentElement.scrollWidth > clientWidth` (horizontal overflow), elements whose
right edge passes the viewport, elements with `overflow: hidden` whose `scrollWidth` exceeds
`clientWidth` and hold text (clipping), elements with `overflow: auto` that actually scroll
(inner scroll), and `data-demo-errors`. Do it at 1366x768, 1440x900, 1920x1080, 2560x1440,
768x1024 and 375x812. Never `location.reload()` and measure in the same call. If the browser
pane is shared with the person, use a separate tab and tell them before you drive it.

### Fit targets

- 1440x900: each role's home fits without page scroll when the brief says it must (the
  sample board does); elsewhere page scroll is fine, inner scroll is not.
- 1920 and 2560: content fills the width (rem sizing scales the type up at 1700 and 2200 px);
  no huge empty bands.
- 768: the rail becomes a top strip; two-column screens stack.
- 375: everything in one column, no horizontal scroll, the top bar keeps the PROTOTYPE chip.
