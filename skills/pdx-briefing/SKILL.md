---
name: pdx-briefing
description: Make the For PDX briefing, the internal narrated walkthrough hidden inside the prototype that teaches a colleague who has never seen this project how to run the demo on their own. Use when the demo script is done, or when you say "make the For PDX briefing", "the for pdx thing", "update the briefing", "add the voice to the briefing" or "a colleague has to run this demo without me".
user-invocable: false
---

# For PDX briefing (stage `briefing`)

The briefing is a narrated, chaptered walkthrough that lives inside the prototype behind a small
"For PDX" button in the bottom-left corner. A PhoenixDX consultant who has never seen the project
watches it once and can run the demo without the presales lead. It covers the client (by role),
their industry in five minutes, the words they will hear (said right), the processes that
matter, the rules, the roles and personas, what was built and why, the demo minute by minute,
the traps and the likely questions.

| File | What it is |
|---|---|
| `04_Demo/briefing/briefing.json` | The script: chapters of spoken sentences, each with a picture (shape in `references/briefing-json.md`) |
| `04_Demo/briefing/tts/` | Recorded voice, one clip per sentence plus word timings (only with consent) |
| `04_Demo/briefing/shots/` | Screen pictures captured from the prototype for "screen" chapters |
| `04_Demo/briefing/qa/` | Pictures of the player from the self-check |
| the prototype deliverable | Gets the player, the script and the voice embedded in its three briefing slots |

Commands run from the project root. `python` means the interpreter recorded in
`.demo-builder/project.json` under `toolchain.python` (normally `python`). Never `python -I`.

**Args.** `after briefing` (the refine loop handing back in a later turn): go to step 9.

**Picking up.** Stage `doing`, the briefing embedded and its check passing, no loop open (it was
paused): go to step 8b.

## Talking to the salesperson

- Plain words only. Never show paths (except a finished deliverable's full path), tool or script
  names, JSON, chapter ids or "TTS". Say "the briefing", "the voice", "captions", "chapters".
- Open with the verdict, keep each message under about 12 lines, prefer a small table.
- The moment they correct anything, record it: `python _tools/scaffold/dc.py feedback "<their words>"`.
- You cannot hear audio. Never say the voice "sounds" good; ask them to listen.

## Rules the briefing must keep

1. **Internal only.** It is PhoenixDX branded and marked "Internal: close this before you share
   your screen". It may say things we would never say on screen (why the deal matters, what to
   avoid); label those "keep this to yourself" in the narration.
2. **People by role, never by name**, ours or theirs: "the Head of Operations", "their IT
   manager", "the presales lead". Personas are the prototype's invented people and may be named
   as such ("Sam, the fictional dispatcher"). Nothing from `.demo-builder/private-names.txt`.
   The tools refuse a script that contains one of those names.
3. **Numbers come from `02_Requirements/counts.json`** or the prototype's own data, never typed
   from memory. Invented figures are called illustrative.
4. **Honest.** Never say the prototype was built on OutSystems, ODC or any platform. Later-phase
   items are "shown as coming later". In an Agentic OutSystems or AI-first engagement, the AI the
   prototype shows in this release is "scripted for the demo and marked illustrative". What
   PhoenixDX would build it on is the confirmed engagement (`engagement` in project.json and, when
   it exists, `02_Requirements/blueprint.json`), said as a proposal, kept to yourself. No
   estimates, prices, days or headcounts.
5. **Language.** No em or en dashes. Australian English. Dates as DD Month YYYY. Short spoken
   sentences (under about 25 words), no symbols the voice would read oddly (write "and",
   "per cent", "to"). No AI speak.
6. **Matches the demo script.** The run chapters follow `04_Demo/presenter-script.json` part by
   part, same order, same timings, same deep links. If they disagree, the script wins.

## As a background stage (autopilot fast lane)

When the prompt says this runs as a background stage: do everything below except the messages to
the salesperson and the pictures, and use the light checkpoint in
`../build-demo/references/autopilot.md` section 2 instead of the refine loop of step 8b. The voice
follows `consents.neuralVoice` as it is; never ask. The script it narrates is
`04_Demo/presenter-script.json` as checked in the script stage's step 6. Finish with one line: done
or blocked, and why.

