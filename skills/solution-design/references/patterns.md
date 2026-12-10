# Patterns: from screens and journeys to a component inventory

How to decide what the components are, which states each one needs, and which UX patterns to
name. The prototype is the ground truth: read its screens (and `03_Prototype/qa/hashes.json` when
it exists) before you write a single component.

## 1. Derive the inventory

Walk every screen in `reqs.json` and every hero journey in `plan.md`, step by step, and list the
pieces a person touches or reads. Group them into components; one component may appear on several
screens (`usedOn`). For each, decide:

| question | goes to |
|---|---|
| What is it called in the customer's words? | `name` |
| What is it for, in one sentence? | `purpose` |
| Which gallery kind draws it? (`build_blueprint.py --kinds`) | `kind`, `category` |
| Which states change what a person sees or can do? | `states` (below) |
| Which platform building block builds it? | `platformMapping` (`platform-odc.md`, `platform-o11.md`) |
| How big is it to build, relative to the others? | `size` S, M or L |

Every app has: the app frame, buttons, status chips, a toast with undo, an empty state, a dialog.
Most have: a list or table, a card, a form, a notice. Add the domain pieces the prototype shows
(a board, a schedule, a stop card, a measure tile, a chart). Later-phase and AI ideas are one
`aiPreview` component, never a working feature. The demo's person switcher is a component too,
marked "not built" in its mapping.

Aim for 12 to 30 components. Fewer than 12 usually means the domain pieces are missing; more than
30 usually means one component was split by screen.

## 2. States worth drawing

Draw the states that change what a person sees or may do; skip pure hover (it is live in the
gallery anyway).

| component type | states to consider |
|---|---|
| record in a list or card | default, selected, being dragged, flagged (rule, risk, special handling), done |
| list or table | with rows, one selected, empty, loading |
| form field | empty, typing, missing or invalid, locked, saved |
| action | primary, plain, quiet, danger, not allowed for this role, working |
| feedback | success with undo, refused with the reason, information with the next step |
| status | each status the customer names (good, waiting, refused, under way, not yet) |
| schedule or board | the day, can take it, over a limit, cannot take it, refused |
| mobile task | next, later, done with proof |
| measure | neutral, on target, needs attention |
| overlay | confirm, destructive |

The rules of the app decide states: if a rule can refuse something, draw the refusal; if a role
cannot do something, draw "not allowed".

## 3. Choosing a kind, or writing markup

- Use a built-in kind when the prototype draws the thing the same way (most do).
- Use `custom` with `preview` markup when the prototype has its own piece no kind covers. Copy the
  markup from the prototype's renderer, keep only its classes (`build_blueprint.py --classes`),
  replace live data with fictional sample text, and drop any `onclick` and similar attributes.
- When the prototype has no style for a needed pattern (the starter has no form fields), the
  `form` kind draws it from the prototype's tokens and the page says so. Tell the prototype stage
  in one line if it should gain that pattern.
- After every prototype change, rebuild: `check_blueprint.py` fails the moment the gallery uses a
  class the prototype no longer has (drift).

## 4. UX patterns by kind of app

Name 4 to 8 patterns in `designSystem.uxPatterns`, each with why it fits this customer and a
source: the customer's own file when they asked for it, a public guide (WCAG, a recognised
usability guide, the platform's pattern docs) otherwise, or `illustrative` with a note.

| kind of app | patterns that usually fit |
|---|---|
| operations board (dispatch, rostering, scheduling) | people against time; drag with a button alternative; refuse in place; limits shown as they are reached |
| case or request handling (approvals, claims, referrals) | one queue, oldest or most urgent first; master detail; decision with a reason; history timeline |
| booking and self-service (clients, members, public) | start from the message or link; few steps; plain words; confirm and change without signing up |
| field and mobile work | one primary action per card; works without signal; proof captured on the device |
| dashboards | four or fewer headline measures; each number computed and sourced; drill into the records behind it |
| every app | undo instead of "are you sure"; status never by colour alone; empty states that say what to do next; keyboard and screen reader paths |

## 5. Plain words for the salesperson

| we say | not |
|---|---|
| "how it would really be built" | architecture, bounded contexts |
| "the pieces the screens are made of" | component inventory |
| "the building blocks OutSystems already has" | OutSystems UI patterns |
| "how big each piece is, compared with the others" | estimates, effort |
| "things we would check before promising" | risks register, accelerators |
