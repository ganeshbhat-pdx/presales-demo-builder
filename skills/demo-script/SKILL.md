---
name: demo-script
description: Write the demo script and the presenter run-sheet for the prototype - what to say, what to click, how long each part takes, a short version, the questions you will get and what to do if something goes wrong. Use when the prototype is ready and you want to rehearse or run the demo, when you want to change the wording of the script, or after the prototype has changed and the script needs to catch up.
user-invocable: false
---

# Demo script and presenter run-sheet (stage `script`)

This stage turns the finished prototype into two things the presenter uses on the day:

| Deliverable | What it is | File name |
|---|---|---|
| Demo Script | plain, readable talk track, "nothing fancy" | `python _tools/scaffold/dc.py name demoScript` |
| Presenter Run-Sheet | second-screen page: one step at a time, big SAY lines, a link per step that opens the prototype on the right screen, a clock per part, the short version, checklist, questions, recovery | `python _tools/scaffold/dc.py name runSheet` |

Both come from ONE source, `04_Demo/presenter-script.json`, so they cannot drift. The builder
`python _tools/script/build_runsheet.py` checks the source, the prototype and the Demo Script
against each other before it writes anything. The For PDX briefing stage reads the same JSON,
so keep it accurate.

Use the Python recorded in `.demo-builder/project.json` under `toolchain.python` (normally
`python`). Run every command from the project root.

**Args.** `after script` (the refine loop handing back in a later turn): go to step 8.

**Picking up.** Stage `doing`, the run-sheet built and checked, no loop open (it was paused): go
to step 7.

## Rules that apply to everything you write here

- Audiences stay separate. SAY lines are for the room. DO lines and Notes are for the
  presenter only. Nothing a presenter reads may appear inside the prototype; the builder
  fails if it finds a SAY line or a Note there. Never add a tour, tooltip or caption to the
  prototype to make the script easier.
- No em dashes or en dashes, anywhere, ever. Australian English. Dates as DD Month YYYY.
- People by role. Persona names come from the prototype and are fictional; never use the
  name of a real person from the inputs (check `.demo-builder/private-names.txt`).
- Never say the prototype is built on OutSystems, ODC or any platform. It is "a hand-built
  prototype prepared by PhoenixDX".
- Every number said aloud is on screen (computed by the prototype) or labelled as
  illustrative. Never type a count from memory.
- Later-phase and AI items are "options", every time they come up. In an Agentic OutSystems or
  AI-first engagement, the AI the prototype shows in this release is "illustrative, scripted for
  the demo": say what the agent suggests and that a person approves; never that a model is live.
- Never say what the app would be built on as a fact about the prototype. When asked, the
  confirmed engagement is what PhoenixDX proposes (`engagement` in project.json), said as a
  proposal, never as how the prototype was made.
- No cost or price talk, no estimates in the room, no claims about what the customer's
  current systems cannot do, no headcounts, competitors genericised.
- Detail: `references/writing-the-script.md`. Field rules: `references/presenter-script.md`.
  Checks and what each builder message means: `references/checks.md`.

## Steps

### 1. Start the stage

```
python _tools/scaffold/dc.py stage script doing
```

Read `.demo-builder/feedback.md` first and apply every correction in it. Read
`.demo-builder/project.json`:

- `artefacts.demoScript` false: this stage is switched off. Tell the user in one line and
  ask whether to switch it on (`dc.py set artefacts.demoScript true`). Stop if they say no.
- `artefacts.runSheet` false: write the JSON and the Demo Script, run the checks, but the
  builder will not build the run-sheet page. Do not mention the run-sheet to the user.
- `prototype.frozenAt` set: the prototype is frozen. Change nothing in it.

### 2. Learn the prototype and the plan (read, do not guess)

1. Roles, screens and scenes, read live from the prototype:
   ```
   python _tools/script/build_runsheet.py --dump-demo
   ```
   Every deep link you write must come from this list (a scene's `hash`, or
   `#/<screen>?role=<role>`). Never invent a scene.
2. Read the prototype source for what each scene shows: the seed data and its story
   (`DATA`), the opening page (`DATA.opening`: gave, told, kept, fixed, new), role guards,
   phase and AI chips, and the numbers the screens compute. If the verify stage left
   contact sheets in `03_Prototype/qa/`, look at them.