## Steps

### 1. Start

1. Read `.demo-builder/project.json` and all of `.demo-builder/feedback.md`.
2. If `artefacts.forPdxBriefing` is false: run `python _tools/briefing/embed_briefing.py --clear`
   (removes any old briefing from the prototype; it is a no-op when there is none), then
   `python _tools/scaffold/dc.py stage briefing skipped --note "not wanted"` and stop. Say one
   line: the For PDX briefing is switched off for this demo.
3. If `prototype.frozenAt` is set, the prototype is frozen. Embedding changes it, so ask with
   AskUserQuestion: "Add the briefing to the frozen prototype?" with "Yes, add it" (the BRD
   screenshots get retaken) and "Not now" (the briefing waits). On not now:
   `dc.py stage briefing blocked --note "prototype frozen"` and stop.
4. `python _tools/scaffold/dc.py stage briefing doing`

### 2. Gather the facts

Read, in this order, and note facts with where they came from:

1. `CLAUDE.md`, `01_Research/research.md`, `01_Research/input-digests.md`.
2. `02_Requirements/reqs.json`, `counts.json`, `brief.md`, `plan.md` (approved direction, hero
   moments, what is coming later), `gap-analysis.md`.
3. `04_Demo/presenter-script.json` and the demo script deliverable (`dc.py name demoScript`).
   If there is no presenter script yet, the demo script stage has not run: run
   `dc.py stage briefing blocked --note "demo script not written yet"`, tell them in one line
   that the briefing follows the demo script, and stop.
4. The prototype's `window.DEMO` block (roles, personas, screens, scenes with deep links). Read
   it from the prototype file; do not guess deep links.
5. The Instant Expert pack, when `04_Demo/expert/expert.json` exists: `industry`, `processes`
   (with their prototype links, added at the demo script step), `jargon` (with `pronounce` and
   `tts`) and `tough`. It feeds the chapters "The industry in five minutes", "Words you will
   hear" and "The processes that matter", and the pronunciation map
   (`references/outline.md`, "From the Instant Expert pack").

### 3. Write the script

Write `04_Demo/briefing/briefing.json` following `references/outline.md` (which chapters, what
goes in each, how to write for the voice) and `references/briefing-json.md` (the exact shape and
every picture kind). Aim for 14 to 22 chapters and 12 to 20 minutes.

- If a `briefing.json` exists, this is an update: change only what the newer sources or the
  salesperson's corrections require. Keep chapter ids stable so unchanged sentences keep their
  recorded voice.
- Add every acronym and odd name to `pronounce` (for example `"PDX": "P D X"`). With an Instant
  Expert pack, add every jargon term's `tts` too (its "Pronunciation map (for the narrator)").
  Captions always show the written form.

### 4. Check the script

`python _tools/briefing/embed_briefing.py --check`

It validates the shape, the picture data, dashes, and the private names list, and says how
long the briefing runs. Fix every error and run it again until it says the script is fine. Read
the notes (long sentences, crowded pictures) and fix the real ones. Then read the whole script
once as a new consultant would: could they run the demo from it alone? Fill the gaps.

### 5. The voice (consent)

- `consents.neuralVoice` is true: go to step 6.
- It is false and `briefing.json` has no `voiceAsked`: ask once with AskUserQuestion,
  "Add a spoken voice to the For PDX briefing?"
  - "Yes, add the Australian voice (Recommended)": "The narration text is sent once to
    Microsoft's online speech service to make the recording. No names of people are in it. Takes
    a minute or two."
  - "No, captions only": "Nothing leaves this computer. The briefing plays silently with
    word-by-word captions."
  Record that you asked: set `"voiceAsked": "<YYYY-MM-DD>"` in `briefing.json`. On yes:
  `python _tools/scaffold/dc.py set consents.neuralVoice true`.
- It is false and `voiceAsked` is set: do not ask again. Captions only.

### 6. Record the voice (only with consent)

1. `python _tools/briefing/tts_gen.py --list` and skim the spoken text for anything the voice
   will say oddly; add it to `pronounce` and list again.
