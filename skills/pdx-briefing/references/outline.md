# The chapters, and how to write them for the voice

The reader is a PhoenixDX consultant who has never seen this customer, this project or this
prototype, and has to run the demo tomorrow without the presales lead. After one viewing they
should know who is in the room, the industry and its words, what to click, what to say, what not
to say, and how to recover. 18 to 26 chapters, 12 to 20 minutes. **The tools refuse a briefing
that runs under 12 minutes, or that leaves a part of `04_Demo/presenter-script.json` without a
chapter** (`embed_briefing.py --check` and `check_briefing.py` both fail). With an Instant Expert
pack, "The industry in five minutes" and "The processes that matter" come in and "How things
move" goes out (the process chapter covers it).

Two worked examples, both fictional: the Harbourline Freight briefing, a modernisation (25
chapters, about 15 minutes, five demo parts, captured screens),
`_tools/briefing/showcase/briefing.json`, and the Coastal Community Health briefing, a new build
(24 chapters, about 13 minutes, four demo parts, the day chapter, the three Instant Expert
chapters), `_tools/briefing/showcase/coastal-briefing.json`. Read the one that matches the
project before writing your first; never copy their words into a real project.

**A new build** (`projectType: "new-build"`) has no old system, so the briefing never says kept
or fixed (the tools refuse it as a class), "today" always means their way of working (never their
software), and the day the prototype's opening tells gets its own chapter (below).

## Chapter outline

Adapt it to the project; drop a chapter that has nothing true to say, never pad.

| # | Chapter | Picture | What it says | Facts from |
|---|---|---|---|---|
| 1 | Welcome | `title` | What this is, who it is for (PhoenixDX only), what it covers. Use chapters and the transcript to jump around; the For PDX button comes back at the same place. | project.json |
| 2 | The client | `bullets` rows | Who they are in one line, who will be in the room (roles from `audience`), whose project it is, what each role will judge. Roles, never names. | project.json, research.md |
| 3 | Why this project exists | `bullets` rows | The pain in their own words, what success looks like to them, what wins this. Internal points marked `warn` and narrated as "keep this to yourself". | input-digests.md, brief.md, plan.md |
| 4 | The industry in five minutes | `process` (the value chain) | Only with an Instant Expert pack. What the industry is, how it makes money, the force pushing on it hardest, the rule that matters most in the room, where it is heading. One sentence each. One step per stage (`title` its name, `detail` what happens, `pain` where it goes wrong). | expert.json `industry` |
| 5 | What the app does | `bullets` cards | The job it does in one sentence, then one card per thing it does (an icon each, a `hash` to its scene). For a modernisation, what stays the same; for a new build, what is new and, when project.json has `existingSystem`, what that product keeps doing (it stays as it is; the app exchanges data with it). | brief.md, plan.md |
| 6 | Words you will hear | `jargon` | The words the room will use, each said the way they say it, with its plain meaning. With a pack: the 6 terms the demo leans on (its cheat sheet `words` first). Without one: the customer's words only, as `bullets` cards. | expert.json `jargon`, input-digests.md, reqs.json |
| 7 | Measures that matter | `kpi` | Three or four numbers the room cares about, each counted, sourced or marked illustrative. Four items show two by two on a tablet or a phone. | expert.json `kpis`, discovery notes |
| 8 | The processes that matter, or How things move | `process` | The process the demo is built around, step by step: who does each step, where it goes wrong today, and the scene that fixes it (`hash`). An approval or exception as the `branch`. On a new build it covers the other processes and never contradicts the day chapter. | expert.json `processes`, reqs.json rules |
| 8b | Their day today, and with <App> (**new build only**) | `process` with `today` and `withApp` | The day the prototype's opening tells, row for row: the brief's day today, then the day with the app. Say the counts ("eight steps, three hand-offs and three waits"), walk the waits and hand-offs, and narrate every illustrative step or wait as "from what we understand; check this in the room". Each of the app's steps has its scene's `hash`. Same step count as the opening: the tools refuse a mismatch. | brief.md section 2, both tables and the "Before and after" line |
| 9 | The rules that matter | `bullets` cards | The handful of rules the demo proves, each card with `hash` and `where` ("See it refused") opening its scene. | reqs.json `rules` |
| 10 | Roles and who plays them | `roles` | Each role, what it can and cannot do, its fictional persona, how to switch person. Give each role its `id`; the persona comes from the prototype. | reqs.json roles, window.DEMO.roles |
| 11 | What we were given | `kpi` (counted) | The material the customer gave us and what we found in it, with `count` specs, never typed. A modernisation: kept, fixed, new, open decisions. A new build: requirements (all new, `requirements.class=new`), open decisions, and the day today against the day with the app (`day.today.steps` and `day.app.steps`, or hand-offs and waits). Every card an icon, or none. Never internal PDX document names or codenames. | reqs.json, counts.json, brief.md, gap-analysis.md |
| 12 | How the prototype works | `screen` with `"image": "auto"` | One offline file, invented data that resets on reload, the opening page, switching person, what is shown as coming later. Pins by `selector` on the opening page, one per sentence. | plan.md, window.DEMO |
| 13 | Before the meeting | `bullets` checks | The pre-flight list: fresh window, full screen, what to close, what to keep on your own laptop. | presenter-script.json `before` |
| 14 | The run, minute by minute | `timeline` | One item per presenter-script part: start time, title, what happens and its minutes, its first link. Same order and minutes as the script. | presenter-script.json `parts` |
| 15+ | One chapter per demo part | `steps` (with pictures) | See "The demo chapters" below. Title them "Part 2: Dispatcher 1 plans the day" so the chapter list reads as the run. A long part (more than four steps, or ten minutes or more) may take two chapters, both naming the same `part`. | presenter-script.json `parts[].steps` |
| | If time is short | `timeline` | The cut: which parts to keep, each with its shorter minutes (`cutMinutes`), and a `note` naming what is left out. | presenter-script.json `cut` |
| | Traps and recovery | `traps` | Every recovery line from the script, plus traps found while testing. | presenter-script.json `recovery`, feedback.md |
| | Stay credible | `bullets` rows, `warn` | Data is invented. Coming-later items are options, not promises. No estimates in the room. Never claim a platform. Never criticise their current tools. A new build adds two: never call a requirement kept or fixed, and say "today" about their way of working, never their software; and treat illustrative steps as our understanding, to confirm. | quality bars, newbuild notes |
| | Questions you will get | `bullets` rows | Question as the label (written as asked: "Is this our data?"), the short answer as the text, and the same answer said in full. Always "Is this our data?", "Is this the real system?" and "How long will it take?" (answer: the requirements document sizes it, no estimate in the room), then the script's own questions; with an `existingSystem`, "What happens to <it>?" (it stays as it is; the new app exchanges data with it). Six rows at most. | presenter-script.json `questions`, expert.json `tough`, plan.md |
| last | You are ready | `title` | Watch the demo chapters again just before, rehearse once with the prototype, good luck. Its `heading` and first three `chips` become the end card's recap ("Remember"), so write the chips as three short reminders. | |

