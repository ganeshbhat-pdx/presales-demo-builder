# `04_Demo/presenter-script.json`: the one source for the script and the run-sheet

DESIGN.md section 9 defines the shape. This page adds the field rules the builder enforces
and the optional fields it understands: `title`, `look`, `short`, `viewport`, `target` and
`live` on a step, `cutMinutes` and `viewport` on a part, and a top-level `roles` list.
Anything else is ignored with a warning.

## Shape

```json
{
  "title": "Dispatch Hub demo",
  "minutes": 45,
  "cut": { "minutes": 15, "parts": ["p1", "p2", "p6"] },
  "before": ["Open the prototype from the **Open the prototype** button on the run-sheet ..."],
  "parts": [
    { "id": "p1", "title": "The opening", "role": null, "minutes": 5, "cutMinutes": 2,
      "steps": [
        { "title": "What you are looking at",
          "do": "Leave the opening page up while you talk.",
          "at": "#/welcome",
          "say": ["This is a working prototype of Dispatch Hub, prepared by PhoenixDX ...",
                  "All the data on screen is invented ..."],
          "note": "If someone asks what it is built in, it is a hand-built prototype." }
      ] },
    { "id": "p2", "title": "Dispatcher", "role": "dispatcher", "minutes": 10, "cutMinutes": 7,
      "steps": [
        { "title": "Today on one screen", "do": "Open the board as the dispatcher.",
          "at": "#/board?role=dispatcher&scene=today", "target": ".lanes", "say": ["..."] },
        { "title": "Drag to assign", "do": "Drag HF-24120 onto Ruby Chen.",
          "at": "#/board?role=dispatcher&scene=assign", "live": true,
          "target": "[data-k=\"job:HF-24120\"], [data-k=\"blk:HF-24120\"]",
          "look": "HF-24120 now sits on Ruby Chen's day, with Undo one press away.", "say": ["..."] },
        { "title": "Dangerous goods", "do": "Select HF-24121.", "short": false,
          "at": "#/board?role=dispatcher&scene=dg", "say": ["..."] }
      ] },
    { "id": "p3", "title": "On the road", "role": "driver", "minutes": 7, "viewport": "phone",
      "steps": [ { "title": "The day on a phone", "do": "Point at the next stop.",
                   "at": "#/myjobs?role=driver&scene=today", "target": ".stop.next", "say": ["..."] } ] }
  ],
  "questions": [{ "q": "Is this our data?", "a": "No. It is invented sample data ..." }],
  "recovery":  [{ "if": "A drag does not drop", "then": "Press `F` on the run-sheet (Do it for me). The prototype shows the result." }]
}
```

## Fields

| Field | Rule |
|---|---|
| `title` | Required. What the run-sheet and Demo Script are called, e.g. "<App> demo". |
| `minutes` | Required. Full length. The part `minutes` must add up to it exactly. |
| `cut` | Optional short version. `parts`: ids of the parts it keeps, in order. `minutes`: its length. The kept parts' `cutMinutes` (or `minutes` when a part has none) must add up to it exactly. |
| `before` | Before-you-start checklist, one action per item. |
| `parts[].id` | Required, unique, short (`p1`, `p2` ...). |
| `parts[].title` | Required. For a role part, the role's name ("Dispatcher"); the run-sheet adds "signed in as <persona>". Keep it under about 30 characters: it labels the run order ribbon on two lines. |
| `parts[].role` | A role id from the prototype (`--dump-demo`), or `null` for the opening and the close. |
| `parts[].minutes` | Required, above 0. |
| `parts[].cutMinutes` | Optional: the part's minutes in the short version. Only on parts the short version keeps. |
| `parts[].viewport` | Optional, `"phone"` or `"desktop"`: the default for every step in the part (a step's own `viewport` wins). Use `"phone"` for a role that works on a phone. |
| `steps[].title` | Optional but recommended: four to eight words, what the room is about to see. |
| `steps[].do` | The click or gesture that puts the screen in the state the SAY lines talk about. One sentence or two. |
| `steps[].say` | List of lines, one spoken paragraph each, usually one to three. A step needs at least one SAY line or a DO line. |
| `steps[].at` | Optional deep link into the prototype, starting `#/`. Use a scene's `hash` from `--dump-demo` when one fits, else `#/<screen>?role=<role>`; `#/welcome` (or `#/`) is the opening page. Never add `shot=1` (that is for screenshots). A link that signs in as someone other than the part's person is called out as a change of person. |
| `steps[].note` | Optional, for the presenter only: a trap, an open question to raise, a fact to have ready. |
| `steps[].look` | Optional "On screen: look for" line: what the room should notice once the DO is done. Left out, the run-sheet uses the notes of the scene the link replays. Write it when the scene notes are vague or presenter-ish. |
| `steps[].short` | Optional, `false` leaves the step out of the short version (only in a part the short version keeps; a kept part must keep at least one step). |
| `steps[].viewport` | Optional, `"phone"` or `"desktop"`. `"phone"`: the step's picture is taken at 390 x 844 and shown in a phone frame on the stage, in Next up, on the sheet, in the full-size view and in the print. |
| `steps[].target` | Optional CSS selector in the prototype: where the DO points (the button to click, the card to drag, the message to read out). The builder checks it matches something visible on the step's own screen (an error if not), draws a ring round it on the picture, and passes it to the prototype window, where it pulses when the run-sheet can reach that window (both served from the same place, such as the project's preview server). A comma list is fine: for a live step, name the thing before and after the move, e.g. `[data-k="job:HF-24120"], [data-k="blk:HF-24120"]`. Take selectors from the prototype's own markup (`data-k` keys, class names); never a long generated path. |
| `steps[].live` | Optional, `true` when the presenter does the DO live in the prototype (a drag, a click, a photo) and `at` is the result. Needs `at`. Drive mode then leaves the prototype where it is on Next (and pulses the target), the stage marks the DO "Live", and **Do it for me** (`F`, also the aside button and the Recover panel) opens `at` to show the result when the live move fails. Recover also offers **Start this step again**, which reloads the screen before the DO. |
| `questions[]` | `q` and `a`, both required. Write `q` as the customer would ask it, without quote marks. |
| `recovery[]` | `if` and `then`, both required. |
| `roles` | Optional `[{ "id", "name", "persona" }]`. Only needed when the prototype cannot be opened; the builder otherwise reads roles from the prototype, then from `reqs.json`. |

