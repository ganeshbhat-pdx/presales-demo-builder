# {{Customer}} {{App}}: prototype build brief

**For:** a fresh build session with no other context. This brief is self-contained: everything needed to build the prototype is here or in the files it names.
**From:** PhoenixDX presales, {{DD Month YYYY}}
**Mission:** build a clickable, interactive, offline prototype of {{App}} for {{Customer}}: {{one line on what it lets people do}}.
**Kind of project:** {{Modernisation of their current system / New build / New build that extends their existing product}}
**Register:** `02_Requirements/reqs.json` holds {{counts.requirements}} requirements; every number in this brief comes from `02_Requirements/counts.json`. Ids such as `{{AREA}}-01` point into the register.

<!-- guide: How to fill this template.
- Replace every {{...}} and delete every guide comment, including this one. docs_check.py fails on leftovers.
- Two kinds of project share this template. Some parts come in two versions, each between a marker line naming its kind ("variant: modernisation" or "variant: new-build") and an "end variant" marker line. Keep the version for projectType in .demo-builder/project.json, delete the other version, then delete every marker line. A project that extends an existing product is a new build (project.json existingSystem says what it extends). docs_check.py fails on leftover markers and on the wrong version.
- Numbers come from counts.json, from counting the rows of a table in this brief, or are computed by the prototype from its data. Never type a count from memory.
- People are described by role, never by name. Persona names are invented.
- No em or en dashes. Australian English. Dates as DD Month YYYY (code and deep links may use YYYY-MM-DD).
- Never say the prototype was, or will be, built on any particular platform.
- Keep the section numbers and titles: other steps look for "## 1." to "## 11.". -->

---

## 1. The pitch

