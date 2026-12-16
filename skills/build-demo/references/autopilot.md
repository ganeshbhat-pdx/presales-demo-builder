# Autopilot: one click to a finished demo

`mode` in `.demo-builder/project.json` is `checkpoints`, `autopilot` or `guided`
(`python _tools/scaffold/dc.py mode` prints it). New projects start in **checkpoints** mode (since
1.7.0): everything in this file applies to it too, plus the three team review moments in
`team-checkpoints.md`, which are the only places it stops. Projects made before autopilot existed
read as guided.

**Guided** is the original flow: every checkpoint opens its piece beside the chat and waits for
"Perfect, carry on".

**Autopilot** runs every stage from intake to handover without waiting, except for the look of
the app (section 3): the salesperson always answers the look and feel questions and picks one of
three designs before the prototype is built. Everywhere else, where a guided run would ask, autopilot
takes the recommended answer, writes down what it chose and why, and keeps going. The salesperson
reviews everything once, at the end, and can change any piece then. These rules override every
"ask", "wait" and "end the turn" in the stage skills while the mode is autopilot.

## 1. Questions with a recommended answer

Any AskUserQuestion a stage skill would send (direction rounds, the engagement question, length,
roles, the hero moment, "fold in the new files now?", the BRD freeze question, and so on), **except
the design direction's questions and its pick, which always go to the salesperson** (section 3):

1. Do not send it.
2. Take the option the skill marks Recommended. If there is none, pick the answer the evidence
   supports best: the customer's files first, then the research, then the skill's stated default.
3. Record it, with the evidence in a few plain words:
   `python _tools/scaffold/dc.py decide <stage> "<the question>" "<the answer taken>" --why "<evidence>"`
4. Apply it exactly as if the salesperson had picked it, including any `dc set` the skill runs for
   that answer. For the engagement question, also `dc set engagement.confirmed true`.

Multi-select questions (roles to show, hero journeys): take every option the skill would
recommend, at most the number the skill allows.

## 2. Checkpoints (refine loops): one review where judgement matters, checks everywhere else

Every stage already runs its own scripted self-check (research, expert, plan, blueprint, script,
briefing, BRD). On autopilot those checks are the gate, and a model review is spent only where it
changes the result a client sees.

**Full self-review** for `plan` (with the blueprint) and `prototype`, plus the client pitch
inside the `script` stage:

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

At most two rounds: one, plus a second only if the stage's checks still fail after the first.
Never loop on taste.

**Light checkpoint** for `research`, `expert`, `blueprint` (when its checks pass), `script` (the
run-sheet wording), `briefing` and `brd`: once the stage's self-check passes, run
`refine open --stage <checkpoint>` then `refine approve --stage <checkpoint> --note "Autopilot:
checks passed"` and carry on. No review copy, no snapshot, no card. These pieces are built from the
same research and plan that were reviewed, and their checks already cover facts, citations,
names, dashes and layout; the final cross-check at handover (section 7) reads them all once.

## 3. What still stops autopilot

Autopilot never takes these decisions for the salesperson (checkpoints mode adds its three team
review moments, `team-checkpoints.md`):

- **The look of the app.** The design direction (`demo-builder:design-direction`, inside the plan
  stage after the go-ahead) asks its look and feel questions and shows three designs, then waits
  for the salesperson to pick one. Send its questions as they are, wait for the answers, and only
  then carry on by yourself. Say in one line why you stopped: "One choice for you before I build:
  how the app should look."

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

## 4a. A vague brief: work out what they most likely need

Typical input is just a company name and one vague line, such as "help improve efficiency for
gathering prices". That is a normal case, not a failure, and the demo must still be thorough.
Right after research, and before the plan's direction questions:

1. **Read the line against the company.** Use `01_Research/company-profile.md`, the industry and
   processes angles, and anything in their files. Ask what this company, in this industry, at this
   size, would most likely mean by those words. Who does the work today, in which process, with
   which systems, and where does it hurt? "Gathering prices" for a distributor is supplier quotes
   and price lists. For a services firm it is estimating and rate cards. For a retailer it is
   competitor price monitoring.
2. **Write three readings** to `02_Requirements/interpretation.md`. For each one, give the problem
   in their words, the users, the core process and why it fits this company, with the research
   source ids. Score each from 1 to 5 on fit to the company, fit to the words, and how strong a
   demo it would make.
3. **Pick the strongest** and build the whole demo on it: the plan, the prototype, the script and
   the pitch. Record it with `dc decide plan "What do they most likely need?" "<reading>" --why
   "<evidence>"`. Fold the best idea from the runner-up into the demo as a "coming later" or AI
   option where it fits naturally.
4. **Be open about it with the client.** The pitch's "What you told us" slide becomes "What we
   think you need": the reading, why we think so, and one line inviting correction. The opening
   page of the prototype says the same in one line. At handover, list the other two readings with
   one line each: "Say 'build reading 2 instead' to rebuild around it."
