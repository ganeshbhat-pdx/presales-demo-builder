# briefing.json: the exact shape

`04_Demo/briefing/briefing.json`, UTF-8, two-space indent. The tools check it
(`embed_briefing.py --check`) and refuse anything they cannot play. A complete worked example
(fictional) is `_tools/briefing/showcase/briefing.json`.

```json
{
  "title": "For PDX: running the Dispatch Hub demo",
  "voice": "en-AU-NatashaNeural",
  "rate": "+6%",
  "pronounce": { "PDX": "P D X", "DG": "D G" },
  "voiceAsked": "2026-10-08",
  "rehearse": "c15",
  "chapters": [
    { "id": "c01", "title": "Welcome",
      "say": ["Sentence one.", "Sentence two."],
      "visual": { "kind": "title", "data": { } } },
    { "id": "c15", "title": "Part 1: why we are here", "part": "p1",
      "say": ["..."], "visual": { "kind": "steps", "data": { "items": [ ] } } }
  ]
}
```

| Field | Rules |
|---|---|
| `title` | Shown in the player header. "For PDX: running the <App> demo". |
| `voice`, `rate` | Optional. Defaults `en-AU-NatashaNeural` and `+6%`. Changing either re-records every sentence. |
| `pronounce` | Written form to spoken form, whole words, case-sensitive. Applies to the recorded voice only; captions keep the written form. With an Instant Expert pack, every jargon term's `tts` goes in here (`"DIFOT": "dif ot"`). Record ids read digit by digit go here too (`"HF-24120": "H F two four one two oh"`). |
| `voiceAsked` | Date the salesperson was asked about the voice (YYYY-MM-DD). Stops the skill asking twice. |
| `rehearse` | Optional, a chapter id: where the end card's "Rehearse the demo chapters" starts. Use the first demo chapter. Without it, the first timeline or screen chapter. |
| `chapters[].id` | Short, starts with a letter (`c01`, `c02`, ...). **Keep ids stable** across edits: recordings are matched by chapter id and sentence position. Inserting a chapter? Give it a new id (`c07b`) rather than renumbering. |
| `chapters[].say` | One or more sentences, each spoken and captioned on its own. Under about 25 words. Sentence `n` (from 0) is recorded as `tts/<id>-<n>.mp3`. |
| `chapters[].part` | Optional: the id of the `04_Demo/presenter-script.json` part this chapter walks (`"p2"`). A demo chapter names its part; two chapters may name the same long part. The player heads it "Demo part 2 of 5, 12 minutes", read from the script, and shows who is signed in from the `role=` in each step's own `hash`, as the prototype's people: "As Dispatcher 1, the Dispatcher", or, for a part that changes person, one avatar per person with the one for the step being talked about in full ("As Team Lead 1, the Team Lead"). Never type the persona. An id the script does not have is an error. |
| `chapters[].visual` | Optional. Without one, the chapter shows its own sentences as a list. |

## What the tools refuse

`embed_briefing.py` (and `--check`) and `check_briefing.py` fail when:

