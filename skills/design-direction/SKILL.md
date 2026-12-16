---
name: design-direction
description: Pick the look of the demo app before it is built. Asks a few quick questions about how it should look and feel, shows three designs of their main screen side by side, and builds the demo app from the one the salesperson picks. Always waits for the salesperson, even on autopilot. Runs inside the plan stage, after the go-ahead and before the Solution Blueprint. Use when the plan says so, or when you say "show me designs", "three designs", "change the look", "pick a design" or "redo the design".
user-invocable: false
---

# Design direction: three designs, the salesperson picks (inside stage `plan`)

The salesperson decides how the demo app looks. You ask a few questions about the look and
feel, show three designs of the same main screen, and build from the one they pick. This is a
human checkpoint on **every** run: on autopilot too, never answered for them, never skipped.

| Made here (all in `02_Requirements/design/`) | What it is |
|---|---|
| `options.json` | the screen the options show, their answers to the questions, three options |
| `option-1.html` to `option-3.html`, `compare.html` | each design as a page, and the three side by side |
| `option-N.png`, `compare.png` | pictures to send in the chat |
| `chosen.json` | the picked design: the full, checked token set the prototype is themed from |

Commands run from the project root. `python` is `toolchain.python` in project.json;
`dc` is `python _tools/scaffold/dc.py`; `design` is `python _tools/design/design_options.py`.

**How you talk to them.** Plain words: "the look", "colours", "headings", "how the main screen is
laid out", "corners". Never file names, tokens, hex codes, "composition" or "CSS". Show, don't
tell: the three designs as a picture, with at most three plain lines beside it.

## When this runs

- From the plan stage, straight after "Yes, build it" (plan step 8a) and before the Solution
  Blueprint. The `plan` stage stays `doing` throughout.
- On request ("change the look", "redo the design"): run it again; once a new design is picked
  and a prototype exists, re-theme it (step 6) and say which screens changed.
- Args `after design`: go straight to step 6.

## 1. Start

1. Read `.demo-builder/feedback.md` (apply every line), `.demo-builder/project.json` (customer,
   appName, projectType, brief.users), `02_Requirements/plan.md` (hero journeys, roles shown),
   `02_Requirements/brief.md` (the hero screen, its fields and statuses, the cast),
   `01_Research/palette.json` and `01_Research/research.md` ("Brand and accessibility" and the
   look and feel of their site and apps), and `02_Requirements/design/chosen.json` if it exists.
2. `dc stage plan doing --note "Choosing the look of the app"`
2a. Past demos: `python _tools/library/library.py search --kind screen --json` (won demos first,
   with pictures) and `python _tools/library/library.py lessons`. Let one of the three designs
   start from the best-fitting pattern when one fits (say so in its one-line idea), and steer clear
   of what past lessons say missed. In checkpoints mode, the first look's answer
   (`first_look.py --status`) is the team's word on direction.
3. If `chosen.json` exists and they did not ask to redo it, say in one line which design was
   picked and when, and hand back. Nothing is asked twice.

## 2. The look and feel questions (human in the loop)

