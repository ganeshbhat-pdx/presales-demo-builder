# Building `02_Requirements/reqs.json`

The register is the single source of truth. The prototype opening page, the demo script, the BRD and
the sizing workbook all read it, and every total comes from the `counts.json` that
`python _tools/plan/reqs_check.py` writes beside it. Keep it as its own file; never hide it inside the
prototype.

## Shape

```json
{ "schema": 1,
  "areas":   [{ "prefix": "DSP", "name": "Dispatch board" }],
  "roles":   [{ "id": "dispatcher", "name": "Dispatcher", "source": "00_Inputs/Discovery notes.md Roles" }],
  "screens": [{ "id": "board", "title": "Dispatch board", "roles": ["dispatcher", "lead"] }],
  "requirements": [{
    "id": "DSP-03", "title": "Block double bookings",
    "statement": "Prevent two dispatchers assigning the same job or overlapping a driver's jobs.",
    "area": "DSP", "class": "fixed", "phase": 1, "moscow": "must",
    "source": [{ "doc": "00_Inputs/Discovery notes.md", "ref": "Pain 1" }],
    "roles": ["dispatcher"], "screens": ["board"], "scene": "#/board?role=dispatcher&scene=conflict",
    "workPackage": "WP-01", "size": "M",
    "acceptance": ["An overlapping assignment is refused with the reason shown."],
    "openQuestion": null }],
  "rules":        [{ "id": "BR-01", "statement": "...", "source": [{ "doc": "...", "ref": "..." }] }],
  "integrations": [{ "id": "INT-01", "system": "Finance system", "direction": "out", "purpose": "..." }],
  "nonFunctional":[{ "id": "NFR-01", "statement": "..." }],
  "workPackages": [{ "id": "WP-01", "name": "Dispatch board", "size": "L", "notes": "" }],
  "decisions":    [{ "id": "D-01", "question": "...", "options": ["...", "..."], "recommendation": "...",
                     "answer": null, "owner": null, "date": null }] }
```

Every top-level list must be present (use `[]` when empty). `screens` is an addition to DESIGN.md
section 11 that mirrors the prototype's `DEMO.screens`; always write it so screen references are checked.

## Ids

- Pattern for every id: `^[A-Z][A-Z0-9]{1,5}-\d{2,3}$`, so `DSP-01` and `M36-01` are both fine.
  Decisions may also use `D-01`.
- Requirements: `<area prefix>-NN`, numbered from 01 within each area in source order. Rules `BR-NN`,
  integrations `INT-NN`, non-functional `NFR-NN`, work packages `WP-NN`, decisions `D-NN`.
- An id is unique across every list.
- **Never renumber.** Scenes, screenshots, the BRD and the sizing workbook cite ids. A dropped requirement
  stays, with `"moscow": "wont"` and `"scene": null`; a new one takes the next free number.

## Areas

Two to six capitals or digits, starting with a capital; three letters reads best (`DSP`, `DRV`). One area
per capability the customer would recognise, usually 4 to 12. Non-functional needs go in `nonFunctional`,
not in an area.

## Roles

- Only roles the sources name, using the customer's own term for `name`. `source` is one string: the
  document and place (`"00_Inputs/brief.pdf p3"`).
- `id` is one lowercase word (`dispatcher`, `lead`); it goes into deep links.
- Never invent a role to make the demo richer. If two sources disagree on the role set (four roles here,
  five there), that is a contradiction: add a decision and ask about it.

## Screens

`{ "id", "title", "roles" }`. `id` is one lowercase word. `roles` lists who can open it. The opening page
(`#/`) is not listed; the prototype stage owns it.

## Requirement fields

