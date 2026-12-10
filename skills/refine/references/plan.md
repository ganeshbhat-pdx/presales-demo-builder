# Refining the plan (checkpoint `plan`)

The plan is the direction everything else is built from: the brief, the hero journeys, the
requirements register and the open decisions. People see it on the Demo Studio (journeys,
requirements map, decisions waiting on them); the words themselves live in
`02_Requirements/brief.md` and `plan.md`. The plan skill calls this loop at its step 8, after
the direction rounds, so this is where the salesperson gives the go-ahead.

## Open it

1. `python _tools/studio/build_studio.py`
2. `review --artefact plan --stage plan --hash "#journeys"` (requirements: `#requirements`,
   decisions: `#needs`, roles: `#roles`)

Say, for example: "The plan is on the right: who does what, and the moments we will show. Pin
anything that should change, or tell me here." Then, in the same message, show the final plan
in under 12 lines (the plan skill's step 8.1 table) and ask the go-ahead straight away (below):
most people approve here.

## The verdict for this checkpoint is the go-ahead

Ask it with AskUserQuestion, header "Go ahead?", question "Go ahead with this plan?":
- "Yes, build it (Recommended)": "I lock the plan, work out how we would build it, then build
  the clickable prototype." This is "Perfect, carry on" (the band's button means the same).
- "Change something first" (after a round: "Another round"): "Tell me or pin what to change; I
  update the plan and ask again."
- "Undo the last round" (only after a round): "The plan goes back to how it was before round <n>".
"Not yet" (typed) is a pause: `refine close --stage plan`, leave the stage `doing`, and say they
can press Continue when ready.

Direction choices that come up in notes (which journeys lead, how long the demo runs, which role
opens) go through AskUserQuestion with the wireframe and timeline previews from
`../build-demo/references/visual-moments.md`.

## From a note to the change

- A journey, a screen or the demo order: `plan.md` and `brief.md` (the plan skill's
  templates), keeping the requirement ids they cite.
- A requirement's wording, phase or priority, and for a modernisation its class (kept, fixed,
  new; a new build is new throughout): `reqs.json`; every count in the Studio and later in the
  prototype and BRD comes from it.
- A decision the person can answer now: write the answer into its `decisions[]` entry
  (`answer`, `owner` as a role, `date`).
- For a new build, a step of the day today ("they stopped using fax"): that step in the brief's
  "How the work is done today" table; it stays illustrative unless a customer file says it.
- New build or modernisation changes the whole story: follow `build-demo`'s "Changed answers".

## Apply and check

1. `refine snapshot --stage plan` (keeps the brief, plan, register, counts, gap analysis and the
   Studio page).
2. Edit the files with the Write or Edit tool.
3. `python _tools/plan/reqs_check.py` (rewrites `counts.json`) and
   `python _tools/plan/docs_check.py`; fix until both pass.
4. `python _tools/studio/build_studio.py`, then rebuild the review copy.

## Before and after

`python _tools/refine/compare.py --stage plan --hash "#journeys"` (or the section the note was
on). When the change is mostly words in plan.md, the plan card
(`python _tools/studio/card.py plan`) after the change is the clearer picture.

## Verdict and hand back

"Yes, build it": `refine approve --stage plan`; hand back to the plan skill at step 8.3 (invoke
it with args `after plan` if it is not in this conversation): it records the approval, then runs
the Solution Blueprint (step 8b, its own loop, checkpoint `blueprint`) and finishes the stage.
