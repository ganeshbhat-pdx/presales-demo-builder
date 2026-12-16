---
name: prototype
description: Build the clickable demo app, the pitch itself. Turns the approved plan into a working prototype in the customer's colours, with an opening page that shows what they gave us and what they told us, one sign-in per role, and every screen the demo needs. Use after the plan is approved, or when you say "build the prototype", "make the demo app", "show me the prototype", "change the prototype" or "I have feedback on the prototype".
user-invocable: false
---

# Build the prototype (stage `prototype`)

The prototype is the pitch: one offline HTML file the customer can open anywhere. It starts
from a working starter (a fictional freight "Dispatch Hub" that already has every mechanism)
and becomes the customer's app. The human checkpoint is **look at it**: the refine loop
(checkpoint `prototype`, DESIGN 17.2) opens it beside the chat, the salesperson pins or types
notes, every round is fixed and shown as a before and after, until they say it is perfect.

Commands run from the project root. `python` means `toolchain.python` in
`.demo-builder/project.json` (normally `python`). Never `python -I` for our own tools.

| Reference (load when you reach that step) | What is in it |
|---|---|
| `references/starter-map.md` | The starter's regions, the runtime contract, every reusable pattern and how to replace the sample domain |
| `references/build-method.md` | Fragments, splicing, checks, rollback, looking at it, the fit matrix |
| `references/opening.md` | Filling the opening page from the inputs, the register and the legacy screenshots |
| `references/quality-bars.md` | The bars, the CSS traps, the language rules and the pre-show checklist |
| `references/feedback-rounds.md` | The rules every refine round keeps (the refine loop runs the rounds themselves) |

**Args.** `after prototype` (the refine loop handing back in a later turn): go to step 8.
`prototype <screen>` from a caller: the same as no args; the screen is where the loop opens.

## Talking to the salesperson

- Plain words only. Never show paths (except the finished prototype's full path), script names,
  JSON, ids, "scene", "region", "splice", "token" or "deep link". Say "the demo app", "the
  opening page", "the sign-in for each role", "the screen where...".
- Open with the verdict, keep each message under about 6 lines, prefer a small table.
- The moment they correct anything, record it before doing anything else:
  `python _tools/scaffold/dc.py feedback "<their words>"`.

## Non-negotiables (from the user's own corrections; detail in `references/quality-bars.md`)

1. One self-contained offline file: classic script, no CDN, webfonts, imports or network.
2. "Prepared by PhoenixDX for <Customer>", a PROTOTYPE chip and "All data is fictional" stay
   visible. Never claim any build platform. Their own logo only via `embed_logo.py`.
3. Roles come from the customer's sources; each role sees only its own job, in its own words.
   One persona per role, named by a role label ("Admin 1", "Consultant A", "Centre Manager 2"),
   never an invented personal name and never a real person's (check
   `.demo-builder/private-names.txt`); seed people are labelled the same way. Signing in as a
   persona lands as them. The sweep fails a persona with a personal name (`madeup`).
9. Never name a platform, product or vendor the customer has not confirmed
   (`.demo-builder/confirmed-systems.txt`). Sign-in is "Sign in" or "Sign in with your
   organisation account", never "Sign in with Okta" unless they told us. The sweep checks it
   (`vendor`). Their screenshots are used only as masked copies (`embed_shot.py` does it).
4. Every number on screen is computed from the data or labelled with its source. Invented
   figures are labelled illustrative. No hand-typed counts.
5. Later-phase and AI features appear only as marked chips. The seed tells one coherent story
   and never breaks the app's own rules. In an Agentic OutSystems or AI-first engagement the AI
   the customer asked for is in this release, shown honestly: a scripted interaction written from
   the seed (what triggers it, what the agent suggests and why, its sources), marked
   "Illustrative" on screen, with a person approving before anything changes and undo after.
   Never a real model call (the file is offline), never a claim about what a model can do.
6. Fits with no overlap, clipping, double scrollbars or needless inner scroll at 1366x768,
   1440x900, 1920x1080, 2560x1440, 768 and 375 wide. Refresh keeps your place.
7. Audiences stay separate: opening page = client story, app = product only. No presenter
   wording, requirement ids, scope talk or internal PDX material on any screen.
8. No em or en dashes anywhere, ever. Australian English. Dates as DD Month YYYY.

## Steps

### 1. Start