Set top-level `"rehearse"` to the first demo chapter's id: the end card's "Rehearse the demo
chapters" starts there.

## The demo chapters

The demo chapters are what a colleague runs the room from, so they carry the most care.

- **One chapter per presenter-script part**, in the script's order, each with `"part": "<id>"`.
  The player then heads it "Demo part 2 of 5, 12 minutes" with who is signed in beside it, read
  from the `role=` of each step's deep link and the prototype's people (never typed): "As Dispatcher 1,
  the Dispatcher", or, when the part changes person, each person in order with the one for the
  step being talked about in full. The check fails a chip that names anyone the steps are not
  signed in as.
- **The picture is `steps`**: one step per script step, each with `title`, `do` (what to click,
  under about 12 words) and `say` (a short quote of the script's own line, under about 20
  words). Give each step its scene's `hash`, `"image": "auto"` and a `pin` (a selector for the
  element the step points at; the prototype's `SCENES` list has a `look` selector for every
  scene, use it). The screen beside the steps changes to each step's picture as the narration
  reaches it, and the camera moves in on its pin.
- **One sentence per step**, in order, with the step's `at` on that sentence. Open with one
  sentence on the part (who, how long, why it matters) and close with one on what to watch for
  or a fallback. A step's pin named by the chapter's last sentence keeps the camera on it.
- A part that is played at phone size gets `"device": "phone"`: its pictures are taken at 390 x
  844 and shown in a handset frame, with a close up of the lit element beside it on wider
  screens. Pin each phone step on the one element the sentence is about.
- **Say exactly what to do and what to say.** "Drop HF-24122 on Driver 3, then read the refusal
  out loud and pause" is useful; "show the conflict handling" is not. Use the prototype's own
  seed names and ids so the words match what is on screen.
- The run chapters follow the script part by part, with the same order, minutes and links. If
  the briefing and the script disagree, the script wins.

## From the Instant Expert pack