- the briefing runs **under 12 minutes** (recorded clips count at their own length, the rest at
  about 165 words a minute, plus the player's pauses), or
- a part of `04_Demo/presenter-script.json` has **no chapter**: none names it in `part`, and
  none has every deep link of that part's steps. Every demo part needs its own chapter.

- the project is a **new build** (`projectType: "new-build"` in project.json) and the briefing
  uses kept or fixed as a requirement class (a `count` of `class=kept` or `class=fixed`, a card
  labelled Kept or Fixed, or narration that calls something kept or fixed; a line that says
  never to call anything kept or fixed is fine), or
- a new build has no day chapter (a `process` with `today` and `withApp`, below), or its steps,
  hand-offs and waits differ from the brief's "Before and after" line (the same day the
  prototype's opening tells).

They also refuse any shape error below, an em or en dash anywhere, and any name from
`.demo-builder/private-names.txt`. They warn on long sentences, more than 8 items (6 steps, 10
process steps), and on phone-heavy pictures: more than 5 numbers, 6 process steps or 6 terms.

`check_briefing.py` also fails, at seven sizes, when a caption or a heading leaves one word alone
on its last line, a record id (`HF-24123`) breaks at its hyphen, the numbers in one row of number
cards do not start level, a row of chips leaves one chip alone, a lit element leaves the frame (a
handset's too), a pin badge covers the words around its element, a demo chapter's "As ..." chip
names anyone but the people its steps are signed in as, a button's name runs two words together,
the clock moves what sits beside it as it passes 10:00, a handset's close up cuts its lit element,
or a short last row of cards, terms or numbers is not centred under the rows above it. The player
balances captions, headings and chip rows, centres a short last row of a grid and keeps record ids
whole by itself; the script only has to give it the facts.

## Timing: `at`

Every item in a picture appears as the narration reaches it. By default items appear one by one
from the second sentence on, spread over the chapter. To tie an item to a sentence, give it
`"at": <sentence number from 0>`. The heading always shows from the start. The item being talked
about is lit; on a screen the camera moves in on the pin being talked about.

## The ten picture kinds

`title`, `bullets`, `screen`, `roles`, `timeline`, `traps`, `steps` (a demo part), and three
for the industry chapters that draw on the Instant Expert pack: `process`, `jargon` and `kpi`.
Every kind except `title` draws the chapter heading. All kinds accept `"heading"` (defaults to
the chapter title), `"kicker"` (defaults to "Chapter N of M", or "Demo part N of M, X minutes"
on a chapter with a `part`) and most accept a short `"note"` under the picture. Items may carry
`"icon"`, one of: truck box user users clock shield alert check phone chart link doc pin bell
camera calendar flag bolt search route star list monitor chat speaker arrow target lock
building mail cog trend info (others are drawn without one and the check warns).

A picture with three items or fewer gets a large format; four to six fill best. On a phone,
keep to the limits in `outline.md` ("Phone limits").

### `title`
```json
{ "kind": "title", "data": { "kicker": "PhoenixDX internal briefing",
  "heading": "Dispatch Hub, from zero to running the demo",
  "sub": "The client, the rules, the roles and the demo, step by step.",
  "chips": ["The client", "Rules", "Roles", "The run", "Traps"] } }
```
`sub` appears with sentence 1, `chips` with sentence 2. Use for the first and last chapters. The
first one is the cover: the player adds the customer, app and demo day from `project.json`, the
running time, and the play button under the heading. **The last one is the recap**: its
`heading` and first three `chips` become the end card's "Remember" list, beside Open the
prototype, Rehearse the demo chapters, Watch again and Close. Write those chips as three short
reminders ("F5 resets, same person").

### `bullets`
```json
{ "kind": "bullets", "data": { "layout": "rows", "items": [
  { "label": "The driver", "text": "Retire a 2011 desktop app.", "icon": "truck", "at": 1 },
  { "label": "Internal only", "text": "Never say this on screen.", "tone": "warn", "flag": "Internal" },
  { "label": "What wins", "text": "Their own process, a decade newer.", "tone": "hi" },
  "A plain string item is fine too" ] } }
```
- `layout`: `rows` (label beside text; default when items have labels), `checks` (ticked list;
  default for plain strings) or `cards` (grid; set `"cols": 2` or `3`).
- `tone`: `warn` (light red, for traps and internal-only points), `hi` (navy, for the one thing
  to remember). Use sparingly. `flag` (rows): a short tag on the right ("Never in the room").
- **Cards with a scene:** a card may carry `hash` (a real `window.DEMO.scenes` deep link) and
  `where`, the chip's words (default "Where it shows"), for example "See it refused".
- Up to 6 items read well everywhere; 8 still fit a laptop but shrink on a phone.

### `screen`
```json
{ "kind": "screen", "data": { "hash": "#/welcome", "image": "auto",
  "caption": "Their story first, then step inside as the dispatcher.",
  "pins": [ { "selector": ".op-h1", "label": "Their story", "at": 1 },
            { "selector": ".ba", "label": "Before and after", "note": "Let them drag it", "at": 2 } ] } }
```
- `hash`: a deep link from `window.DEMO.scenes` (never guessed). The player shows "Open it in
  the prototype"; it closes the briefing and goes there, and the For PDX button brings the
  briefing back at the same place.
- `image`: `"auto"` captures the screen from the prototype in screenshot mode
  (`04_Demo/briefing/shots/<id>.jpg`, retaken with `embed_briefing.py --capture`), or a path to a
  PNG or JPEG in the project. Leave it out for a live-link card only (smallest file).
- `device`: `"phone"` captures at 390 x 844 and shows a handset frame; default desktop (1440 x 900).
- `pins`: **prefer `selector`**, a CSS selector measured in the prototype when the picture is
  captured (`shots/<id>.pins.json`: the element's box, the box around its words, and the words
  near it), so the pin lands on the element and the camera frames it. Typed `x` and `y` (per cent
  of the picture) are for pictures that are not `"auto"` only. A selector that matches nothing
  visible is reported and that pin left out. `note` adds a second line in the legend.
- **Choose the whole thing** the sentence talks about: the driver's row (`.lane[data-k="lane:D2"]`),
  not a fragment inside it. A wide element whose words fill only part of it (a banner, a row) is
  framed around its words.
- **The camera.** While a sentence names a pin (its `at`), the screen moves in on it (up to 1.8
  times, never so far that the lit element leaves the frame, a handset's narrow screen included),
  dims the rest and rings it. Its numbered badge sits just outside the ring where it covers none
  of the words around it (above, below or beside, measured at capture); where only the number
  fits it shows the number, and where even that would cover words it shows none (the ring, the
  lit legend and the lit step carry it). A sentence with no pin shows the whole screen; nothing
  drifts. A pin named by the chapter's last sentence keeps the camera on it to the end; while
  playing it pulls back in the pause before the next chapter. So: one pin per sentence reads
  best, and pins on the same sentence are framed together.
- Each captured picture adds about 100 to 230 KB; the same screen used twice is embedded once.

### `steps` (one demo part)
```json
{ "kind": "steps", "data": { "heading": "One board, and the rules on it", "items": [
  { "title": "Drag to assign", "do": "Drag HF-24120 onto Driver 6, then point at Undo",
    "say": "Assigning is a drag. HF-24120 onto Driver 6, done.",
    "hash": "#/board?role=dispatcher&scene=assign", "image": "auto",
    "pin": "[data-k=\"blk:HF-24120\"]", "at": 2 },
  { "title": "A double booking refused", "do": "Drop HF-24122 on Driver 3 and read the refusal aloud",
    "say": "HF-24122 overlaps a job Driver 3 already has, so the board refuses it and says why.",
    "hash": "#/board?role=dispatcher&scene=conflict", "image": "auto", "pin": ".notice", "at": 3 } ] } }
```
- Each step needs `do` (what to click or point at, under about 12 words). `title` names the
  step; `say` is a short quote of the presenter script's own line for that step.
- `hash` adds a See it button that opens the step's scene.
- `image: "auto"` on a step captures that step's own screen (`shots/<id>-s<n>.jpg`); `pin` is a
  selector on it (use the scene's `look` selector from the prototype's `SCENES`). The screen
  beside the steps changes to each step's picture as the narration reaches it, and the camera
  frames its pin. A step without a picture uses the chapter's: `hash` and `"image": "auto"` on
  `data`, with the steps' pins measured on it.
- `device: "phone"` on `data` takes every picture of the chapter at phone size in a handset frame
  (for a part the presenter runs at phone size). On a laptop, a big monitor or an upright tablet
  the handset gets a **close up** beside it: the lit element whole, at about real size, joined to
  the phone by a soft funnel, with the steps under it (before anything is lit it shows the
  screen's first pin, unringed). A phone stage has no room for it and shows the handset alone.
  Give every phone step a `pin` on the element that proves the point (a card, a banner, a
  button row), not on a whole screen: the close up is only as good as the pin.
- Who is signed in comes from each step's `hash` (`role=lead`): a part that signs in as the
  Dispatcher and then as the Team Lead shows both people, in order, and lights the one for the
  step being talked about. Give every step its real deep link and the chip is right by itself.
- Without any picture, the steps show in full: what to click beside what to say.
- On a laptop the screen sits beside the step names and the step being talked about shows in
  full below them; on an upright tablet or a phone the screen runs across the top with numbered
  dots and the current step's card under it.
- Up to 6 steps. Write one sentence per step and give each step that sentence's `at`.

### `roles`
Cards (default):
```json
{ "kind": "roles", "data": { "roles": [
  { "id": "dispatcher", "name": "Dispatcher", "does": "Plans the day. Drags jobs onto drivers.",
    "can": ["Assign", "Reassign"], "at": 1 } ],
  "note": "Roles come from the discovery notes. Personas are invented." } }
```
Or a matrix, when `columns` is given (`marks` is one 1 or 0 per column):
```json
{ "kind": "roles", "data": { "columns": ["Assign", "Approve", "Confirm", "Reports"], "roles": [
  { "id": "lead", "name": "Team Lead", "marks": [1, 1, 0, 1] } ] } }
```
**Give each role its `id`** (the prototype's role id). The embed fills `persona`, `initials` and
the avatar colour from the prototype's `ROLES`, so the avatars match its person switcher; do not
type personas (any typed persona is replaced, and the embed says so). `check_briefing.py` warns
when a role or persona is not one of `window.DEMO.roles`. `cols` sets the card grid.

### `timeline`
```json
{ "kind": "timeline", "data": { "items": [
  { "time": "4:00", "title": "A dispatcher plans the day", "detail": "Drag, a refusal, the approval. 12 min",
    "hash": "#/board?role=dispatcher&scene=today" } ],
  "note": "Same order, minutes and links as the run sheet." } }
```
The minute-by-minute run, and the "If time is short" cut. `time` is text ("5:00", "5 to 15") or
a number of minutes. An item with `hash` gets a small "Open" button. Seven or more items flow
into two columns.

### `traps`
```json
{ "kind": "traps", "data": { "items": [
  { "if": "The board looks empty", "then": "You are signed in as the wrong role. Switch to the dispatcher." } ] } }
```
Same `if` and `then` shape as `recovery` in `presenter-script.json`, so recovery lines copy
straight across.

### `process`
```json
{ "kind": "process", "data": { "steps": [
  { "title": "Bookings close", "who": "Customer", "detail": "Tomorrow's jobs arrive by 3 pm." },
  { "title": "Assign jobs to drivers", "who": "Dispatcher", "pain": "Two dispatchers book the same driver.",
    "hash": "#/board?role=dispatcher&scene=conflict", "at": 2 },
  { "title": "Run sheets out", "who": "Driver", "icon": "truck" } ],
  "branch": { "title": "Over 10 hours", "from": 1, "detail": "Goes to the Team Lead to approve.",
              "hash": "#/approvals?role=lead&scene=overtime" } } }
```
A process drawn as numbered nodes with arrows (running down the stage on a tablet or a phone).
Each step needs a `title`; `who` (the role or system doing it), `detail`, `pain` (where it goes
wrong, drawn in red, a short phrase), `hash` (a "See it" button), `illustrative` (true: an
"Illustrative" tag, for general practice that is not the customer's own) and `tone` are
optional. `branch` is one optional side path (an exception or an approval) hanging off step
`from` (0-based); it shows only on a process of six steps or fewer. Up to 6 steps on a briefing
that must read on a phone (10 at most). Use it for "The processes that matter" and, with the
value chain as its steps, "The industry in five minutes".

**A new build's day** (`today` and `withApp` instead of `steps`): the chapter "Their day today,
and with <App>". Two lanes side by side (on a phone, one at a time under a switch that shows both
tallies), one row a step: its title, who does it, a red mark where the work changes hands, and
under it where it waits and what goes wrong. Each lane's tally (steps, hand-offs, waits) is
counted from its rows and counts up; under the app's lane, what got shorter ("3 fewer steps").
The app's steps each open their scene.
```json
{ "kind": "process", "data": { "heading": "Referral to first appointment",
  "today": { "label": "How it runs today", "steps": [
    { "title": "Referral arrives by fax, email or message", "who": "Referrer", "handoff": true,
      "wait": "Until the inbox is opened", "waitIllustrative": true, "pain": "Three channels, one inbox", "at": 2 },
    { "title": "Typed again into the record system", "who": "Intake Officer", "pain": "Typed in twice", "at": 2 } ] },
  "withApp": { "label": "With Shorelink", "steps": [
    { "title": "One queue, whatever the channel", "who": "Referrer", "handoff": true,
      "hash": "#/referrals?role=intake&scene=queue", "at": 5 } ] },
  "note": "The steps are theirs; the waits marked Illustrative are our understanding, to confirm in the room." } }
```
Copy the rows from the two tables in `02_Requirements/brief.md` section 2 ("How the work is done
today", "The day with <App>"), one row each, in order: `handoff` true where the Hand-off cell says
yes, `wait` for every Wait cell that is not "none" (a short phrase), `illustrative` or
`waitIllustrative` where the Basis says so, `pain` from "What goes wrong" (a short phrase; on a
crowded stage the player drops it, then `who` and the note, before it shrinks the words), and the scene link
as `hash`. Shorten the titles to fit one line, never the count: the tools refuse a day whose
steps, hand-offs or waits differ from the brief's "Before and after" line.

### `jargon`
```json
{ "kind": "jargon", "data": { "terms": [
  { "term": "Con note", "means": "The consignment note: the paperwork that travels with the freight.",
    "say": "con note", "example": "Every job has a con note number.", "not": "An invoice", "at": 1 } ] } }
```
A grid of word cards. `term` and `means` are required; `say` (how to say it, shown beside a
speaker icon), `example` (the term used in a sentence) and `not` (do not confuse with) are
optional. A term without `say` takes its spoken form from `pronounce` when the briefing is
embedded; a `say` that is only the term's letters ("P O D" for POD) is not shown. Up to 6 terms
reads well. `cols` sets the grid.

### `kpi`
```json
{ "kind": "kpi", "data": { "items": [
  { "label": "Things they asked for", "count": "requirements", "icon": "list" },
  { "label": "Brand new", "count": "requirements.class=new", "of": "requirements" },
  { "label": "Typical on-time rate", "value": 94, "suffix": "%", "illustrative": true,
    "note": "Across the industry; contract targets vary" } ] } }
```
Number tiles that count up. Every number is counted or has a basis, never typed bare:
- `count` counts a list in `02_Requirements/reqs.json` when the briefing is embedded: one of
  requirements, roles, rules, integrations, decisions, areas, workPackages, nonFunctional,
  optionally filtered (`requirements.class=new`, `decisions.answer=null&phase=1`). Never with
  `value`. For a new build it can also count the day from `brief.md`'s two tables:
  `day.today.steps`, `day.today.handoffs`, `day.today.waits`, `day.app.steps`,
  `day.app.handoffs`, `day.app.waits` (source "Counted from brief.md").
- otherwise `value` (a number) with a `source` (plain words) or `"illustrative": true`.
- optional: `prefix`, `suffix`, `decimals`, `note`, `delta` with `trend` (`up` or `down`),
  `bar` (0 to 1, or `of`: a count spec that turns the number into a share), `spark` (a list of
  two or more numbers), `tone`, `icon`.
- A value steps its type down until it fits its card. Four numbers show two by two on a tablet
  or a phone; five show the first across the top on a phone. Keep to 4 or 5. Give every card an
  `icon` or none: when only some have one, the others keep the icon's room so the numbers in a
  row start level, which leaves a gap.
- Narration numbers are still typed by hand: keep the sentence and the card in step.

## What the tools add when embedding

The prototype's data slot holds `{ "v": 1, "title", "chapters", "audio", "images", "customer",
"app", "demoDate", "brand", "people", "rehearse" }`; `people` is the prototype's roles (name,
persona, initials, avatar colour) for the "As ..." chips. `audio` maps `<chapterId>-<n>` to the base64 MP3,
its length in seconds and the start time of each caption word. `images` holds any picture used
more than once (referred to as `@<n>`). Before embedding: `kpi` items with `count` get their
counted `value` (and `of` its bar); `jargon` terms without `say` take it from `pronounce`;
roles take the prototype's persona, initials and avatar colour; pins and step pins with a
`selector` take the measured box; a chapter with `part` gets its part number, minutes and
signed-in role from the presenter script. Sentences without a current recording (changed
text, no consent) are played with captions paced at about 165 words a minute. `tts_gen.py`
records only sentences whose words changed; a sentence that moved (to another place in its
chapter, or another chapter) takes the recording it already has, so nothing is sent again. There is no
browser read-aloud: the voice is the recorded neural voice or none. You never edit the
embedded copy; edit `briefing.json` and embed again.
