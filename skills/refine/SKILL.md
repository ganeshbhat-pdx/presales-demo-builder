---
name: refine
description: Look at it together and polish it until it is perfect. Opens the piece being reviewed (the demo app, the Instant Expert pack, the plan, the Solution Blueprint, the research, the run-sheet, the For PDX briefing or the BRD) beside the chat, collects notes as pins on the page or in plain words, makes every change, shows before and after, and repeats until you say it is perfect, then carries on with the demo by itself. Use at every checkpoint, or when you say "I have feedback", "let me review it", "change this", "another round", "read my notes", "read my review notes", "here are my notes", "perfect, carry on", "undo the last round" or "pause".
user-invocable: false
---

# The refine loop (DESIGN 17.2)

Every human checkpoint runs this loop: open it, collect notes, change everything asked, show
before and after, ask "Perfect, or another round?", repeat until perfect, then hand back so the
demo carries on by itself (DESIGN 17.3). The person is a non-technical salesperson: plain words,
one picture, at most **three lines of text per message**. Never show paths (except a finished
deliverable's full path), script names, JSON, ids, "selector", "route", "hash" or "snapshot".

Commands run from the project root; `python` is `toolchain.python` in
`.demo-builder/project.json`. `refine` below means `python _tools/refine/refine_log.py`,
`review` means `python _tools/refine/make_review.py`, `dc` means `python _tools/scaffold/dc.py`.
If `_tools/refine/` is missing, the project's helpers are older than the plugin: run
`python "<plugin root>/templates/scaffold/scaffold.py" --project . --force-tools` once (the
plugin root is two levels above this skill's base directory).

**Autopilot and checkpoints.** When `mode` is `autopilot` or `checkpoints` (`dc mode`) and a stage
skill called this loop at its checkpoint (not the person asking to review something), do not open
the pane or wait. Run the self-review round in `../build-demo/references/autopilot.md` section 2
instead, then hand back exactly as after "Perfect" (step 6). One exception: in `checkpoints` mode
the `prototype` checkpoint is the team's third review moment and runs as written, with the pitch
and script opening shown beside it (`../build-demo/references/team-checkpoints.md` section 4). When the person asks to review a piece ("review the
prototype", "I have feedback"), this full loop runs as written, whatever the mode.

## Which checkpoint, and its reference

The caller names the checkpoint in this skill's args (`<checkpoint> [screen]`, for example
`prototype board?role=dispatcher`). Load its reference before step 2: what to open, where the
notes go, the stage's own rebuild and checks, how to show before and after, and where to hand
back.

| checkpoint | reference | opened as | called by (stage) | after "Perfect" |
|---|---|---|---|---|
| `research` | `references/research.md` | the Demo Studio, research wall | research (`research`) | research skill, its finish |
| `expert` | `references/expert.md` | the Instant Expert pack | instant-expert (`expert`) | instant-expert skill, its finish |
| `plan` | `references/plan.md` | the Demo Studio, plan sections | plan (`plan`) | plan skill, the go-ahead (8.3), then 8b |
| `blueprint` | `references/blueprint.md` | the Solution Blueprint | solution-design (inside `plan`) | solution-design skill, its step 8 |
| `prototype` | `references/prototype.md` | the demo app | prototype (`prototype`) | prototype skill, step 8 |
| `script` | `references/script.md` | the presenter run-sheet | demo-script (`script`) | demo-script skill, step 8 |
| `briefing` | `references/briefing.md` | the demo app with the For PDX player | pdx-briefing (`briefing`) | pdx-briefing skill, step 9 |
| `brd` | `references/brd.md` | the BRD pages as pictures (no pins: a PDF) | brd (`brd`) | brd skill, step 9 |

No checkpoint named: if `refine status --json` shows a loop open, use its `stage`; otherwise use
the stage that is `doing` in `dc status` (inside the plan stage, `blueprint` once
`02_Requirements/blueprint.json` exists and the plan is approved); if still unclear, ask once
with AskUserQuestion (the four most likely, each with a one-line preview of what opens).

## What the person may say, and what it means

The progress band shows a Refine band while a loop is open; its buttons submit these words.
They may also type them, or anything like them.

| they say | do |
|---|---|
| "Read my review notes", "Here are my notes", "Send my notes", "done", notes typed in the chat | step 3 |
| "Perfect, carry on", "looks good", "that's right", "Yes, build it" | step 6, Perfect (with no round made, approve straight away) |
| "Undo the last round" | step 6, Undo (only when `refine status --json` says `canUndo`) |
| "Another round", "one more thing" | step 6, Another round |
| "Continue building my demo" (the Continue button) while a loop is open | read the pins (step 3.1): any open pin or new chat note is step 3; none is the verdict question (step 6) |
| "Pause", "stop", "later", "Pause after this step" | `refine close --stage <checkpoint>`; one line ("Paused. Press Continue when you're ready."); end the turn. The stage stays in progress and the checkpoint opens again next time |
| "Open my demo studio", "Where is my demo up to?" | do that (build-demo, status), change nothing here, and say the loop is still open |

## 1. Start or resume the loop

1. Read `.demo-builder/feedback.md`: every earlier correction still holds in every round.
2. `refine status --stage <checkpoint> --json`. If `open` is false:
   `refine open --stage <checkpoint> --artefact <what the reference opens>`.
   If a loop is open and its `phase` is `applied`, go straight to step 6 (the verdict); if it is
   `collecting` and the person has just sent notes, go to step 3.
3. For the prototype (and briefing) only: if `prototype.frozenAt` is set in project.json, say in
   one line that it is frozen and ask before changing anything; no answer means no change.

## 2. Open it beside the chat

1. Make the review copy (it carries the Feedback button; the real file never does):
   `review --artefact <name> --stage <checkpoint> [--hash "<screen to start on>"]`
   Write a screen without its leading `#/` (`board?role=dispatcher`, `welcome`; Git Bash rewrites
   anything that starts with a slash, and the tools add it back) and a section of a long page
   with its `#` (`#jargon`). It prints `In the browser pane: <url>`. A refusal line is plain: fix
   the cause (usually the piece does not exist yet: run its stage first). Never copy the overlay
   into a deliverable.
2. Desktop app (the `mcp__Claude_Browser__*` tools exist, perhaps deferred: load
   `preview_list`, `preview_start`, `navigate` and `javascript_tool` with ToolSearch in one
   call): `preview_list`; reuse this project's server (configuration `prototype` or `studio`).
   Otherwise `preview_start` with `name: "prototype"` (`"studio"` for research and plan). If the
   running server's port differs from the url's, use the running port. Then `navigate` to the
   url.
3. No browser pane (terminal, other editors) or it fails: open the deliverable itself in their
   default browser (`start "" "<full path>"` on Windows, `open "<full path>"` on macOS) and
   collect notes in the chat only. Do not mention pins there.
4. Say what to look at, in one or two lines, then end the turn. For example:
   "The demo app is open on the right, on the dispatcher's board. Click Feedback to pin a note
   on anything, or just tell me here what to change. Say perfect when it's right."
   PDFs and pictures (the BRD): send the page pictures the reference names with `SendUserFile`
   (`display: "render"`) instead, and ask for notes in the chat.
   A reference may name a first question to ask in the same message (the research themes, the
   plan's go-ahead): ask it there instead of ending the turn, and act on the answer as it says.

## 3. Collect the notes (three ways, whichever they use)

1. **Pins** (pane only): run the READ expression from `_tools/refine/read_pins.js` with
   `javascript_tool` (action `javascript_exec`, the whole line as `text`; reproduced at the end
   of this file). Save the result with the Write tool to
   `.demo-builder/refine/<checkpoint>/pins-round-<n>.json` and run
   `refine pins --stage <checkpoint> --pins-json <that file>`. Each open pin has `n`, `note`,
   `text` (what the element says), `route` (the screen) and `rect`: use them to find what to
   change; never read a pin's selector out to the person.
2. **Chat**: every point they typed.
3. **Choices**: a note with an obvious set of answers ("make it pop", "a different colour",
   "shorter") gets one AskUserQuestion (up to four options, the consequence in each
   description, a `preview` sketch under 12 lines and 44 characters, ASCII only, as in
   `../build-demo/references/visual-moments.md`). Never ask what you can decide from the
   quality bars.

Record each correction that should stick beyond this round, in their words:
`dc feedback "<their words>"`. A pin about one word on one screen is not a standing rule; "we
call them depots" is.

Reply in one line with the count and that you are on it ("Got 4 notes: 3 pins and 1 from the
chat. Making the changes now."). Nothing to change ("looks good"): go to step 6 and offer
"Perfect, carry on" first.

## 4. Make every change

1. `refine snapshot --stage <checkpoint>` **before** touching anything (it keeps the files this
   checkpoint builds from and its deliverable, so "Undo the last round" can put them back).
2. Apply every note with the stage's own method, exactly as the reference says (for the
   prototype: fragments and `splice.py`, never hand edits of the big file). A note that would
   break a quality bar (a real logo, a real name, an invented number shown as real, a platform
   claim, days or dollars): do the nearest honest thing and say why in one line at the verdict.
3. Run the stage's own checks (the reference lists them) and fix until they pass.
4. Do only what was asked. No redesigns of things nobody mentioned.

## 5. Show it again, before and after

1. Rebuild the review copy with the same command as step 2.1, then `navigate` the pane to the
   new url (same screen; the address changes each build, so the page really reloads).
2. Mark the pins this round addressed as done: the DONE expression from `read_pins.js` with
   their ids in the last brackets. The page shows them ticked. Leave a pin open if it was not
   done, and say why at the verdict.
3. The picture: `python _tools/refine/compare.py --stage <checkpoint> --hash "<screen>"
   --pins <pins file>` (options per reference: `--viewport 375x812` for a phone note,
   `--pdf-pages 3,7` for the BRD). It prints `Compare: <png>` and `Changed: <n> areas`. Send
   the PNG with `SendUserFile` (`display: "render"`, `status: "normal"`). Notes on several
   screens: one picture per screen, at most three. `Changed: 0 areas` on a screen you changed
   means you are looking at the wrong screen or the change did not land: find out before
   sending. An "After" side that shows a blank page means the browser could not open the file
   (a very long folder path): send the stage's own picture instead (the reference names it).
4. Log the round: `refine round --stage <checkpoint> --note "<each note>" ... --change "<each
   change, in plain words>" ...` (one flag per item).

## 6. The verdict

Beside the picture, at most three lines: what changed, anything not done and why. Then ask with
AskUserQuestion, header "This round" (the plan's reference words this question as the go-ahead):
- "Perfect, carry on (Recommended)": description "I lock this in and go on to <next step> by
  myself"; preview: the changes this round, one per line.
- "Another round": "Pin or type more notes on the page; I change them the same way".
- "Undo the last round": "Everything goes back to how it was before round <n>" (only when
  `canUndo`).

**Perfect.**
1. `refine approve --stage <checkpoint>`, then `review --check` (fails if any deliverable carries
   the overlay; fix before going on).
2. `python _tools/studio/build_studio.py`. Say one line: "Locked in. Next: <step>."
3. Hand back: carry on with the calling skill at the step after its checkpoint (the table's last
   column). If that skill's instructions are not in this conversation (a new session, or the
   person pressed the band's button in a later turn), invoke it with the Skill tool and args
   `after <checkpoint>`: every skill that calls this loop jumps to the step after its
   checkpoint when given those args.
4. When that stage is marked done, keep going without waiting for Continue (DESIGN 17.3): follow
   `demo-builder:build-demo`'s loop (invoke it if it is not already running this turn) until the
   next checkpoint or the end.

**Another round**: `refine next --stage <checkpoint>`, then step 2.4 (the pane is still open;
one line), and wait.

**Undo**: `refine undo --stage <checkpoint>`, rerun the stage's checks, rebuild the review copy
and reload the pane, reopen the pins that round had ticked (`javascript_tool`:
`DCReview.reopen(["<id>", ...])`), then one line ("Back to how it was before round <n>.") and
ask the verdict question again without the Undo option if nothing older is left to undo
(`refine status --json` says `canUndo`).

## Rules every round

- One picture per moment, three lines beside it, plain words, no paths or tool names.
- Every number you say comes from tool output (`Changed:`, the READ result, `refine status`).
- The browser pane is the person's: navigate it only to the review url for this loop, never
  use it to test, and never run anything there but the two read_pins expressions and
  `DCReview.reopen`. Tests use the stage's own headless checks.
- Review copies live in `review/` folders and are never handed over; `review --check` fails
  if any deliverable carries the overlay. Run it before handing back after the last round.
- No em or en dashes anywhere, Australian English, people by role.

## The two expressions (exact text of `_tools/refine/read_pins.js`)

READ (open pins on this page, plus how many are done):

```
(() => { let a = []; try { a = JSON.parse(localStorage.getItem('dc-review') || '[]'); } catch (e) { return { error: 'Pins cannot be read here: ' + e.message }; } if (!Array.isArray(a)) a = []; const page = location.pathname, proj = (window.DCReviewConfig || {}).project, mine = a.filter(p => p && (!p.page || p.page === page) && (!proj || !p.project || p.project === proj)); return { page, route: location.hash, overlay: !!window.DCReview, open: mine.filter(p => p.status !== 'done').map(p => ({ id: p.id, n: p.n, route: p.route, note: p.note, text: p.text, selector: p.selector, tag: p.tag, rect: p.rect, viewport: p.viewport, ts: p.ts })), done: mine.filter(p => p.status === 'done').length }; })()
```

DONE (replace the ids in the last brackets):

```
((ids) => { let a = []; try { a = JSON.parse(localStorage.getItem('dc-review') || '[]'); } catch (e) { return { error: 'Pins cannot be read here: ' + e.message }; } if (!Array.isArray(a)) a = []; const t = new Date().toISOString(), page = location.pathname, proj = (window.DCReviewConfig || {}).project, here = p => p && (!p.page || p.page === page) && (!proj || !p.project || p.project === proj); let marked = 0; a.forEach(p => { if (here(p) && ids.includes(p.id) && p.status !== 'done') { p.status = 'done'; p.doneAt = t; p.updatedAt = t; marked++; } }); try { localStorage.setItem('dc-review', JSON.stringify(a)); } catch (e) { return { error: 'Pins cannot be saved here: ' + e.message }; } if (window.DCReview && DCReview.refresh) DCReview.refresh(); const mine = a.filter(here); return { marked, open: mine.filter(p => p.status !== 'done').length, done: mine.filter(p => p.status === 'done').length }; })(["PIN_ID_1", "PIN_ID_2"])
```

An `error` result means the browser blocks storage: say "I cannot read the pins in this
window; please type your notes here" and carry on with the chat notes.