1. `python _tools/scaffold/dc.py stage prototype doing`
2. Read all of `.demo-builder/feedback.md`, `.demo-builder/project.json` (customer, appName,
   projectType, existingSystem, engagement, demoDate, audience, `prototype.version`,
   `prototype.frozenAt`) and `.demo-builder/private-names.txt` if it exists.
3. If `prototype.frozenAt` is set, the prototype is frozen: change nothing unless the
   salesperson asks in this conversation, and say so in one line.
4. If the prototype file already exists, this is a feedback round: go to step 7 (the refine
   loop picks up where it was, or starts a new one).

### 2. Read the plan

Read `02_Requirements/brief.md`, `plan.md`, `reqs.json`, `counts.json` (if `counts.json` is
missing or older than `reqs.json`, run `python _tools/plan/reqs_check.py`), `gap-analysis.md`,
`01_Research/input-digests.md`, `research.md` and `palette.json`. List the customer's real
legacy screenshots in `00_Inputs/` and `00_Inputs/_extracted/`. If there is no approved plan,
mark the stage blocked (`dc.py stage prototype blocked --note "plan not approved"`), say so in
one line and offer to run the plan.

If the Instant Expert pack exists, also read `04_Demo/expert/expert.md` sections "3. Core
processes", "4. Words you will hear", "5. Measures that matter" and "7. Talk like an insider".
The app speaks the industry's language: labels, statuses, column headings, empty states and
toasts use the customer's own words first, then the industry's real terms (never a word on the
"avoid" list); seed data looks like the real thing (real document types, reference formats,
licence or vehicle classes, shift patterns, the order a process really runs in); dashboard
figures sit in the ranges "Measures that matter" gives and are still computed from the seed.
Never copy an industry fact onto a screen as the customer's own figure.

**Start from the library.** `python _tools/library/library.py search --kind screen` (and
`--kind flow`, `--kind animation`, `--kind opening`) lists building blocks from past demos, the
ones from won demos first. Open the two or three that fit (`library.py show <id>`: its code and
picture) and adapt them instead of starting from nothing; record each one you use with
`library.py use <id> --how "<what you took>"`. They are starting points: the customer's words,
data and brand still win.

Write down, before touching the file: the roles and one labelled persona each; each role's
home screen and nav; the screens; every scene `reqs.json` names (screen, role, scene id); the
rules the app must enforce; the cast (the handful of records that make each hero moment
happen) and the volume (generated history for dashboards); what is a later-phase chip; and, in
an agentic or AI-first engagement, each AI moment from the brief's "AI shown in the demo" (its
trigger, the suggestion written from the cast, the approval, the Illustrative mark). For a new
build that adds to a product they keep (`existingSystem`), that product appears only as a
connected system (a labelled, simulated link), never a redrawn screen.

### 3. Create the file and theme it

1. `python _tools/prototype/splice.py --init` copies the starter to the deliverable name and
   records it in project.json. Get the name with `python _tools/scaffold/dc.py name prototype`.
2. **The picked design.** When `02_Requirements/design/chosen.json` exists (the plan stage's
   three designs; there always is one for a project planned since it existed), theme from it:
   `python _tools/prototype/tokens.py --from 02_Requirements/design/chosen.json`. It is the
   design the salesperson chose, already checked: colours, top bar, corners and heading face,
   applied exactly. Build the main role's home screen in its layout (`composition`: `overview`
   is the numbers then the list, `worklist` a list with the detail beside it, `board` work moving
   across its stages), and keep the same look on every screen. Never mix in another option.
   Without a `chosen.json` (an older project), `python _tools/prototype/tokens.py --from
   01_Research/palette.json` maps the measured palette onto the colour tokens, derives the tints
   and refuses anything under 4.5:1. Fix and rerun until it passes. Set `--font` only through
   the palette's system font stack.
3. `python _tools/prototype/embed_logo.py --file "<the prototype>"` puts their logo in the brand
   mark (it does nothing when research found none). Run it again after every rebuild of the file.

### 4. Replace the sample with the customer's app

Work region by region, in fragments under `03_Prototype/src/`, never by hand-editing the big
file. `references/starter-map.md` says what each region holds; `references/build-method.md`
says how to splice. In this order:

1. `data`: customer, app name, `today` (the demo date, or today, as YYYY-MM-DD), `nowMin`, the
   seed, `sso` wording, the opening story (step 5), the rules, and the domain seed: a cast
   written outcomes first plus a volume generator with realistic bands.
