# `02_Requirements/blueprint.json`

The single source of the Solution Blueprint. `build_blueprint.py` draws the page from it; the BRD
(components, integrations and work package sections) and the sizing workbook read it too. UTF-8,
two-space indent. Every rule of the page applies to the JSON: no em or en dashes, Australian
English, people by role, relative sizes only (S, M, L), never days, hours, people or dollars.

Start it with `python _tools/blueprint/build_blueprint.py --seed`: the target comes from the
confirmed engagement in project.json (`--target odc`, `o11`, `agentic`, `ai-first` or `other`
overrides it). The seed copies the colours from the palette (or the prototype's tokens), the motion
tokens of DESIGN 16.4, a type scale, spacing and corners, a starting component inventory, one row
per screen, role, integration, non-functional need and work package from `reqs.json`, and for the
`agentic` and `ai-first` targets an `agentDesign` to fill. You fill the rest from the research.
`--check-only` validates without building.

## Top level

```jsonc
{
  "schema": 1,
  "preparedAt": "2026-10-09",              // YYYY-MM-DD, shown as 09 October 2026
  "research": "web",                       // "web" (solution-architect agents) or "offline"
  "overview": {...}, "designSystem": {...}, "components": [...], "platform": {...},
  "architecture": {...}, "agentDesign": {...},   // agentDesign: agentic and ai-first targets only
  "screenMap": [...], "buildApproach": {...}, "sources": [...]
}
```

## `overview`

| key | what |
|---|---|
| `summary` | two or three sentences: what we will build, on what, and why. The hero's lede. |
| `what` | 2 to 5 short bullets of what we will build, in the customer's words |

## `designSystem`

```jsonc
"designSystem": {
  "tokens": {
    "colour": [{ "name": "Accent", "token": "--accent", "value": "#0F6E78",
                 "use": "Fills: primary buttons, active nav", "source": "01_Research/palette.json" }],
    "font":   { "ui": "<stack>", "display": "<stack>", "head": "<stack>", "mono": "<stack>" },
    "motion": [{ "name": "Micro", "token": "--dur-micro", "ms": 160, "use": "Hover and press" }],   // 120 to 900
    "easing": [{ "name": "Enter", "token": "--ease-enter", "value": "cubic-bezier(.2,.7,.2,1)", "use": "Things arriving" }]
  },
  "typeScale": [{ "name": "Page title", "size": 25, "lineHeight": 1.15, "weight": 700,
                  "face": "head",          // ui | display | head | mono: the stack used for the specimen
                  "upper": false, "use": "One per screen", "sample": "Today's board" }],
  "spacing": [{ "name": "m", "value": 12, "use": "Inside cards" }],          // px
  "radii":   [{ "name": "Card", "value": 10, "use": "Cards and panels" }],   // px
  "uxPatterns": [{ "id": "UX1", "name": "Drag to assign, with a button too",
                   "why": "...", "where": ["board"],                        // screen ids
                   "sourceIds": ["S12"] }]                                  // or "illustrative": true, "note"
}
```

Colours come from tool output (the seed), never typed: the first colour is the accent and is drawn
large. The page computes each colour's contrast on white itself. A colour whose `token` the
prototype also defines with another value raises a warning: the gallery shows the prototype's.

## `components`

Every component the customer's screens are made of, each with every state worth showing. The page
draws each state live with the prototype's own CSS (the live component gallery).

```jsonc
{
  "id": "jobCard",                         // short word, unique; screenMap and work packages point at it
  "name": "Job card",
  "kind": "recordCard",                    // how the gallery draws it (table below)
  "category": "data",                      // navigation | data | status | input | feedback | overlay | chart | ai | layout
  "purpose": "A job waiting for a driver ...",
  "states": [{ "id": "selected", "label": "Chosen", "note": "Lanes show who can take it",
               "text": "...", "title": "...", "action": "...", "meta": "..." }],  // or just "selected"
  "usedOn": ["board"],                     // screen ids from reqs.json
  "platformMapping": { "platform": "odc", "buildingBlock": "Card Item pattern inside a List",
                       "notes": "Assign button is the keyboard and touch path" },
  "size": "M",                             // S | M | L, relative effort to build this component
  "sample": { ... },                       // the wording the gallery uses (below)
  "preview": { "selected": "<article class=\"job sel\">...</article>" }       // optional markup per state
}
```

A state's `id` picks what is drawn (the kind's states below). `label` is the caption (it defaults
to the id in words), `note` a short line beside it. `text` replaces the main text for that state;
`title`, `action` and `meta` replace the sample's title, button label and meta line for that state.

