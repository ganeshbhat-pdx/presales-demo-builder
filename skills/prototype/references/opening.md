# The opening page

The first thing the customer sees, before anyone signs in. Its job: show that this was built
from THEIR material and THEIR words, and how each piece became something on screen. It is a
short scrolling story with motion (a before / after wipe, numbers counting up, a job moving
through its day, sections revealing as you scroll), not a table and not a login form. A
presenter who has told it before skips it with "Step inside".

Everything on it comes from `DATA.opening` in the `data` region, and its shape follows
`DATA.projectType` (copied from project.json): a **modernisation** tells what you gave us, what
you told us, how a record moves, before and after (the old screen against the live app, and the
race), and kept / fixed / new; a **new build** tells what you told us, the day in the life today,
the day in the life with the app, and what is new (see "New builds" below).

```js
opening: {
  headline: "Your dispatch board.", headline2: "Rebuilt from what you told us.",
  rolesFrom: "your discovery notes",          // "The four roles from ..." on Step inside
  lede: "...one or two sentences, may contain <b>bold</b>...",
  proof: ["three short", "promises the app", "visibly keeps"],
  gave:  [{ kind, art, file, name, note, took, parts: [["Roles", ["...", "..."]], ...] }],
  told:  [{ q, src, did, scene, frame, verbatim }],
  kept:  [{ was, wasNote, src, line, lineFile, now, nowNote, scene, frame }],   // same shape for fixed and new
  fixed: [...],
  new:   [{ ..., phase: 2, ai: true }],                         // later phase and AI rows get a chip
  legacy: { shot, file, illustrative, label, newLabel, caption },
  journey: { title, thing, job, driver, before: { label, illustrative, steps }, after: { label, steps }, source },
  flow: { job, short, title, sub, again, stages: [{ id, label, icon, who, also, alsoWhat, when, count, rules, what, scene, frame }] },
  stats: [{ from, n, label, pre, dp, suf }]
}
```

## Where each part comes from

| Part | Source | Rule |
|---|---|---|
| `gave` | the files in `00_Inputs/` (via `01_Research/input-digests.md`) | one card per thing the customer supplied (group 15 screenshots into one card). `file` names it in 00_Inputs: a file name or glob, or a list (`"screens/*.png"`); `check_proto.py` fails a card whose file is not there and warns about inputs with no card. `kind` is a short label (Notes, Spec, Screens, Sheet, Video, Email, Code, Data); `art` picks the drawing: notes, screens, sheet, video, mail, code, data. `took` says what we took from it, in one sentence. `parts` (optional) lists what we took, grouped (`[label, [items]]`): with one or two sources the section shows the source large beside these lists, and every count is a list's length |
| `told` | meeting notes, emails, recordings, the brief | close paraphrases of their material, shown without quote marks and tagged "paraphrased" beside `src` ("Discovery notes", "Briefing, 23 September 2026"). Set `verbatim: true` only for words a person actually said or wrote: those get real quote marks. `did` is what the app does about it, and it must be true in the app. `scene` and `frame` name the still the story shows for it |
| `kept` / `fixed` / `new` | `02_Requirements/reqs.json` `class`, with the gap analysis | one row per requirement that matters in the demo (all of them when there are 15 or fewer). `was` describes how it works today from their own material; `line` is the line in their material it comes from (shown in the old idiom under it, with `lineFile` or the first `gave` file as its label), so the "Today" card is never a half-empty box; `now` is the same moment in the new app; `scene` and `frame` give the row its still. A new build has no `kept` or `fixed` (empty arrays) |
| `phase`, `ai` | the requirement's `phase` and whether it is an AI idea | the row shows "Phase n option" or "AI, phase n option" |
| `legacy` | real screenshots of the current system | see below |
| `journey` | an everyday task done the old way, against the app's own rules | `before.steps` are `[place, step]`. When the customer did not describe the steps themselves, set `before.illustrative: true` and say so in `source` ("Illustrative steps, drawn from your notes, to confirm with your dispatchers"): the race then carries an "Illustrative, to confirm" tag. Steps and places are counted, never typed |
| `flow` | the domain's lifecycle (the notes, the Instant Expert's processes) | see below. `short` names the section, its nav button and its story beat ("How a job moves"); `title` and `sub` (a string or a function) head it; `again` labels the replay button |
| `stats` | computed | see below |