3. `02_Requirements/plan.md` and `brief.md`: agreed demo length, role order, what must be
   shown, what is out of scope.
4. `02_Requirements/reqs.json`: roles, rules, integrations, later-phase items, and every
   open question (`decisions` with no `answer`, and requirements with an `openQuestion`).
   These become the questions to ask in the close.
5. `project.json`: `audience`, `demoDate`, `notes`, `projectType`, `artefacts.instantExpert`.
6. The Instant Expert pack, when it exists: `04_Demo/expert/expert.md` sections "4. Words you
   will hear", "7. Talk like an insider", "8. Demo bridge" and "9. Tough questions" (exact
   values in `04_Demo/expert/expert.json`). How to use them:
   `references/writing-the-script.md` ("Sounding like an insider").

### 3. Decide the shape

- Length: the agreed length from the plan or notes. If nothing was agreed, use 45 minutes:
  the opening 5, in the app 25, questions and close 15, with a 15 minute short version
  (opening 2, the most important role 7, close 6). Say so at the checkpoint.
- One part per role, in the agreed order (usually the person doing the daily work first),
  each signed in as that role's persona. A role with nothing to show gets no part; say why
  in a Note in the close or in "What is deliberately not in here".
- The short version always keeps the opening, the most important role and the close.

### 4. Write the source: `04_Demo/presenter-script.json`

Shape and field rules: `references/presenter-script.md`. In short: `title`, `minutes`,
`cut` (`minutes`, `parts`), `before`, `parts` (`id`, `title`, `role`, `minutes`,
`cutMinutes`, `steps` of `title`, `say`, `do`, `at`, `note`), `questions`, `recovery`.
Minutes must add up, for both versions. How to write each part:
`references/writing-the-script.md`.

### 5. Write the Demo Script

First time (no Demo Script yet):

```
python _tools/script/build_runsheet.py --draft-md
```

This writes the Demo Script from the JSON using the merged outline (before you start, what
this is, timing, one part per role, questions you will get, staying credible, what is
deliberately not in here, recovery, reference card). Then replace each
`<!-- WRITE: ... -->` comment with plain prose as it asks. Keep the layout the draft uses
for parts and steps (`**DO:**`, `> **SAY:**`, `*Note: ...*`); the checker relies on it.

Later (the Demo Script exists): edit it directly, and make the same change in the JSON.
Never use `--draft-md --force` on a Demo Script the user has read or edited.

### 6. Build and check

```
python _tools/script/build_runsheet.py --shot --pdf
```

It must end with "Run-sheet built" and exit 0. It reports parts, steps, minutes, links
checked against the prototype, presenter wording searched for in the prototype, and
whether the Demo Script matches. On any problem it writes nothing and lists what to fix in
plain words; fix every one and run it again. "Links: NOT checked" is not a pass: find out
why (see `references/checks.md`) and fix it.

Then look at your work:

- `04_Demo/qa/runsheet-1440x900.png` and `runsheet-1920x1080.png`: nothing clipped, the
  current step obvious, the SAY lines large.
- `04_Demo/qa/runsheet-print.pdf`: render two or three pages to PNG with PyMuPDF and look:
  no orphaned headings, no cut-off text.
- Read the whole Demo Script once, start to finish, as the presenter would.
- Work through the checklist in `references/checks.md` (numbers, names, claims, language,
  open questions asked in the close, later-phase items called options).

Fix everything you find, rebuild, and check again before showing the user.

### 6a. Fast lane (autopilot): start the briefing now

When the project is on autopilot and the For PDX briefing is on, start it as a background stage
the moment step 6 passes (`../build-demo/references/autopilot.md` section 7: `dc stage briefing
doing --background`, then the Agent call with `demo-builder:pdx-briefing`). It needs only the
checked script and the prototype. Then carry on here with 6b and 6c while it runs.

Once the deck and the film exist (step 6c), start the review panel's `pitch` round
(`../build-demo/references/autopilot.md` section 8) and fix its findings before the stage is done.

### 6b. Bring the Instant Expert pack in line with the script

