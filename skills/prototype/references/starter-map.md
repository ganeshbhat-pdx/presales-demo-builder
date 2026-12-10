# The starter: map, contract and patterns

The starter (`_tools/prototype/starter.html`) is a complete app shell populated with a
fictional freight domain (Harbourline Freight, "Dispatch Hub": roles dispatcher, lead, driver,
ops; screens welcome, board, approvals, myjobs, stop, job, dashboard, exceptions). Every role has
at least two screens of its own work. Every mechanism the customer's prototype needs already
works in it. Keep the engine; replace the sample.

`python _tools/prototype/splice.py --list` prints the regions with line numbers.

## Regions

| Region | Keep or replace | Holds |
|---|---|---|
| `tokens` (CSS) | set with `tokens.py` | colours, fonts, radii. Change only through `tokens.py` |
| `base` (CSS) | keep | reset, type, `.btn` `.chip` `.card` `.eyebrow` `.empty` |
| `shell` (CSS) | keep | top bar, rail, lens strip, credit line, toasts, dialogs, palette, sign-in overlay, guide, phone |
| `opening` (CSS) | keep | the provenance page, the lifecycle (`.fl`), the race (`.jr`), the story |
| `screens-css` (CSS) | replace | styles for the customer's screens (the sample's board, approvals, Team week `.tw-*`, dashboard) |
| `responsive` (CSS) | adjust | container queries for the app (in rem), media queries for the opening, height queries last |
| `version` (JS) | `splice.py --stamp` | `DEMO_VERSION` |
| `data` (JS) | replace | `DATA`: customer, app, `projectType`, `existingSystem`, `today`, `nowMin`, `seed`, `sso`, `limits`, `opening`, `rules`, the domain seed, `requests`, `history`, `map` |
| `roles` (JS) | replace | `ROLES`, `ROLE_NAV`, `CAN`, `NEED`, `CAN_LABEL`, `LENS` |
| `screens` (JS) | replace | `SCREENS` registry: `{id, title, roles, render}` |
| `engine` (JS) | keep | everything generic (below) |
| `store` (JS) | replace | `buildStore()`, queries, rule checks, `weekStats()` |
| `actions` (JS) | replace | every state-changing handler, `paletteActions()`, `paletteSearch(q)`, the AI preview's `lateRisk()` |
| `renderers` (JS) | keep shell and opening, replace screens | `shellHTML`, `openingHTML`, `flowHTML`, `raceHTML`, the story, `routeMapHTML`, `screenX()` per screen, `DIALOGS` |
| `scenes` (JS) | replace | `SCENES`, `asRole()` |
| `boot` (JS) | keep | `window.DEMO`, the `data-demo-*` attributes and start-up |

Slots filled by other tools (keep each element and its type exactly):
`script#dc-legacy` (JSON list of `{id, src, w, h, label}`, written by `embed_shot.py`),
`style#dc-briefing-css`, `script#dc-briefing-data` (JSON, `null` when empty),
`script#dc-briefing-js` (written by the briefing stage). Never mention these slots in an HTML
comment with tag syntax: tools find them by tag text. When the briefing data slot is not
`null`, boot adds `html.dc-has-briefing`, which keeps the bottom-left corner clear for the
briefing's own launcher; keep anything new out of that corner too.

## Runtime contract (read by QA, screenshots, the run-sheet and the briefing)

```js
window.DEMO = {
  ready,       // true after the first render settles
  version,     // DEMO_VERSION, mirrors project.json prototype.version
  roles:   [{ id, name, persona, home }],
  screens: [{ id, title, roles }],
  scenes:  [{ id: "<screen>.<scene>", title, hash, role, notes }],
  go(hash)     // navigate; Promise resolved after render
};
```

Deep links: `#/<screen>?role=<role>&scene=<scene>&id=<record>&shot=1`.
- `role` signs in as that role's persona. A link's role wins over a scene's default role.
- `scene` rebuilds the store from the seed, resets the screen switches (`resetToggles()`: board
  filter, AI preview, dashboard day) and then runs the scene with its renders held back, so the
  same link always shows the same picture, even after a reload that restored a toggle.
- `id` opens a record screen. `shot=1` adds `html.dc-shot`: no motion, presenter-only items
  (class `presenter`) hidden, toasts stay on screen. The briefing launcher must check
  `document.documentElement.classList.contains("dc-shot")`.