<!-- guide: One paragraph. Who the customer is (public facts from research.md, no people's names), what they run today or how the work is done today, why now, and the reaction we want from the audience. End with "This prototype is the pitch." -->

{{Customer}} {{public one-line description}}. Today {{what they use, or how the work gets done, and what hurts, with the source}}. {{What they asked for}}. The audience is {{audience roles from project.json}}. This prototype is the pitch: it must make them say "{{the reaction we want, in their words}}".

## 2. What WOW means here

<!-- guide: The design mandate, adjusted to this customer. Modernisation: keep the mental model users already have and make everything around it a decade newer. New build: there is no old screen to keep, so make the outcome the customer asked for visible in the first minute, and tell the story through how the work is done today. A prototype that only replicates the old screens, or only lists features, is a failure. -->

<!-- variant: modernisation -->
- **Keep the mental model:** {{the workflow users must recognise instantly, from the legacy screenshots and LEGACY lines}}.
<!-- end variant -->
<!-- variant: new-build -->
- **Make the outcome visible in the first minute:** {{the job to be done and the outcome the customer asked for, in one line}}.
<!-- end variant -->
- **Make it look like a shipped product:** modern, clean, generous whitespace, real typography, status pills with colour meaning, smooth micro-interactions. Desktop first {{or phone first, from the sources}}, responsive.
- **Make it feel alive:** live search, inline validation with helpful messages, optimistic actions, toasts with Undo, a timeline on every record that changes.
- **Outcomes first:** the demo opens on the outcome the customer asked for ({{success criterion, quoted, with doc and ref}}) and the seed data is scripted so that outcome is visible on screen.
- **Show the make-better features, not just parity:** see section 7.

<!-- variant: new-build -->
### How the work is done today

<!-- guide: A new build has no old system to show, so the story starts from how the work is done today. Take the process the main hero journey follows from 04_Demo/expert/expert.md "3. Core processes" (or, with no Instant Expert pack, from the customer's own description of their day in 01_Research/input-digests.md). One row per step, in order, three to eight steps.
- Who: a role from reqs.json, or an outside party (a client, a referrer, another organisation).
- Hand-off: "yes" when the work passes to another person, team or system at this step, else "no".
- Wait: how long the work sits before the next step, in words ("1 to 3 days"), or "none".
- Basis: the customer's file and place (00_Inputs/... and a ref), a research heading (01_Research/research.md and the heading), or "illustrative" for general industry knowledge. Never cite the Instant Expert pack: its facts trace back to one of those three.
- The existing product line: only when project.json has existingSystem (the project extends a product they already have); otherwise delete it.
The prototype's "day in the life today", its before and after, and the BRD's "How the work is done today" are all drawn from this table. -->

**The existing product:** {{what they already have that the new app extends or sits beside, from project.json existingSystem and the sources}}. It stays as it is: the prototype never redraws its screens; where work passes to or from it, a labelled simulated step shows the hand-off ({{INT id}}).

**The process:** {{process name, in the customer's words or the industry's}}, from {{what starts it}} to {{the outcome}}.

| # | Step today | Who | Hand-off | Wait | What goes wrong | Basis |
|---|---|---|---|---|---|---|
| 1 | {{step}} | {{role or party}} | {{yes / no}} | {{wait in words, or none}} | {{what goes wrong, or runs smoothly}} | {{00_Inputs/... and ref, 01_Research/research.md and heading, or illustrative}} |

### The day with {{App}}

<!-- guide: The same piece of work, done in the new app, following the main hero journey below. One row per step. Hand-off and Wait as above. Scene: the deep link that shows the step (copied exactly from reqs.json), or "not shown". Requirements: the ids the step proves. -->

| # | Step with {{App}} | Who | Hand-off | Wait | Scene | Requirements |
|---|---|---|---|---|---|---|
| 1 | {{step}} | {{role or party}} | {{yes / no}} | {{wait in words, or none}} | `{{#/screen?role=roleId&scene=sceneId}}` | {{IDs}} |

<!-- guide: Count the rows of the two tables above (a hand-off is a "yes" cell, a wait is any Wait cell other than "none"). docs_check.py counts them too and fails when this line disagrees. -->

**Before and after:** today {{n}} steps, {{n}} hand-offs and {{n}} waits; with {{App}} {{n}} steps, {{n}} hand-offs and {{n}} waits.
<!-- end variant -->

### Hero journeys

<!-- guide: The journeys agreed in the direction rounds (plan.md). One to three. Each is a short numbered click path: the role, the scene link it starts from, what the audience sees, and the requirement ids it proves. The demo script is written from these. New build: the first journey is the day in the table above, and each journey follows a real process step by step. -->

1. **{{Journey name}}** (as {{role name}}, starts at `{{#/screen?role=roleId&scene=sceneId}}`)
   1. {{step: what is clicked and what the audience sees}} ({{IDs}})
   2. {{step}}

## 3. Form factor

- **One self-contained HTML file.** Classic `<script>` only (no `type=module`), no CDN, no webfonts, no imports, no network. System font stacks only. It opens by double-click from disk and as an Artifact. Saved at the project root as `{{prototype file name from dc.py name prototype}}`.
- **Start from the starter shell** `_tools/prototype/starter.html` and keep its runtime contract: `window.DEMO` (roles, screens, scenes, `go(hash)`, `ready`), hash deep links `#/<screen>?role=<roleId>&scene=<sceneId>`, `&shot=1` for screenshots, a seeded PRNG, a pinned today, UTC date maths, and `can(action)` checked in render and in every state-changing handler.
- **Honesty markers, always visible:** "Prepared by PhoenixDX for {{Customer}}", a PROTOTYPE chip and "All data is fictional". Never the customer's logo. Never a claim about which platform it was built on.
- **Palette:** customer-inspired accent {{hex values and measured contrast ratios from 01_Research/palette.json}}, used on about 5% of pixels (primary action, active navigation marker). Text and controls meet WCAG AA, measured.
- **Simulated sign-in:** one persona per role (section 5). Signing in as a persona lands as that persona on their own home screen.
<!-- variant: modernisation -->
- **Opening page** at `#/`: the provenance story, visual and animated, not tables and not slow. What you gave us ({{inputs by plain name, never internal PDX documents or codenames}}), what you told us ({{the pains and wants, in their words}}), and what we kept, fixed and added. The kept, fixed and new numbers are read from the register counts embedded in the data, never typed.
- **Legacy screenshots:** {{paths of the customer's real screenshots in 00_Inputs or 00_Inputs/_extracted, or "none supplied"}}. Use them as they are, never redrawn.
<!-- end variant -->
<!-- variant: new-build -->
- **Opening page** at `#/`: the story in three beats, visual and animated, not tables and not slow; each beat holds long enough to read.
  1. **What you told us:** {{the pains and wants, quoted in their words, each with its source}}.
  2. **The day in the life today:** the steps, hand-offs and waits from "How the work is done today" in section 2, drawn as a process (who does what, where it waits, where it goes wrong). Every step whose basis is illustrative carries an "Illustrative" mark.
  3. **The day in the life with {{App}}:** the same day from "The day with {{App}}", each step opening its scene in the app.
  What you gave us ({{inputs by plain name, never internal PDX documents or codenames}}) is the source line under the story. The before and after compares the process (steps, hand-offs, waits), counted from the data, never typed. Everything in the app is new: there is no kept or fixed.
- **Screens of today:** none. This is a new build, so no old screen is shown or redrawn{{, and their existing product appears only as a labelled connected system, never as a redrawn screen}}.
<!-- end variant -->
- **Fit:** no overlap, clipping, double scrollbars or needless inner scroll at 1366x768, 1440x900, 1920x1080 and 2560x1440, and usable at 768 and 375 wide. Sticky headers never cover content. A refresh keeps your place.

## 4. Domain model and seed counts

### Entities

<!-- guide: One row per entity the screens need. Fields and statuses use the customer's own names from the sources. -->

| Entity | Key fields | Statuses | Source |
|---|---|---|---|
| {{Entity}} | {{fields}} | {{statuses}} | {{doc, ref}} |

### Scripted cast (outcomes first)

<!-- guide: The handful of fictional records each hero journey needs, written by hand, and the outcome each produces on screen. Everything else is generated volume. The cast must never contradict a rule in section 6. -->

| Record | Why it exists | Journey | Requirements |
|---|---|---|---|
| {{fictional record}} | {{the moment it creates in the demo}} | {{journey}} | {{IDs}} |

### Volume

- Pinned today: `DATA.today = "{{YYYY-MM-DD}}"` ({{the demo date, or the planning date when there is none}}).
- Seed targets: {{about N of each entity}}. These are targets for the seed generator, not facts about the customer.
- Every figure on screen is computed from the seeded data, or labelled with its source. A figure that is neither is labelled "illustrative".
- Seeded PRNG so every run and every screenshot is identical.

## 5. Roles and personas

<!-- guide: One row per role in reqs.json, same order, ids identical. Each role sees only what it can do, in its own context, never a carbon copy of another role's pages. Mark roles the direction rounds left out of the demo as "built, not shown" or "not built". -->

| Role id | Role | Persona (fictional) | Lands on | Can | Cannot | Source | In the demo |
|---|---|---|---|---|---|---|---|
| `{{roleId}}` | {{Role}} | {{invented name, job title}} | `{{#/screen}}` | {{actions}} | {{what it never sees or does}} | {{doc, ref}} | {{yes / built, not shown}} |

## 6. Core rules the prototype must enforce

<!-- guide: Every rule from reqs.json rules that the demo touches, plus the role guards. Say how the screen explains the rule (greyed with the reason beside it, a blocked action with a plain message), never by silently hiding things. -->

1. **{{BR-01}}: {{rule in one line}}.** On screen: {{how it is enforced and explained}}. ({{requirement IDs}})

## 7. The make-it-better showcase

<!-- variant: modernisation -->
### Kept, fixed and new

<!-- guide: Two or three headline examples per class with ids. Counts come from counts.json byClass. -->

- **Kept** ({{counts.byClass.kept}}): {{examples with IDs}}
- **Fixed** ({{counts.byClass.fixed}}): {{examples with IDs}}
- **New** ({{counts.byClass.new}}): {{examples with IDs}}
<!-- end variant -->
<!-- variant: new-build -->
### What is new

<!-- guide: Everything in a new build is new; there is no kept or fixed. Name the headline capabilities in the order the day runs, each with its ids and the step of "How the work is done today" it changes. The count comes from counts.json byClass.new. -->

- **New** ({{counts.byClass.new}}, everything in this build): {{headline capabilities with IDs, in the order the day runs}}
- **Where the day changes most:** {{the step today that hurts most, and what replaces it, with IDs}}
<!-- end variant -->

### Later phases and AI: chips only

<!-- guide: Every phase 2 or later requirement and every AI idea, shown only as a clearly marked chip ("Phase 2", "AI, later") where it would appear, with a one-line tooltip. Never a working feature. Use what the direction rounds agreed. -->

| Chip | Appears on | Tooltip | Requirement |
|---|---|---|---|
| {{Phase 2}} | `{{screen}}` | {{one line}} | {{ID}} |

## 8. Screens

| Screen id | Title | Roles | What it shows | Requirements |
|---|---|---|---|---|
| `{{screen}}` | {{Title}} | {{roleIds}} | {{content, states, popups}} | {{IDs}} |

### Scenes

<!-- guide: One row per distinct scene link in reqs.json, copied exactly. These become DEMO.scenes; the demo script, run-sheet, screenshots and BRD figures all replay them. -->

| Scene link | What it shows | Requirements |
|---|---|---|
| `{{#/screen?role=roleId&scene=sceneId}}` | {{the state on screen}} | {{IDs}} |

### Audience separation

- The opening page is the client story. The app screens are the product only: no requirement ids, scope tooling, presenter wording or internal notes on any screen.
- The For PDX briefing is internal and is added later by its own step. Requirements and scope belong in the BRD, not in the prototype.

## 9. Acceptance criteria

- Opens as a single file from disk and as an Artifact, with no network.
- Every hero journey in section 2 works end to end, by clicking and from its scene link.
- Every role in section 5 lands as its persona and sees only its own pages and actions; guards hold in every handler.
- Every rule in section 6 is enforced and explained on screen.
- Every number on screen is computed from the data or labelled with its source.
- Fits at the six sizes in section 3; refresh keeps your place.
- Honesty markers always visible; no customer logo; no platform claim; no em or en dashes in any visible text.
- Requirement acceptance for the requirements the demo shows:
  - **{{ID}}:** {{acceptance from reqs.json}}

## 10. Out of scope for the prototype

- Real integrations ({{INT ids and systems}}): shown as simulated steps, labelled.
- Real sign-in, real messages, data migration, the delivery plan and sizing.
- {{requirements marked wont, with IDs, or "none"}}
- Later phases beyond their chips (section 7).
<!-- variant: new-build -->
- {{Only when the project extends an existing product: "Rebuilding <the existing product>: it stays as it is and appears only as a connected system." Otherwise delete this line.}}
<!-- end variant -->

## 11. Open questions

<!-- guide: Every open decision in reqs.json and every requirement openQuestion. The prototype runs on the recommendation meanwhile and never presents it as the customer's answer. -->

| Decision | Question | The prototype assumes meanwhile | Requirements |
|---|---|---|---|
| {{D-01}} | {{question}} | {{recommendation}} | {{IDs}} |