5. **Fill the gaps with sourced or illustrative content, never with blanks.** The roles, volumes and
   steps come from the industry research, marked illustrative where the customer did not give
   them, so the demo still feels specific.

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
- Each stage: one progress line and its one picture from `visual-moments.md`, made **without
  waiting**. Right after `dc stage <id> done`:
  1. `python _tools/studio/build_studio.py` (about a second, no browser), so the Studio is always
     current.
  2. `python _tools/studio/card.py <kind> [--stage <id>] [--facts ...] --detach`. It returns at
     once and prints the PNG path it will write; the card renders in its own process while you
     start the next stage. Every card is kept, numbered, in `.demo-builder/studio/cards/timeline/`.
  3. Send the PNG (SendUserFile, as `visual-moments.md` says) at your next natural pause, usually
     after the next tool call or two, once the file exists and no `.pending` file sits beside it.
     Never wait or poll for it; if it is not there yet, send it after the following step. If it
     never appears (no browser), say nothing.
  The kinds: the stage card for setup, intake, verify and sizing; `research` (the wall), `expert`,
  `plan`, `blueprint`, `prototype`, `brd` and `handover` for their stages. No checkpoint pictures or
  before and afters on autopilot, since no one is reviewing yet.
- A background stage (section 7) makes no pictures itself. When its agent reports back done, start
  its card the same way and send it at the next pause.
- At the end (the handover), add a short table of the decisions taken on autopilot, read from
  `.demo-builder/decisions.md`, newest last, and one line: "Tell me to change any of these, or say
  'review the prototype' (or the plan, the research, the BRD) to go over any piece together."
  That opens the normal refine loop for that piece.

## 6. Switching modes

- "Stop at checkpoints", "let me review as we go", "switch to guided": `dc set mode guided`, one line,
  and the next checkpoint waits as usual.
- "Just run it", "autopilot", "do the rest yourself": `dc set mode autopilot`, one line, and carry on.
- "Use the team checkpoints", "normal mode": `dc set mode checkpoints`, one line, and carry on.

## 7. The fast lane: parallel stages and the right model for each

Autopilot runs independent work at the same time, so the build is as quick as it can be without
dropping a check. There is **no time cap** (the team decided its review moments matter more than
the clock; one to two hours is normal). Never skip a stage, cut a skill short or hand-make a
deliverable to save time (`team-checkpoints.md` section 5). `dc timings` shows each stage's
time and the time spent waiting on the team, and `python _tools/scaffold/usage.py` adds tokens and
an estimated cost per stage; give the totals in one line in the handover message.

**Models.** The main session (Opus) keeps the work where judgement or design quality shows to the
client: the vague-brief readings, the plan, the prototype, the demo script and the pitch, and every
fix. The agents carry their own model in their definitions: researchers, solution architects and
QA on Sonnet, the file digester on Haiku. Background stages below run as `general-purpose`
agents with `model: "sonnet"`.

**Starting a background stage.** One Agent call with `run_in_background: true`,
`subagent_type: "general-purpose"`, `model: "sonnet"`, and a prompt that says: the project folder
(absolute path), the plugin folder, "This project is on autopilot; read
<plugin>/skills/build-demo/references/autopilot.md first", "Invoke the Skill
`demo-builder:<skill>` (args: <args>) and follow it to the end, as a background stage: no
messages to the salesperson, no pictures, no browser pane", and "Finish with one line: done or
blocked, and why". Mark the stage first: `dc stage <id> doing --background`. `dc next` then passes
over it and answers `wait` once only handover is left while it runs. When a background agent
reports back, check `dc status`; if it says blocked, handle it as any blocked stage.

**The timeline.**

| when | main session (Opus) | in the background (Sonnet) |
|---|---|---|
| setup, intake | setup; intake (digesters on Haiku) | |
| research | colours and logo while the eight angles run; the board; the readings (4a) | the eight angles |
| research done | plan: brief, gap, direction decisions | **Instant Expert** (`instant-expert`) |
| plan | write the plan; full self-review | solution architects (started as soon as the direction is decided) |
| plan done | prototype; full self-review | |
| verify | probe, motion and language fixes | sheet reading and browser pass (`prototype-qa`) |
| script | write and check the script, then start the briefing; then the pitch (6c) and the Instant Expert alignment (6b) | **For PDX briefing** (`pdx-briefing`) once `04_Demo/presenter-script.json` passes its check |
| from verify done | | **BRD then sizing** (`brd` with args `fast-lane`, see the BRD skill) |
| all done | handover (waits for `dc next` to stop saying `wait`) | |

Rules that keep the parallel run safe:
- Every `dc` write holds the project lock, so parallel stages never lose each other's updates.
- Only one writer per file. The prototype is changed only by the main session (verify fixes) and
  then by the briefing's embed step. The BRD's screenshots wait for the briefing to be done
  (its fast lane waits for that), so they always match the final prototype.
