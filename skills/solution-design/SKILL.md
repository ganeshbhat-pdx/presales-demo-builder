---
name: solution-design
description: Work out how we would really build the app - how it is designed (the customer's colours, type, spacing and motion), what every component looks like (live, in every state), what we build it on (OutSystems Developer Cloud, OutSystems 11, Agentic OutSystems or an AI-first solution, as agreed in the plan), the AI agents for an agentic engagement, and how we build it (apps, data, integrations, security, work packages and risks) - and show it as the internal Solution Blueprint page, refined with you until it is right. Runs inside the plan stage once the direction is approved. Use when you say "solution design", "how would we build this", "what would it look like on ODC", "show me the solution blueprint", "architecture", "what tech would we use", "design the agents" or "update the blueprint".
user-invocable: false
---

# Solution design and the Solution Blueprint (inside stage `plan`)

| Made here | What it is | Read by |
|---|---|---|
| `02_Requirements/blueprint.json` | the design: tokens, components and states, platform fit, architecture, the agent design (agentic engagements), screen map, build approach, sources (`references/blueprint-json.md`) | this skill, the BRD (components, integrations, work packages), the sizing workbook |
| `<Customer> <App> - Solution Blueprint.html` (kind `solutionBlueprint`) | one offline internal page, PhoenixDX branded, marked "Internal: solution design": overview and fit, design system with live motion, the live component gallery, architecture, the agent design, screen map, integrations, data model, security and roles, build approach, sources | the salesperson, the PhoenixDX architects |
| `02_Requirements/qa/blueprint-1440.png`, `blueprint-375.png` | pictures to send in the chat | this skill |

Commands run from the project root. `python` means `toolchain.python` in
`.demo-builder/project.json` (normally `python`); never `python -I`. `dc` means
`python _tools/scaffold/dc.py`. The build and check commands (the refine loop uses the same two):

```
bp    = python _tools/blueprint/build_blueprint.py   [--seed | --check-only | --shots | --open | --kinds | --classes]
check = python _tools/blueprint/check_blueprint.py
```

## When this runs

- **From the plan stage**, straight after the salesperson says "Yes, build it" (plan step 8b) and
  before the plan stage is marked done. The stage list does not change: `plan` stays `doing` until
  this skill hands back, then the plan skill finishes (its step 9).
- **On request** at any later stage ("update the blueprint", "what would it look like on ODC"),
  and **after the prototype changes**: the gallery is drawn by the prototype's own CSS, so rebuild
  and check (a component using a class the prototype no longer has fails the check).
- **Args** `after blueprint` (the refine loop handing back in a later turn): go straight to step 8.
- It needs an approved `02_Requirements/plan.md` and a `reqs.json` that passes `reqs_check.py`.
  If the plan is not approved yet, say so in one line and go back to the plan.

## Talking to the salesperson

- Plain words: "how we would really build it", "the pieces the screens are made of", "the
  building blocks OutSystems already has", "the AI agents and what each may do", "how big each
  piece is compared with the others", "things we would check before promising". Never paths
  (except the finished page's full path), JSON, tool names, "schema", "lens", "subagent",
  "entity", "target" or "bounded context".
- Show, don't tell: one line while it works, then the page open in the browser and a picture,
  with at most three plain lines beside it. Numbers come from tool output, never typed.
- Every correction: `dc feedback "<their words>"` the moment it is given, then act on it.

## Rules that never bend

1. **Relative sizes only**: S, M or L. Never days, hours, weeks, people, prices or dollars.
2. **Every platform claim has a source** (url and the date it was opened) or is marked
   illustrative with a note. Nothing stays unverified. Customer facts cite the customer's file.
3. **Nothing is promised**: PhoenixDX accelerators are "to evaluate". A model is a named family
   the stack or a source supports, or "to confirm"; never a benchmark or a price.
4. **Internal only**: PhoenixDX branding, never the customer's logo, never on a shared screen.
   Never claim the prototype was built on the platform: it is a clickable mock-up.
5. People by role, never by name (check `.demo-builder/private-names.txt`). No em or en dashes.
   Australian English. No cost framing. Competitors genericised.
6. The gallery uses the prototype's own classes; a class the prototype lacks fails the check.
7. **Only a confirmed engagement is final.** Build on `engagement` in project.json only once
   `confirmed` is true (step 2).

## Steps

### 1. Start

1. Read `.demo-builder/feedback.md` (apply every line), `.demo-builder/project.json` (customer,
   app, projectType, existingSystem, engagement, consents.webResearch, preview.port),
   `02_Requirements/plan.md` (approved?), `reqs.json`, `brief.md`, `01_Research/research.md`,
   `01_Research/palette.json`, `02_Requirements/design/chosen.json` (the design the salesperson
   picked: its colours, corners, heading face and main screen layout are the design system's
   starting point, never changed here), and `04_Demo/expert/expert.md` sections 3 and 4 when they exist.
2. `dc stage plan doing --note "Working out how we would build it"`
3. If `02_Requirements/blueprint.json` exists this is a **refresh**: keep it, update only what
   changed (new screens, a changed prototype, the salesperson's correction, a new engagement type),
   then go to step 6.

### 2. What we build it on (the confirmed engagement)

`engagement.confirmed` true (the plan confirmed it at its step 7): say it in one line ("Building
on OutSystems Developer Cloud, as agreed.") and carry on. Not confirmed (an older project, or
this skill run on request): ask the plan's engagement question now
(`../plan/references/direction-rounds.md`, "Before round 1: what kind of engagement", from this
skill's base directory), record the answer as it says, then carry on.

| engagement type | blueprint target | reference to start from |
|---|---|---|
| `outsystems-odc` | `odc` | `references/platform-odc.md` |
| `outsystems-o11` | `o11` | `references/platform-o11.md` |
| `outsystems-agentic` | `agentic` | `references/platform-odc.md` and `references/platform-ai.md` |
| `ai-first` | `ai-first` | `references/platform-ai.md` |
| `other` | `other` (`platform.name` is the platform they named) | `references/patterns.md` only; stay neutral wherever that platform's own documentation cannot be cited |

### 3. Start the blueprint

`bp --seed`. The target comes from the confirmed engagement (the table above); `--target <target>`
overrides it. It writes `02_Requirements/blueprint.json` with the colours from the palette (or the
prototype's tokens), the motion tokens, a type scale, spacing and corners, a starting component
inventory, one row per screen, role, integration and work package, and for `agentic` and
`ai-first` an `agentDesign` to fill. It never overwrites (it says so); in a refresh, skip this step.

### 4. Research how we would build it

Say one line first: "Working out how we would build <App> on <platform>: five angles at once."

- **Web research on** (`consents.webResearch` true): start five `solution-architect` agents in
  **one** message with the Agent tool, `subagent_type: "demo-builder:solution-architect"`, no model
  override, one per lens: `platform`, `ux`, `integration`, `security`, `build`. Each brief gives:
  the lens; the customer and country; three lines on what the app does; the engagement type, its
  target and the likely stack; the roles; the screens (ids and titles); the integrations (ids,
  system, direction, purpose); the non-functional needs; the component ids and kinds from the
  seed; the work package ids; today's date; and the full text of the reference file(s) from the
  table in step 2 pasted in. For the agentic targets, say which part of `agentDesign` the lens
  returns (the agent file's "For the agentic kinds"). If that agent type is not available, use
  `general-purpose` and paste the whole of `agents/solution-architect.md` from the plugin folder
  (two levels above this skill's base directory) at the top of each brief.
- **Web research off**: no agents and no web. Work from the reference files and
  `references/patterns.md`: copy the sources you use from their tables (with the dates shown
  there), cite the customer's own files for their facts, and mark anything else `illustrative`
  with a note (every agent design item, offline).

When the agents return, check each answer parses as JSON and follows the rules; drop any item whose
source is missing from its `sources`.

### 5. Merge into `blueprint.json`

Follow "Merging the solution-architect lenses" in `references/blueprint-json.md`. Then write the
parts only you can write, from the prototype and the brief (`references/patterns.md` says how):

1. `overview`: what we will build, on what, and why, in two or three sentences, plus 2 to 5
   bullets in the customer's words.
2. The **components**: walk every screen and hero journey; 12 to 30 components, each with the
   states that change what a person sees or may do, `usedOn`, a kind from the table (or `custom`
   with markup from the prototype's own classes: `bp --classes`), and `sample` wording in the
   customer's words with the prototype's fictional data.
3. `screenMap`: every screen, its components, building blocks, data, integrations, complexity.
4. For `agentic` and `ai-first`: `agentDesign` (`references/platform-ai.md` says where each
   question lands): every agent that changes data has a human checkpoint, and every tool is also an
   integration row.
5. Anything still unknown stays honest: a fit row with verdict `open`, a risk, a question for the
   customer in the plan's open questions. Never guess.

### 6. Build and check

1. `bp --check-only`: fix every error it lists (each says what to change).
2. `bp --shots`: builds the page and saves the two pictures. Warnings: fix the real ones (a colour
   that differs from the prototype, a screen in no app, a work package not covered, a target that
   disagrees with the engagement).
3. `check`: fix until it ends `Result: PASS`. A gallery drift failure means a component uses a
   class the prototype does not have: change the component's kind or markup to the prototype's
   classes, or tell the prototype stage what it is missing. Never edit the page by hand.

### 7. Show it, then refine it with them

1. **Open it** in the browser pane: `preview_list`; reuse a running `prototype` or `studio`
   server, else `preview_start` with `name: "studio"`; then `navigate` to the url `bp` printed
   (`In the browser pane: http://127.0.0.1:<port>/<page>`). Elsewhere, or if that fails: `bp --open`.
2. Send the cover picture: `SendUserFile` with `02_Requirements/qa/blueprint-1440.png`,
   `display: "render"`.
3. At most three plain lines, for example: "Here is how we would build Dispatch Hub on OutSystems
   Developer Cloud: 3 apps, 27 pieces in 86 states, every one shown live in Harbourline's colours.
   The dispatch board is the one bespoke piece; everything else uses building blocks OutSystems
   already has. Pin anything you would change, or tell me here." (Agentic: name the agents and
   where a person approves their work.)
4. **The refine loop** (DESIGN 17.2): use the Skill tool with `demo-builder:refine` and args
   `blueprint`. Its `references/blueprint.md` reopens the page as a review copy with pins, applies
   every note to `02_Requirements/blueprint.json`, rebuilds with `bp --shots`, checks with `check`
   and shows a before and after, round after round. Carry on to step 8 only after "Perfect, carry
   on". If the refine skill is not available, run the same loop yourself: notes in the chat, copy
   blueprint.json to `02_Requirements/blueprint-rounds/round-<n>.json` before each round, apply,
   rebuild, check, `navigate` again, and ask "Perfect, or another round?".

### 8. Hand back to the plan

1. `check` ends `Result: PASS`.
2. `dc stage plan doing --note "Solution blueprint ready: <n> components, <platform>"` (numbers
   from the `Contents:` line of `bp`).
3. Return to the plan skill's step 9, which finishes the stage (invoke `demo-builder:plan` with
   args `after blueprint` if its instructions are not in this conversation). Tell the salesperson
   in one line what happens next: "Next I build the clickable prototype."

## When something goes wrong

- `bp` says the prototype CSS was not found: the starter is used; carry on (the gallery uses the
  research palette). After the prototype exists, rebuild so the gallery matches it exactly.
- A lens comes back empty or broken: run that one agent again once; if it fails again, fill that
  part from the reference files and mark it illustrative.
- The salesperson wants days or prices: say plainly that the blueprint sizes work relative to each
  other only, and that the sizing workbook (an optional later step) is where the architects turn
  S, M and L into their own estimates.
- They change the platform or the kind of engagement mid-way: record it as
  `../build-demo/references/answers.md` says ("The kind of engagement"), then update `platform`,
  the building blocks and, for the agentic kinds, `agentDesign`, and rebuild.
- A page or a screenshot will not open because the folder path is very long: `bp --open` opens a
  copy; the build itself handles long paths.