## Text rules

- The only markup allowed in any text: `**bold**` for on-screen labels and buttons, and
  `` `F5` `` for keys. No other Markdown, no HTML, no links.
- No line breaks inside a string. Split long SAY text into separate lines in the list.
- No em dashes or en dashes (the builder refuses them, including their HTML entities and escape codes).
- `before` and `recovery` appear in both the run-sheet and the Demo Script, so write them to
  read right in both: "the run-sheet", never "this run-sheet" or "this document".
- Every SAY line, DO line, Note and `look` must also appear, word for word, in the Demo
  Script, and the other way round. The builder checks both directions.
- A phone step's DO describes what the presenter does on the shared screen. The prototype
  shows a phone role as a phone at desktop width, so never ask for browser device tools.

## How the run-sheet uses it

- **Stage** (the presenter's own screen, one step at a time): crumbs (part, who is signed in,
  "Step n of N"; they wrap rather than cut, and from 1280 wide the part name is left to the
  ribbon and the rail), the title, the DO as a card (with a "Live" line on live steps), "On screen:
  look for", the SAY large, the Note ("For you only"), and an aside with the picture of the
  screen the step lands on (ringed where the DO points, a phone frame for a phone screen),
  its requirement chips and the timing. A fit pass keeps all of it above the dock with no
  page scroll at 1024 x 768 and up: tighter spacing, then a smaller SAY, then compact close
  chips, a shorter picture, smaller decision cards; big type (`B`) steps down a pixel at a
  time when even that does not fit (the top bar and the dock keep the normal size). Below
  900 px wide the aside sits under the step. On a big screen with room, a strip of the part's
  steps as pictures sits under SAY, one click to any of them, and the picture of the screen
  grows. The rail marks a phone step with a "Phone" chip (once on the part when every step of
  it is a phone screen).
- **Before you start**: the checklist, one Start button, who you sign in as (each person once,
  in order), the build checks, and the demo at a glance: on screens with room a storyboard of
  every step's picture in run order under the checklist, otherwise a 14-picture filmstrip in the
  side column; one click to go there. A build without the browser says "Not checked" for the
  links, never "0 of N".
- **The close** (the last part): a "How to close" kicker, four one-line close moves to tick,
  the time left in the plan, and the open decisions from `reqs.json` to pick answers from.
- **The finish**: time per part drawn as plan against actual bars, "Agreed next step" (what,
  owner as a role, when), their answers, "What they asked", and **Copy follow-up note** (plain
  text with all of it). The clock stops when the finish opens.
- **The clock**: elapsed against the plan, pace (ahead, on plan, behind), and the step's
  planned window. Every figure is whole seconds floored once, so they always agree. Running
  more than two minutes late in the full version, a nudge states what switching would do
  ("Switch now: skip Parts 3 and 4, finish at 27:23 of 35:00, not 42:58"), and only when the
  switch leaves something out or saves two minutes. Switching to the short version part-way
  through re-plans from the clock: the time used so far counts as planned (each finished part
  at what it took), every kept step from here keeps its short-version length, so the part plans
  on the rail, the finish bars and the follow-up note always add up to the re-planned total.
  The note and the finish also state the short version's own length. Switching back and forth
  on the same step within a minute keeps the first re-plan, so the promised finish never creeps.
- **Links**: every link opens the prototype file next to the run-sheet in one named window
  (`dc-demo`), so each click drives the same window. Each open changes the link so the screen
  always replays from its scene: `&replay=<n>` added to the fragment replays it in the open page,
  and **Rebuild this screen** (Recover) changes `?r=<token>` before it to reload the file from
  scratch. The prototype ignores both, and `&focus=<selector>` (a step's target).
- **Keys**: arrows, Space, Page Up and Page Down (presentation clickers) move between steps;
  1 to 9 jump to a part; Enter opens the current step in the prototype; F is Do it for me;
  Z shows the picture full size; T starts and pauses the clock; S switches full and short;
  D makes Next also move the prototype; B makes the type bigger; 0, Q and R jump to the
  checklist, likely questions and recovery; Home and End go to the first and last step.
- Place, clock, ticks, answers, notes and the agreed next step survive a refresh (per
  browser, on that machine only). On screens above 1920 wide everything scales with the width.
- **One live tab**: a second tab of the same run-sheet follows the first (same place and
  clock, a banner says so) and changes nothing, so time is never counted twice; "Use this tab
  instead" hands over, and it takes over by itself when the first tab closes.
- **Sheet** and print: every step on one page with its picture (phone frame and ring
  included), the change-of-person, Live and Phone markers; printing (the Print button or
  Ctrl+P) gives an A4 copy of the version on screen, with each part heading kept with its
  first step.