- A background stage never asks a question: it takes the recommended answer and logs it with
  `dc decide`, as section 1 says.
- If the Agent tool cannot run in the background here, run the same stages in the main session in
  the usual order. Nothing else changes.

**What the fast lane removed, and why it is safe.** Per-stage pictures stay, but render in the
background (`card.py --detach`), so they never hold up the next stage. Model self-reviews only on the plan, the
prototype and the pitch (the other pieces have scripted checks and are cross-checked once at
handover). Eye-checks at three screen sizes instead of six (all six are still measured). Research
follow-ups only for the angles the demo is built on. Each researcher has a search budget.

**The final cross-check (handover).** Before the gate, read once, side by side: the plan's "what
they most likely need", the prototype's opening page, the script's opening, the pitch's "What we
think you need" and the BRD's objectives. They must tell the same story with the same names,
numbers and roles. Fix any that disagree in its own stage's way, then run the gate.

## 8. The review panel: four roles while it builds

Four roles look at the demo while it is being built, so it is right before anyone sees it. Their
reviews run in parallel with the build, never one after another, so they add little time.

| role | who plays it | model | when |
|---|---|---|---|
| **Supervisor** | you, the main session | Opus | throughout: holds all the research (company, topic, industry, aesthetic, audience), briefs the others, decides which findings to act on, and double-checks everything at the end |
| **Sales pitcher** | `demo-builder:sales-pitcher` | Opus | the plan, the prototype, the pitch |
| **Designer** | `demo-builder:designer` | Opus | the plan's journeys, the prototype, the pitch |
| **Client** | `demo-builder:client-persona` | Sonnet to build the persona, `model: "opus"` to review | the plan, the prototype, the pitch |

**1. The client persona (during research).** When `brief.presentingTo` in project.json has a name
or a position, start `demo-builder:client-persona` in `profile` mode as a ninth background agent
in the same message as the eight research angles. Give it the name, the position, the company and
its website. It writes `.demo-builder/private/persona.md` and adds the name to
`.demo-builder/private-names.txt`, so the sweep blocks the name from every client deliverable. With
no name or position, skip it; the client reviewer then plays the most senior role in `audience`,
built from the research.

Privacy, always: public professional information only, never a login, nothing personal, no contact
details, no sensitive attributes and no inference about them. The persona is private: it never
appears in the prototype, the pitch, the script, the BRD or any file the client sees. Address the
person by role in client material.

**2. The supervisor's brief (when research is done).** Write `.demo-builder/panel/brief.md`, one
page: who the company is (from `company-profile.md`), what they most likely need (the reading
chosen in 4a and why), the audience and the persona's top three priorities, the brand and palette,
the engagement, and the three things this demo must get right. Every reviewer reads it first.

**3. Panel rounds.** Each round starts all its reviewers in **one** message, in the background,
each with: the project folder, the mode (`review` for the client), the piece to look at with its
paths, and "Return in the format your instructions give, at most 8 findings, within 4 minutes of
work". Save each answer to `.demo-builder/panel/<round>-<role>.md`.

| round | starts | reviewers look at | you, meanwhile |
|---|---|---|---|
| `plan` | when `plan.md` is drafted, before your self-review | `02_Requirements/plan.md`, `interpretation.md`, the hero journeys | do your own self-review of the plan, then merge |
| `prototype` | in the verify stage, with the QA agents, once the 3-size sheets exist | `03_Prototype/qa/sheets/`, the opening page screenshot, the prototype file | fix the probe, motion and language findings |
| `pitch` | when the deck and the film are made (script stage 6c) | the deck's slide text and screenshots, the film's storyboard, the HTML pitch if that was the fallback | the Instant Expert alignment (6b); the briefing runs in the background |

**4. Acting on findings.** You, the supervisor, read all three answers together. Fix every `must`
and every `should` that two reviewers agree on or that the client raised, with the stage's own
method (the splice method for the prototype), and record what you did in
`.demo-builder/panel/log.md`: one line per finding, `fixed`, `kept` (with why) or `later`. Taste
disagreements: the client's view wins on content, the designer's on look and accessibility, the
sales pitcher's on story and order. Never wait more than 5 minutes for a reviewer; a late answer
is folded into the next round or the final check. One round per piece: no review loops.

**5. The supervisor's final double check (handover).** Before the gate: the cross-check in
section 7, then `.demo-builder/panel/log.md` has no `must` left open, the persona's top three
questions each have an answer in the script or the pitch, and `python _tools/qa/sweep.py` is clean
(it also proves the persona's name is in no deliverable). The handover message gives each role's
last score in one line, for example "Panel: sales 9, design 9, client 8 (would sign off)".

**Guided mode.** The same panel runs, and its findings are shown beside each checkpoint as
"What the panel said" before the salesperson gives their own notes.
