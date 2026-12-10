# Autopilot: one click to a finished demo

`mode` in `.demo-builder/project.json` is `autopilot` or `guided` (`python _tools/scaffold/dc.py mode`
prints it). New projects start on autopilot. Projects made before autopilot existed read as guided.

**Guided** is the original flow: every checkpoint opens its piece beside the chat and waits for
"Perfect, carry on".

**Autopilot** runs every stage from intake to handover without waiting. Where a guided run would ask, autopilot
takes the recommended answer, writes down what it chose and why, and keeps going. The salesperson
reviews everything once, at the end, and can change any piece then. These rules override every
"ask", "wait" and "end the turn" in the stage skills while the mode is autopilot.

## 1. Questions with a recommended answer

Any AskUserQuestion a stage skill would send (direction rounds, the engagement question, length,
roles, the hero moment, "fold in the new files now?", the BRD freeze question, and so on):

1. Do not send it.
2. Take the option the skill marks Recommended. If there is none, pick the answer the evidence
   supports best: the customer's files first, then the research, then the skill's stated default.
3. Record it, with the evidence in a few plain words:
   `python _tools/scaffold/dc.py decide <stage> "<the question>" "<the answer taken>" --why "<evidence>"`
4. Apply it exactly as if the salesperson had picked it, including any `dc set` the skill runs for
   that answer. For the engagement question, also `dc set engagement.confirmed true`.

Multi-select questions (roles to show, hero journeys): take every option the skill would
recommend, at most the number the skill allows.

## 2. Checkpoints (refine loops) become a self-review

When a stage reaches its checkpoint, do not open the piece beside the chat and do not end the turn.
Instead, run one self-review round:

1. `refine open --stage <checkpoint> --artefact <what the reference opens>`
2. Review the piece as a demanding PhoenixDX presales lead would, against the stage's own quality
   bars and checks (the refine reference for that checkpoint lists them) and against
   `.demo-builder/feedback.md`. Look for: anything that reads generic rather than specific to this
   customer, wrong or invented facts, broken or empty screens, weak storytelling, and accessibility
   or contrast failures.
3. `refine snapshot --stage <checkpoint>`, then fix what you found with the stage's own method,
   and run the stage's checks until they pass.
4. `refine round --stage <checkpoint> --note "Self-review: <each finding>" ... --change "<each change>" ...`
5. `refine approve --stage <checkpoint>` and carry on with the calling skill at the step after its
   checkpoint, exactly as after "Perfect, carry on".

At most two self-review rounds per checkpoint: one, plus a second only if the stage's checks still
fail after the first. Never loop on taste.

## 3. What still stops autopilot

Autopilot never takes these decisions for the salesperson:

- **Installing helper programs** on their computer (setup). Ask once, as the build-demo skill says,
  then carry on.
- **Sending anything off the computer** that onboarding did not already allow (for example, voice
  generation when `consents.neuralVoice` is false). Skip it and record that you skipped it with
  `dc decide`.
- **A blocked stage with no safe way forward**, such as no browser or helpers that failed to install.
- **"Pause"**, or any message they type while you work. Handle it, then carry on unless they said stop.

## 4. Very little input

When `00_Inputs` holds nothing but its README, do not stop and ask for files. Instead:

1. Tell intake there are no files. It records the customer, project, app name, audience and notes
   from project.json as the brief.
2. If web research is allowed, research does the heavy lifting: who the customer is, their
   industry, the processes where this kind of app helps, and what great apps of this kind look like.
3. Every assumption that stands in for a missing fact (the users, the core process, the day the
   demo tells) is recorded with `dc decide` and shown in the prototype as illustrative.

When there are no files and web research is off, there is nothing to build from. Stop and ask for a
few lines describing the brief.

## 4b. Inferring what the form left open

The one-click form leaves some answers to you. `infer` in project.json says which:

- `infer.projectType` true: once intake has read the files (or the brief, if there are none),
  decide whether this is a new build, a modernisation, or a new build that adds to a product they
  keep. Base it on the files, `brief.driver` ("replace an old system" points to modernisation) and
  the research. Then run `dc set projectType <value>` (plus `dc set existingSystem "<what>"` for an
  add-on), `dc set infer.projectType false`, and `dc decide intake "New build or modernisation?"
  "<answer>" --why "<evidence>"`.
- `infer.releaseModel` true: in the plan, choose one release unless the scope clearly splits, for
  example into must-haves plus AI or integration extras, or the files mention phases. Then run
  `dc set releaseModel ...`, `dc set infer.releaseModel false`, and `dc decide`.
- `customer` is "Prospect" (no company given): build from `brief.need` and the industry, keep
  everything generic to that industry, and record it with `dc decide`.
- `brief.companySize`, `brief.users` and `brief.driver` steer the research briefs, the roles in the
  plan, and the pitch's "What you told us" slide. When they are empty, the research fills them.

## 5. Talking to them on autopilot

- At the start, one line: "Autopilot is on: I'll build the whole demo and show you everything at the end. Say pause at any time."
- Each stage: one progress line, plus at most one picture per stage (`visual-moments.md`). No
  checkpoint pictures, since no one is reviewing yet.
- At the end (the handover), add a short table of the decisions taken on autopilot, read from
  `.demo-builder/decisions.md`, newest last, and one line: "Tell me to change any of these, or say
  'review the prototype' (or the plan, the research, the BRD) to go over any piece together."
  That opens the normal refine loop for that piece.

## 6. Switching modes

- "Stop at checkpoints", "let me review as we go", "switch to guided": `dc set mode guided`, one line,
  and the next checkpoint waits as usual.
- "Just run it", "autopilot", "do the rest yourself": `dc set mode autopilot`, one line, and carry on.
