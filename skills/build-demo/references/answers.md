# Changing the onboarding answers

The answers live in `.demo-creator/project.json`. Change them only with `dc set` (that is
`python _tools/scaffold/dc.py set <dotted.key> <json-value>`), then confirm in one plain line.
`true`, `false`, `null` and numbers are read as JSON; anything else is taken as plain text, so
names and dates need only ordinary double quotes. Dates are `YYYY-MM-DD`.

| they say | run |
|---|---|
| "Add the sizing workbook" | `dc set artefacts.sizingWorkbook true` (its stage comes back as to do) |
| "Drop the For PDX briefing" | `dc set artefacts.forPdxBriefing false` (a stage not started becomes skipped) |
| "I don't need the Instant Expert" | `dc set artefacts.instantExpert false` (a stage not started becomes skipped) |
| "Make me the Instant Expert after all" | `dc set artefacts.instantExpert true` (its stage comes back as to do; `dc next` runs it next) |
| "Yes, use the voice after all" | `dc set consents.neuralVoice true` |
| "Don't search the web" | `dc set consents.webResearch false` |
| "The demo is on 3 November" | `dc set demoDate 2026-11-03` |
| "No date yet" | `dc set demoDate null` |
| "It's a modernisation, not a new build" | `dc set projectType modernisation` (first `dc set existingSystem null` if one was noted) |
| "It's a new build after all" | `dc set projectType new-build` |
| "It adds to their client portal" (a new build beside a product they keep) | `dc set projectType new-build`, then `dc set existingSystem "their client portal"` |
| "It's on OutSystems 11", "it's an AI-first engagement" (any of the kinds below) | "The kind of engagement" below |
| "Phased delivery" | `dc set releaseModel phased` |
| "The app is called Yard Hub" | `dc set appName "Yard Hub"` |
| "The audience is the COO and two team leads" | `dc set audience "Chief operating officer, two team leads"` |
| "Unfreeze the prototype" (only when asked explicitly) | `dc set prototype.frozenAt null` |

## The kind of engagement (DESIGN 18)

| they say | type id |
|---|---|
| "OutSystems Developer Cloud", "ODC" | `outsystems-odc` |
| "OutSystems 11", "O11", "on their own servers" | `outsystems-o11` |
| "AI agents on OutSystems", "Agentic OutSystems" | `outsystems-agentic` |
| "AI-first", "an agentic solution", "LLM and agents first" | `ai-first` |
| another platform, or "not decided" | `other` |

When the salesperson names it themselves, it is confirmed. Run, in this order (confirming last,
because a new type always needs confirming again):

```
dc set engagement.type <type id>
dc set engagement.stack '["<the likely stack for this customer>", "..."]'
dc set engagement.confirmed true
```

A new type brings its own name and default stack, but a stack set by hand for the old type stays:
set the stack again whenever the type changes, specific to this customer (their identity provider,
their data platform, the model provider they named). Confirming stamps the date by itself. Record it with `dc feedback "Engagement: <their words>"`.
If the Solution Blueprint already exists, ask whether to redo it now for the new type (the
`solution-design` skill).

Notes:

- Stage statuses never change through `dc set`; use `dc stage <id> <status> [--note "..."]`.
- Changing the customer, project or app name changes the deliverable file names. Before doing it,
  say so in one line and ask; afterwards, move any finished deliverables to `_superseded/` and
  rebuild them through their stages (set those stages back to `todo`).
- `CLAUDE.md` in the project was written at setup and is not regenerated. When an answer it shows
  changes (customer, project, app, audience), update the matching line in `CLAUDE.md` by hand so
  the two agree; project.json wins if they ever disagree.
- Turning web search or the voice on is consent to send something off the computer. Only do it
  when the salesperson says so in this conversation.
- Record any standing preference that came with the change: `dc feedback "<their words>"`.