- `#/welcome?at=op-gave` scrolls to an opening section (`op-gave`, `op-told`, `op-flow`,
  `op-journey`, `op-trace`, `op-sign`); with `shot=1` the page starts at that section instead,
  because a headless capture ignores scroll position.
- A scene may carry its own `hash` instead of `#/<screen>?role=&scene=`: the story is
  `{screen: "welcome", id: "story", hash: "#/welcome?story=1"}`, and `#/welcome?story=1&beat=3`
  opens it at a beat.
- A link without a role uses the session's person; a screen the role cannot see goes to its home.

The `<html>` element carries `data-demo-ready`, `data-demo-errors`, `data-demo-route`,
`data-demo-role`, `data-demo-scene`, `data-demo-scenes` (space-separated hashes),
`data-demo-version`, `data-demo-type` (`new-build` or `modernisation`, from `DATA.projectType`),
and what the opening claims as the customer's material, for `check_proto.py`: `data-demo-gave`
(`[{name, kind, file}]`), `data-demo-legacy` (`{shot, file, illustrative, caption}`) and
`data-demo-journey` (`{type, illustrative, source, before, after}`, where each side is
`{steps, handoffs, waits, illustrative, scenes}` counted from the journey arrays). On a new build
`check_proto.py` holds those counts to the brief's "Before and after" line, and fails any visible
kept or fixed label, any illustrative step without its mark and any step of the day with the app
whose scene does not exist.

## Engine (generic; use, do not rewrite)

