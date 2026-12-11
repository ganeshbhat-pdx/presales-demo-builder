---
name: verify
description: Test the prototype properly before anyone sees it - every screen for every role at laptop, big-monitor, tablet and phone sizes, plus every animation - then fix everything that is cut off, overlapping, hard to read, scrolling twice, moving too fast or too slowly, or saying something it should not. Use when someone says "test it", "check the prototype", "does it fit on my screen", "it looks wrong on my monitor", "the animations feel off", or when the build reaches the Test step.
user-invocable: false
---

# Test the prototype (stage `verify`)

The prototype must fit and read cleanly at **1366x768, 1440x900, 1920x1080, 2560x1440, 768x1024
and 375x812**, for every role, on every screen and in every scene, with nothing clipped, overlapping,
scrolling twice, low in contrast or showing internal wording, and its motion must feel right:
never too fast or too slow, story beats long enough to read, and still when the computer asks
for less motion. This stage measures all of that in a real browser, looks at every page, fixes
every defect and measures again until nothing is left. Fix everything found; never hand the
person a menu of defects to choose from.

`dc` below means `python _tools/scaffold/dc.py`. All commands run from the project root.

## 0. Start

1. `dc stage verify doing`
2. Read `.demo-builder/feedback.md` and follow every line in it.
3. `dc status --json`: note `prototype` (`file`, `version`, `frozenAt`) and `previewPort`.
   If `frozenAt` is set the prototype is frozen: measure and report only, make no
   edits, and ask with AskUserQuestion whether to unfreeze to fix what you found (options:
   "Unfreeze and fix" - the prototype changes before the demo; "Leave it frozen" - the defects stay
   and are listed in the handover notes).
4. Tell the person in one line: "Testing the prototype at six screen sizes now. This takes a few
   minutes."

## 1. Static check

`python _tools/prototype/check_proto.py --scenes`

Fix every failure before measuring (section 7). Warnings are read and judged, not ignored.

## 2. Measure every page at every size

```
python _tools/qa/shots.py --hashes
python _tools/qa/shots.py --probe
```

- `--hashes` reads the roles, screens and scenes from the prototype itself and writes
  `03_Prototype/qa/hashes.json` (every role x screen, the opening page, every scene).
- `--probe` runs `qa_probe.js` inside the prototype in a headless browser at exactly each size,
  walks every page in that list and measures it. It prints one summary line per size and one
  line per defect (type, CSS selector, measurement, sizes, pages). Exit 1 means defects.
  Full results: `03_Prototype/qa/probe-<size>.json` (grep them; do not read them whole).
- Over about 80 pages, run it in the background or one or two sizes at a time
  (`--viewports 1366x768,1440x900`). A run that cannot finish says why in plain words.

What each defect type means and how it is measured: `references/checks.md`.

## 3. Look at every page

```
python _tools/qa/shots.py --matrix
```

**On autopilot (fast lane)**: the probe in section 2 already measures every page at all six
sizes, so the eye pass covers three: `python _tools/qa/shots.py --matrix --viewports
1366x768,1920x1080,375x812` (laptop, big monitor, phone; tablet and 1440 sit between them and the
probe covers their geometry). Do not read the sheets yourself: start the sheet reading and the
browser pass of section 4 together, in one message, as `demo-builder:prototype-qa` agents in the
background (they run on Sonnet), one per size for the sheets with the "Looking at the sheets"
list from `references/checks.md`, plus the review panel's `prototype` round (sales pitcher,
designer, client; `../build-demo/references/autopilot.md` section 8), and fix the motion and
language findings (sections 5 and 6) while they work. Their findings join the fix list in section 7. After a round of fixes, re-shoot only the pages you changed, at one size.

One screenshot per page per size, then labelled contact sheets (6 per sheet) in
`03_Prototype/qa/sheets/<size>-NN.jpg`. Roughly one second per screenshot with six running at
once; over about 100 screenshots, start it with `run_in_background` and wait for it.

**Read every sheet** with the Read tool. The probe measures geometry; your eyes catch the rest:
the list of what to look for is in `references/checks.md` ("Looking at the sheets"). Note each
visual defect with its sheet and tile (`1366x768-02 tile 4`, the tile label names the page).

## 4. Browser pass: pop-ups and refresh

Deep links cannot open menus and dialogs, and only a real browser can reload. The
`prototype-qa` agent does both, plus its own walk, with the Playwright browser. How to start the
preview server, how many agents to start and the exact prompt: `references/browser-pass.md`.

- Never use the person's own browser pane for this.
- No Playwright tools at all: skip this section and say in the stage note that pop-ups and
  refresh were not browser-checked.

## 5. Language and audience check

`python _tools/qa/sweep.py`

Fix every finding in the prototype or `03_Prototype/src/` now: dashes, real names, contact
details, presenter or internal wording, scope words (BRD, work package), codenames, outside
web addresses, counts that do not match the requirements register. Findings in other files
belong to their own stages; note them for handover.

## 6. Motion that feels right

`python _tools/qa/check_motion.py --gate`

