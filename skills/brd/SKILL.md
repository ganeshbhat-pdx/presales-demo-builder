---
name: brd
description: Write the Business Requirements Document (the BRD) for the customer. A PhoenixDX-branded PDF that walks through every screen of the prototype with screenshots, lists every requirement with where it came from, the rules, integrations, open decisions and the work packages with relative sizes. Use when the demo is ready and you say "write the BRD", "make the requirements document", "the customer wants the BRD" or "update the BRD".
user-invocable: false
---

# Business Requirements Document (stage `brd`)

| What | Where | Made by |
|---|---|---|
| Figure list | `05_BRD/figures.json` | `_tools/brd/figures_from_scenes.py`, then you |
| Screenshots | `05_BRD/shots/<id>.jpg` | `_tools/qa/shots.py` |
| The BRD's words | `05_BRD/brd.json` (shape: `references/brd-json.md`) | you |
| The PDF, page renders, QA report | `05_BRD/build/`, `05_BRD/qa/` | `_tools/brd/build_brd.py` |
| The deliverable | `<Customer> <Project> - Business Requirements Document.pdf` at the project root | `build_brd.py` |

The human checkpoint is the **freeze**: the screenshots and the BRD must match the prototype exactly,
so nothing in the prototype changes after this stage starts unless the salesperson says so.

Commands run from the project root. `python` means `toolchain.python` from `.demo-builder/project.json`
(normally `python`). Never run our tools with `python -I`.

**Args.** `after brd` (the refine loop handing back in a later turn): go to step 9.

**Picking up.** Stage `doing`, the PDF delivered and the self-check clean, no loop open (it was
paused): go to step 8b.

## Talking to the salesperson

- Plain words. Never show file names other than the finished PDF's full path, never tool names, JSON,
  ids, "scene", "register", "token" or "figures.json". Say "the screenshots", "the list of what they
  asked for", "the questions still open".
- Open with the verdict, under about 6 lines, a small table rather than paragraphs.
- The moment they correct anything, record it: `python _tools/scaffold/dc.py feedback "<their words>"`.

## Quality bars for the BRD

1. A BRD, not an architecture document. It stands on its own beside the prototype, screen by screen:
   what is on it, its states, the popups it opens, the rules it enforces, how complex it is.
2. Every requirement traced to its source, its screen, its figure and its work package (generated).
3. Relative size only (S, M, L). No days, hours or dollars anywhere. Licensing and the customer's own
   effort are separate lines.
4. Every number comes from the register or is computed by the build. Never type a count; use tokens.
5. People by role, never by name. No personal contact details. Competitors genericised.
6. No em or en dashes. Australian English. Dates DD Month YYYY. No AI speak, no contract speak, no
   cost framing, no claims about what the customer's systems cannot do.
7. Never say what platform the prototype was built on. What PhoenixDX proposes to build it on is
   the confirmed engagement (`engagement` in project.json, never an unconfirmed one), named as a
   proposal where the document discusses delivery. Later-phase items are marked as later; in an
   Agentic OutSystems or AI-first engagement the AI capabilities in this release are requirements
   like any other, and the figures that show them say the AI was scripted for the prototype.
8. PhoenixDX brand (the build applies it): navy, red only for section numbers, markers and figure
   labels, Arial, rounded cards, the icon top right and the "N Confidential / PhoenixDX®" footer.
9. Made only here. The BRD PDF comes only from this skill's build (`build_brd.py`), which stamps
   what it wrote; the handover gate fails a BRD made any other way, by hand or by a stand-in
   script, however short the time. Systems the customer never confirmed are open questions,
   never requirements that name a vendor (`vendor` in the sweep).

## Steps

### 1. Start

1. `python _tools/scaffold/dc.py stage brd doing`
2. Read `.demo-builder/feedback.md` (all of it) and `.demo-builder/project.json`. If
   `artefacts.brd` is false: `python _tools/scaffold/dc.py stage brd skipped --note "BRD switched off"`,
   tell the salesperson in one line, and stop.
3. Load the brand: use the Skill tool for `anthropic-skills:phoenixdx-brand` and read it before
   writing anything. The build already carries its colours, footer, icon, cover and closing pages; the
   skill governs the wording choices (red used sparingly, Australian English, outline icons only). If
   the skill is not available, carry on: the tokens are built in.

### 2. Freeze the prototype (human checkpoint)