| Need | Use |
|---|---|
| Deterministic numbers | `rngFrom(DATA.seed)` gives `r()`, `r.int(a,b)`, `r.pick(arr)`, `r.real(a,b)`. A separate stream (`rngFrom(DATA.seed+13)`) keeps one part of the seed from shifting another |
| Dates (UTC only) | `isoAdd`, `dow`, `fmtDate` (DD Month YYYY), `fmtDay`, `fmtShort`, `hm(min)`, `when(min)`, `toMin("hh:mm")`, `fmtH(hours)` |
| Text | `esc()` on every interpolated value, `plural(n,"job")`, `inWords(n)`, `cap()`, `listAnd()` |
| Icons | `icon(name, size)`: board check truck chart search chev x ok no warn info clock camera pin arrow undo shield user logout refresh bell doc spark route box hourglass compass map link. Add paths to `ICON_PATHS`; stroke icons only |
| Rendering | screens return HTML strings; `render()` patches the DOM with a keyed morph. Give list items `data-k="<kind>:<id>"`; add `data-flip` to anything that should glide when it moves (the board's lanes do) |
| Roles | `can(action)` in render, `guard(action)` as the first line of every handler (shows `NEED[action]` and returns false), `canSee(screen)`, `me()` |
| Undo | `remember(label, jobId)` snapshots the store just before a change and returns the undo entry; pass it to `toastUndo(msg, u)`. `u` may instead be a function that reverses the change (it re-checks its guard). Ctrl Z, the top bar, the palette and every toast's Undo share one stack; only the person who made a change can undo it, and undoing an older change takes back the later ones too. A toast leaves when its change is undone, by any of those routes |
| Feedback | `toast(msg, "good"\|"bad")` (floating toasts sit under the page's header row, never over its tools; on a phone they sit in the page), `announce(msg)` for screen readers, `flashEl(selector)` |
| Dialogs | add a builder to `DIALOGS`, open with `openDialog({kind, ...})`; `dlgShell(title, body, footer, wide)`; focus, Tab trap and Esc are handled. Dialogs sit outside `.app`, so style them for a phone with `@media`, not `@container` |
| Palette (Ctrl K) | screens come from `ROLE_NAV`; add `paletteActions()` and `paletteSearch(q)` (records, their jobs, and what this role can do with them) in `actions`, guarded like everything else |
| Navigation | `nav(screen, {id})`, links via `hashFor(screen, UI.role, {id})`, `switchRole(role)` (the world card says what changed), `signOut()`, `resetDemo()` |
| Numbers that animate | `<span data-count="42" data-count-key="unique">42</span>` (`data-dp`, `data-suf` for decimals and %). Always render the final value as text too |
| Entry motion | class `stagger` on list items |
| Labels that may not fit | class `fit` on a label inside a fixed-size box (with `data-short` for a shorter form, and `data-bare` to let it drop its icon as a last try): measured in layout pixels, so a label inside a scaled preview fits exactly as it does at full size; hidden when it would clip, full text stays in `title`. A box whose first label cannot show at all gets `nolabel`, and stills and the race leave such a block out rather than draw it empty (no blank blocks anywhere) |
| Live stills | `previewHTML(w, h, o)` (the first role's home) and `sceneStillHTML("screen.scene", o)` draw any screen on a fresh copy of the seed. `o.frame` is the element to frame on, `o.fit` `"w"` (width) or `"c"` (contain), `o.max` and `o.min` bound the zoom, `o.edge` puts the frame's left edge at that fraction of the box (the hero uses it so the new side starts on the lane column edge; `data-at` reports where it landed). Sizes are given at a 15 px root font and grow with it, so a still lays out the same on every screen. A frame far narrower than the still frames its container instead, and the top edge never starts halfway through a line of text: it lifts to the top of that line, again and again, until it runs clear (a still never cuts a title in half). `lazyStill(el)` draws one into an element with `data-scene` and `data-frame` the first time it is needed |
| Refresh | the hash keeps screen and person; add deliberate UI choices (tabs, filters) to `UI_KEYS`; never record ids |
| The phone | at 1024 px and wider the driver's screens render inside a 390 x 844 phone (sized in rem) on a backdrop; `phoneFrame()` decides |
| The board by keyboard | on the board, `J` and `K` step through the waiting jobs (`boardStep`), `Enter` gives the chosen one to the best driver who can take it (`boardAssignTop`, the same `checkAssign` as a drag, so an over-limit pick becomes a request), `Esc` lets it go. `boardPicks(job)` ranks the drivers; the notice says who Enter would choose. Scene `board.keys` |
| Motion | tokens in `base`: `--dur-micro` 160 ms (hover, press), `--dur-ui` 240 ms (panels, toasts, tabs), `--dur-move` 420 ms (glides, route changes), `--dur-story` 700 ms (story pieces, rings, drawing a line), `--ease-out` for arrivals and `--ease-move` for moves. Nothing under 120 ms or over 900 ms; count-ups (`data-count`) run 1000 ms. Write new motion with the tokens, never a literal duration; `python _tools/qa/check_motion.py --gate` must pass |
| The guide | off by default, never under `&shot=1`. Walks `SCENES` role by role; each step replays its scene. A scene's `look` (a selector list) is ringed, and the first time a step shows, the page scrolls so every ringed element is in view under the top bar (or the first one, when they cannot all fit). `lookText` says what to look for, in product words. An open guide follows the page: a scene link moves it to that moment. On a wide screen the guide follows the app in the tab order; on a narrow one it sits in the page flow above the app and comes first; the skip link is always first |

## Data shapes the sample uses (replace the values, keep the shapes)

- `DATA.projectType` (`"modernisation"` or `"new-build"`, copied from project.json) chooses the
  opening and the story (see `opening.md`); `DATA.existingSystem` (new build only, optional) names
  a product they keep, drawn as a connected system that "stays as it is", never redrawn.
- The clock: the demo runs at the pinned minute `DATA.nowMin`. `tick()` returns it, so every
  event, request and photo made during the demo is stamped with that minute and agrees with the
  board's now line and the Team week's "Today so far"; events keep their order by when they were
  added.
- `DATA.requests`: requests raised earlier on the demo day, so a deciding role never lands on
  an empty list: `{id, job, driver, by, at, status, decidedAt, to, reason}` with status
  `pending`, `approved`, `declined` or `given` (to `to`, someone with room). `buildStore()`
  counts each request's hours from the jobs, so they always agree with the board.
- `DATA.history`: last week on today's capacity model. `weekday`, `saturday` and `sunday` are
  shares of the fleet day (drivers x `limits.dayHours`); each day books that share with job
  lengths drawn from today's seed, each job to the driver with most room, never over the limit
  unasked. `onTime`, `dip` (`{offset, rate, why}`), `lateWhy`, `lateMin`, `refusedPerDay` shape
  the outcomes. `requests` (`perDay`, `lead`, `decideMin`, `approved`, `given`, `declineWhy`,
  `lateAfter`) adds last week's overtime requests on their own random stream: a late job that
  fits only the busiest driver's run, then approved (the driver goes over the limit), given to
  someone with room, or declined (moved to the next day). Each history day carries `jobs`,
  `requests`, `hoursBy`, `byDriver`, `lateWhy`, `overtime`; the store also returns
  `pastRequests` (numbered on into today's ids, like jobs) and `pastJob(id)` finds a past job,
  whose timeline (`pastEvents`) includes its request and decision.
- `DATA.map`: `places` on a 0 to 100 grid, `water`, `depot`, `depotName`, `note`, and
  `kmPerUnit` (illustrative distances for the AI preview). `routeMapHTML({list, hl, now, fresh,
  label, ar})` draws a driver's day (`ar` widens the frame into a strip where height is short, as
  on the driver's Next stop): loaded legs, empty drives, the depot, zoomed to the day's
  places with room for their names; `routeLabels(svg)` places the names once the map is on
  screen, at 11 px or more there, leaving out any that would collide; `routeAt(svg, t)` puts the
  truck where the plan has it at minute `t` and `routeRun()` drives it.
- `weekStats()`: last week's delivered, on time, rate (one decimal), refused overlaps, double
  bookings (last week and today) and overtime days. The numbers band and the operations
  dashboard read it, so a figure is counted in one place.
- `ROLES[]`: besides `{id, name, persona, initials, home, job, can}`, a role may carry `team`
  (the driver ids it leads; the Team week filters on it), `pic` (`{scene, frame}`: the still
  of its own picture, shown on the opening's sign-in cards and in the story's last beat) and
  `glance()` (one line counted from the data, captioned over that picture on the sign-in card).
- The Team Lead's dashboard (`screenTeamWeek`, scene `dashboard.team`) is the lead's own work,
  not the operations dashboard: every request about the lead's drivers last week and today,
  raised, approved, given away, declined and waiting; the median minutes to decide; each
  driver's daily hours against the limit as a heatmap with the decisions marked on their day;
  and which approved long days ended with a late drop (`lateAfterApproval`).
- Each role's second screen is its own work, not a copy: the Operations Manager's Exceptions
  (`screenExceptions`, scenes `exceptions.customer` and `exceptions.driver`) groups last week's late
  deliveries by customer, by driver or by reason (`UI.exc.by`, kept on refresh), with each group's
  on-time rate, minutes late, a day strip, the reasons and every late job opening its record; the
  driver's Next stop (`screenStop`, scene `stop.pickup`) is the job in hand: where and when, the
  leg on the map, the checks at the door one at a time (`stopChecks`), then the same pickup and
  delivery handlers as My jobs, so the rules and Undo are shared. The dispatcher's keyboard flow is
  above. A further role screen follows the same rule: its own question, its own filter.
- The AI preview (`toggleAiPreview`, scene `board.ai`) scores each job from three plain signals
  in `lateRisk(j)`: the buffer before the pickup (the gap less the empty drive), the distance
  for its window, and the driver's hours at the drop, each with its value; the reason is the
  biggest. Choosing a card shows how its score adds up and rings the job on the board.

## The opening and the story

`DATA.opening` is documented in `opening.md`: `gave` (each with its `file` in 00_Inputs and its
`parts`), `told` (paraphrases unless `verbatim`), `kept` / `fixed` / `new` (each with `scene`
and `frame` for its still), `legacy` (`file` or `illustrative`), `journey`, `flow` and `stats`.

- Kept, fixed and new rows each show a still of the screen where they land (`scene`, `frame`),
  drawn as the row comes near.
- `flow` drives "How a job moves" (section `op-flow` and the story's third beat): `flowHTML()`,
  `flowAt(box, t)` paints the moment `t` ms in (the story's clock drives it), `flowPlay()` and
  `flowPick()`; stage counts are counted from today's jobs (`flowCount`).
- The race (`raceHTML`, `raceAt(box, t)`) runs `journey` against the app's own `checkAssign()`.
- The story (`storyBeats`, `storyBeatHTML`, `storyBeatTick`) is its own telling, not the page
  replayed. Modernisation: the title with the live board; where it started (the notes, each with
  the still of where it landed, from `told[].scene` and `frame`); how a job moves; the race (the
  old way as hops between places, one lane with ids only, the checks in a few words) over the route
  map; the people inside with their own pictures (`ROLES[].pic`). New build: what you told us, the
  day today, the day with the app, the numbers, the people inside. Every beat holds for its reading
  time, counted from its own on-screen words the way `check_motion.py` counts them (`beatWords`,
  decorative stills left out): 2.5 s plus 230 ms a word plus a 0.5 s margin, never over 14 s. A beat
  keeps under 47 words (`HOLD.words`): notes and quotes show as many as fit; a process beat with
  step texts splits into parts. When the whole story would pass 58 s it trims itself (fewer notes,
  short step labels, then pictures without step text) rather than rushing. Space pauses, the arrows
  move, Esc closes; pictures fill a big screen (two by two from 1300 x 860), and a tablet held
  upright keeps them, stacked under the words.

## Shell and screen patterns

- Page: `pageHead(title, sub, tools)`, then `lensHTML("<screen>")`, then the screen body. The
  shell adds the credit line and PROTOTYPE chip; never remove them.
- `LENS[screen][role] = {t, scope, can: [...], cant: [...]}`: one line per role per screen in
  that role's words. The can/cannot chips must be the same flags the handlers enforce.
- `ROLE_NAV[role]` = groups of `{id, label, icon}`. A role carries only screens that are part
  of its job. Two roles sharing a screen get different titles, framing and controls; when the
  work differs, give the role its own renderer (`screenDashboard` hands the lead to
  `screenTeamWeek`).
- `navCount(id)` (in `renderers`) returns a badge only for something actionable.
- Cards `.card > .card-h + .card-b`; facts grid `.facts`; timeline `.tl`; status `.chip.good|warn|bad|info|acc`.
- Later phases: `phaseChip(n)` or `phaseChip(n, true)` for AI; a disabled-looking chip whose
  click explains it is an option for a later phase. Never a working later-phase feature.
- The board: choosing a job lifts the drivers who can take it to the top (they glide there),
  the notice offers them as quick picks, and on a phone the waiting list folds to the chosen
  job, so the answer is in view without scrolling.
- The opening's hero shows a live, scaled render of `ROLES[0]`'s home screen, framed on
  `.board-main` with its left edge on the divider's resting line. Put the role with the most
  telling home screen first.
- App breakpoints are container queries in rem (`@container app (max-width:85.27rem)` is
  1279 px at 15 px): a still whose layout grows with the root font keeps the same layout.

## Tokens

Colours, fonts and radii live in the `tokens` region and change only through `tokens.py`.
`--glow` (the hero's glow) is derived: 10% of the accent over the canvas, and `muted`, `ink-2`
and `accent-ink` are measured on it. `--font-head`, `--head-track` and `--head-em` set the
display face of H1 and the big H2s only; `tokens.py --head sans|serif|"<stack>"` switches it
(a palette may name `headStack`).

## Replacing the sample domain

1. Read the sample screen closest to each new screen (board = planning grid with drag and
   drop and rule checks; approvals = list and detail with decide buttons; myjobs = phone-first
   task list with a photo capture dialog; job = record detail with timeline, integrations and a
   route map; dashboard = KPI tiles and SVG charts computed from history; Team week = a role's
   own decisions and a heatmap). Copy its structure, not its words.
2. Store: write the cast as plain arrays in `DATA` (outcomes first: decide what each hero
   moment needs, then write the records that produce it), derive histories in `buildStore()`
   from those outcomes, and generate volume with `rngFrom(DATA.seed)` inside realistic bands.
   Assert your own rules in the seed: nothing in it may break a rule the app enforces.
3. Rules live in one function each (`checkAssign` is the pattern) returning
   `{ok, kind, short, reason}`; the screen shows `short`, the refusal shows `reason`.
4. Every handler: `if(!guard("x.y")) return;` first, then ownership checks with a reason
   (`guardOwn` is the pattern), then `const u=remember(label, id)`, the change, an event in the
   history, `render()`, and `toastUndo(msg, u)` where the action is reversible.
5. Scenes: `{ screen, id, role, title, notes, look, lookText, run(){...} }`. `run()` uses the
   real handlers (wrap setup done as another role in `asRole(role, fn)`, which also mutes its
   toasts). Every scene in reqs.json must exist; add one for each role's own picture.
6. Keep keys (`data-k`) stable and unique. Element `id`s must be unique on the page; the
   opening renders `ROLES[0]`'s home inside its preview, so that screen must not reuse the
   opening's ids (`main`, `op-*`, `ba-stage`).
