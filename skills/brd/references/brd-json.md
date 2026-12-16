# `05_BRD/brd.json`: the BRD's words

`build_brd.py` builds the whole PDF from three files. Only this one is prose you write:

| File | Holds | Written by |
|---|---|---|
| `02_Requirements/reqs.json` | requirements, roles, areas, rules, integrations, non-functional needs, work packages, decisions | the plan stage (never hand-edit counts) |
| `05_BRD/figures.json` | one entry per screenshot | `figures_from_scenes.py`, then you |
| `05_BRD/brd.json` | everything a reader needs that the register does not say | you |

Everything that can be generated is generated: counts, the requirement tables, traceability, the work
package table, the contents page, figure numbers, section numbers, the cover and closing pages. Do not
repeat register content in `brd.json`; add what the register cannot say (why, how it behaves, what
makes it hard).

## Text rules (the build enforces the ones marked *)

- * No em or en dashes anywhere. Use a hyphen, a comma or two sentences.
- * No real person's name (the build checks `.demo-builder/private-names.txt`). Roles only: "the Head of Operations", "a dispatch team lead".
- People in the prototype are fictional but still named by role: the build warns when `brd.json` names a
  persona or a seed person ("write 'the Dispatcher' instead"), and captions and alt text taken from scene
  notes say "the Driver's jobs" and "a driver" in place of the names.
- * No numbers typed by hand for anything the register counts. Use tokens (below).
- * Work package notes, component `what` and `buildNote`, accelerators, `licensing`, `customerEffort` and
  decision effects carry no days, hours, weeks or dollars. A business rule's own limit ("the 10 hour limit",
  "10 hours a day", "10 hours of driving") is the rule, not an estimate, and passes.
