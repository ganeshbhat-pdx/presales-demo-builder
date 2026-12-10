# Filling brief.md, gap-analysis.md and plan.md

The brief is read by a build session that has nothing else: no conversation, no memory of the inputs.
If something matters for the build, it is in the brief or in a file the brief names by path.

Templates: `_tools/plan/brief.tmpl.md`, `_tools/plan/gap-analysis.tmpl.md`, `_tools/plan/plan.tmpl.md`.
Copy, then replace every `{{...}}` and delete every `<!-- guide: ... -->` comment.
`python _tools/plan/docs_check.py` fails on any that remain.

## Two versions, one template

Some parts of each template come in two versions, each between a marker line naming its kind
(`<!-- variant: modernisation -->` or `<!-- variant: new-build -->`) and `<!-- end variant -->`.
Keep the version for `projectType` in `.demo-creator/project.json`, delete the other version, then
delete every marker line. A project that extends a product they already have (`existingSystem` in
project.json) is a new build. `docs_check.py` fails on a leftover marker and on the wrong version: a
new build with kept or fixed in it, or a modernisation brief with no Kept, Fixed and New examples.

## Numbers

- Totals come from `02_Requirements/counts.json`: `requirements`, `byClass`, `byPhase`, `byMoscow`,
  `roles`, `screens`, `demoed`, `openQuestions.count`, `decisions.open`. Read the file; do not count by eye.
- After any change to `reqs.json`, run `reqs_check.py` again before touching the documents.
  `docs_check.py` fails when `counts.json` is older than `reqs.json`, and when a document states a total
  larger than the register's.
- New build: the "Before and after" line counts the rows of the two day tables in section 2 (steps,
  "yes" hand-offs, waits other than "none"). `docs_check.py` counts them too and fails on a mismatch.
- Seed volumes in section 4 are targets for the generator ("about 40 jobs"), not facts about the
  customer, and the brief says so. Figures from a source are quoted with the source.

## brief.md, section by section

1. **The pitch.** One paragraph. Public facts about the customer from `research.md` (what they do, scale
   only if a public source states it), what they use today or how the work is done today, and what
   hurts (quoted pains), what they asked for, the audience by role (from `project.json`), the reaction
   we want. No platform. No people. The header's "Kind of project" line says modernisation, new build,
   or new build that extends their existing product.
2. **What WOW means here.** Modernisation: the mental model to keep (the screens and flows users know,
   from legacy screenshots and `LEGACY` lines), then what becomes a decade newer. New build: the job to
   be done and the outcome visible in the first minute, then the two day tables (below). Then **Hero
   journeys**: one to three numbered click paths, each naming the role, the starting scene link and the
   requirement ids each step proves. Mark "(proposed)" until the direction rounds settle them.

   **New build: How the work is done today.** One real process, the one the main hero journey follows:
   from `04_Demo/expert/expert.md` "3. Core processes", or from the customer's own description of their
   day in `01_Research/input-digests.md` (their steps and words win when both exist). Three to eight
   rows: the step, who does it (a role from `reqs.json`, or an outside party such as a client or a
   referrer), hand-off (`yes` when the work passes to another person, team or system), wait (in words,
   or `none`), what goes wrong (or "runs smoothly"), and the basis: the customer's file and place
   (`00_Inputs/...`), a research heading (`01_Research/research.md ...`), or `illustrative`. A step can be
   the customer's while its wait is illustrative; say so in the basis ("...; the wait is illustrative").
   Never cite the Instant Expert pack: cite what its fact rests on. With `existingSystem`, start the
   section with "**The existing product:**" and one plain line on what it is and how the prototype
   treats it (never redrawn; hand-offs to it are labelled simulated steps).

   **New build: The day with the app.** The same piece of work done in the new app, following the main
   hero journey: the step, who, hand-off, wait, its scene link (copied exactly from `reqs.json`; the
   check fails on any other) and the requirement ids. Then the "Before and after" line.
3. **Form factor.** Keep the template's fixed bullets. Fill: the prototype file name from
   `python _tools/scaffold/dc.py name prototype`; palette values and measured contrast as recorded in
   `01_Research/palette.json` (quote, do not recompute); the inputs for the opening page's "what you
   gave us" by plain names (never internal PDX documents or codenames) and "what you told us" as short
   quotes of their pains and wants.
   - Modernisation: the paths of real legacy screenshots, or "none supplied".
   - New build: the opening in three beats, each named exactly so the check finds it: **What you told
     us** (quotes with sources), **The day in the life today** (the day today table drawn as a process,
     illustrative steps marked), **The day in the life with <App>** (the day with the app, each step
     opening its scene). The before and after compares steps, hand-offs and waits, never screenshots.
     "Screens of today: none", plus the existing product as a connected system when there is one.
   If an existing prototype exists, add: "Improve `<file>`, do not replace it; keep what the gap
   analysis lists under existing work to reuse."