### Kinds and their states

`python _tools/blueprint/build_blueprint.py --kinds` prints this list from the code.

| kind | draws (prototype classes) | states |
|---|---|---|
| `appShell` | top bar, side menu, page title (`app topbar rail nav page-h card`) | `desktop`, `compact` (menu folds to icons), `phone` |
| `roleSwitcher` | demo person switcher, what changed, user menu (`rq wc menu`) | `default`, `switched`, `menu` |
| `roleLens` | whose view and what they can do (`lens`) | `default`, `limited` |
| `button` | `btn` | `primary`, `secondary`, `ghost`, `danger`, `small`, `large`, `disabled`, `loading` |
| `statusChip` | `chip` | `good`, `warn`, `bad`, `info`, `accent`, `neutral`, `phase`, `ai`, or any chip modifier the prototype has (`dg`) |
| `card` | `card card-h card-b` | `default`, `actions`, `empty`, `loading` |
| `list` | selectable rows in a card (`req-list req`) | `default`, `selected`, `empty`, `loading` |
| `table` | row list (`drl drl-r`) | `default`, `flagged`, `empty` |
| `recordCard` | a draggable record (`job`) | `default`, `selected`, `dragging`, `flagged` |
| `schedule` | people against time (`lanes ruler lane track blk hbar`) | `default`, `canTake`, `overLimit`, `cannotTake`, `refused` |
| `scheduleBlock` | one block on a lane (`blk`) | `assigned`, `inProgress`, `done`, `pending`, `flagged`, `clash`, `risk` |
| `notice` | `notice` | `error`, `info`, `choices` |
| `toast` | `toast` | `success`, `undo`, `error` |
| `dialog` | `overlay dlg` | `confirm`, `danger` |
| `emptyState` | `empty` | `empty`, `noResults`, `firstUse` |
| `kpiTile` | `card kpi` | `default`, `good`, `warn` |
| `barList` | `bars-h bh` | `default`, `empty` |
| `meter` | `hbar` | `ok`, `warn`, `over` |
| `progressRing` | `ring` | `start`, `partial`, `complete` |
| `timeline` | `tl tli` | `inProgress`, `complete`, `exception` |
| `stepList` | `run-list` | `default`, `complete` |
| `mobileTaskCard` | `stop stop-a pod` | `next`, `default`, `done` |
| `segmented` | `seg` | `first`, `second` |
| `commandPalette` | `pal` | `results`, `empty` |
| `aiPreview` | `chip ai`, `chip phase`, `ai-panel` | `chip`, `phase`, `panel` |
| `form` | gallery supplement `bpx-*` drawn from the prototype's tokens (the starter has no form styles) | `default`, `focus`, `error`, `disabled`, `success` |
| `menu` | `menu mi` | `default` |
| `integrationStatus` | `int-row` | `ok`, `waiting`, `failed` |
| `photoCapture` | `cam pod` | `capture`, `captured` |
| `chart` | bars and a line in `card chart` | `default`, `selected` |
| `custom` | only `preview` markup | any state id you give markup for |

The wide kinds (`appShell`, `schedule`) are drawn at a fixed design width and scaled to fit, so the
prototype's container queries see a real desktop, tablet or phone.

### `sample`: one shape for every kind

| key | used by |
|---|---|
| `title` | heading of cards, lists, charts, dialogs, notices; the record's name on cards; the measure's name on tiles |
| `text` | body text, the toast message, the AI panel's explanation |
| `label` | primary button or action label; the info notice's heading |
| `meta` | the secondary line: route, time, source of a number |
| `id`, `time`, `to`, `chip`, `tone` | record cards and stop cards (`tone`: good, warn, bad, info, accent, neutral) |
| `value`, `limit`, `max`, `unit` | tiles, meters, rings |
| `items` | rows: `[{id, title, meta, chip, tone, icon, value, time, initials, bar}]`. For `schedule`, each item is a person with `value` (hours) and `blocks: [{id, title, start, end, status, flag}]` (hours as decimals, status `done`, `picked`, `assigned`, `pending`); add `start`, `end`, `now`, `limit`, `resource` to the sample |
| `roles`, `can`, `cannot`, `same` | role switcher and lens |
| `options` | segmented control labels |
| `app`, `persona`, `role`, `group`, `subtitle`, `panel` | app shell (persona and role are role words, never names) |
| `empty`, `info`, `placeholder`, `query`, `valueLabel`, `barLabel` | empty text, notice hint, form placeholder, palette query, chart readout words |