`src` on a trace row names the customer's document and the place, the way they would find it
("Discovery notes, rule 1", "Home screen screenshot", "Order email"). Never a requirement id.

## How a job moves (`flow`)

One record's life, the equivalent of the customer's own process picture, shown as section
`op-flow` and as the story's third beat. Each stage names who acts (`who`, a role id, or
`null` for the system; `also` for a second role that decides there, with `alsoWhat`), `when`
(a function of the followed record, so its times are read from the seed), `count` (a key whose
live count of today's records comes from the store: the sample uses waiting, assigned, picked,
delivered, notified, finance), the `rules` that fire there (ids in `DATA.rules`, each with a
`short` name; the id shows only as a small tag beside the plain words), `what` happens, and the
`scene` and `frame` its still shows. The page plays the record through its stages once when the
section comes into view; each stage is a tab that shows its detail and still. In the story the
story's clock moves it, so pause and scrub work.

## New builds (`projectType: "new-build"`)

There is no old screen to show. The opening runs, in this order: **What you told us** (the `told`
quotes, with the `gave` files as a source line under them), **The day in the life today**
(`journey.before` drawn as a process: one lane per person, a card per step, a dashed accent arrow
at each hand-off, a clock at each wait, what goes wrong in the bad colour, an "Illustrative" chip on
every illustrative step or wait), **The day in the life with <App>** (`journey.after` in the same
lanes, each step a button that opens its scene as the person who does it; `DATA.existingSystem`, if
set, as a dashed connected node that "stays as it is"), then the counts side by side (steps,
hand-offs, waits, each a count-up), **What is new** and Step inside. No screenshot wipe, no race,
and nothing anywhere says kept or fixed. The hero shows the live app alone, framed on the first
role's home.

Steps are `[who, step, extras]`; the extras are optional, so a modernisation's two-element steps
keep working:

```js
journey: {
  title: "Referral to first appointment", thing: "referral",
  source: "Steps from your discovery workshop; the waits are our estimate",
  before: { label: "How it runs today", steps: [
    ["Referrer", "Referral arrives by fax, email or secure message",
      { short: "Into the shared inbox", handoff: true, wait: "until someone opens the shared inbox",
        waitIllustrative: true, wrong: "Three channels, one inbox; referrals wait unread" }],
    ["Intake Officer", "Re-key the referral into the client record system", { short: "Typed in again", wrong: "Typed in twice" }]
  ] },
  after: { label: "With Shorelink", steps: [
    ["Referrer", "The referral lands in one queue, whatever the channel",
      { short: "One queue", handoff: true, scene: "#/referrals?role=intake&scene=queue" }]
  ] }
}
```

`handoff`, `wait` (words) and `wrong` come from the brief's "How the work is done today" table;
`illustrative` (the step) or `waitIllustrative` (its wait) from its Basis column; `scene` (a deep
link or `screen.scene`) and `toSystem` (the step that hands over to the existing product) for the
day with the app; `short` is a two to four word label the story uses when the full step would
make a beat too long to read. Steps, hand-offs (steps with `handoff`) and waits (steps with
`wait`) are the arrays' own counts, never typed, and `check_proto.py` holds them to the brief's
"Before and after" line. Stats for a new build come from the same arrays:
`{ from: "Your discovery workshop", pre: () => `${J.before.steps.length} to `, n: () => J.after.steps.length, label: "steps from a referral to a first visit" }`.
The story for a new build: what you told us, the day today, the day with the app, the numbers,
the people inside; each beat holds for its own reading time.

## Step inside

One card per role: a still of that person's own picture (`ROLES[].pic`), their day in one line
counted from the data (`ROLES[].glance()`) captioned over it, who they are, what their job is and
what they may do. The whole card signs in. This is the last section, so it carries the most
visual weight: four different worlds before anyone signs in.

## Numbers band

Six figures across a dark band from the customer's world, each counted up on reveal, each
with its source in a chip under it. The number sits on top, its label below, the source chip
at the bottom, so the numbers line up whatever the sources say. Every value is a function, so
it can never drift from the data:

