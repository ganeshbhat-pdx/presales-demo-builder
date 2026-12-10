# Direction rounds: asking the salesperson

The salesperson is not technical. They know the customer, the room and the stakes; ask them about
those, never about files or formats.

## Format (AskUserQuestion)

- At most **4 questions per call**, each with **2 to 4 options**. "Other" is added automatically; never
  add your own.
- `question`: plain words, ends with a question mark.
- `header`: up to 12 characters (`Roles`, `Hero moment`, `Later items`, `Length`).
- Option `label`: 1 to 5 words. The recommended option goes **first** and ends with " (Recommended)".
- Option `description`: the **consequence** of picking it, in one sentence: what the demo will do or
  not do, what the audience will see.
- `multiSelect: true` only when several answers can be true together (roles to show, hero journeys).
- Option `preview`: a small monospace sketch shown beside the option (under 12 lines and 44
  characters, ASCII only, no em or en dashes, values from the files). Use it for the role each
  option shows, the demo timeline for each length, and a tiny wireframe for a layout choice.
  Patterns: `../../build-demo/references/visual-moments.md` ("Checkpoints").
- Before each call, write 3 to 8 plain lines: the verdict first, then a small table. All numbers from
  `counts.json` (and, for a new build, the day tables in `brief.md` section 2). A small text figure of
  the demo order helps when asking about length.
- The project type changes two questions (below): a modernisation asks for the hero moment; a new build
  asks which day the demo should tell, and checks that today's day looks right. Never ask a new build
  about old screens: it has none.
- The kind of engagement is asked first, on its own (below), and changes question 3 of round 1: an
  Agentic OutSystems or AI-first engagement asks how the AI appears, because the AI is in this
  release.

## Before round 1: what kind of engagement (one question)

Intake worked out the kind of engagement from their files (`engagement` in
`.demo-builder/project.json`: type, label, likely stack, confidence, evidence) without confirming
it. Confirm it now, before round 1, because it shapes the AI question in round 1 and the Solution
Blueprint. One AskUserQuestion, header `Engagement`, question "What would we build <App> on?
Their files point to <label>." (with no evidence: "What would we build <App> on?"):

- First option: the inferred type, label ending " (Recommended)", its `preview` the evidence from
  project.json (the "Engagement" sketch in `../../build-demo/references/visual-moments.md`: up to
  four pieces, each file and place with a short paraphrase, then the confidence; under 12 lines and
  44 characters). With no type inferred, recommend the most likely for this kind of app, preview
  "Nothing in their files says; my best guess".
- Then the three most likely of the others, each with its consequence:

| label | description (the consequence) |
|---|---|
| OutSystems Developer Cloud | "PhoenixDX's default: fully managed cloud, web and phone apps on one platform; every screen maps to ODC building blocks." |
| OutSystems 11 | "For a customer already on OutSystems 11, or one that must host it themselves; maps to OutSystems 11 modules and its architecture layers." |
| Agentic OutSystems | "AI agents, models and tools built on OutSystems Developer Cloud; the demo shows what the agents do, honestly marked, and the blueprint designs each agent and where a person approves its work." |
| AI-first | "The agents, the model, the tools and their knowledge come first; the blueprint designs the agent architecture, model choice, tools and connections, retrieval, evaluation and guardrails." |

"Other" (always added) covers another platform or "not decided": type id `other`, and its name goes
in the stack. Record the answer at once (`dc` is `python _tools/scaffold/dc.py`):

```
dc set engagement.type <outsystems-odc | outsystems-o11 | outsystems-agentic | ai-first | other>
dc set engagement.stack '["<the likely stack for this customer>", "..."]'
dc set engagement.confirmed true
```

The type line and the stack line only when the answer differs from what intake wrote (a new type
needs a new stack); the confirm line always (it stamps the date). Then a row in `plan.md` "Direction
agreed" ("What we would build it on", their answer, the date) and `dc feedback "Engagement: <their
words>"` when they corrected the inferred type.

## Before round 1: the summary

