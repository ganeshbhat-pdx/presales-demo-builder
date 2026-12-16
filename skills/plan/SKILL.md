---
name: plan
description: Plan the demo before anything is built. Turns everything the customer gave us into one list of what they asked for, a build brief, and a few quick choices for you to approve (what kind of engagement it is and what we would build it on, which roles to show, the day the demo tells, how long it runs, what stays as "coming later"), then works out how we would build it (the Solution Blueprint). Works for a brand new system as well as a replacement of one they have, on OutSystems or as an AI-first piece of work. Use when the research is done, or when you say "plan the demo", "what will the demo show", "update the requirements" or "the customer answered our questions".
user-invocable: false
---

# Plan the demo (stage `plan`)

This stage turns the inputs and research into the plan every later step builds from:

| File (all in `02_Requirements/`) | What it is | Who reads it |
|---|---|---|
| `reqs.json` | The requirement register (shape in `references/register.md`) | prototype, script, BRD, sizing |
| `counts.json` | Every total, written by `reqs_check.py`. The only place numbers come from | prototype opening page, BRD, sizing |
| `brief.md` | Self-contained build brief, 11 sections | the prototype stage |
| `gap-analysis.md` | Verdict and gap table traced to requirement ids | the prototype stage, the BRD |
| `plan.md` | The direction the salesperson approved (internal) | prototype, demo script, run-sheet, Demo Studio |
| `design/chosen.json` | The look of the app the salesperson picked from three designs (step 8a, the `design-direction` skill) | prototype, Solution Blueprint |
| `blueprint.json` and the Solution Blueprint | How we would build it (step 8b, the `solution-design` skill) | BRD, sizing workbook, the architects |