```js
stats: [
  { from: "Fictional seed, today", n: () => S.jobs.length, label: () => `jobs across ${S.drivers.length} drivers on today's board` },
  { from: "Illustrative, to confirm", pre: () => `${J.before.steps.length} to `, n: () => J.after.steps.length, label: "steps to put one job on a driver" },
  { from: "Fictional seed, last 7 days", n: () => weekStats().rate, dp: 1, suf: "%", label: "of last week's deliveries on time" }
]
```

`label` and `pre` may be functions; `dp` and `suf` format the number. Allowed sources for `n`:
`DATA`, `ROLES`, `SCREENS`, `SCENES`, the store `S` and its helpers (`weekStats()`). Name the
source plainly: "Fictional seed" (with the period it covers) for sample data, "Illustrative, to
confirm" for anything not from their material, "Counted from job records" for a count of the
store. A total from the requirement register may be shown only if it is copied into `DATA`
from `counts.json` with `from: "Your requirement list"` (never typed from memory). Prefer
figures from their world (jobs, drivers, refusals, on-time rate) to counts of our own work.
Keep it to four to six stats; the grid adapts to the count.

## Legacy screenshots (modernisation only)

Use the customer's real screenshots, never a redraw. Pick the one screen their team knows best
(usually the home or main working screen), then:

```
python _tools/prototype/embed_shot.py "00_Inputs/_extracted/<folder>/<file>.png" --id legacy-home --label "<System> home screen"
```

and set `legacy: { shot: "legacy-home", file: "<file in 00_Inputs>", label: "<System>, <year>",
newLabel: DATA.app, caption: "Left: <b><System> today</b>, from the screenshot you sent." }`.
The hero then shows their screen on the left and the live new app on the right, with a
draggable divider that wipes across once on load and comes to rest on the new side's lane
column edge (the live board is framed so its left edge sits on that line, and fades out at
the right and bottom edges where the day carries on). Crop out real people's names and data
first if the screenshot shows any (Pillow, saved as a new file in `03_Prototype/src/`), and say
so in the caption ("names removed"). The first real screenshot embedded removes the starter's
sample.

With no screenshot in 00_Inputs, either set `legacy: { shot: null }` (the hero shows the live
app on its own, captioned as the live prototype) or keep a picture of the old system marked
`illustrative: true`, with a label and caption that say so ("DispatchPro, illustrated";
"illustrated from your notes until we see the real screen"). `check_proto.py` fails an old side
with neither a `file` in 00_Inputs nor `illustrative`, and an illustrative one whose caption
claims a screenshot was sent. (While the sources are still exactly the starter's sample, straight
after `--init`, these are warnings, so early splices are not refused; any edit makes them failures.)

## Never on the opening page

- Internal PDX documents, plans, estimates or codenames; requirement ids; scope or decision talk.
  (A rule's id may sit as a small tag beside its plain words on the lifecycle.)
- Presenter wording ("click here", "now show them..."); prices, days, headcounts.
- Claims about what the customer's current systems cannot do. Describe what happens today
  from their own material, plainly ("Checked by eye against the roster"), not a judgement.
- Material the customer did not give, or words in quote marks they did not say.
- Competitors by name; real people's names; the customer's logo.
- Any platform claim: it was "Prepared by PhoenixDX", built as a prototype, nothing more.

## Check it

- `check_proto.py` passes the provenance check: every `gave` card is a file in 00_Inputs, and
  the hero's old side is either a file there or marked illustrative.
- Every `told` line can be found in a source; only `verbatim` lines carry quote marks.
- Every `did` and every `now` is something the app visibly does (or a marked later chip).
- At 1366x768 the hero (headline, lede, buttons, before / after) is visible without scrolling,
  and the new side shows labelled jobs with no word cut at the divider.
- Screenshot each section with `#/welcome?at=op-gave&shot=1` (also `op-told`, `op-flow`,
  `op-journey`, `op-trace`, `op-sign`; on a new build `op-today` and `op-withapp`) and each story
  beat with `#/welcome?story=1&beat=<n>&shot=1`, at 1366, 1440, 1920, 768 and 375 wide, and read
  them: no still cuts a line of text at its top edge, no block in a still is drawn empty, every
  beat's pictures fill the room.
- `python _tools/qa/check_motion.py --gate` passes: every beat holds for its words.