2. `python _tools/briefing/tts_gen.py`. It records only sentences that changed, six at a time.
   If the command times out or some sentences fail, run it again: finished clips are kept.
3. If the voice helper is missing it says so; the setup stage installs it. If it still fails
   (no internet, blocked network), carry on with captions only and say so in the final message.

### 7. Put it in the prototype

`python _tools/briefing/embed_briefing.py`

It snapshots the prototype, captures any screen pictures marked `"auto"`, embeds the player,
the script and the voice, prints the new file size, and refuses above 16 MB. Running it again
with nothing changed leaves the file as it is. If it reports voice clips out of date, run step 6
again, then this step. If the salesperson agreed in step 1 to add it to a frozen prototype, add
`--allow-frozen`; the BRD step retakes its screenshots because the prototype is newer.

### 8. Self-check in a real browser

1. `python _tools/briefing/check_briefing.py --shot <id of a busy chapter>`
   It opens the prototype in a headless browser and checks: the launcher shows bottom-left, it
   opens the player, the clock and the word-by-word captions advance, every chapter's picture
   fits at 1440x900, 1366x768, 1920x1080, 2560x1440, 768 and 375 wide, Esc closes, and the
   launcher is gone under `&shot=1` (screenshots). Fix anything that fails and run it again.
2. Look at the picture it saved in `04_Demo/briefing/qa/`. Check the captions and the chapter
   picture read well. Do the same for one "screen" chapter and the run chapters.
3. Never use the person's browser pane to test: the check's headless browser does that. The
   refine loop (step 8b) opens it for them.

### 8b. Look at it together (the refine loop, checkpoint `briefing`)

Use the Skill tool with `demo-builder:refine` and args `briefing`. Its `references/briefing.md`
opens a review copy of the demo app with the player inside, beside the chat: they press For PDX,
pin anything in a chapter or type notes, and say if a word sounds wrong (you cannot hear audio).
Each round changes `briefing.json`, records the voice again only for changed sentences (with
consent), embeds, checks and shows a before and after. Record standing corrections with `dc.py
feedback`. Carry on to step 9 only after "Perfect, carry on". If the refine skill is not available,
ask them to watch it and tell you what to change, and repeat steps 3 to 8 for each change.

### 9. Finish

1. `python _tools/scaffold/dc.py stage briefing done --note "<n> chapters, <m> minutes, narrated|captions only"`
2. Show it, as the `briefing` row of `../build-demo/references/visual-moments.md` (from this
   skill's base directory) says: `python _tools/studio/build_studio.py`, then
   `python _tools/studio/card.py stage --stage briefing --facts "<n> chapters, <m> minutes" "Narrated" "Inside the prototype, bottom left"`
   ("Captions only" in place of "Narrated" without the voice), sent with `SendUserFile`
   (`display: "render"`), or the stage widget when the inline visual tool is offered. If the
   card fails, skip the picture silently.
3. Beside it, two or three plain lines, for example: "The For PDX briefing is in the
   prototype: 18 chapters, about 15 minutes, with the Australian voice and captions. A colleague
   presses the small For PDX button bottom-left to watch it. If a word ever sounds wrong, tell me
   (I cannot hear audio)." Give the prototype's full path
   (`dc.py name prototype --path`). Remind them it is internal: close it before sharing a screen.
   The demo then carries on by itself.

## When something goes wrong

- **A word sounds wrong** (they tell you): add it to `pronounce`, run step 6 then step 7. Only
  the sentences containing that word are recorded again. Record the fix with `dc.py feedback`.
- **Too big** (over 16 MB): shorten the narration, use fewer screen pictures, or embed captions
  only with `embed_briefing.py --no-audio`, and say which you did.
- **They switch the briefing off later:** `dc.py set artefacts.forPdxBriefing false`, then
  `embed_briefing.py --clear`. Switched back on: run this skill again.
- **The prototype changes after the briefing was made:** check the deep links and screen
  chapters still match (`embed_briefing.py --capture` retakes the screen pictures), re-embed and
  re-run the check.
- **A check fails because of the prototype itself** (missing slots, script error on load): say
  so in one line and mark the stage blocked with that note; the prototype stage owns the fix.
