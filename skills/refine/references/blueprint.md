# Refining the Solution Blueprint (checkpoint `blueprint`)

The Solution Blueprint (DESIGN 17.1) says how we design it, what the components look like,
what it is built on and how it is built. It is built from `02_Requirements/blueprint.json` by
the `solution-design` skill, which runs inside the plan stage (the stage stays `plan`; the
checkpoint is `blueprint`). Its schema is `../solution-design/references/blueprint-json.md`.
Notes become edits of blueprint.json, never of the page. The deliverable is kind
`solutionBlueprint` (`python _tools/scaffold/dc.py name solutionBlueprint --path`); it is internal.

The two commands that build and check it (the solution-design skill calls them `bp` and `check`):

```
python _tools/blueprint/build_blueprint.py [--check-only | --shots]
python _tools/blueprint/check_blueprint.py
```

## Open it

`review --artefact blueprint --stage blueprint [--hash "#<section>"]`

The page's sections, to start on or compare at: `#overview`, `#fit` (platform fit), `#design`
(design system), `#components` (the live component gallery), `#architecture`, `#agents` (the
agent design, agentic and AI-first engagements only), `#screens` (screen to platform map),
`#integrations`, `#data`, `#security`, `#build` (build approach), `#sources`.
The review copy prints its own `In the browser pane:` address; the real page's address is the
`In the browser pane:` line of `python _tools/blueprint/build_blueprint.py`. The page sets
`data-bp-ready="1"` on `<html>` once every component is drawn, so a capture taken before that is
not the finished page.

If the review refuses because there is no Solution Blueprint yet, run the solution-design skill
first. Say, for example: "The Solution Blueprint is open on the right: the look, the components
and how it would be built. Pin anything you would change, or tell me here." Start on
`#components` when the person has not looked before: the live component gallery is where most
pins land (every component in the customer's colours, in every state).

## From a note to the change

- A component's look or a state ("the chips are too loud", "show an empty state"): its entry in
  `components` (its `states`, `sample` wording or `kind`; `python _tools/blueprint/build_blueprint.py --kinds`
  lists every kind and its states). Colours come from the palette tokens, so a colour note is a
  palette change that also reaches the prototype: ask first, with swatch previews.
- The platform or the kind of engagement ("can we show this on OutSystems 11?", "this is really
  an AI-first piece"): ask with AskUserQuestion, the consequence beside each option (OutSystems
  Developer Cloud; OutSystems 11; Agentic OutSystems; AI-first), the current confirmed type first.
  Record the answer as `../build-demo/references/answers.md` ("The kind of engagement") says, so
  `engagement` in project.json stays the one truth, and `dc feedback "Engagement: <answer>"`.
  Then update `platform` (target, name, why, fit) and every `platformMapping` and `screenMap`
  building block with that platform's real names (`../solution-design/references/platform-odc.md`,
  `platform-o11.md`, or `platform-ai.md` for the agentic kinds).
- Architecture, integrations, data, roles, and for the agentic kinds the agents, tools, model and
  guardrails: their parts of `architecture` (`../solution-design/references/platform-ai.md` says
  where each goes); every claim keeps its source in `sources`.
- Sizes stay relative (S, M, L). Never days, hours, people or dollars, whatever the note asks;
  say so in one line if asked (the sizing workbook is where the architects estimate).

## Apply and check

1. `refine snapshot --stage blueprint` (keeps blueprint.json and the page).
2. Edit `02_Requirements/blueprint.json` with the Write or Edit tool. Never run `--seed` in a
   round: it starts a new file.
3. `python _tools/blueprint/build_blueprint.py --check-only`: fix every error it lists.
4. `python _tools/blueprint/build_blueprint.py --shots`: builds the page and saves
   `02_Requirements/qa/blueprint-1440.png` and `blueprint-375.png`; read its `Contents:` line for
   the counts you mention.
5. `python _tools/blueprint/check_blueprint.py` until it ends `Result: PASS`. A gallery failure
   names a component and a class the prototype does not have: change that component's kind or
   markup to the prototype's classes (`build_blueprint.py --classes` lists them).
The BRD and the sizing workbook read blueprint.json when their stages run.

## Before and after

`python _tools/refine/compare.py --stage blueprint --hash "#<section of the note>"`. If the
After side is blank (a very long folder path), send `02_Requirements/qa/blueprint-1440.png`
instead.

## Verdict and hand back

Perfect: `refine approve --stage blueprint`; hand back to the solution-design skill at its step 8
(invoke it with args `after blueprint` if it is not in this conversation), which hands back to
the plan skill's step 9; then `build-demo` carries on to the prototype by itself.