When `04_Demo/expert/expert.json` exists, chapters 4, 6 and 8 come from it (read the JSON for
exact values; `04_Demo/expert/expert.md` has the same content as text). Draft them with
`python _tools/briefing/expert_chapters.py` (prints the three chapters; `--process <id>` picks the
process, `--ids c04,c06,c08` the ids, `--into` writes them into briefing.json and adds every term's
spoken form to `pronounce`), then make the words your own: the drafts keep the pack's basis
(illustrative steps tagged, illustrative facts said "as a rule" or "typically") and short labels
that fit the picture at every size.

| Chapter | Picture data | From expert.json |
|---|---|---|
| The industry in five minutes | `process` `steps`: `title`, `detail`, `pain` | `industry.valueChain[]`: `name`, `what`, `watch`. The sentences: `industry.summary`, one of `makesMoney`, the strongest of `forces`, the `regulation` item that matters in the room (its `forUs`), one of `trends` |
| Words you will hear | `jargon` `terms`: `term`, `means`, `say`, `example`, `not` | `jargon[]`: `term`, `plain`, `pronounce` (the reading guide shown on screen), `sentence`, `notToConfuse`. Up to 6 terms |
| The processes that matter | `process` `steps`: `title`, `who`, `pain`, `hash` | `processes[].steps[]`: `name`, the lane name of its `actor`, `whatGoesWrong`, `prototypeScene`. Up to 6 steps on one picture; a `branch` for a common exception is optional |

- **The pronunciation map.** For every jargon term with a `tts` value, add
  `"<term>": "<tts>"` to `pronounce` (the "Pronunciation map (for the narrator)" in
  `expert.md` lists them all). Captions keep the written term; the voice says it right.
- **Facts keep their basis.** Say a sourced fact plainly; say an illustrative one as "typically"
  or "as a rule of thumb". Never turn an industry figure into a fact about the customer.
- **Questions you will get** also draws on the pack's tough questions, with the same answers.
- **Before the meeting** adds one check: "Take the Instant Expert quiz; aim for 80 per cent."
- The pack itself is a separate internal page: name it ("your Instant Expert pack") but never
  link to it from the briefing, which lives inside the prototype.

## Writing for the voice

- One idea per sentence, under about 25 words, in the order you would say it out loud.
- Write it the way it is said: "per cent" not "%", "and" not "&", "to" not "-" in ranges, "about
  twelve thousand" or "12,000" (both read well), times as "five minutes", keys as "Control,
  Shift and M" (the picture may show "Ctrl+Shift+M").
- Acronyms: if it is spoken letter by letter, add it to `pronounce` (`"BRD": "B R D"`). Product or
  place names the voice may stress oddly go there too, respelt (`"Harbourline": "Harbour line"`),
  and so do record ids the room reads digit by digit (`"HF-24120": "H F two four one two oh"`).
- No markdown, quotes around whole sentences, brackets, slashes or emoji. Short quoted phrases
  for what to say in the room are fine: Say: "this is your board today".
- Address the consultant as "you". Calm and direct. No hype, no "seamless", "robust",
  "leverage", "empower", "delve".
- Every sentence also shows as a caption, so it must read well silently too.
- The voice is the recorded Australian neural voice (with consent) or none: without consent the
  briefing plays as timed captions. There is no browser read-aloud.

## Pictures

- The picture supports the sentence; it does not repeat it word for word. Short labels, one line
  of text each.
- Give items `at` so each one appears with the sentence that talks about it.
- Use `warn` for things to avoid and internal-only points, `hi` for the one thing to remember.
  At most two of each per chapter.
- **Phone limits.** The briefing must read on a phone: at most 5 numbers on a `kpi` picture
  (4 is best: two by two), at most 6 steps on a `process`, 6 terms on `jargon`, 6 steps on
  `steps`, 6 rows or cards on `bullets`. More drops labels under 9 px at 375 wide; split the
  chapter instead. The check warns above these. The day chapter is the one exception: its two
  lanes show one at a time on a phone, so up to 10 rows a lane read well.
- Short labels: a `pain`, a `wait` or a card's text is a phrase, not a sentence ("Typed in
  twice", "A day or two of phone tag"). On a crowded stage the player drops what goes wrong, then
  who does each step and the note, before it makes the words small.
- Three items or fewer get a large format; four to six fill best.
- Use `screen` with `"image": "auto"` for the opening page and any hero screen that is not a
  demo part. The demo parts carry their own pictures as `steps`. Pins take a `selector`,
  measured from the prototype, never typed percentages.

## Never

- Real people's names, ours or the customer's, or any contact details.
- Claims about what the customer's current systems cannot do. Say what the new app does.
- Prices, day counts, headcounts or competitors' names.
- Internal PDX document names, codenames or tooling.
- Anything the demo script contradicts.