Before the questions, at most two short lines: what you know about their brand ("Their site is calm and
corporate: deep navy, one orange for actions, lots of white") and what the main screen is for
("The dispatcher's day starts on today's runs").

Then one AskUserQuestion with these four (recommended option first, its label ending
" (Recommended)", chosen from the research and the plan; each description is the consequence;
a small `preview` sketch where it helps, under 12 lines and 44 characters, ASCII only):

| header | question | options |
|---|---|---|
| `Feel` | How should the app feel to them? | Calm and trusted / Bold and modern / Warm and friendly / Clean and technical |
| `Brand` | How strongly should their brand show? | Their colours throughout / Balanced: brand frame, quiet page / Subtle: their colour on actions only |
| `Main screen` | How should the main screen be laid out? | Overview: numbers then the list / Work list with the detail beside it / Board: work moving across stages |
| `Device` | Where will they mostly use it? | A desktop or laptop / A tablet on the floor / A phone on the move |

Record every answer at once: in `options.json` (`answers`, step 3), as a row in `plan.md`
"Direction agreed" ("Look and feel", their answers, the date as DD Month YYYY), and
`dc feedback "<their words>"` for anything typed under Other.

## 3. Three designs

1. `design --seed` (once) writes `options.json` from the measured palette.
2. Fill `content` from the brief, and delete its `todo` line: `nav` (the main role's screens, in
   their words), `screen` and `screenEm` (the hero screen's title, its last word or two in
   `screenEm`), `subtitle` (the demo day), `user` (that role's persona from the cast), `action`
   and `secondary` (the screen's main actions), `kpis` (three or four, values from the cast or
   `counts.json`), `columns` and five to eight `rows` (the cast, fictional, never a real
   person's name), `statuses` (each status's tone: `info`, `good`, `warn`, `bad` or `accent`),
   `lanes` (the statuses in workflow order, for a board), `aiHint` (only for an AI moment the
   plan shows, marked illustrative), `detailAction` and `detailSecondary`. Set `device` from the
   answer (`desktop`, `tablet` or `phone`) and `answers` as `[{"q": "Feel", "a": "<answer>"}, ...]`.
3. Shape the three `options`. **What they answered is the same in all three; what they left to
   you varies.** Each option: `name` (two to four plain words), `idea` (one line), `composition`
   (`overview`, `worklist` or `board`, from the main screen answer), `head` (`serif` or `sans`)
   and `tokens` with the starter's names: `accent`, `accent-text`, `accent-ink` from the palette,
   then `ink`, `bar`, `canvas`, `surface`, `radius`, `radius-sm` as the feel and brand answers
   say. Guide: calm and trusted is serif headings, soft corners (10px and 6px), a deep neutral
   bar; bold and modern is sans, rounder corners (14px and 8px), the bar in a deep shade of their
   colour; warm and friendly is sans, round corners (16px and 10px), a warm off-white canvas;
   clean and technical is sans, sharp corners (4px and 3px), a charcoal bar. "Their colours
   throughout" puts their colour in the bar; "Subtle" keeps the bar neutral and the accent on
   actions only. Make the three clearly different, never three shades of one idea.
4. `design --build`. It derives the tints and refuses any option whose text falls below 4.5:1.
   Fix what it names (a darker bar or ink, a lighter canvas) and build again until it passes.
5. `design --shots` makes a picture of each option at their device's size, and `compare.png`.
   If it cannot (no browser), open `compare.html` instead and carry on.
6. Open `02_Requirements/design/compare.html` in the browser pane (the Studio's preview server
   serves the project folder: navigate to `/02_Requirements/design/compare.html`), and send
   `compare.png` with SendUserFile (`display: "render"`).

## 4. They pick (human in the loop)

Beside the picture, one line per option: its name and what makes it different. Nothing else. Then one AskUserQuestion, header `Design`, question "Which design should I build the
app from?":

- one option per design, label "<N>. <name>" (the recommended one first, " (Recommended)" on
  its label), description its `idea` and its consequence ("The app is built with their colour in
  the top bar and a work list beside the detail."), `preview` a small ASCII sketch of its layout;
- "Other" (always added) takes a mix or a change ("2, but with 1's headings").

A mix or a change: change that option in `options.json`, build, shots, show it again with a
before and after, and ask again. At most three rounds; then build on their latest pick and say so.

## 5. Record the pick

1. `design --choose <N> --note "<what they said, in their words>"` writes `chosen.json`.
2. A row in `plan.md` "Direction agreed": "Design", "<N>. <name>: <idea>", the date.
3. `dc decide plan "Which design should the app be built from?" "<N>. <name>" --why "Picked by the salesperson"`
   (on autopilot this shows in the decisions table as theirs, never as an assumption).
4. `dc feedback "Design: build from option <N>, <name>. <anything they added>"` so every later
   stage, the refine rounds included, keeps it.
5. One line: "Building from design <N>, <name>." Hand back to the plan stage (its step 8b).

## 6. A prototype already exists (a redo)

`python _tools/prototype/tokens.py --from 02_Requirements/design/chosen.json` re-themes it,
then rebuild the main role's home screen in the picked layout (`references` of the prototype
skill: starter-map and build-method), run the prototype checks, and show a before and after.

## Rules

- Never pick for them, never skip, never answer from feedback alone: this waits on autopilot too.
- Every value on the options is fictional and every name is a role's persona from the cast;
  people's real names (`.demo-builder/private-names.txt`) never appear. No customer logo.
- Text passes 4.5:1 in every option; the tool enforces it and is never forced.
- No em or en dashes. Australian English. Dates as DD Month YYYY in anything a person reads.