Only when `artefacts.instantExpert` is true and `04_Demo/expert/expert.json` exists. Now that
the prototype and the script are settled, the pack's process steps, demo bridge and tough
questions can point at the real screens. Invoke the `demo-builder:instant-expert` skill with the
Skill tool and tell it: "Refresh for the demo script: follow references/refresh.md. The expert
step is already done; leave its status as it is, no picture, do not open the page." It links
each process step and measure to its scene, rewrites the bridge in the script's order, adds the
script's questions to its tough questions (same answers) and adds quiz questions about the demo,
then rebuilds and checks the pack. When it returns, carry on here; the script stage is still the
current step. If the refresh changed a bridge `say` line, re-read it against the matching SAY
line: the two must never contradict (change the script, not the pack, if the script is wrong).

### 6c. The client pitch (when `artefacts.clientPitch` is true)

Write the customer-facing presentation as `references/pitch.md` says. That means a **Slides** deck
in PhoenixDX branding (`references/pdx-brand.md`, or the `anthropic-skills:phoenixdx-brand` skill
when it is available), co-branded with their logo, plus a short **Motion** film of their demo app in
use, both made with the artifact types when they are available. Otherwise make one self-contained
HTML deck. It tells their story and ends with a button into the live prototype.
Read `01_Research/company-profile.md`, the opening page's story, the Instant Expert's measures,
the Solution Blueprint and this script first, so the deck and the demo tell the same story in the
same order. Then run `python _tools/pitch/check_pitch.py` until it prints `Pitch OK`, and look at
it once. In the run-sheet's first part, add a line that the pitch comes first, then the live demo.

### 7. Human checkpoint: the refine loop on the wording (checkpoint `script`)

1. The picture first, as the `script` row of `../build-demo/references/visual-moments.md`
   (from this skill's base directory) says: `python _tools/studio/build_studio.py`, then
   `python _tools/studio/card.py stage --stage script --title "Demo script ready to read" --facts "<minutes> minute run, <cut> minute cut" "<parts> parts, <roles> roles" "<n> likely questions answered"`
   (numbers from the build output; the title says it is ready because the step stays in
   progress until they approve), sent with `SendUserFile` (`display: "render"`); if the card
   fails, skip it silently. Give the full path of the Demo Script (it is plain text; the chat is
   fine for its wording).
2. Use the Skill tool with `demo-builder:refine` and args `script`. Its `references/script.md`
   opens the run-sheet beside the chat with the Feedback button, takes pinned or typed notes, and
   runs every round. For a change of length, order or the short version it asks with a timeline
   `preview` ("Demo order and length" in `visual-moments.md`).
3. Every round keeps this stage's rules: record each correction at once with
   `python _tools/scaffold/dc.py feedback "<their words>"`; change the Demo Script and the JSON
   together, never the prototype for a wording change (a change that really needs the prototype
   goes back to the prototype stage, and this stage runs again afterwards); rebuild and re-check
   (step 6); if a part, a scene or a question moved, run step 6b again so the pack keeps up.
4. Carry on to step 8 only after "Perfect, carry on". If the refine skill is not available, ask
   with AskUserQuestion yourself ("Looks right, carry on" / "I want to change some wording" /
   "Change the length, the order or the short version") and repeat until they are happy.

### 8. Finish the stage

```
python _tools/scaffold/dc.py stage script done --note "<minutes> minutes (short version <n>), <parts> parts, <links> links checked"
```

Then `python _tools/studio/build_studio.py`, and tell the user, in two or three plain lines:
the script and run-sheet are ready (full paths), how to use the run-sheet on the day (open the
prototype from it, keep it on your own screen, arrows to move, S for the short version), and
what comes next; the demo then carries on by itself. If the Instant Expert pack was refreshed, add one line: its talking points now
open the matching screens, and its quiz has questions about this demo worth taking again.

## When the prototype changes later

Any change to the prototype can break a deep link or make a SAY line wrong. After every
prototype change (and before handover), run:

```
python _tools/script/build_runsheet.py --check-only
```

It fails if a link no longer exists, if the run-sheet was built for an older prototype or
an older script, or if the Demo Script and JSON disagree. Then re-read the scenes that
changed, update the wording in both files, rebuild (step 6), run step 6b, and set the stage
back to `done` with a fresh note. The ArchiveBox script was rewritten three times; expect it.

## What to say to the user

Plain words only. Never mention JSON, file paths (except a deliverable's full path), the
builder, scenes, hashes, exit codes or this skill. Say "the script", "the run-sheet", "the
prototype", "the short version", "the links in the run-sheet". Open with the verdict, keep
it under about 12 lines, and prefer a small table to a paragraph.
