# {{Customer}} {{App}}: demo plan

**Status:** {{Waiting for approval / Approved DD Month YYYY}}
**Verdict:** {{one line: ready to build, or ready once n questions are answered}}

<!-- guide: How to fill this template.
- This file is internal (PhoenixDX only). It records the direction the salesperson approved; the prototype, the demo script and the run-sheet are built from it.
- Every number comes from 02_Requirements/counts.json, or from brief.md section 2 for the day today and with the app.
- Some parts come in two versions, each between a marker line naming its kind ("variant: modernisation" or "variant: new-build") and an "end variant" marker line. Keep the version for projectType in .demo-builder/project.json (a project that extends an existing product is a new build), delete the other, then delete every marker line.
- Replace every {{...}} and delete every guide comment. No em or en dashes. Dates as DD Month YYYY. Roles, never people's names.
- docs_check.py --final needs: Status "Approved", a filled "Direction agreed" table and a "Contradictions found" section. -->

## At a glance

| | |
|---|---|
<!-- variant: modernisation -->
| Requirements | {{counts.requirements}} ({{byClass.kept}} kept, {{byClass.fixed}} fixed, {{byClass.new}} new) |
<!-- end variant -->
<!-- variant: new-build -->
| Requirements | {{counts.requirements}}, all new (a new build) |
| The day the story tells | {{process name}}: {{today's steps, hand-offs and waits against the same with the app, from brief.md section 2}} |
<!-- end variant -->
| Phase 1 | {{byPhase.1}} ({{byPhaseMoscow.1.must}} must have) |
| Later phases, shown as chips only | {{sum of later phases}} |
| Roles | {{counts.roles}} |
| Screens | {{counts.screens}} |
| Requirements the demo shows | {{counts.demoed}} |
| Open questions for the customer | {{decisions.open}} |

## Direction agreed

<!-- guide: Every question asked in the direction rounds, plus the final go-ahead, with the answer in the salesperson's words and the date. New build: include the answer to "Is this how their day runs today?". -->

| # | Question | Answer | Date |
|---|---|---|---|
| 1 | {{question}} | {{answer}} | {{DD Month YYYY}} |

## Hero journeys

<!-- guide: Keep each line exactly in this shape: the Demo Studio reads it. New build: the one line says which real process the journey follows ("from referral to first visit"). -->

1. **{{Journey}}** (as {{role}}): {{one line}}. Scenes: `{{#/screen?role=roleId&scene=sceneId}}`

## Demo length and order

Full run: {{n}} minutes. Short cut: {{n}} minutes (parts {{list}}).

| Part | Role | Minutes | Shows | Scenes |
|---|---|---|---|---|
<!-- variant: modernisation -->
| 1 | Opening page | {{n}} | The provenance story | `#/` |
<!-- end variant -->
<!-- variant: new-build -->
| 1 | Opening page | {{n}} | The story: what you told us, the day today, the same day with {{App}} | `#/` |
<!-- end variant -->
| {{n}} | {{role}} | {{n}} | {{what}} | `{{scene}}` |
| {{n}} | Questions | {{n}} | | |

## Roles shown

| Role | Persona (fictional) | In the demo | Why |
|---|---|---|---|
| {{Role}} | {{persona}} | {{yes / built, not shown / not built}} | {{reason}} |

## Later phases and AI

| Chip | Where it appears | Requirement |
|---|---|---|
| {{Phase 2}} | {{screen}} | {{ID}} |

## Contradictions found

<!-- guide: Every contradiction the check found, including the ones already fixed. Resolution is one of: "brief corrected", "decision raised (D-nn)", "deliberate: new by design", "source error, noted". Write "None found" only when the check really returned nothing. -->

| # | The brief said | The source says (doc, ref) | Resolution |
|---|---|---|---|
| 1 | {{claim}} | {{what the source says, doc and ref}} | {{resolution}} |

## Open questions for the customer

| Decision | Question | Recommendation | Status |
|---|---|---|---|
| {{D-01}} | {{question}} | {{recommendation}} | {{open / answered by role, DD Month YYYY}} |

## What happens next

- Build the prototype from `02_Requirements/brief.md`.
- {{anything the salesperson asked for}}