| Field | Rule |
|---|---|
| `title` | Short and plain, up to about 8 words. |
| `statement` | The source's own words. Trim, never reword. If the source is a fragment, add the fewest words that make a sentence and keep its nouns and verbs. |
| `source` | `[{ "doc", "ref" }]`, at least one. `doc` is relative to the project root and names the original file in `00_Inputs/` (use the `_extracted/` path only for files that exist only inside an archive). `ref` is the page, slide, heading, bullet or timestamp. Ideas we bring are sourced to `01_Research/research.md` and its heading. |
| `class` | Modernisation: `kept` (the legacy app does it and we keep the behaviour), `fixed` (the legacy app does it with a pain the sources name, and we remove the pain), `new` (no legacy equivalent). New build: `new` for everything, including a pain from how the work is done today (phone tag, a spreadsheet) that the app removes; `reqs_check.py` refuses `kept` or `fixed` on a new build. |
| `phase` | A whole number. Single release: everything wanted now is 1; "later", "phase 2" and AI ideas we bring are 2. Phased: follow the sources' phases. In an Agentic OutSystems or AI-first engagement (`engagement.type` `outsystems-agentic` or `ai-first`), the AI capabilities the customer asked for are wanted now: phase 1 like any other requirement. |
| `moscow` | `must` (the source requires it, a success criterion or rule depends on it), `should` (the source wants it), `could` (an idea, a nice to have, a later phase), `wont` (a source rules it out of this release, or a decision dropped it). |
| `roles` | Role ids that use it. |
| `screens` | Screen ids where it appears (empty for back-end only needs). |
| `scene` | The deep link for each requirement the demo will show: `#/<screen>?role=<roleId>&scene=<sceneId>`. The screen must be in `screens`, the role in `roles`. Scene ids are short lowercase words (`today`, `assign`, `conflict`); several requirements may share one. Later-phase requirements may have a scene that shows their chip. `null` for anything not shown (integrations, back-end, dropped). |
| `workPackage` | One work package id. |
| `size` | Relative only, never days or dollars. `S`: presentational, few states. `M`: state, interaction, rules or accessibility beyond the obvious. `L`: something others depend on, many states, or an integration. |
| `acceptance` | One to three observable sentences (what a tester sees). Every phase 1 `must` has at least one. |
| `openQuestion` | The question in plain words, or `null`. Every open question also gets a decision. |

## Rules, integrations, non-functional

- `rules`: business rules the system enforces, in the source's words, with sources.
- `integrations`: the customer's systems as the sources name them, `direction` `in`, `out` or `both`, and
  the purpose in one line. Never say what those systems cannot do. Third-party competitors are
  genericised ("a telematics provider"). A new build that extends a product they keep
  (`existingSystem` in project.json) lists that product here, usually `both`, with what passes each way;
  it is never a source of kept requirements.
- A new build's spreadsheets, paper forms and phone calls are how the work is done today, not systems:
  they go in the brief's day today table, not in `integrations`.
- `nonFunctional`: only what a source states (devices, widths, accessibility, security, volumes) plus
  WCAG 2.2 AA, which applies to every PhoenixDX build.

## Work packages

Group what gets built together: usually one per area or major screen, plus "Later phase options" for
phase 2 and later. Usually 4 to 10. `size` is relative S, M or L; `notes` is short or `""`.

## Decisions

- One decision per open question, and one per contradiction that needs the customer. `options` holds 2 to 4
  short answers; `recommendation` is one of them; `answer`, `owner` and `date` start as `null`.
- When answered: `answer` is the chosen option or the person's words; `owner` is who answered, as a role
  ("PhoenixDX presales" for an answer given in the direction rounds, or the customer role such as "Head of
  Operations"); `date` is `YYYY-MM-DD`. Clear the matching requirement's `openQuestion` and apply the
  answer to the requirements it affects.
- Demo-only choices (roles to show, demo length, hero journeys) are not decisions: they go in `plan.md`.
  Register decisions print in the BRD, which the customer reads.

## Running the check

```
python _tools/plan/reqs_check.py
```

Prints `OK` with totals and writes `counts.json`, or `FAIL` with one line per problem, each starting with
the offending id. It also fails on em or en dashes and on any name from `.demo-creator/private-names.txt`.
It never writes `counts.json` when there are errors. `counts.json` carries `reqsSha256`, the hash of the
`reqs.json` it was made from, so any later step can tell when it is stale.

`counts.json` keys: `requirements`, `areas`, `roles`, `screens`, `rules`, `integrations`, `nonFunctional`,
`workPackages`, `demoed` (requirements with a scene), `byArea`, `byClass`, `byPhase`, `byMoscow`,
`byRole`, `byWorkPackage`, `bySize`, `byScreen`, `byPhaseClass`, `byPhaseMoscow`, `workPackagesBySize`,
`openQuestions {count, ids}`, `decisions {total, open, answered, openIds}`. Every enum value is present,
zero included. A requirement with two roles counts once under each role.

## Updating an approved plan

Used when new inputs arrive, when the customer answers questions after a demo, or when scope changes.

1. Copy the current file to `_superseded/reqs (vN superseded).json` (N is the next free number).
2. Keep every id. Add new requirements at the next free number. A dropped one becomes `wont` with no scene.
3. Customer answers: fill `answer`, `owner` (their role), `date`; update the requirements they affect;
   clear `openQuestion`.
4. Run `reqs_check.py`, then update `brief.md`, `gap-analysis.md` and `plan.md` and run `docs_check.py`.
5. Tell the salesperson which finished pieces now show old numbers (the prototype's opening page, the BRD,
   the sizing workbook) and offer to refresh them. Do not reset other stages yourself.