Icons (`icon`) are the prototype's own (the starter has `board check truck chart search chev x ok no
warn info clock camera pin arrow undo shield user logout refresh bell doc spark route box hourglass
compass map link`), plus `calendar`, which the gallery supplies.

Write sample text in the customer's words, from the prototype and the brief, and only fictional
data (the prototype's cast). People by role, never names.

### `preview` markup (kind `custom`, or to override a state)

Plain HTML using only the prototype's classes: list them with
`python _tools/blueprint/build_blueprint.py --classes`. Inline `style` is allowed for layout.
No `<script>`, `<style>`, `<link>`, `<iframe>`, no `on...=` handlers, no `javascript:`, nothing
from the network (images only as `data:` URIs). The check fails any class the prototype's CSS
does not have, so copy markup from the prototype's own renderers.

## `platform`

```jsonc
"platform": {
  "target": "odc",                         // odc | o11 | agentic | ai-first | other
  "name": "OutSystems Developer Cloud (ODC)",   // required for other
  "why": [{ "text": "...", "sourceIds": ["S7"] }],
  "fit": [{ "area": "dataResidency", "verdict": "good", "note": "...", "sourceIds": ["S7"] }],
  "alternatives": [{ "name": "OutSystems 11", "why": "...", "when": "..." }]
}
```

`fit` has one row for each area: `identity`, `hosting`, `dataResidency`, `integration`, `mobile`,
`offline`, `scale`. `verdict`: `good`, `workable`, `risk` or `open` (still to confirm; the only one
that may have no source). Notes say what it means for this customer, in plain words.

The target follows the engagement in `.demo-builder/project.json` (DESIGN 18): `outsystems-odc` is
`odc`, `outsystems-o11` is `o11`, `outsystems-agentic` is `agentic` (AI agents built on ODC: its
building blocks use the ODC names), `ai-first` is `ai-first` (set `name` to the solution's own
words, for example "AI-first agentic solution on <the framework in the stack>"), `other` is
`other`. The build and the check warn when the two disagree, and while the engagement is not yet
confirmed. For the agentic targets, the `hosting` and `dataResidency` rows also say where the
models run and where prompts and the customer's data go.

## `architecture`

```jsonc
"architecture": {
  "apps": [{ "id": "dispatchHub", "name": "Dispatch Hub", "kind": "web",   // web | mobile | pwa | portal | service | agent
             "purpose": "...", "screens": ["board", "approvals"] }],      // every reqs screen in one app
  "libraries": [{ "id": "theme", "name": "Harbourline Theme", "kind": "ui", "purpose": "...", "usedBy": ["dispatchHub"] }],
  "entities": [{ "name": "Job", "keyFields": ["Id", "JobNumber", "DriverId"], "owner": "dispatchHub",
                 "notes": "...", "links": ["Customer"] }],                 // a field ending Id links to that entity
  "roles": [{ "id": "dispatcher", "can": ["Assign and reassign jobs"] }],  // every role in reqs.json
  "integrations": [{ "id": "INT-01", "system": "Finance system", "direction": "out",   // in | out | both
                     "pattern": "REST",                                    // REST | event | file | connector
                     "frequency": "Nightly", "app": "integrations", "notes": "...", "sourceIds": ["S11"] }],
  "nonFunctional": [{ "id": "NFR-01", "need": "...", "approach": "...", "sourceIds": ["S8"] }]   // id optional
}
```

Every integration in `reqs.json` appears once with its own id. `can` lists are short verbs the
security matrix shows against each role.

## `agentDesign` (targets `agentic` and `ai-first`)

Required for those two targets; the page draws it as the agent design section (`#agents`), laid
out against the PhoenixDX agentic maturity canvas (named, never copied).