If `_tools/qa/check_motion.py` is missing, the project's helpers are older than the plugin: run
`python "<plugin root>/templates/scaffold/scaffold.py" --project . --force-tools` once (the plugin
root is two levels up from this skill's base directory), then run the check.

It reads every finished page in the project (the prototype with its For PDX player, the Instant
Expert pack, the Demo Studio and, later, the run-sheet) and judges every transition, animation
and script tween, every story beat and every briefing chapter against the bounds the user set:

| what | must be |
|---|---|
| a transition, animation or script tween | 120 to 900 ms (a hover or press about 160 ms, panels and toasts 240 ms, moves 420 ms, story transitions 700 ms) |
| a number counting up | 900 to 1400 ms |
| a story beat or a briefing chapter | on screen for at least 2.5 s plus 0.23 s for every word it shows (the need stops growing at 14 s); a silent story beat never holds longer than 14 s |
| reduced motion | nothing moves, loops or draws itself when the computer asks for less motion; a fade may stay |

It switches reduced motion on in a headless browser and looks at every element on the page, and
counts the words of every story beat. One block per page: a score line, then `FAIL`, `WARN` and
`NOTE` lines, then `Result: PASS` or `Result: FAIL` (exit 1). `--json` gives the same as data.

- **Fix every `FAIL` in the prototype's own screens now** (section 7; recipes and the traps in
  `references/motion.md`). With `--gate` these are the only failures that block.
- Lines on the For PDX player (marked "in the For PDX player"), the run-sheet, the Instant
  Expert or the Demo Studio come from the plugin's own page templates. A rebuild would undo any
  edit, so never change them in the page or in `_tools/`: note them for the handover.
- `WARN` lines are read and judged. `NOTE ... could not tell` lines say plainly what the check
  could not measure (a timed sequence with several steps, how many words a toast shows): look at
  that part of the prototype yourself when it matters to the demo.

## 7. Fix everything

1. Make one list from sections 1 to 6. Merge duplicates (same selector, same cause).
2. Change the prototype only through the prototype skill's splice method:
   `python _tools/prototype/splice.py --label <what-changed> ...` (one `--plan` file per round of
   fixes). It snapshots the file first, checks it after, and puts it back if the check fails.
   Never edit the deliverable by hand.
3. Fix the cause, not the symptom. Recipes per defect type and the traps that caused them before
   are in `references/fixing.md` (layout and language) and `references/motion.md` (motion).
   Never "fix" by:
   - hiding or shrinking content (no `overflow: hidden` over text, no text under 14 px, no
     `display: none` on something a role needs);
   - adding `data-qa-ignore` (reserved for the For PDX launcher) or `data-qa-scroll-ok`
     (allowed only on a wide data table that genuinely needs to scroll sideways on a phone);
   - typing a number: every count on screen is computed from the data;
   - switching motion off to pass the motion check, marking something `motion: count-up` or
     `motion: story-clock` that is not one, or speeding the story up past reading time.
4. Keep the app's own rules intact: role guards in render and in every handler, seed data that
   tells one story, one persona per role.

## 8. Measure again until nothing is left

Repeat sections 1, 2, 5 and 6 after every round of fixes, section 3 for the pages you changed and
section 4 when a pop-up or the routing changed. Finish only when:

- `shots.py --probe` reports **0 defects at all six sizes**;
- `sweep.py` reports nothing in the prototype or its fragments;
- `check_motion.py --gate` ends `Result: PASS`;
- every sheet you looked at last is clean.

If the same defect survives three honest attempts, stop: `dc stage verify blocked --note
"<what and where>"` and tell the person plainly what is wrong and what you tried. Never loop
without end and never mark the stage done with a defect left.

## 9. Self-check before marking done

- `03_Prototype/qa/probe-*.json`: six files, each `"total": 0`, each newer than the prototype,
  and `demoVersion` equal to `prototype.version`.
- `03_Prototype/qa/sheets/`: newer than the prototype for every size you looked at.
- `hashes.json` page count matches the walk (`pages` in each summary line).
- The last `check_motion.py --gate` run came after the last change to the prototype.
- No `data-qa-ignore` or `data-qa-scroll-ok` added except as allowed in section 7.
- Snapshots exist in `03_Prototype/snapshots/` for every round of fixes.

## 10. Done

```
dc stage verify done --note "<pages> pages at 6 sizes: <fixed> problems fixed, none left"
```

Show it, as the `verify` row of `../build-demo/references/visual-moments.md` (from this skill's
base directory) says: `python _tools/studio/build_studio.py`, then
`python _tools/studio/card.py stage --stage verify --facts "<pages> pages at 6 sizes" "<found> problems found and fixed" "0 left"`
and send the PNG it prints with `SendUserFile` (`display: "render"`), or the stage widget when
the inline visual tool is offered. If the card fails, skip the picture silently.

Then, beside it, two or three plain lines, numbers first, no file paths, no tool names.
For example:

> I tested all 58 pages of the prototype at six screen sizes, from a phone up to a 27-inch
> monitor, and every animation in it. I found 17 problems (text cut off, two labels too faint to
> read, a story part that moved on before it could be read) and fixed all of them; a final check
> found none left. Next: the demo script.

If they correct anything along the way, record it first: `dc feedback "<their words>"`.
