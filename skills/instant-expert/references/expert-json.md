# `04_Demo/expert/expert.json`

The single source for the Instant Expert. `build_expert.py` turns it into the page
(`<Customer> <App> - Instant Expert.html`), `expert.md` and `summary.json`;
`check_expert.py` and the builder validate it with the same rules (`_tools/expert/expertlib.py`),
so a file the builder accepts is a file the checker accepts.

A complete, real example: the Harbourline Freight test project used to build this component
(road freight dispatch). Every message the tools print names the item the way you would ("Jargon
4 (POD) has no source ...") and says what to do.

## Rules that apply to every field

- **Facts carry their basis.** Any object marked "fact" below needs `"sourceIds": ["S3", ...]`
  (ids from `sources`), or `"illustrative": true` with an optional short `"note"` saying why
  ("General industry practice; rates vary by carrier"). Both together are allowed (part sourced,
  part general). The page shows a source chip that jumps to the source, or an amber
  "Illustrative" chip; `expert.md` shows `[S3]` or `(illustrative)`.
- **Nothing stays unverified.** Researchers flag doubtful items with `"unverified": true`. Before
  building, find a source or replace the flag with `"illustrative": true` and a `"note"`. Any
  `unverified` key anywhere fails the check.
- **People by role only.** "the head of operations", never a name; no email addresses or phone
  numbers. Names in `.demo-builder/private-names.txt` and honorific plus name ("Ms Smith") fail.
- **No em or en dashes**, in any form: the character itself, its escape code or its HTML entity. Use a comma, a colon or "to"
  for ranges ("90 to 98 per cent"). Australian English. Hyphens in words are fine.
- **Dates** are `YYYY-MM-DD`, `YYYY-MM` or `YYYY`; the page shows them as `1 July 2026`,
  `August 2025`, `2025`.
- **Ids** (`p1`, `s3`, `vc2`, lane ids) are lowercase letters, digits and hyphens, unique in
  their list. Source ids are `S1`, `S2`, ...
- **Deep links** are prototype hashes like `#/board?role=dispatcher&scene=conflict`, taken from
  `python _tools/expert/build_expert.py --scenes` (never invented). Before a prototype exists,
  leave them `null` and the bridge empty.
- **Competitors are genericised, no cost or price framing, no headcounts, no claims about what
  the customer's current systems cannot do.** Industry economics ("how it makes money") is
  allowed; it is about their industry, never about our price.

## Top level

| field | type | rule |
|---|---|---|
| `schema` | `1` | required |
| `customer` | text | the customer's name, as in `project.json` (a mismatch is a warning) |
| `preparedAt` | `YYYY-MM-DD` | the research date |
| `research` | `"web"` or `"offline"` | `"web"` needs at least one source with a url; `"offline"` means web research was off (sources are the customer's files; general knowledge is illustrative) |
| `customer60` | object | section 1 |
| `industry` | object | section 2 |
| `processes` | list, 3 to 6 | section 3 |
| `jargon` | list, 8 to 40 (aim for 15 to 30) | section 4 |
| `kpis` | list, 3 to 8 | section 5 |
| `theirWorld` | object | section 6 |
| `insider` | object | section 7 |
| `bridge` | list, 0 to 10 | section 8 (empty until the prototype exists) |
| `tough` | list, 4 to 14 | section 9 |
| `quiz` | list, 10 to 15 | section 10 |
| `cheatSheet` | object | section 11 |
| `sources` | list, 1 to 60 | everything cited |

## 1. `customer60`: the customer in 60 seconds

```json
"customer60": {
  "oneLiner": { "text": "Harbourline Freight moves freight by road for business customers. ...", "sourceIds": ["S1"] },
  "whatTheyDo": [ { "text": "...", "sourceIds": ["S1", "S2"] } ],
  "scale":      [ { "text": "Every vehicle reports its position every 60 seconds.", "sourceIds": ["S1"] } ],
  "whyNow":     [ { "text": "...", "sourceIds": ["S6", "S7"] } ],
  "wantFromUs": [ { "text": "Success means tomorrow planned in under 15 minutes ...", "sourceIds": ["S1"] } ]
}
```

All five are facts. `oneLiner` (one or two sentences) is the big quote and the hero subtitle.
`whatTheyDo` 1 to 4, `scale` 1 to 3 (describe scale in words, never headcounts; an empty list
is a warning), `whyNow` 1 to 4, `wantFromUs` 1 to 4 (from their own files: pains, wants,
success measures).

## 2. `industry`: the industry in 5 minutes

```json
"industry": {
  "name": "Road freight and dispatch",
  "summary": { "text": "Road freight moves goods between businesses by truck ...", "sourceIds": ["S8"] },
  "makesMoney": [ { "text": "Carriers charge per consignment by weight or cubic size ...", "illustrative": true, "note": "General industry practice" } ],
  "valueChain": [ { "id": "vc1", "name": "Book", "what": "The customer books a pick-up ...", "watch": "Late or incomplete bookings ...", "illustrative": true } ],
  "forces":     [ { "name": "A safety duty on the whole chain", "effect": "...", "sourceIds": ["S4"] } ],
  "regulation": [ { "name": "Chain of Responsibility", "short": "CoR", "what": "...", "forUs": "...", "sourceIds": ["S4"] } ],
  "trends":     [ { "name": "Digital proof of delivery", "what": "...", "horizon": "now", "illustrative": true } ]
}
```

- `name`: short; it completes the hero line "Walk in sounding like you have spent years in
  <name>" and the heading "The industry in 5 minutes: <name>".
- `summary` (fact): two or three sentences, with one sourced number if you have one.
- `makesMoney` (facts, 2 to 5): revenue model, levies, what drives margin. Industry economics only.
- `valueChain` (facts, 3 to 7; 4 to 6 reads best): drawn as chevrons. `name` under 28 characters,
  `what` one sentence, `watch` (optional) where it goes wrong, shown in red.
- `forces` (facts, 2 to 6): what is pushing on the industry now.
- `regulation` (facts, 1 to 6): `short` is the badge (an acronym up to 8 characters; optional),
  `what` the rule in plain words, `forUs` what it means for the demo and what not to claim.
- `trends` (facts, 2 to 6): `horizon` is `now`, `next` (next two years) or `watch`.

## 3. `processes`: core processes (3 to 6)

```json
{ "id": "p1", "name": "Plan tomorrow",
  "summary": "Every afternoon the dispatch desk turns tomorrow's bookings into runs ...",
  "trigger": "Tomorrow's bookings close at the cut-off",
  "outcome": "Every job is on a run and every driver has a run sheet",
  "sourceIds": ["S1", "S3"],
  "lanes": [ { "id": "customer", "name": "Customer" }, { "id": "dispatcher", "name": "Dispatcher" } ],
  "steps": [
    { "id": "s3", "name": "Assign jobs to drivers", "actor": "dispatcher",
      "whatGoesWrong": "Two dispatchers edit the roster at once and the same driver is booked twice.",
      "whoFeelsIt": "Drivers sent two ways at once, and customers whose freight is late.",
      "prototypeScene": "#/board?role=dispatcher&scene=assign" } ] }
```

- The process is a fact (sourceIds or illustrative). A step may carry its own `sourceIds` or
  `illustrative`; otherwise it inherits the process's basis.
- `lanes` (2 to 6): the swimlanes, in display order, each a role or a system. Names under 22
  characters. Use the customer's role names from `reqs.json` when they exist.
- `steps` (3 to 8, in order): `name` under 44 characters (it sits in a diagram box), `actor` is
  a lane id. `whatGoesWrong` and `whoFeelsIt` are text or `null` (a step that runs smoothly);
  at least one step per process should say what goes wrong. `prototypeScene` is a deep link or
  `null`.
- The page draws a swimlane diagram per process (a numbered stepper on phones). Clicking a
  step shows what goes wrong, who feels it, and "See it in the prototype", which opens the
  prototype at that scene in the named window `dc-demo` (the run-sheet uses the same window).
- Bridge rows and the cheat sheet refer to steps as `"<process id>.<step id>"`, e.g. `"p1.s3"`.

## 4. `jargon`: the jargon decoder and flashcards

```json
{ "term": "DIFOT", "plain": "Delivered in full, on time: the share of deliveries that arrive complete ...",
  "sentence": "DIFOT is the number their customers judge them on.",
  "notToConfuse": "OTIF (on time, in full) is the same idea with the words swapped.",
  "pronounce": "DIF-ot", "tts": "dif ot", "category": "Measures", "illustrative": true }
```

- Fact. `term`, `plain` and `sentence` are required; the sentence should use the term the way
  their staff would (a warning if it does not contain it).
- `notToConfuse`, `pronounce`, `tts`, `category`: text or `null`/absent.
  - `pronounce` is the guide a person reads ("DIF-ot", "TORT-liner", "P O D, or pod").
  - `tts` is how the narrator voice should say it, for the For PDX briefing's `pronounce` map
    (`"DIFOT": "dif ot"`, `"HVNL": "H V N L"`). `expert.md` lists every term with either.
  - `category` groups terms for the filter chips (for example Paperwork, Operations, Rules,
    Vehicles, Measures). Keep to five or six categories.
- Terms are unique (case-insensitive). Mark a term you are not sure the customer uses as
  illustrative with a note.

## 5. `kpis`: measures that matter (3 to 8)

```json
{ "name": "DIFOT (delivered in full, on time)",
  "definition": "The share of deliveries that arrive complete and inside the agreed window.",
  "typicalRange": "90 to 98 per cent", "rangeSource": null, "illustrative": true,
  "note": "Indicative range; contract targets vary by customer",
  "better": "higher", "gauge": { "min": 80, "max": 100, "low": 90, "high": 98, "unit": "%" },
  "howPrototypeMoves": "Clashes are blocked before they reach a driver ...",
  "scene": "#/dashboard?role=ops&scene=week" }
```

- `typicalRange` is text. Its basis is `rangeSource` (one source id) or `"illustrative": true`.
  Never present an unsourced benchmark as fact. The customer's own targets (from their files)
  are sourced to that file.
- `better`: `"higher"` or `"lower"` (optional). `gauge` (optional): numbers with
  `min <= low <= high <= max`; drawn as a bar with the range highlighted. `unit` is appended to
  the labels (`"%"`, `" min"`, `""`).
- `howPrototypeMoves`: one sentence; `scene` (optional) adds a "Show it" button.
- `sourceIds` (optional) can cite the definition.

## 6. `theirWorld`

```json
"theirWorld": {
  "facts":           [ { "text": "Completed jobs go to the finance system every night.", "date": "2026-10", "sourceIds": ["S1"] } ],
  "strategySignals": [ { "text": "...", "date": "2025-08", "sourceIds": ["S9"] } ],
  "systems":         [ { "name": "Telematics", "role": "Vehicle position every 60 seconds", "direction": "in", "sourceIds": ["S1"] } ],
  "news":            [ { "date": "2026-08-01", "headline": "...", "whyItMatters": "...", "sourceIds": ["S6"] } ]
}
```

- `facts` (facts, 1 to 10): each needs a `date` (when it was true or published; for facts from
  the customer's files, the month the files were given).
- `strategySignals` (facts, up to 6; empty is a warning): what their leadership says publicly,
  plans, priorities. `date` optional.
- `systems` (facts, up to 8): the systems landscape from the inputs and reqs.json
  integrations. `direction` as seen from the new app: `in` (feeds the app), `out` (fed by the
  app), `both`, `replace` (the app replaces it), `none` (alongside). Drawn as a hub map; on
  phones as a list. Name only systems the customer named; never claim what they cannot do.
- `news` (facts, up to 10; empty is a warning): dated public news about the customer or, when
  there is none, about their industry or regulator. `whyItMatters` is one sentence for the
  presenter. The page merges facts and news into one timeline, newest first.

## 7. `insider`

```json
"insider": {
  "use":     [ { "say": "Jobs, runs and con notes", "why": "That is how dispatch talks ..." } ],
  "avoid":   [ { "say": "Orders", "instead": "Jobs, or consignments", "why": "Orders is retail and warehouse language." } ],
  "askThem": [ { "q": "What time is your booking cut-off, and how many jobs arrive after it?", "why": "..." } ]
}
```

Advice, not facts (no sources needed). `use` 3 to 8, `avoid` 2 to 8, `askThem` 3 to 8. Good
`askThem` questions come from the open decisions in `reqs.json` and the gaps in research.

## 8. `bridge`: the demo bridge (after the prototype exists)

```json
{ "pain": "Two dispatchers book the same driver at once", "processStep": "p1.s3",
  "scene": "#/board?role=dispatcher&scene=conflict",
  "say": "Two of you can plan at once now. If a job would overlap, the board refuses it and says why ..." }
```

`pain` in their words (from the inputs), `processStep` a real `"<process>.<step>"`, `scene` a
prototype scene, `say` the line for the room (no platform claims, no estimates, coming-later
items called options). The check warns when a prototype exists and the bridge is empty.

## 9. `tough`

```json
{ "q": "How long will this take, and what will it cost?",
  "a": "We do not estimate in the room. The requirements document sizes each part ...",
  "tag": "Objection" }
```

4 to 14. `tag` optional (`Question`, `Objection`); `sourceIds` optional when the answer states
a fact. Always include: is this our data, is this the real system, how long and how much
(answer: the requirements document sizes it), and the questions this customer will ask.

## 10. `quiz` (10 to 15)

```json
{ "q": "Under standard hours, what is the most a solo heavy vehicle driver may work in any 24 hours?",
  "options": ["10 hours", "12 hours", "14 hours", "16 hours"],
  "answer": "12 hours",
  "why": "Standard hours allow at most 12 hours of work in any 24 ..." }
```

- 3 to 5 distinct options; `answer` is the exact text of the right option (a 0-based position
  also works, but text cannot drift when options are reordered); `why` is shown after answering.
- Mix: about a third jargon, a third the customer's own world (their pains, rules, success
  measures), a third industry and safe behaviour in the room ("what is the safest thing to say
  about compliance?"). Wrong options should be plausible, never silly.

## 11. `cheatSheet` (prints on one A4 page)

```json
"cheatSheet": {
  "headline": "Harbourline plans freight across two disconnected tools. They want one live board ...",
  "openWith": "You told us two things hurt most: double bookings and paper proof of delivery. ...",
  "remember": ["Their words: jobs, runs, con notes, POD. Not orders or shipments.", "..."],
  "numbers":  [ { "value": "12 h", "label": "Most work in any 24 hours under standard hours", "sourceIds": ["S3"] },
                { "value": "90 to 98%", "label": "A typical DIFOT range", "illustrative": true } ],
  "words": ["Con note", "POD", "Run", "DIFOT"],
  "ask":   ["Does the 10-hour limit include breaks?"],
  "avoid": ["Promising compliance", "Estimates, prices or timeframes"]
}
```

`remember` 2 to 4, `numbers` up to 6 (facts), `words` 4 to 12 exact jargon terms, `ask` 1 to
4, `avoid` 1 to 4; keep each line under 150 characters. The sheet also lists every process
as one line of step names. The check prints it and fails if it is not exactly one A4 page.

## `sources`

```json
{ "id": "S3", "title": "Work and rest hours: standard hours", "publisher": "National Heavy Vehicle Regulator",
  "url": "https://www.nhvr.gov.au/...", "date": "2026-07-01", "accessed": "2026-10-08" }
{ "id": "S1", "title": "Discovery call notes", "publisher": "The customer (discovery call)",
  "file": "00_Inputs/Discovery notes.md" }
```

- Web source: `url` (http or https), `accessed` (`YYYY-MM-DD`, required), `date` of
  publication when known. Customer file: `file` (project-relative path), no url.
- Titles without em or en dashes (replace them with a colon).
- Number once across the file. A source nothing cites is a warning.

## What the build writes besides the page

- `04_Demo/expert/expert.md`: the same content as plain sourced text, in section order, plus
  "Pronunciation map (for the narrator)" and Sources. The For PDX briefing draws its "The
  industry in five minutes" and "Words you will hear" chapters from it (or from expert.json),
  and the demo script draws jargon and Q&A from it.
- `04_Demo/expert/summary.json`: `builtAt`, `file`, `storageKey`, `counts` (processes, steps,
  jargon, kpis, tough, quiz, bridge, sources, facts, sourced), `research`, `preparedAt`,
  `prototypeLinked`. The Demo Studio reads it.

## Readiness (kept in the presenter's browser)

The page keeps progress in `localStorage` under `summary.json`'s `storageKey`
(`dc-expert:v1:<customer-app-slug>`), as JSON:
`{ "v": 1, "visited": [section ids], "known": [lower-case terms], "learning": [...],
"quizBest": 0-100 or null, "quizLast", "quizAttempts", "readiness": 0-100, "updatedAt" }`.
Readiness = 20% sections explored + 30% words known + 50% best quiz score. Every storage call
is wrapped, so the page still works when storage is blocked (progress then lasts one visit).
A page served from the same origin (the Demo Studio through the project's preview server)
can read the same key.