```
The plan is ready for your direction. They asked for 11 things: 9 we can show now, 2 are for later.

| What they asked for | How many |
|---|---|
| Kept from today's system | 2 |
| Fixed | 2 |
| New | 7 |
| Questions still open for the customer | 2 |

Roles in their documents: Dispatcher, Team Lead, Driver, Operations Manager.
Four quick choices and I can lock the plan.
```

A new build has nothing kept or fixed; show the day instead:

```
The plan is ready for your direction. They asked for 17 things: 14 we can show now, 3 are for later.

| | Today | With Shorelink |
|---|---|---|
| Steps to get a referral to a first visit | 8 | 5 |
| Hand-offs | 3 | 3 |
| Waits | 3 | 1 |

Roles in their documents: Client, Intake Officer, Clinician, Service Manager.
3 questions are still open for the customer. Four quick choices and I can lock the plan.
```

## Round 1 (always)

Adapt the options to the project; these are patterns, not fixed text.

**1. Roles to show** (`multiSelect: true`, header `Roles`)
"Which roles should the audience see the app as?"
- One option per role when there are 4 or fewer; the description says what the audience sees as that
  role ("Plans tomorrow's jobs on the board and sees conflicts blocked").
- More than 4 roles: offer groups, recommended first: "The 3 who do the work (Recommended)", "All 6
  roles", "Only Dispatcher and Driver". The description names the roles and says what happens to the
  others ("Built, but not walked through in the demo").