- Australian English (organise, colour, licence as a noun). Dates in `YYYY-MM-DD` in the JSON; the PDF prints DD Month YYYY.
- No AI speak, no contract speak, no cost framing ("considerations", not "cost drivers"). No claims about what the customer's current systems cannot do: say what happens today and what changes. Competitors are genericised.
- Never say the prototype was built on any platform. It is "the prototype" or "the working prototype".
- Plain sentences. Each field is one to three sentences unless it says otherwise.
- * One capture size. A size written anywhere in `brd.json` ("390 by 844", "captured at 375 px", "375
  pixels wide", "screenshots at 1440 px") must be a size some figure was captured at, or `--check` fails;
  once the PDF is built, its printed text is scanned the same way (generated lines included) and a size no
  figure has fails the build (`sizeClaims` in the QA report).
- New build (`projectType` `new-build`): every requirement is new, so nothing says Kept or Fixed. The
  build fails on a `kept` or `fixed` class, warns on "Kept" or "Fixed" used as a class word in `brd.json`,
  and prints no class column, class table, class legend or Kept/Fixed/New glossary term; the requirements
  section says "Everything in a new build is new". `currentState` with legacy screens or figures is an error.
- Tense: a document dated before `project.json` `demoDate` says the prototype "will be demonstrated" (and
  "in the order the demonstration tells them"), one dated after it may say it "was demonstrated"; the build
  warns on the wrong tense ("has been demonstrated", "the demonstration told", "since the demo").
- * Dates from one place. A date the prose gives the demonstration ("will be demonstrated on ...") must be
  `project.json` `demoDate`, or `--check` fails: write `{date:demo}` and it prints the right one. The
  screenshots carry the prototype's pinned sample day (`DATA.today`); section 8 opens with a "Sample day"
  note that names it, so dated screens read as a sample day, not as records from after the document date.

### Formatting and tokens

Every text field is HTML-escaped. Two things are interpreted:

| Write | Prints | Use for |
|---|---|---|
| `**Dispatch Hub**` | **Dispatch Hub** | a name the reader must notice |
| `{n:requirements}` | `11` | any count (digits) |
| `{nw:openDecisions}` / `{Nw:roles}` | `two` / `Four` | a count in words, lower or capitalised |
| `{sec:decisions}` / `{Sec:decisions}` | `section 17` / `Section 17` | cross references; numbers change when sections appear or disappear, so never type "section 9" |
| `{sec:traceability}` | `Appendix A` | appendices |
| `{screen:board}` | `section 8.1` | a screen's specification |
| `{fig:fig-03}` | `Figure 3` | a figure |
| `{date:demo}` / `{date:sample}` / `{date:issue}` | `20 October 2026` / `Tuesday 20 October 2026` / `08 October 2026` | the demonstration date (`project.json` `demoDate`), the prototype's pinned sample day, this version's date |

Count keys: `requirements areas roles rules integrations nfr workPackages decisions openDecisions
answeredDecisions openQuestions withScene kept fixed new must should could wont phase1 phase2 ...
phases sizeS sizeM sizeL screens overlays shellOverlays screenOverlays figures components risks`.

Section keys, in print order (a section that does not apply is left out and the rest renumber):
`purpose background objectives roles current today journeys requirements screens components rules
integrations nfr data scaffolding workpackages accelerators assumptions decisions nextsteps` and appendices
`traceability glossary`. `current` appears for a modernisation (or whenever `currentState` is given) and
never for a new build; `today` ("How the work is done today") appears for a new build with `workToday`,
in the place Current state takes in a modernisation; `journeys` when `journeys` is given, `data` when
`data` is given (or the solution blueprint has entities), `components` when `components` is given (or the
blueprint has components).

A register id written in any text field (`DSP-03`, `BR-01`, `WP-04`, `D-02`) prints as a link inside the
sentence: bold, underlined, at the sentence's own size, with no pill or padding, so "(DSP-01, DSP-03)"
sets as tightly as words do; a bracket before it and punctuation after it stay on its line. Lists of ids
(a figure's "Shows", the work package table) print as chips. Write ids plainly; do not wrap them in tokens.

## The fields

R = required (the check fails without it). Everything else is optional with the default shown.

### Document control and front matter

```jsonc
{
  "schema": 1,
  "version": "1.0",                 // bump to 1.1 when a sent version changes; the old PDF moves to _superseded
  "date": null,                     // optional; when given it must equal the current version's history date
  "status": "Draft for review",     // shown in document control
  "coverTitle": ["Harbourline Freight", "Dispatch Modernisation"],   // default [customer, project]; 2 short lines
  "coverSubtitle": "What we are building, the requirements behind it, and the work packages it is sized against.",
  "history": [{ "version": "1.0", "date": "2026-10-20", "change": "First issue, written beside the frozen prototype." }],  // R: a dated row for the current version
  "confirming": [{ "title": "The scope.", "detail": "...", "section": "purpose" }],   // default: scope, requirements, rules, integrations, open decisions, all counted
  "readers": [{ "reader": "A solution architect sizing the build", "read": "..." }],  // default: four readers with live section numbers
  "notThis": ["It is not a technical design. ..."],                                   // default: three bullets
  "sources": [                                                                          // R
    { "source": "Discovery call notes", "short": "Discovery notes", "doc": "00_Inputs/Discovery notes.md",
      "contributes": "The pains, the wants, the four roles, the two business rules and the success measures." }
  ]
}
```

- The document has one date: the current `version`'s row in `history`. The cover, the document control
  page, the version history, the closing page and the sizing workbook all print it, and the build never
  uses the day it runs, so rebuilding the same version tomorrow changes no date. `--check` fails when that
  row has no date, when a date is not `YYYY-MM-DD`, or when `date` is given and differs from it. A new
  version is a new `history` row with its own date and a bumped `version`.
- Say "frozen" only once the prototype is frozen (`dc.py freeze` sets `prototype.frozenAt`); the build
  warns otherwise. The contents page states what the figures were captured from, counted: "working
  prototype version 1 (16 at 1440 by 900 and 2 at 390 by 844 on a phone)", and the freeze date when there
  is one.
- `sources`: every input document the BRD relies on, by a human name (`source`), the shorter label used
  in traceability tables (`short`), the file it is (`doc`, matching the register's `source.doc`) and
  what it contributes. Any document the register cites but you leave out is added with a generic line
  and a warning. The working prototype row is added for you.
- Never list internal PhoenixDX documents or codenames as sources for a client document unless the
  salesperson says the customer has seen them.

### 1 Purpose and scope (`purpose`, R)

```jsonc
"purpose": {
  "paragraphs": ["What the system is for and why now.", "That a prototype exists and this document describes it."],  // R
  "inScope": ["Extra in-scope bullets the register does not hold, e.g. a one-off data load."],
  "later": { "DSP-06": "The condition or reason for a later-phase requirement." },
  "outOfScope": [{ "item": "Customer self-service portal", "reason": "Named in discovery as a later idea." }]
}
```
The in-scope table (by area) and the later-phase table are generated from the register. For a single
release, later items print as "Named for later, not in this release".

### 2 Background (`background`, R) and 3 Objectives (`objectives`, R)

```jsonc
"background": {
  "paragraphs": ["How the work is done today, from the customer's own words."],   // R
  "problems": [{ "problem": "What happens today", "consequence": "The effect", "change": "What changes (REQ ids)" }],
  "note": { "title": "What is not stated", "text": "Gaps in the evidence, said plainly." }
},
"objectives": [{ "objective": "Plan tomorrow quickly", "measure": "Under 15 minutes per dispatcher.", "source": "Discovery notes, Success" }]
```
Objectives and measures come from the customer's success criteria, never invented. If the customer
gave none, say so in one objective ("Measures to agree") rather than making one up.

- Put the objective that matters most first: when it has a `measure`, it prints as a dark "The measure
  that matters" callout above the objectives table (the measure large, the objective and source beneath).
- In `problems`, cite the requirement ids in `change` ("One live board that refuses overlaps (DSP-01,
  DSP-03)."). Each journey prints a one-line "Today / With <app>" strip above its storyboard, taken from
  the problem whose `change` cites the most of the journey's requirements; no citation, no strip.

### 4 Roles

```jsonc
"rolesIntro": "{Nw:roles} roles, from the discovery call. ...",
"roleNotes": { "dispatcher": { "does": "What this role does in the system.", "landsOn": "board" } },
"capabilities": [{ "capability": "Assign and reassign jobs", "roles": ["dispatcher"] }]
```
Role names and sources come from the register. `landsOn` is a screen id. `capabilities` prints a
matrix with an outline tick per role; keep it to the actions that differ between roles. Every role card
ends with the same two lines: where it lands, how many requirements it touches and where it works ("In a
browser" or "On a phone", from the prototype), then its source.

### 5 Current state (`currentState`; modernisation projects)

```jsonc
"currentState": {
  "paragraphs": ["How the current system and process work, from the sources."],
  "legacy": [{ "screen": "Roster spreadsheet", "evidence": "Discovery notes, Pain 1",
               "characteristic": "Edited by several people at once.", "rebuiltAs": "Driver lanes ({screen:board})" }],
  "figures": [{ "file": "00_Inputs/_extracted/legacy/p3.png", "caption": "The current job list", "text": "..." }]
}
```
Use the customer's real legacy screenshots (`figures[].file`, relative to the project root) when they
exist; never redraw them. Point `file` at the masked copy whenever the picture shows real names
(`python _tools/qa/mask_names.py masked <original>` prints the path to use); the sweep and
`mask_names.py check` fail a BRD source that names the unmasked original. They are numbered with the other figures.

### 5 How the work is done today (`workToday`; new builds)

A new build has no current system to show, so this section takes Current state's place: the day as the
customer does it today, step by step, then the same day with the app. Copy the two tables in
`02_Requirements/brief.md` section 2 (`### How the work is done today` and `### The day with <App>`), one
array entry per row.

```jsonc
"workToday": {
  "paragraphs": ["There is no system today to rebuild, so this section describes the work instead. ..."],
  "process": "Referral to first appointment",          // the day's name, printed in the heading
  "source": "Steps from your discovery workshop; the waits are our estimate.",  // one line above the sources
  "steps": [{                                          // R: the day today, in order
    "step": "Referral arrives by fax, email or secure message",   // R
    "who": "Referrer",                                 // R: a register role id, or words for someone outside the app
    "handoff": true,                                   // the step hands the work to someone else
    "wait": "until someone opens the shared inbox",    // "none" or empty: no wait
    "wrong": "Three channels, one inbox; referrals wait unread",  // "runs smoothly" when nothing goes wrong
    "basis": "00_Inputs/Discovery notes.md, today step 1 and Pain 4; the wait is illustrative",
    "illustrative": false,                             // the whole step is our assumption (basis "illustrative")
    "waitIllustrative": true                           // only the wait is our estimate
  }],
  "withApp": [{                                        // the same day with the app
    "step": "The referral lands in one queue, whatever the channel", "who": "Referrer",
    "handoff": true, "wait": "none",
    "screen": "referrals",                             // links the step to its screen specification
    "reqs": ["TRI-01"],                                // register ids, printed as chips
    "replaces": [1, 2]                                 // step numbers of the day today it takes the place of
  }],
  "existingProduct": "Their client portal."            // only when the new app extends something they keep
}
```
- The section prints the counts first, Today against With the app, then the day today as numbered
  cards (who, "Hands off", the wait with an Illustrative chip when it is our estimate, what goes wrong),
  then the same day with the app (each card links to its screen specification, carries its requirement
  chips and says which steps of today it takes the place of), then "Where each step comes from": each
  step's `basis` printed as its source, a customer file by its human name.
- Counts are never typed: steps are the array's length, hand-offs the steps with `handoff`, waits the
  steps with a `wait` that is not `none`. On the Coastal fixture: today 8 steps, 3 hand-offs, 3 waits (all
  3 marked illustrative); with Shorelink 5, 3 and 1. When `brief.md` carries the "Before and after" line,
  `--check` fails if the arrays count differently.
- A journey on a new build opens with a Today / With the app strip from `workToday`: the steps the
  journey's `removes` lists (step numbers of the day today), else those the best-matching app step
  `replaces`, with what goes wrong and the wait (marked illustrative when it is).

### 6 Journeys (`journeys`; optional)

```jsonc
"journeysIntro": "Three journeys cover the day.",
"journeys": [{ "title": "Plan tomorrow", "role": "dispatcher", "intro": "...",
               "steps": [{ "step": "What happens, one sentence.", "screen": "board", "reqs": ["DSP-01"],
                           "figure": "fig-02",          // optional, see below
                           "role": "ops",               // optional: who does this step, when not the journey's role
                           "focus": ".decide" }],       // optional: a CSS selector in the prototype to enlarge
               "removes": [5] }]                         // new build: the steps of workToday this journey takes away
```
Take them from the hero journeys in `02_Requirements/plan.md` and the demo script, rewritten for a
reader (no presenter wording).

The section prints as a storyboard, two step cards a row, every card the same shape (picture above
words; an odd last step sits in the first column). Each card leads with an enlarged detail of the figure that shows the step, linked to it with a
"Fig. N" label, at twice the scale of the full screenshot so the text in it reads at 100 percent zoom.

- Which figure: the build picks a figure on the step's screen that proves one of the step's `reqs` (the
  journey's role first), else the screen's first figure; name `figure` only when that guess is wrong.
- Which detail, in order: the step's `focus` (a selector in the prototype's source, such as `.decide` for
  the Approve and Decline buttons); else the overlay the step's words name, when the figure shows one
  ("an Undo toast appears" crops to the toast; "a dialog", "a pop-up" or "a modal" to the dialog; "a
  notice" or "a banner" to the notice); else where the scene asks the eye to look (its `look` selector).
  Each is measured in the prototype at build time as whole elements, not just their text; one wider than
  the detail can hold reads from its first group of words (a notice's text, not the Dismiss button at its
  far end). With nothing measured, the detail is what changed from the screen's first state.
- No edge of a detail runs through a line of text: the build measures every visible word and picture in
  the prototype, then moves the crop, and grows it only when it must (up to about half as big again, so it
  stays legible), until every edge falls between words and no picture is left as a sliver. When no crop
  of that shape exists (a full-width legend beside a wide notice), the words an edge would still cut are
  left out of the detail: each is set in the colour around it, with the rest of its phrase and its icon,
  so no half word shows and the card keeps its shape. Words dimmed behind an open dialog are left out only
  where they show, never over the dialog. The QA report lists such steps under `storyboardTrimmed`
  (`storyboardFaded` stays empty: nothing fades).
- A detail never ends on a heading over a sliver of what it introduces: a title in the lower half of the
  crop whose map, chart or photo the bottom edge (or the screen's own foot) cuts through costs more than a
  cut word, so the crop moves up to end on the controls above it, or grows to hold the whole card.
- The build warns when a step names a toast, dialog or notice that its figure does not show, or that the
  detail holds less than 80 percent of. Point the step at the right `figure`, or give it a `focus`.
- Who: a step whose figure (or `role`) is another role than the journey's carries that role's tag, so a
  journey can hand over from the Dispatcher to the Team Lead and say so.

### 7 Functional requirements

Generated from the register (by area, with class, phase, priority, size, work package, acceptance and
any linked decision; a new build has no class column). Add one intro sentence per area if it helps: `"areaNotes": { "DSP": "..." }`.

### 8 Screen specifications (`screens`, R; `overlays`)

One entry per screen in the prototype, in the order a user meets them. Every screen id the register
uses must have an entry.

```jsonc
"screensIntro": "optional replacement for the generated intro",
"screens": [{
  "id": "board",                       // R, the prototype's screen id (DEMO.screens)
  "title": "Dispatch board",           // default: the register's screens title, else the id
  "route": "#/board",
  "purpose": "One line for the screen inventory.",
  "roles": ["dispatcher", "lead"],     // default: the register's screen roles, else the roles of its requirements
  "intro": ["One or two paragraphs: what the screen is for."],
  "figures": ["fig-01", "fig-02"],     // default: every figure whose hash routes to this screen, in figures.json order
  "onScreen": "Regions and controls actually present, in reading order.",             // R
  "states": "Empty, loading, error, blocked, read-only and role variants, each named.", // R
  "opens": ["Assignment undo"],        // optional; when given it must agree with overlays[].from
  "enforces": "Free text about checks this screen applies.",
  "rules": ["BR-01"],                  // rule ids; their statements print under Enforces
  "size": "L",                         // S, M or L
  "complexity": "What makes it more than a list and a form.",                        // R
  "considerations": ["Delivery considerations bullets (no estimates)."],
  "parts": [{                          // optional named sub-sections, printed after the main screenshot
    "title": "Assigning a job",
    "paragraphs": ["Optional lead-in."],
    "table": { "head": ["#", "The dispatcher", "What the board checks"],          // optional
               "rows": [["1", "Selects a waiting job.", "Every lane says whether that driver can take it."]] },
    "figures": ["fig-03"]              // optional: figures printed inside this part instead of under the spec
  }]
}],
"overlays": [{ "name": "Assignment undo", "type": "Toast", "from": ["board"], "behaviour": "Contents, validation, dismissal.",
               "figures": ["fig-02"],          // optional: the figures that show it open, when its name does not say so
               "shell": false }],              // true: the app shell opens it (a persona menu), listed once, not per screen
"figureText": { "fig-01": "A longer caption sentence after the figure title." }
```
- `parts` gives a screen named sub-sections the way a detailed specification does: a wizard's steps, the
  anatomy of a lane, the triggers a list reacts to. A table whose first column is `1`, `2`, `3` prints
  as numbered steps. Every row has as many cells as `head`. Use parts for what the screen does in
  sequence or in detail; keep `onScreen` and `states` for the inventory.
- On a screen more than one role opens, the specification gains a "How it differs by role" table read
  from the prototype's lens (`demo-model.json`): what the screen tells each role, and what each can and
  cannot do there. Nothing to write; fix the prototype's lens if it is wrong.

- `overlays[].from` is the one source of what each screen opens: the screen inventory counts it, each
  specification lists it with the figure that shows it open, and a screen's `opens`, when given, must
  agree. An overlay marked `"shell": true` belongs to the app shell: it is listed once and each screen
  says "plus the app shell" instead of counting it. Every dialog a figure was captured with must be an
  overlay opened from that screen (matched by `figures`, else by a word of its title); the build fails
  otherwise.
- Describe what the prototype actually does. Open it and look; read its source for every modal,
  drawer, popover, toast, confirmation and empty state. Overlays are easily missed when work is sized
  from a screen count, so list every one (`type`: Modal, Drawer, Popover, Toast, Full screen, Menu).
- A figure's caption comes from `figures.json` ("Today's board"); `figureText` adds one sentence. Without
  `figureText` the caption sentence is the prototype scene's own notes (what state is visible), and a
  role figure's sentence is the difference between the roles, from the lens. The build appends "As the
  Dispatcher. Shows DSP-01." from the figure's link and `reqs` ("Shows RPT-02, phase 2 option" for a
  later-phase requirement shown as a marked option), and a "One option while D-02 is open" chip when a
  requirement it shows is linked to an open decision through `decisionNotes.reqs`.
- Alt text is generated from the scene notes and the role note on screen; nothing to write.
- A wide screenshot always prints full width, one to a row, so its text stays legible; a role figure
  prints directly below the figure it pairs with. Phone-sized screenshots in a row print side by side at
  the same 116 mm, three to a row (a run of four prints as two pairs, so no phone is left alone).
- A figure that would open a page after a gap may shrink into the gap, never below three quarters of its
  natural height (a wide screenshot keeps at least 72 mm, about 115 mm wide) so its words stay legible.
- A later state of a screen, or the same state seen by another role, carries a numbered ring on what it is
  there to show (the region that differs from the screen's first state, or from the paired role's figure);
  the caption's "1" line says what it is, and the alt text says the same.
- A screen whose main screenshot would open a page after a gap it cannot shrink into prints its text
  first: its `parts`, or with no parts its specification, then the screenshot.

### 8a Reusable components (`components`; strongly recommended)

```jsonc
"components": [{ "component": "Driver lane",
                 "what": "One driver's day on a time ruler, with hours, job blocks and a now marker.",
                 "usedBy": ["board", "approvals"],                    // screen ids
                 "buildNote": "What makes it more than a widget: drop target, live checks.",
                 "size": "L" }]                                        // S, M or L
```
The building blocks the screens share, each built once. Sizing reads this before the screens, and the
sizing workbook lists them with the screens that use them. Name what the prototype actually reuses
(open it: cards, lanes, meters, dialogs, toasts, chips, timelines, charts, capture); no estimates.

### 9 to 11 Rules, integrations, non-functional

```jsonc
"rulesIntro": "optional",
"ruleNotes": { "BR-01": { "behaviour": "What the user sees when the rule fires.", "screens": ["board"] } },
"integrationNotes": { "INT-01": { "phase": 1, "status": "In scope", "workPackage": "WP-04",
                                  "detail": ["Paragraphs for a subsection about this integration."] } },
"nfrNotes": { "NFR-01": { "basis": "Stated", "note": "optional extra sentence" } }
```
`basis` is `Stated` (from the customer's material) or `Proposed` (a PhoenixDX target to confirm).

### 12 Data (`data`; strongly recommended)

```jsonc
"data": { "intro": "A proposal to confirm. Names are indicative.",
          "entities": [{ "name": "Job", "purpose": "...", "fields": "Key fields, comma separated", "phase": 1 }],
          "volumes": [{ "measure": "Jobs per day", "volume": "Not stated", "source": "To confirm" }] }
```
Volumes come from the sources or say "Not stated". Never invent a volume.

### 13 Prototype scaffolding

Generated: the opening page, named by the beats it really holds (from `DATA.opening`, read by
`figures_from_scenes.py` into `demo-model.json`: "what you gave us; what you told us; how the work moves;
the old way against the new; what is kept, fixed and new", or for a new build "the day today and the day
with <App>"), left out when the prototype has no opening story; the persona switcher; the pinned date and
fictional data; the PROTOTYPE marker; and the later-phase chips, only when a figure shows one.
The internal For PDX briefing is never named in this client document. Add rows for anything else that
exists only for the demo (never internal PhoenixDX material):
`"scaffolding": [{ "element": "...", "purpose": "...", "inBuild": "No" }]`.

### 14 Work packages and 15 Accelerators

```jsonc
"workPackageNotes": { "WP-01": { "delivers": "What it delivers.", "considerations": "What shapes it.",
                                 "dependsOn": ["WP-02"], "phase": 1 } },
"licensing": "Platform subscription line, no figures.",
"customerEffort": "What the customer provides: people, data, decisions, testing.",
"accelerators": [{ "name": "DX Auth", "application": "Where it could apply.", "appliesTo": ["WP-01"] }]
```
The package table, requirements closed, sizes, phase totals, "What moves the size" (from
`decisionNotes`) and the "Sized separately" lines (build effort, platform licensing, customer effort)
are generated. Relative size only: S, M, L. PhoenixDX accelerator names (DX Auth, DX Compliance, DX CTI
Connector, DX Doc Hub, DX FeatureFlags, DX Forms, DX Grant, DX IO) are named as options to evaluate,
never as assumed savings.

### 16 to 18 Assumptions, decisions, next steps

```jsonc
"assumptions": [{ "assumption": "Drivers have company phones.", "ifWrong": "What changes if not." }],
"dependencies": [{ "dependency": "Finance export layout", "owner": "Harbourline finance", "neededFor": "WP-04" }],
"risks": [{ "risk": "Two dispatchers assign at once and one board shows a stale day.",
            "likelihood": "Medium", "impact": "High",                  // Low, Medium or High
            "mitigation": "Prove live updates between two sessions early in WP-01." }],
"decisionNotes": { "D-01": { "why": "Why it matters.", "reqs": ["DSP-04"], "moves": ["WP-02"],
                             "effect": "Which way the answer moves the work (no numbers)." } },
"nextSteps": [{ "step": "Walk through this document beside the prototype.", "who": "PhoenixDX presales", "when": "Week of 26 October 2026" }],  // R
"closingNextStep": "Confirm the {nw:openDecisions} open decisions in {sec:decisions}."   // default: generated from open decisions
```
With `risks` the section is titled "Assumptions, dependencies and risks" and gains a likelihood by
impact map. Risks come from the sources and the prototype (what could stop a work package), never
invented to fill the map; owners are roles.

Decisions themselves (question, options, recommendation, answer, owner, date) live in the register.
`decisionNotes.reqs` links a decision to the requirements it settles; linked requirements show a
"Decision D-01" chip instead of the bare open question. Owners and "who" are roles, never names.

### Appendix B Glossary

`"glossary": [{ "term": "DG", "meaning": "Dangerous goods." }]`. Kept/Fixed/New (a modernisation) or New
build (a new build), MoSCoW, work package, relative size, prototype and PhoenixDX are added for you. Add
every acronym and customer term used.

### The solution blueprint (`02_Requirements/blueprint.json`, when there is one)

When the solution-design skill has written a blueprint (`skills/solution-design/references/blueprint-json.md`),
the BRD and the sizing workbook read it; without one they build exactly as before:

| Blueprint | Feeds |
|---|---|
| `components[]` (`name`, `purpose`, `states`, `usedOn`, `size`; `screenMap[].components` adds screens) | section 9 and the workbook's Components sheet, replacing `brd.json` `components` (a warning says to remove them) |
| `architecture.integrations[]` (`pattern`, `frequency`, by register id) | the integrations table's "Direction and pattern" column, with a source line |
| `architecture.entities[]` (`name`, `notes`, `keyFields`) | section 13 Data, when `data.entities` is empty |
| `buildApproach.workPackages[]` (`components`) | a "Builds" line in each package's detail |
| `buildApproach.accelerators[]` (`name`, `what`, `for`) | section 16, when `accelerators` is empty (always to evaluate, never promised) |

Sizes stay S, M or L, read from the blueprint and the register; the BRD never invents an estimate, and it
never prints the blueprint's platform mapping (the BRD names no platform).

## `figures.json`

DESIGN.md section 8 shape, one entry per screenshot:
```json
[{ "id": "fig-03", "hash": "#/board?role=dispatcher&scene=conflict", "caption": "A double booking refused",
   "reqs": ["DSP-03"], "width": 1440, "height": 900 }]
```
- `figures_from_scenes.py` drafts it from the prototype's `DEMO.scenes` and keeps your edits on re-runs.
  A requirement with no `scene` joins the `reqs` of any scene whose title or notes name it (a later-phase
  option shown as a marked chip: "Late delivery prediction, previewed as an AI option" shows RPT-02), so
  traceability gives it a figure. It also writes `05_BRD/build/demo-model.json`: roles, screens, scenes
  (with each scene's `look` selector), the per-role lens, the device each role works on and the
  fictional seed people, the pinned sample day and the opening page's beats (counted).
- Devices: it signs each role in on its home screen; a role the prototype draws inside a phone frame (or
  one `DEMO.roles` marks `"device": "phone"`) works on a phone, and one `DEMO.roles` marks `"device":
  "tablet"` (captured at its tablet size, 1024 x 768) is "on a tablet" on the role cards and the
  integration diagram. Every screen only phone roles open is
  captured at the phone's own size (the starter's 390 x 844, or 375 x 812 when a requirement or
  non-functional need names "375 px"), never as a phone drawn on a 1440 x 900 page,
  and an existing entry with the wrong size is resized (it says so: capture it again). The integration
  diagram and the role cards read the device from the same model (a role whose every figure is phone-sized
  counts as a phone too). The build fails on a phone-only screen captured wide.
- A later-phase requirement whose marked chip is visible in a figure (the board's "Optimise routes, phase
  2 option" chip) belongs in that figure's `reqs` too; add it by hand when the scene's notes do not name
  it, so traceability does not call it unproven. The At a glance lede counts these apart: "9 of them shown
  working in the prototype and 2 more previewed as marked options".
- Every requirement with a `scene` must appear in some figure's `reqs` (the build fails otherwise).
- Every figure proves something: a figure with empty `reqs` and no `pairWith` is a warning. Add the
  requirement it shows (the request waiting on the Team Lead shows the hours limit approval), or remove it.
- Captions are short noun phrases in sentence case. Phone screens use the phone's size (`"width": 390,
  "height": 844` for the starter), which `figures_from_scenes.py` sets for you. A capture size written in
  `brd.json` ("1440 by 900", "captured at 375 px") must be a size some figure has; the build fails otherwise.
- Remove scenes that are scaffolding (the opening page) unless a screen spec needs them.

## What the check reports, and the fix

| Message | Fix |
|---|---|
| `X names screen 'y', which has no entry in brd.json screens` | add a `screens` entry with that id |
| `Figure fig-07 belongs to no screen` | add it to a screen's `figures`, or delete it from figures.json |
| `has a scene in the prototype but no figure shows it` | add the requirement id to the right figure's `reqs` |
| `Screenshot ... is older than the prototype` | run `python _tools/qa/shots.py` again |
| `unknown section / figure / count` | fix the token spelling (keys above) |
| `long dash` | rephrase with a hyphen, comma or two sentences |
| `reads like an estimate` | remove the days, hours or dollars (a rule's own limit, "the 10 hour limit", is fine) |
| `Figure fig-06 ... shows no requirement` | add the requirement it shows to its `reqs` in figures.json |
| `brd.json names '...', a fictional person in the prototype` | say the role instead, as the message suggests |
| `unknown role '...' on a step` | a journey step's `role` must be a register role id |
| `counts.json says ...` | run `python _tools/plan/reqs_check.py`, then build again |
| `names a real person` | replace the name with the role |
| `history has no row for version X` | add a `history` row for the current `version` saying what changed |
| `history row for version X has no date` / `is not a date` | give that row its issue date as `YYYY-MM-DD` |
| `brd.json date (...) differs from the version X row of history` | remove `date`, or make it the same as the history row |
| `Figure fig-08 shows 'myjobs', which only phone roles open, but it was captured wide` | run `figures_from_scenes.py`, then `shots.py` |
| `says "... frozen ...", but the prototype has not been frozen` | freeze first (`dc.py freeze`), or name the version instead |
| `says "...captured at 375 px...", but no figure was captured at 375 px` | name the size the figures show, or run `figures_from_scenes.py` and `shots.py` |
| `A capture size no figure was taken at: page N says ...` (after the build) | the printed text names a size the figures do not have; fix the words that print it |
| `workToday has an unknown field` / `steps[N] needs step and who` | use the fields above |
| `workToday counts N steps ... but brief.md says ...` | copy the brief's two tables again |
| `withApp[N]: unknown screen` / `is not in the register` / `replaces: N is not a step number` | fix the screen id, requirement id or step number |
| `X is classed kept, but this is a new build` | the plan stage owns `reqs.json`: every class on a new build is `new` |
| `screens.X.opens disagrees with overlays[].from` | remove `opens` (the build reads `from`) or make the two agree |
| `Figure N was captured with the dialog '...' open, but no overlay ... is it` | add the overlay with `from`, or name the figure in its `figures` |
| `screens.X.opens names the app shell's ...` | leave shell overlays out of `opens`; the specification lists them apart |
| `overlays[N] '...' has no from` | list the screens that open it, or mark it `"shell": true` |
| `says "demonstrated on ...", but project.json demoDate is ...` | write `{date:demo}` |
| `says "... has been demonstrated ...", but the document is dated ..., before the demonstration` | say it will be demonstrated |
| `DRV-01 names 375 px, but Figure 11 ... was captured 390 wide` | run `figures_from_scenes.py` (it captures at the width the register names), then `shots.py` |
| `journey ... names a toast, but Figure N shows none` | point the step's `figure` at the one that shows it, or add `focus` |