```jsonc
"agentDesign": {
  "summary": "Two agents draft and triage; a person approves every booking change.",
  "agents": [{
    "id": "triageAgent",                     // short word, unique
    "name": "Referral triage agent",
    "job": "Reads a new referral, suggests its category and the first free slot, in one or two sentences.",
    "tools": [{ "name": "Find free slots", "via": "MCP server: diary", "purpose": "read the diary" }],   // or plain names
    "dataAccess": [{ "what": "Referral", "access": "read" },          // read | write | readwrite
                   { "what": "Appointment", "access": "write" }],     // or "Appointment (write)"
    "humanCheckpoints": [{ "when": "Before a booking is saved", "who": "Intake officer" }],   // or plain sentences
    "model": "A general purpose model from the provider in the stack, to confirm (data residency decides)",
    "evaluation": { "method": "A test set of 50 past referrals, reviewed by a clinician",
                    "measures": ["category agrees", "no booking without approval"] },
    "handsTo": ["outreachAgent"],            // other agent ids, optional
    "sourceIds": ["S4"]                      // or "illustrative": true with a note
  }],
  "orchestration": "How the agents work together, in one or two sentences (optional).",
  "retrieval": "What they know and where it comes from: the knowledge they search (optional).",
  "guardrails": ["Never changes a booking without a person's approval.",
                 "Treats text inside documents as data, never as instructions."]
}
```

Every agent needs `name`, `job`, `model` and `evaluation`. An agent that changes data needs at
least one human checkpoint (the check fails without one). Tools are what it can call: MCP servers,
connectors and APIs, each also an `architecture.integrations` row so the integration map agrees.
`model` is a named family the stack or a source supports, or "to confirm" with what decides it;
never a benchmark or a price. People in checkpoints are roles.

## `screenMap`

One row per screen in `reqs.json`:
`{ "screen": "board", "components": ["dispatchBoard"], "buildingBlocks": ["Card Item", "Tag"],
"dataEntities": ["Job"], "integrations": ["INT-02"], "complexity": "L", "notes": "..." }`.
Building blocks use the platform's real names (`platform-odc.md`, `platform-o11.md`).

## `buildApproach`

```jsonc
"buildApproach": {
  "sequence": [{ "name": "The board", "what": "Board block, assign, double booking check" }],
  "workPackages": [{ "id": "WP-01", "approach": "...", "components": ["dispatchBoard"] }],   // ids from reqs.json
  "accelerators": [{ "name": "...", "what": "...", "for": "WP-01", "status": "to evaluate", "sourceIds": [] }],
  "risks": [{ "risk": "...", "mitigation": "...", "level": "high" }]       // low | medium | high
}
```

Work package names and sizes come from `reqs.json` (the page shows those). Accelerators are always
"to evaluate": nothing is promised.

## `sources`

`{ "id": "S1", "title": "...", "url": "https://...", "publisher": "...", "date": "2026-07-07",
"accessed": "2026-10-09" }`, or a customer file `{ "id": "S12", "title": "Discovery notes",
"doc": "00_Inputs/Discovery notes.md", "publisher": "<Customer> (customer file)" }`. Every
`sourceIds` and `source` must name one of these. Nothing may stay `"unverified": true`.

## Merging the solution-architect lenses

1. Renumber each agent's local sources (`L1`, `L2`) to `S` ids once; the same url is one source.
2. Drop any item whose source is not in that agent's `sources`; drop or resolve every `unverified`
   item (confirm it, mark it `illustrative` with a note, or leave it out).
3. Platform lens: `platform.why`, `platform.fit` (all seven areas), `platform.alternatives`.
4. UX lens: `designSystem.uxPatterns`; each component's `platformMapping` and any components it
   adds (with a kind from the table and the states that matter for this app).
5. Integration lens: each `architecture.integrations` row (pattern, frequency, notes, app).
6. Security lens: `architecture.roles`, the identity and data residency `fit` rows, non-functional
   approaches.
7. Build lens: apps, libraries, entities, `screenMap` building blocks, work package approaches,
   accelerators (to evaluate), risks; for the agentic targets, `agentDesign.agents` (and agent
   apps with `kind: "agent"`). The security lens adds `agentDesign.guardrails`; the integration
   lens's tool rows must match the agents' `tools`.
8. You write: `overview`, component `sample` text and states (from the prototype and the brief),
   `screenMap` components, and anything a lens left as a gap (say it is open, never guess).
9. Run `build_blueprint.py --check-only`, fix every error, then build and run `check_blueprint.py`.