4. **Domain model and seed counts.** Entities with the customer's own field and status names (where
   their files name none, the industry's terms from `04_Demo/expert/expert.md` "Words you will hear",
   and seed values that look like the real thing: real document types, licence classes, plausible
   ranges from "Measures that matter", labelled illustrative when the pack marks them so). The
   **scripted cast**: the few fictional records each hero journey needs, each with the moment it
   creates (a job that would double-book, a driver at 9.5 hours, a referral at day 6 of 7). Check the
   cast against every rule in section 6: a record must never break a rule the app enforces. Pinned
   today: `demoDate` from `project.json` if set, else today's date, written as `DATA.today = "YYYY-MM-DD"`.
5. **Roles and personas.** One row per role in `reqs.json`, same order, ids identical. Persona names are
   invented, plausible for the customer's region, and not in `.demo-creator/private-names.txt`. "Can"
   and "Cannot" make each role's view distinct; "Lands on" is that role's own home screen. The "In the
   demo" column follows the direction rounds.
6. **Core rules.** Every rule the demo touches, with its `BR-` id, how the screen enforces it and how it
   explains itself (greyed with the reason beside it, a blocked action with a plain message). Add the
   role guards: `can(action)` in render and in every handler.
7. **Make-it-better showcase.** Modernisation: kept, fixed and new examples with ids and counts from
   `byClass`. New build: "What is new", the headline capabilities with ids in the order the day runs,
   the count from `byClass.new`, and the step of the day today that changes most. The chips table lists
   every phase 2 or later requirement and every AI idea, where its chip appears and its one-line
   tooltip. Chips are never working features. In an Agentic OutSystems or AI-first engagement, the
   phase 1 AI capabilities are listed apart as "AI shown in the demo": for each, what triggers it,
   what it suggests (written from the seed data), where a person approves, and the on-screen
   "Illustrative" mark, as the direction rounds agreed. Never a real model call.
8. **Screens.** One row per entry in `reqs.json` `screens`, with roles, content, states and popups, and
   requirement ids. Titles in the customer's words, else the industry's (never a word the Instant
   Expert's "avoid" list rules out). The scenes table lists every distinct `scene` link in the register,
   copied exactly. Keep the audience-separation bullets.
9. **Acceptance criteria.** Keep the fixed bullets. Add each demoed requirement's `acceptance` lines.
10. **Out of scope.** Integrations by id and system (simulated and labelled in the prototype), `wont`
    requirements by id, later phases beyond chips, and anything a source puts out of scope. New build
    that extends a product: "Rebuilding <it>: it stays as it is."
11. **Open questions.** Every open decision and every `openQuestion`, with what the prototype assumes
    meanwhile (the recommendation). The prototype never presents the assumption as the customer's answer.

## gap-analysis.md

Decide what is being assessed:

| What exists in 00_Inputs | Assess | Verdict question |
|---|---|---|
| An existing prototype | That file, measured (subagent brief 3 for large files) | Does it do what it is supposed to do? |
| A colleague's reference app | Its screens, rules and data, measured | What does it do that we keep, and what is missing? |
| Legacy screenshots or source (modernisation) | The legacy app as the sources show it | What does the legacy app do, badly or not at all? |
| Nothing (a new build) | The plan itself against the sources | Does the plan cover everything they asked for? |

For a new build, keep the template's new-build version: its Verdict asks "does the plan cover
everything they asked for?" and its **Coverage** table walks every source want, pain, rule, role,
success measure and out-of-scope line, one row each, naming the requirement ids, the screen and the
scene (or "not shown" with the reason). A row with no id is a gap: fix the register before writing the
verdict, then list it under Functional gaps with what was added. Drop the accessibility, design and
existing-work sections when nothing exists to assess; under "Audience and honesty problems" write the
risks the build must avoid (an illustrative step shown as their fact, a pain the plan does not really
remove).

Every row of the gap table names requirement ids and a source (doc and ref). Measured values (contrast
ratios, line counts, overflow in pixels) beat adjectives. Drop sections that do not apply rather than
leaving them empty.

## plan.md

Start it at step 6 (contradictions), fill the rest during and after the direction rounds. It is
internal: it records what the salesperson chose, so the prototype, demo script and run-sheet steps can
follow it. "Demo length and order" gives the full length, the short cut, and one row per part with the
role, minutes and scenes; the demo script step builds its timings from it. For a new build, "At a
glance" says all requirements are new and names the day the story tells (its counts from brief.md
section 2), and part 1 is the three-beat opening.

Keep the "Hero journeys" lines exactly in the template's shape,
``1. **<Journey>** (as <Role>): <one line>. Scenes: `#/<screen>?role=<roleId>&scene=<sceneId>` ``,
and the brief's roles table with its "Role id" and "Persona (fictional)" columns: the Demo Studio
and its plan card read both to draw the journey map and the personas. For a new build, the one line
names the process the journey follows ("follows referral to first appointment, from the shared queue to
a visit on the clinician's day").

## Language and privacy, everywhere

No em or en dashes. Australian English (colour, organisation, prioritise, centre, licence as a noun).
Dates as DD Month YYYY in prose; `YYYY-MM-DD` only inside code, data and deep links. People by role.
No cost or price framing about the work. No claims about what the customer's systems cannot do.
Competitors genericised. Never a build platform claim.