1. If `prototype.frozenAt` is null, or the salesperson has asked for changes since it was set, ask
   with AskUserQuestion: "Freeze the prototype so the BRD matches it?"
   - "Yes, freeze it (Recommended)": no more changes to the prototype; the screenshots and the BRD
     will match it exactly. Give it the freeze sketch as its `preview` ("Freeze" in
     `../build-demo/references/visual-moments.md`, from this skill's base directory), with the
     real version number and figure count.
   - "Not yet, I still have changes": the BRD waits; say "write the BRD" when you are ready.
   The build-demo skill refreshes the Demo Studio just before this question, so the salesperson
   sees the version they are freezing.
2. Yes: `python _tools/scaffold/dc.py freeze`. Not yet:
   `python _tools/scaffold/dc.py stage brd todo --note "waiting for the freeze"`, say so in one line,
   stop.
3. From here on, do not edit the prototype unless the salesperson explicitly asks. If they do, make
   the change, freeze again, and redo steps 3 and 4.

### 3. The figure list

1. `python _tools/brd/figures_from_scenes.py` reads the prototype's scenes and writes
   `05_BRD/figures.json` (it keeps earlier edits). It also writes `05_BRD/build/demo-model.json` (the
   prototype's roles, screens and scenes) for step 5.
2. Edit `figures.json`: short sentence-case captions, phone screens at `"width": 390, "height": 844`,
   drop the opening page and any other scaffolding scene. If the script printed MISSING, add each
   listed requirement to the figure that shows it, or add a figure for it.
3. If the prototype cannot be read (the script says so), use `--from-reqs` and tell nobody: it only
   changes where the captions come from.

### 4. Screenshots

1. `python _tools/qa/shots.py` captures every figure, then `python _tools/qa/shots.py --check`.
2. If any screenshot is missing or older than the prototype, run the capture once more. If it still
   fails, **stop**: `python _tools/scaffold/dc.py stage brd blocked --note "<what failed>"` and tell the
   salesperson in plain words that the screenshots did not come out and what you will try next. Never
   build the BRD with stale screenshots.
3. Open two or three of `05_BRD/shots/*.jpg` and check they show the right screen and role.

### 5. Write `05_BRD/brd.json`

Follow `references/brd-json.md` field by field. Read, in this order:

| Source | For |
|---|---|
| `02_Requirements/reqs.json`, `counts.json` | ids, roles, rules, integrations, packages, decisions (never retype them) |
| `01_Research/input-digests.md`, `00_Inputs/_extracted/` | sources table, background, objectives; for a modernisation the current state and its real screenshots; for a new build, "How the work is done today" from `brief.md` section 2 instead (no current state, no screenshots of an old system) |
| `01_Research/research.md` | context and accelerator fit (no claims about the customer's systems) |
| `02_Requirements/brief.md`, `plan.md`, `gap-analysis.md` | purpose, journeys, scope, what is out |
| `02_Requirements/blueprint.json` (when the Solution Blueprint was made) | each component's name, purpose, states, `platformMapping.buildingBlock` and size; each integration's pattern, frequency and notes; each work package's approach and components; for an agentic engagement, the agents (job, tools, data access, where a person checks). Its sources are internal research: never print them as BRD sources unless a customer file already says the same |
| `.demo-builder/project.json` `engagement` | the confirmed kind of engagement and likely stack, for the delivery wording (only when `confirmed` is true) |
| the demo script and `04_Demo/presenter-script.json` | journeys in the order the demo tells them (reader wording, not presenter wording) |
| the prototype and `05_BRD/build/demo-model.json` | every screen's controls, states, overlays and rules |

For the screen and overlay detail, read the prototype yourself when it is small. When it is long
(more than about 3,000 lines), start one subagent (Agent tool, general-purpose, `model: "sonnet"`) with
the brief in `references/prototype-inventory.md` and check its answer against the screenshots.

Write in the customer's language about the customer's work. Every screen gets `onScreen`, `states`,
`complexity` and a size; every overlay in the prototype is listed; every open decision gets a
`decisionNotes` entry saying why it matters and which package it moves.

### 6. Check, then build

1. `python _tools/brd/build_brd.py --check`. Fix every ERROR (the table at the end of
   `references/brd-json.md` maps each message to its fix) and read every warning. Register errors are
   fixed in `reqs.json`, then `python _tools/plan/reqs_check.py`.
2. `python _tools/brd/build_brd.py`. It renders, measures the contents page numbers until they settle,
   checks footers, icons, dashes and private names, writes page renders and contact sheets to
   `05_BRD/qa/`, and delivers the PDF to the project root (an older version moves to `_superseded/`).

### 7. Look at it and fix the layout

Read every `05_BRD/qa/contact-N.png`, then the cover, document control, contents, one screen page,
Appendix A and the closing page at full size (`05_BRD/qa/page-NN.png`). Follow
`references/layout-qa.md`. Rebuild after fixes. Repeat until every sheet is clean.

### 8. Self-check

- The build printed `DELIVERED:` and `05_BRD/qa/report.json` has an empty `problems` list.
- The contents page numbers match the pages on the contact sheets.
- Every requirement, screen, rule, integration, package and decision appears; counts match
  `counts.json`.
- No person's name, no dash, no days or dollars, no claim that the prototype was built on a platform, no unconfirmed engagement type, no presenter wording.
- The document reads on its own: someone who never saw the demo could size the work from it.

### 8b. Look at it together (the refine loop, checkpoint `brd`)

Use the Skill tool with `demo-builder:refine` and args `brd`. The BRD is a PDF, so its
`references/brd.md` sends the cover and the key pages as pictures (from `05_BRD/qa/`) and takes
notes in the chat, by page. Each round fixes the source (`reqs.json` with `reqs_check.py`, or
`brd.json`), rebuilds with steps 6 and 7, and shows the changed pages before and after. Record
standing corrections with `dc.py feedback`. The prototype stays frozen unless they explicitly ask.
Carry on to step 9 only after "Perfect, carry on". If the refine skill is not available, send the
pages yourself, ask what to change, and repeat steps 5 to 8.

### 9. Deliver and finish

1. `python _tools/brd/build_brd.py --open-only` opens the PDF for the salesperson.
2. `python _tools/scaffold/dc.py stage brd done --note "version <version>, <pages> pages, <figures> screenshots"`
   (numbers from the build output).
3. Show it, as the `brd` row of `../build-demo/references/visual-moments.md` says:
   `python _tools/studio/build_studio.py`, then `python _tools/studio/card.py brd` (a fan of the
   first pages from `05_BRD/qa/`), sent with `SendUserFile` (`display: "render"`). If the card
   fails, skip the picture silently.
4. Beside it, two or three plain lines: what was made, the full path of the PDF, and the
   caveats they should know before sending it (questions still open, anything not yet confirmed). For
   example: "The BRD is ready: 28 pages, every screen with a screenshot, version 1.0.
   C:\...\Harbourline Freight Dispatch Modernisation - Business Requirements Document.pdf. Two
   questions are still open for the customer; they are listed in section 17." The demo then
   carries on by itself.

## Fast lane (autopilot, args `fast-lane`)

Started as a background stage once verify is done (`../build-demo/references/autopilot.md`
section 7), while the main session writes the script and the briefing runs. It splits this stage
around the briefing so the screenshots match the final prototype:

1. Step 1, then steps 3 and 5 (the figure list and `05_BRD/brd.json`), and the json checks of
   step 6. The freeze question waits.
2. The sizing workbook now: invoke `demo-builder:sizing` and follow it (it needs only the
   register and `brd.json`). It marks the sizing stage done.
3. Wait for the briefing: `python _tools/scaffold/dc.py status --json` every 30 seconds until the
   `briefing` stage is `done` or `skipped` (at most 40 minutes; then mark brd blocked with a
   plain note and stop). Use a single shell command that loops and sleeps, not one call per check.
4. Step 2 (freeze, the recommended answer, logged with `dc decide`), step 4 (screenshots), the
   build of step 6, steps 7 and 8, the light checkpoint, and step 9 without pictures.
5. Finish with one line: done or blocked, and why.

## Updating the BRD later

- The customer answered a question or scope changed: update `reqs.json` (plan stage rules), run
  `reqs_check.py`, update `brd.json`, rebuild.
- If the previous PDF has already been sent, raise `version` (1.0 to 1.1) and add a `history` row; the
  build moves the old PDF to `_superseded/` as "(v1.0 superseded)". If it has not been sent, keep the
  version and rebuild in place.
- If the sizing workbook is switched on, rebuild it too (the `sizing` skill) so the two agree.

## When something goes wrong

- Chrome is missing: the build says so. Ask once to install Google Chrome, or use Microsoft Edge (the
  tool finds it on its own).
- The PDF is open in another program: ask the salesperson to close it, then build again.
- The contents numbers do not settle in five passes: a heading is probably on a page boundary; shorten
  the text just before it and rebuild.
- A check is wrong: fix the content, never the check. If the template itself is wrong, say so in one
  line and carry on with what can be done.