The human checkpoints are the **engagement question and the direction rounds** (step 7), then the
**go-ahead** in the refine loop (step 8, checkpoint `plan`), the **look and feel questions and the
three designs** (step 8a, always the salesperson's pick, on autopilot too) and the **Solution
Blueprint's** own loop (step 8b, checkpoint `blueprint`): nothing is built until the salesperson
says go ahead and has picked a design.

**Args.** `after plan` (the refine loop handing back in a later turn): go to step 8.3.
`after design` (the design direction handing back in a later turn): go to step 8b.
`after blueprint` (solution design handing back in a later turn): go to step 9.

**Picking up** (stage `doing`, no refine loop open, for example after "Not yet" or a pause): if
`plan.md` exists and its direction rounds are recorded but it is not approved, go to step 8; if it
is approved and there is no `02_Requirements/design/chosen.json`, go to step 8a; if a design is
chosen and there is no `02_Requirements/blueprint.json` (and no "not now" in feedback.md), go to
step 8b; if the blueprint exists, go to step 9. Step 1.3's update path is for a plan that was
already marked done.

When the Instant Expert pack exists, `04_Demo/expert/expert.md` (written by the `expert` stage) is
an input: the industry's real processes and words shape the hero journeys and the screen names
(step 2), and for a new build its processes are how the work is done today.

Commands run from the project root. `python` means the interpreter recorded in `.demo-builder/project.json` under `toolchain.python` (normally `python`). Never run our own tools with `python -I`.

## Talking to the salesperson

- Plain words only. Never show file paths (except a finished deliverable's full path), tool or script names, JSON, ids, "MoSCoW", "scene", "register" or "variant". Say "the list of what they asked for", "must have / should have / nice to have / not this time", "the moment we show", "coming later", "how their day runs today".
- Open with the verdict, keep each message under about 6 lines, use a small table rather than paragraphs.
- The moment they correct anything, record it: `python _tools/scaffold/dc.py feedback "<their words>"`.

## Two kinds of project

`projectType` in `.demo-builder/project.json` decides how the plan tells the story. Both are first class.

| | Modernisation | New build (also one that extends a product they have) |
|---|---|---|
| Requirement classes | kept, fixed and new | new for everything; `reqs_check.py` refuses kept or fixed |
| What "today" means | their current system: its screens, real screenshots, `LEGACY` lines | how the work is done today: one real process step by step (who, hand-offs, waits, what goes wrong), from the Instant Expert pack or their own files; each step's basis is a customer file, the research, or illustrative |
| Opening story | what you gave us, what you told us, kept, fixed, new | what you told us, the day in the life today, the day in the life with the app |
| Before and after | their real screenshots against the new screens | the process: steps, hand-offs and waits today against the same with the app, counted |
| Gap analysis | what the current system does badly or not at all | coverage: every want, pain, rule, role and success measure has a requirement, a screen and a scene |
| Direction rounds | roles, hero moment, later items, length | the same, with the hero moment asked as "which day should the demo tell?", and a check that today's day looks right |
| Templates | keep the `variant: modernisation` blocks | keep the `variant: new-build` blocks |

**A product they already have.** A new build may extend or sit beside a product the customer keeps (`existingSystem` in project.json, a short note of what it is). It stays as it is: it goes in the register as an integration, the brief names it in one line ("The existing product"), and it is never a source of kept requirements or a redrawn screen.

**When the inputs disagree with the project type.** If a new build's inputs show it really replaces a system they use (screenshots of it, "the old system", a migration), ask once with AskUserQuestion: "Their files describe a current system this would replace. Treat it as a modernisation?" with "Yes, a modernisation (Recommended)" ("The demo shows what we keep, fix and add to their current system.") and "No, a new build" ("The demo tells their day today and the same day with the new app."). On yes: `python _tools/scaffold/dc.py set projectType modernisation`. If a new build's inputs show a product it extends and project.json has no `existingSystem`: `python _tools/scaffold/dc.py set existingSystem "<what it is, in a few words>"` and say so in one line. Record either with `dc.py feedback`.

## Quality bars this plan must build in

These come from the user's own corrections on earlier demos. The plan is where they are won or lost.

1. **Role-true views.** Roles come only from the customer's sources, each with its source. Each role sees only what it can do, in its own context, never a carbon copy of another role's pages. One persona per role; signing in as a persona lands as them.
2. **Outcomes-first story.** Hero journeys start from the customer's own success criteria and biggest pains. The seed data is a small scripted cast that makes those outcomes visible, plus generated volume. Seed data never contradicts the app's own rules.
3. **Computed numbers.** Every count in the brief, plan, prototype, script and BRD comes from `counts.json`, from counting the rows of a table in the brief, or is computed from the prototype's data. Invented figures are labelled illustrative. Never type a total from memory.
4. **Later phases as chips only.** Phase 2 or later and AI ideas we bring appear only as clearly marked chips where they would live, never as working features. In an Agentic OutSystems or AI-first engagement the AI the customer asked for is in this release, shown as a scripted interaction marked illustrative with a person approving (round 1 decides how), never a live model.
5. **Audience separation.** Opening page = the client's story. App screens = product only (no ids, scope tooling, presenter wording or internal notes). For PDX = internal. Requirements and scope = the BRD. Demo-direction choices stay in `plan.md`, never in the register's decisions (those print in the BRD).
6. **Honesty and privacy.** Never claim the prototype was built on a platform (what we would build it on is the confirmed engagement: a proposal). Never the customer's logo. People by role, never by name (`.demo-builder/private-names.txt` lists names that must never appear). No claims about what the customer's systems cannot do. Competitors genericised. A step of "today" that no customer file or research states is marked illustrative.
7. **Language.** No em or en dashes anywhere, including file names. Australian English. Dates as DD Month YYYY in anything a person reads. No AI speak, contract speak or cost framing ("considerations", not "cost drivers").

## Steps

### 1. Start

1. `python _tools/scaffold/dc.py stage plan doing`
2. Read all of `.demo-builder/feedback.md` and `.demo-builder/project.json` (customer, project, appName, projectType, existingSystem, releaseModel, demoDate, audience, artefacts, engagement). Read `.demo-builder/private-names.txt` if it exists.
3. If `02_Requirements/reqs.json` already exists, this is an update (new inputs, or the customer answered questions). Follow "Updating an approved plan" in `references/register.md` instead of starting again.

### 2. Read what we have

1. Read `01_Research/input-digests.md`, `01_Research/research.md` and `01_Research/palette.json`.
2. If `04_Demo/expert/expert.md` exists, read its sections "3. Core processes", "4. Words you will hear", "5. Measures that matter" and "7. Talk like an insider". Use them like this:
   - **Hero journeys** follow a real process, step by step, and land on a step where it goes wrong today (its "what goes wrong" and "who feels it") and on a measure that matters. The customer's own success criteria still pick which one.
   - **How the work is done today (new build).** The process the main hero journey follows becomes the brief's "How the work is done today" table. Each step's basis is what the pack's fact rests on: the customer's file and place, a heading of `01_Research/research.md`, or "illustrative" when the pack marks it so. Where the customer's own files describe their day (input digests, "What you told us"), their steps and words win over the pack's.
   - **Screen names, entity and status names**: the customer's own word first (from their files); where they have none, the industry's word from the jargon list ("Run sheet", "Con note", "Manifest"), never generic software words the "avoid" list rules out ("Orders" when the industry says "Jobs").
   - **Personas and the cast**: job titles and situations from the process lanes, so each role's day looks like the real one.
   - **Never in the register as the customer's word**: requirement statements stay the source's own wording, and an industry fact marked illustrative is never a customer fact. An idea the industry view suggests goes in like any idea we bring (new, sourced to `01_Research/research.md` and its heading). Never cite the Instant Expert pack in the register or the brief: the BRD prints every source, and the pack is internal.
3. **A new build with no Instant Expert pack:** take how the work is done today from the customer's own description of their day (input digests, research). If neither describes it, write the steps from general knowledge of their industry, every one marked illustrative, and ask about them in round 2 (step 7).
4. List `00_Inputs/` and `00_Inputs/_extracted/`. Note: an existing prototype (`.html`), a colleague's reference app (zip, export, source folder), screenshots of a system they use today (images; a new build usually has none), and every source document with its length. Check the project type against them ("When the inputs disagree with the project type" above).
5. **The team's first look and past lessons.** `python _tools/design/first_look.py --status`: in
   checkpoints mode, `waiting` means stop here as `../build-demo/references/team-checkpoints.md`
   section 2 step 5 says; an answer is the team's direction and wins over your own reading. Then
   `python _tools/library/library.py lessons`: what landed and what missed in past demos like this
   one. Let it steer the hero journeys, the order and the length; never copy another customer's
   facts.
6. **Systems we have not seen confirmed.** Any system, product or vendor the plan needs (sign-in,
   records, ERP, email) that is not in `.demo-builder/confirmed-systems.txt` is written generically
   ("their sign-in provider") and becomes an open question in the register, never a fact or a
   requirement naming it.
7. If there are no input digests, the inputs have not been read yet. Run `python _tools/scaffold/dc.py stage plan blocked --note "inputs not read yet"`, tell the salesperson in one line that you need to read the customer's files first, and offer to do that now.

### 3. Pull out the requirements, word for word

- If all the extracted source text together is under about 8,000 words, do it yourself.
- Otherwise start one subagent per long source, in parallel (Agent tool, general-purpose type, `model: "sonnet"`), with the extraction brief in `references/subagents.md`. Merge the results: the same want from two sources is one requirement with two sources.
- Keep the source's own wording in each `statement`, with the document and the place (page, slide, heading, bullet, timestamp). Never invent a requirement; ideas we bring go in as clearly new requirements sourced to `01_Research/research.md`.
- If there is an existing prototype or reference app, read it too. Modernisation: what it already does decides kept, fixed and new, and what the build must preserve. New build: it decides what the build reuses; everything is still classed new.

### 4. Build the register

1. Follow `references/register.md` field by field: areas, roles (each traced to a source), screens, requirements (class, phase, priority, roles, screens, scene link for each one the demo will show, work package, relative size, acceptance, open question), rules, integrations, non-functional needs, work packages, decisions.
2. Class: modernisation projects use kept, fixed and new; new builds use new for everything (a product they keep is an integration).
3. Write `02_Requirements/reqs.json` (UTF-8, two-space indent).
4. Run `python _tools/plan/reqs_check.py`. Fix every error and run it again until it prints `OK`. Read the warnings and fix the real ones (a role with nothing to do, an open question with no decision).

### 5. Write the brief and the gap analysis

1. Copy `_tools/plan/brief.tmpl.md` to `02_Requirements/brief.md` and fill it following `references/brief-and-gap.md`. Keep the version of each two-version part that fits the project type, and delete the other version and every marker line. Take every number from `02_Requirements/counts.json`; for a new build, count the rows of the two day tables for the "Before and after" line.
2. Copy `_tools/plan/gap-analysis.tmpl.md` to `02_Requirements/gap-analysis.md` and fill it the same way. When nothing exists yet, the gap analysis checks that the plan covers everything the sources ask for (for a new build, the Coverage table).
3. Hero journeys, roles in the demo and chips are your recommendation until the direction rounds; mark them "(proposed)".
4. Run `python _tools/plan/docs_check.py` and fix every error. It knows the project type: a new build fails on any kept or fixed, a missing "How the work is done today", a step with no basis, a "Before and after" count that does not match its tables, or an opening not told in three beats.

### 6. Check the brief against the sources

1. Start one subagent with fresh eyes using the contradiction brief in `references/subagents.md`. It compares `brief.md` and `reqs.json` with the sources and returns every contradiction.
2. Check each finding against the source text yourself; do not take it on trust.
3. Resolve each one: the brief was wrong, so correct it; or the sources disagree with each other, so add a decision and ask about it in the direction rounds; or it is deliberate (new by design), so say so.
4. Copy `_tools/plan/plan.tmpl.md` to `02_Requirements/plan.md` (keeping the version that fits the project type) and list **every** contradiction under "Contradictions found", including the ones already fixed.

### 7. Direction rounds (human checkpoint)

Follow `references/direction-rounds.md`. In short:

0. **The engagement, first, in one question** ("Before round 1: what kind of engagement"): the type
   intake inferred comes first, marked recommended, with its evidence as the preview and the
   alternatives with their consequence beside each. The answer is recorded with `dc.py set
   engagement.*` and confirmed (`engagement.confirmed true`). Nothing later treats an unconfirmed
   type as final. When `engagement.type` is still empty (an older project), work it out first as
   `../intake/references/engagement.md` says (from this skill's base directory).
1. Show a short plain summary first: the verdict, a small table (what they asked for: kept, fixed and new for a modernisation; for a new build, how many new things and the day today against the day with the app in steps, hand-offs and waits; roles; questions still open), all numbers from `counts.json` or the brief's tables.
2. Ask with AskUserQuestion: at most 4 questions per call, 2 to 4 options each, the recommended option first with "(Recommended)" in its label, and the consequence of each option in its description. Give options a small `preview` sketch where it helps (each role and what they see, the day as a line of steps, the demo timeline, a layout wireframe), as `../build-demo/references/visual-moments.md` ("Checkpoints") shows.
   - Round 1, always: roles to show, the hero moment (for a new build: "Which day should the demo tell?"), later-phase and AI chips (for an Agentic OutSystems or AI-first engagement: how the AI appears in the demo), demo length and order.
   - Round 2, only if needed: contradictions and open questions that change what gets built. For a new build, always ask "Is this how their day runs today?" when any step of the day today is illustrative.
   - At most one more round, only to follow up an "Other" answer.
3. Record every answer straight away:
   - `plan.md`: the "Direction agreed" table (question, answer in their words, date as DD Month YYYY), hero journeys, demo length and order, roles shown, chips.
   - `reqs.json`: scope and requirement answers only, in `decisions` (answer, owner as a role, date as YYYY-MM-DD), and the requirements they change. Demo-only choices never go in `reqs.json`.
   - A correction to the day today ("they stopped using fax last year"): change that step in the brief's table. The salesperson's word is not a source document, so the step stays illustrative unless a customer file says it.
   - Every correction: `python _tools/scaffold/dc.py feedback "<their words>"`.
4. Update `brief.md` (drop "(proposed)", sections 2, 5, 7 and 11) and the gap analysis "Decisions taken with the user". Run `reqs_check.py` and `docs_check.py` again.

### 7b. The review panel's plan round

Once the direction is recorded in `plan.md` (hero journeys, roles, length), start the panel's
`plan` round (`../build-demo/references/autopilot.md` section 8) and merge its findings into your
review of the plan at step 8.

### 8. "Go ahead with this plan?" (the refine loop, checkpoint `plan`)

1. The final plan in under 12 lines: what we would build it on, hero journeys (for a new build, the day it tells), roles shown, demo length, what stays as "coming later", questions still open for the customer.
2. Use the Skill tool with `demo-builder:refine` and args `plan`. Its `references/plan.md` opens the plan on the Demo Studio beside the chat, shows this table, and asks the go-ahead straight away: "Yes, build it (Recommended)", "Change something first" (a round: pins or typed notes, changes, both checks, a before and after, then the question again) and, after a round, "Undo the last round". "Not yet" pauses: the loop closes, the stage stays doing, and they press Continue when ready; stop here.
3. Yes (the loop approves and hands back here): set `**Status:** Approved <DD Month YYYY>` in `plan.md` and add the go-ahead to "Direction agreed", then step 8a. If the refine skill is not available, ask the go-ahead yourself as `references/direction-rounds.md` ("The go-ahead") shows.

### 8a. The look of the app: three designs (human checkpoint, always)

After "Yes, build it", use the Skill tool with `demo-builder:design-direction` (or follow
`../design-direction/SKILL.md` from this skill's base directory). It asks the salesperson a few
quick look and feel questions (how it should feel, how strongly their brand shows, how the main
screen is laid out, the main device), shows three designs of the main screen side by side, and
records the one they pick in `02_Requirements/design/chosen.json`; the prototype and the Solution
Blueprint are built from it. In checkpoints mode this is the team's second review moment: send
the plan's 12-line summary with the three designs in the same stop and apply any plan notes
before step 8b (`../build-demo/references/team-checkpoints.md` section 3). **This waits for the salesperson on autopilot too**: it is never
answered for them, never taken as a recommended answer and never skipped. Then step 8b.

### 8b. How we would build it (Solution Blueprint)

After "Yes, build it" and the design pick (and only then), run the `solution-design` skill before step 9: use the Skill tool with `demo-builder:solution-design` (or follow `../solution-design/SKILL.md` from this skill's base directory). It builds on the engagement confirmed in step 7 (OutSystems Developer Cloud, OutSystems 11, Agentic OutSystems, AI-first or another platform, and asks what we would build on, each with its consequence, only if that is not confirmed), researches the design system, the components and their states, platform fit, architecture, the AI agents for an agentic engagement, and build approach with five `solution-architect` agents, writes `02_Requirements/blueprint.json`, builds the internal `<Customer> <App> - Solution Blueprint.html`, opens it in the browser pane and refines it with the salesperson until they say it is perfect, then hands back here. The `plan` stage stays `doing` throughout; the stage list does not change. If the salesperson says not now, record it with `python _tools/scaffold/dc.py feedback "<their words>"`, say in one line that it can be made later with "update the blueprint", and carry on to step 9.

### 9. Self-check and finish

1. `python _tools/plan/reqs_check.py` prints `OK` and `python _tools/plan/docs_check.py --final` prints `OK`.
2. Re-read `brief.md` once as the build session will: could someone with no other context build the right prototype from it? For a new build: could they draw the day today and the day with the app from section 2 alone? Fix anything missing.
3. `python _tools/scaffold/dc.py stage plan done --note "<n> requirements, <n> roles shown, <minutes> minute demo, approved, design <N> picked"` (numbers from `counts.json`; add ", blueprint ready" when step 8b made it).
4. Show it, as the `plan` row of `../build-demo/references/visual-moments.md` (from this skill's base directory) says: `python _tools/studio/build_studio.py`, then `python _tools/studio/card.py plan` (the hero journeys by role, the requirement mix and the open questions) and send the PNG it prints with `SendUserFile` (`display: "render"`), or the plan widget when the inline visual tool is offered. If the card fails, skip the picture silently.
5. Beside it, at most three plain lines: what is agreed and what happens next; the demo then carries on to the prototype by itself. A modernisation, for example: "The plan is approved: 11 things the customer asked for, 4 roles, a 35 minute demo built around planning tomorrow without double bookings. 2 questions are waiting for the customer. Next I build the clickable prototype." A new build: "The plan is approved: 17 new things, 4 roles, a 30 minute demo that tells their day today in 8 steps and the same day with Shorelink in 5. 3 questions are waiting for the customer. Next I build the clickable prototype."

## When something goes wrong

- A check keeps failing: fix the register or document, never the check. If a check is wrong, say so in one line and carry on with the rest.
- The sources contradict each other on something the demo depends on and the salesperson does not know: build on the recommendation, keep the decision open, and say so in the brief's section 11.
- The salesperson wants something that breaks a quality bar (for example a working AI feature, or a person's name on screen): say plainly what the bar is and why, offer the closest option that keeps it (a marked chip, a scripted interaction marked illustrative, a role title), and record their final choice with `dc.py feedback`.
- A new build with no description of their day anywhere, and the salesperson unsure: tell the day from general knowledge of their industry, every step marked illustrative, and keep the question for the customer in section 11.