2. `roles`: ROLES (id, name, persona, initials, home, job, can), ROLE_NAV, CAN, NEED, LENS.
3. `screens`: the SCREENS registry (keep `welcome` first, `roles: []`).
4. `store` and `actions`: buildStore(), the queries, one `checkX()` per rule, and every
   state-changing handler starting with `guard()`. Undo through `toastUndo()`.
5. `renderers`: keep the shell and the opening; replace the sample screens and dialogs.
6. `screens-css`: styles for the new screens, reusing the shared classes first.
7. `scenes`: one entry per scene in `reqs.json` (same screen, id and role), plus the opening.
   Each `run()` builds its state through the real handlers, so a scene can never show a
   state the app could not reach.
8. Set `DATA.meta.starter` to false once nothing of the sample remains.

`splice.py` runs `check_proto.py` after every change and puts the file back if it fails.
Fix the cause and splice again; never use `--no-check` to get past a failure.

### 5. The opening page

Fill `DATA.opening` from the inputs and the register exactly as `references/opening.md`
describes: what you gave us, what you told us, kept / fixed / new, the numbers band (all
computed). For a modernisation with real screenshots of the current system, embed the best one:
`python _tools/prototype/embed_shot.py "<image path>" --id legacy-home` and set
`DATA.opening.legacy.shot` to that id. Never redraw a legacy screen; with no real screenshot,
set `legacy.shot` to null and the hero shows the live app on its own.

### 6. Check it, then look at it

1. `python _tools/prototype/check_proto.py --scenes` must print PASS with no starter warnings.
2. Look at it the way the customer will (`references/build-method.md`, "Looking at it"):
   `python _tools/qa/shots.py --hashes`, then `--matrix`, then read the contact sheets; run
   `python _tools/qa/shots.py --probe` and fix every defect it measures. If those tools are not
   there, use the headless screenshot recipe in the same reference. Walk each role's hero
   moments in the browser yourself: sign in from the opening, do the action, undo it.
3. Go through the pre-show checklist in `references/quality-bars.md`. Fix everything; do not
   offer the salesperson a menu of defects.
4. Bump the version: `python _tools/scaffold/dc.py set prototype.version <n+1>` then
   `python _tools/prototype/splice.py --label version --stamp`.

### 7. Look at it together (the refine loop, checkpoint `prototype`)

1. Only when steps 3 to 6 just built it (not when step 1.4 sent you here), the picture:
   `python _tools/studio/build_studio.py`, then `python _tools/studio/card.py prototype` (the
   opening and two people on different screens, from the step 6 screenshots), sent with
   `SendUserFile` (`display: "render"`). If the card fails, skip the picture silently. Give the
   full path (`dc.py name prototype --path`).
2. Invoke `demo-builder:refine` with args `prototype <screen>` (`welcome` after the first build;
   otherwise the screen the person was last looking at). Its `references/prototype.md` opens the
   demo app beside the chat with the Feedback button, says what to try, and runs every round:
   `dc.py feedback` for standing corrections, `refine snapshot`, the change through fragments and
   `splice.py`, `check_proto.py --scenes`, the version stamp, and a before and after. The rules in
   `references/feedback-rounds.md` ("Rules that hold in every round") apply to every round.
3. The stage stays `doing` while the loop waits for notes. When they say "Perfect, carry on", the
   loop approves and hands back to step 8. If the refine skill is not available, run the rounds as
   `references/feedback-rounds.md` describes.

### 8. Finish

1. `python _tools/prototype/check_proto.py --scenes` passes; the version is stamped.
2. `python _tools/scaffold/dc.py stage prototype done --note "version <n>: <roles> roles, <scenes> scenes, <rounds> refine rounds"`
   (`<rounds>` from the loop's "approved after <n> rounds" line).
3. When `02_Requirements/blueprint.json` exists, the blueprint's gallery is drawn with the
   prototype's own styles: `python _tools/blueprint/build_blueprint.py --shots`, then
   `python _tools/blueprint/check_blueprint.py`; a gallery failure names a class the prototype no
   longer has (put it back, or update that component in blueprint.json).
4. `python _tools/studio/build_studio.py` (the last round's before and after is already in the
   chat).
5. Tell them in two or three plain lines: the demo app is ready (full path), what it shows,
   and that next we test it end to end at every screen size before writing the demo script.
   The demo carries on to testing by itself.