**2. Hero moment** (`multiSelect: true`, header `Hero moment`)
"Which moment should the demo be built around? Pick one or two."
- 2 to 4 candidates drawn from the customer's success criteria and biggest pains, best fit first.
  When the Instant Expert pack exists, each candidate is a step of one of its core processes
  where things go wrong today, said in the industry's words.
  Description: what the audience sees and which of their own goals it proves ("Plans tomorrow in
  minutes with zero double bookings: their own success measure").
  Preview: the journey as a line of steps, the hero step marked
  (`Bookings close > Plan runs > [Assign] > Run sheets`).

**2, for a new build. The day the demo tells** (header `The day`)
"Which day should the demo tell? It opens on how this runs today, then the same day with the app."
- 2 to 4 of the Instant Expert's core processes (or the days their own files describe), best fit
  first: the one that ends on their success measure. Label with the process in their words
  ("Referral to first visit"). Description: what the audience sees and the goal it proves ("A
  referral becomes a booked visit in one contact: their first success measure").
- Preview: the day today against the day with the app, counted from the brief's two tables (or, for a
  process not yet in the brief, from the pack's steps), the step that hurts most in brackets:
  ```
  Referral to first appointment
  Today      8 steps  3 hand-offs  3 waits
  Shorelink  5 steps  3 hand-offs  1 wait
  Inbox > Re-key > Triage > Waitlist
   > [Phone tag] > Diary > SMS > Visit
  ```
  The chosen day becomes the brief's "How the work is done today" and the first hero journey.

**3. Later phases and AI** (header `Later items`)
"How should ideas for later phases and AI appear?"
- "Marked chips where they fit (Recommended)": "They see what is coming without mistaking it for this
  release."
- "One look ahead at the end": "Screens stay clean; later ideas appear only in the closing minute."
- "Leave them out": "The demo shows this release only; later ideas live in the requirements document."
Never offer a working later-phase or AI feature: later phases appear only as marked chips.

**3, for an Agentic OutSystems or AI-first engagement. How the AI appears** (header `The AI`)
The AI is what they asked for, so it is in this release, shown honestly.
"How should the AI show in the demo?"
- "Scripted and marked (Recommended)": "Each agent's suggestion is written from the demo's own data,
  marked Illustrative on screen, and a person approves before anything changes; nothing calls a real
  model."
- "Only where a person approves": "The AI appears only at the approval moments of the hero journey;
  the rest of the app is shown without it."
- "As marked chips only": "The AI appears as chips where it would live; the demo shows the screens
  around it."
Later-phase AI ideas we bring are still chips. Never offer a live model: the prototype is offline.

**4. Length and order** (header `Length`)
"How long is the demo slot?"
- "35 minutes, 15 minute cut (Recommended)": "Opening story, the hero moment, then each role; the short
  cut keeps the opening and the hero moment."
- "45 minutes": "Room for every role in depth and 15 minutes of questions."
- "20 minutes": "Opening story and the hero moment only; other roles are offered on request."
If `demoDate` is set, say the date (DD Month YYYY) in the lines before the call.

## Round 2 (only when needed)

For contradictions and open questions that change **what gets built**. One question per item, at most
four; the rest stay open decisions for the BRD.

**New build: is this how their day runs today?** (header `Their day`) Ask whenever any step of the
day today is illustrative. The salesperson knows the customer; this is where a guessed step gets caught
before it reaches the opening page.
"Is this how their day runs today? Steps marked * are our best understanding, not from their files."
- "Looks right (Recommended)": "The opening shows this day, with the * steps marked illustrative."
- "Close, one step is off": "Tell me which; I change it and keep it marked illustrative."
- "Not sure, ask them": "The opening shows this day with the * steps marked, and the steps go to the customer as a question."
- Preview on the first option, the day today as numbered steps:
  ```
  1 Referral arrives (3 channels)
  2 Re-key into client records
  3 Triage: Category 1, 2 or 3
  4 Waitlist spreadsheet   wait*
  5 Phone tag, 2 to 3 calls wait*
  6 Book into the diary
  7 SMS reminder by hand
  8 First visit, or a DNA
  * illustrative
  ```

"Their notes say drivers need a DG licence check, but the call summary says it is handled by the depot.
Which should the demo follow?"
- "Follow the notes (Recommended)": "Drivers without a licence are greyed out for those jobs."
- "Follow the call summary": "No licence check in the app; we note the depot handles it."
- "Ask them, show ours meanwhile": "Built on our recommendation and listed as an open question."

## A third round

Only to follow up an "Other" answer that needs a choice. Never more than three rounds before the
go-ahead.

## The go-ahead

Show the final plan in under 12 lines first:

```
Here is the plan.
| | |
|---|---|
| Built around | Planning tomorrow with zero double bookings |
| Roles shown | Dispatcher, Team Lead, Driver |
| Length | 35 minutes (15 minute cut) |
| Coming later, shown as marked chips | Route suggestions, late delivery warnings |
| Still to ask the customer | 2 questions |
```

Then one question (header `Go ahead?`): "Go ahead with this plan?"
- "Yes, build it (Recommended)": "I lock the plan, work out how we would build it, then build the
  clickable prototype."
- "Change something first": "Tell me what to change; I update the plan and ask again."
- "Not yet": "I stop here. Press Continue when you are ready."
The refine loop asks this for you (`../../refine/references/plan.md`); ask it yourself only when the
refine skill is not available.

## Recording answers

| Answer about | Goes to |
|---|---|
| What kind of engagement, what we would build it on | `dc set engagement.*` and `engagement.confirmed true` (above); a row in `plan.md` Direction agreed |
| Roles to show, hero moment or the day the demo tells, chips, how the AI appears, length and order | `plan.md` only (Direction agreed, Hero journeys, Demo length and order, Roles shown, Later phases and AI), then `brief.md` sections 2, 5 and 7 |
| "Is this how their day runs today?" (new build) | `plan.md` Direction agreed; the brief's day today table (a corrected step stays illustrative unless a customer file states it); "Not sure, ask them" adds a decision asking the customer to confirm their day |
| A requirement or scope question (a contradiction, an open question) | `reqs.json` decisions: `answer`, `owner` ("PhoenixDX presales" unless the customer answered), `date` `YYYY-MM-DD`; update the requirements it changes; also a row in `plan.md` |
| A correction or a "never do that" | `python _tools/scaffold/dc.py feedback "<their words>"` straight away |
| The go-ahead | `plan.md`: `**Status:** Approved <DD Month YYYY>` and a row in Direction agreed |

Dates in `plan.md` and `brief.md` are DD Month YYYY; dates inside `reqs.json` are `YYYY-MM-DD`. After
recording, run `python _tools/plan/reqs_check.py` and `python _tools/plan/docs_check.py`.
