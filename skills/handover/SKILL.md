---
name: handover
description: Final check and hand-over of the finished demo - runs the last quality checks on every file (including how every animation feels, that no review copy slipped into a deliverable, and the Solution Blueprint), puts older versions away, opens every finished file for you, checks the presenter has taken the Instant Expert quiz, and ends with a short tour of the Demo Studio, the research wall, the Solution Blueprint and your Instant Expert pack. Can also make a private link to the prototype. Use when someone says "we're done", "hand it over", "give me the files", "final check", "is it ready to send", or when the build reaches Handover.
user-invocable: false
---

# Handover (stage `handover`)

Nothing leaves the machine until every check passes: the prototype's own check, the requirement
counts, the language, privacy and audience sweep, freshness (nothing built from inputs that changed
afterwards), a last measurement of the prototype at six screen sizes, the motion check (nothing too
fast or too slow, story beats long enough to read, still under reduced motion), the review-copy
check (no Feedback overlay from the refine loop in any deliverable) and, when they were made, the
Instant Expert pack's and the Solution Blueprint's own checks. Then older versions go to
`_superseded/`, every deliverable is opened for the person with its full path, the presenter is
asked about the quiz, a private link to the prototype is offered when it is safe to make one, and a
short visual tour shows the Demo Studio, the research wall, the blueprint and the Instant Expert
pack.

`dc` below means `python _tools/scaffold/dc.py`. All commands run from the project root.

## 0. Start

1. `dc stage handover doing`
2. Read `.demo-builder/feedback.md` and follow every line in it.
3. `dc status --json`: note which artefacts are on, each stage's status, `prototype.frozenAt`.
   A stage that is not `done` or `skipped` (other than this one) means something was never
   finished: tell the person plainly which step, and run that step's skill first if they agree.
4. Tell the person in one line: "Running the final checks on everything before I hand it over."
5. If `_tools/qa/check_motion.py` or `_tools/refine/make_review.py` is missing, the project's
   helpers are older than the plugin: run
   `python "<plugin root>/templates/scaffold/scaffold.py" --project . --force-tools` once (the
   plugin root is two levels up from this skill's base directory).
6. A refine loop still open (`python _tools/refine/refine_log.py status --json` says
   `"open": true`): that checkpoint was never approved. Say which piece in one line and ask whether
   to finish it first (the refine skill) or hand over as it is.

## 1. The gate: every check must pass

On autopilot, first make sure no stage is still running in the background (`dc next` must not say
`wait`), then do the final cross-check in `../build-demo/references/autopilot.md` section 7 and the
supervisor's double check in section 8, step 5.

Run all of them (eight, plus the Instant Expert and Solution Blueprint checks when those were
made), collect every failure, then fix (section 2) and run them all again. Repeat until a full pass
is clean. Details of each check and how to clear each failure: `references/gate.md`.

| # | command | passes when |
|---|---|---|
| 1 | `python _tools/prototype/check_proto.py --scenes` | `Result: PASS` (exit 0) |
| 2 | `python _tools/plan/reqs_check.py` | exit 0; it rewrites `02_Requirements/counts.json`, the counts every other file must match |
| 3 | `python _tools/qa/sweep.py` | `0 problem(s)` (exit 0): dashes in text and file names, AI and contract speak, price framing, contact details, real names, internal wording on customer screens, outside web addresses, counts that disagree with the register, a platform or vendor the customer never confirmed (`vendor`), a made-up personal name on a persona (`madeup`), an unmasked screenshot with real names (`masks`) |
| 4 | `python _tools/qa/freshness.py --gate` | `all current` (exit 0): no deliverable missing, nothing older than what it was built from, and the BRD and sizing workbook made by their own skills (a hand-made one fails as `provenance`: rebuild it with the `brd` or `sizing` skill) |
| 5 | `python _tools/qa/shots.py --probe` | `0 defect(s)` at all six sizes (the prototype may have changed since the Test step) |
| 6 | `python _tools/qa/check_motion.py --gate` | `Result: PASS` (exit 0): in the prototype's own screens every transition and animation lasts 120 to 900 ms (count-ups 900 to 1400 ms), every story beat holds long enough to read and never over 14 s, and nothing moves with reduced motion on. Findings in pages built from the plugin's templates (For PDX player, run-sheet, Instant Expert, Demo Studio) are listed as `Template motion` and go in the handover notes; they never block |
| 7 | `python _tools/refine/make_review.py --check` | `Result: PASS` (exit 0): no deliverable at the root, in `_superseded/` or the Studio carries the refine loop's review overlay (the Feedback button). Review copies live only in `review/` folders and are never handed over |
| 8 | `python _tools/expert/check_expert.py` (only when `artefacts.instantExpert` is true) | `Result: PASS` (exit 0): the pack exists, is current with its content, every link opens a real screen of today's prototype, no dashes, names or contact details, and its cheat sheet prints on one page |
| 9 | `python _tools/blueprint/check_blueprint.py` (only when `02_Requirements/blueprint.json` exists) | `Result: PASS` (exit 0): the blueprint's shape, ids against the register, relative sizes only, every claim sourced, the live gallery still matching the prototype's styles, the platform matching the confirmed engagement, no names or dashes, and a current, offline page |
| 10 | `python _tools/qa/mask_names.py check` | `Result: PASS`: every customer screenshot that shows real names has a masked copy, and nothing points at the unmasked original. Before running it, make sure every picture under `00_Inputs` that a deliverable uses was looked at and is either `clear` or masked (`mask_names.py status`) |

## 2. Clearing failures

- **Fix at the source, then rebuild.** Never edit a PDF, workbook or run-sheet by hand. Change the
  thing it is built from and rebuild with the owning stage's own steps (the `brd`, `sizing`,
  `demo-script` or `pdx-briefing` skill). Rebuild order when several are stale: prototype, then
  `python _tools/qa/shots.py` (BRD figures), then the BRD, the sizing workbook, the run-sheet,
  the briefing embed. `references/gate.md` maps every failure to its fix.
- **Prototype changes** go through the prototype skill's splice method
  (`python _tools/prototype/splice.py`), never by hand. Motion fixes follow the verify skill's
  `references/motion.md` (`../verify/references/motion.md` from this skill's base directory).
- **The Instant Expert pack** is fixed in its content, never in the page: invoke the
  `demo-builder:instant-expert` skill (a broken link after a prototype change: its refresh
  mode; a wording finding: change `04_Demo/expert/expert.json`, then build and check again).
- **The Solution Blueprint** is fixed in `02_Requirements/blueprint.json`, never in the page:
  the `demo-builder:solution-design` skill's steps 6 and 7 (a gallery failure after a prototype
  change usually needs only a rebuild with `python _tools/blueprint/build_blueprint.py --shots`).
- **A review overlay in a deliverable**: rebuild that deliverable from its source with its own
  stage's build (never strip the overlay by hand); review copies stay in their `review/` folders.
- **Frozen prototype** (`prototype.frozenAt` set): do not edit it. Ask with AskUserQuestion:
  "Unfreeze and fix" (the prototype changes before the demo and its figures are recaptured) or
  "Leave it frozen" (the handover goes ahead and the defect is listed in the notes to the person).
  Only an explicit answer unfreezes: `dc set prototype.frozenAt null`.
- **Real names and contact details**: replace with the role ("the Head of Operations"); never move
  a name into a less visible place.
- **The same failure three times**: stop, `dc stage handover blocked --note "<what>"`, and tell the
  person plainly what is wrong.

## 3. Put older versions away

```
python _tools/qa/freshness.py --tidy
python _tools/qa/freshness.py --tidy --apply
```

The first lists root files that look like earlier versions of a deliverable (another name,
"v1", an em dash in the name, older Instant Expert and Solution Blueprint pages too); the second
moves them into `_superseded/` as `<name> (vN superseded)<ext>`. Nothing is deleted. Companion
PDFs of a current deliverable stay. Review copies in `review/` folders are working copies: leave
them where they are and never list them.

## 4. Deliver

Add one line on time and cost from `python _tools/scaffold/usage.py --json` (`totals`): build
time, time with the team at the checkpoints, tokens and the estimated cost, for example "Built in
1 h 20 m, plus 35 m with the team; about 9.4 million tokens (about US$18 at API list prices)."
No transcripts on this computer: give the times only.

1. `python _tools/qa/freshness.py --list` prints every current deliverable with its full path,
   the internal Instant Expert pack and Solution Blueprint among them. Nothing under a `review/`
   folder is a deliverable: never list one.
2. `python _tools/qa/freshness.py --open` opens each one with the computer's own viewer. If that
   fails, open them yourself: Windows `start "" "<full path>"`, macOS `open "<full path>"`.
3. If a send-file tool is available, send the PDFs, the demo script and the prototype as well,
   so the person can forward them. Never send the Instant Expert pack, the Solution Blueprint or
   the For PDX briefing as something to forward: all three are internal.
4. If the person corrects anything now, record it first: `dc feedback "<their words>"`.

**The client pitch.** When `artefacts.clientPitch` is true, check the pitch as part of the gate. If
it was made as artifacts (`pitch.deckUrl`, `pitch.filmUrl` in project.json), give their links first.
Otherwise run `python _tools/pitch/check_pitch.py`. List the pitch first in the deliverables table, since it is what the
salesperson opens in the meeting, then the prototype it links to.

## 5. Offer a private link to the prototype (optional)

`python _tools/qa/sweep.py --artifact`

Only when it prints `Artifact check: ready`, offer it once with AskUserQuestion. When it is not
ready, say in one plain line what is missing and do not offer. Wording, what the copy leaves out,
and the publishing rules: `references/artifact.md`.

## 6. Has the presenter taken the quiz? (Instant Expert pack only)

On autopilot or checkpoints (`dc mode`), do not ask. Say in the final tour that the quiz is ready ("say quiz me
before the demo") and record that with `dc decide handover "Quiz taken?" "Not yet, offered at handover"`.

When `artefacts.instantExpert` is true, the checklist asks this every time.

1. Read `04_Demo/expert/summary.json`. The chat quiz (`demo-builder:quiz-me`) records there
   `readiness` (0 to 100: the share of the core questions last answered right) and `quiz`
   (`best` and `last` round scores in per cent, `at` the time of the last round, `rounds`,
   `mastered` of `core` core questions, `bank`, `source: "chat quiz (quiz-me)"`);
   `04_Demo/expert/quiz-history.json` is the lasting record. If summary.json has no `quiz` but
   that history file exists, the pack was rebuilt since: run the quiz-me skill's `quiz.py status`
   (`../quiz-me/SKILL.md` names the command) and read summary.json again. With a result, say it in
   one line ("The presenter is 85% ready: 17 of 20 core questions, best round 100%, last on 12
   October 2026.") and go on to section 7.
2. Otherwise ask with AskUserQuestion, "Has the presenter taken the quiz?", with the consequence
   beside each option:
   - **Quiz me now (Recommended)** - "Five questions a round here in the chat, four answers each,
     a few minutes. The score is saved with the pack." Then invoke the `demo-builder:quiz-me`
     skill and come back here when it ends.
   - **They took it in the pack** - "The pack keeps their score in their own browser. Nothing
     more to do."
   - **Later, before the demo** - "The reminder goes in the handover notes."
   When `quiz-me` is not in the skill list, leave out the first option and point to the
   self-test at the end of the pack (section 10 of the page) instead.
3. Keep the answer for the stage note and the notes in section 8.

## 6b. Save the best pieces to the pattern library

The library (`python _tools/library/library.py where`) holds building blocks from past demos so
the next one starts further ahead. Tag this demo first if it is not tagged:
`python _tools/library/library.py tag --industry "<the industry, in a few words>" --app "<the kind of app>"`.

Pick at most four pieces that a reviewer praised or that carry the story (the hero screen, the
opening's animated story, a flow such as an approval, a motion recipe). For each:
1. Copy its code into `03_Prototype/library/<name>.js` (or `.css`, `.md`): the render function
   and its CSS, or the motion recipe, with this customer's data replaced by placeholders and
   people as role labels.
2. `python _tools/library/library.py save --kind screen|flow|animation|opening|component --name
   "<plain name>" --summary "<what it shows, one line>" --tags <a,b,c> --file <the file>
   --picture 03_Prototype/qa/<its screenshot>.png`. A pattern with a real name or contact detail
   is refused: fix it and save again.
Say nothing about this in the chat beyond one line in the final notes ("4 pieces saved to the
library for future demos").

## 7. Self-check before marking done

- The last full gate run (all seven checks, plus the pack's and the blueprint's when they were
  made) was clean, and nothing was edited after it.
- `_superseded/` holds every older version the tidy listed; the root holds only current files.
- Every deliverable from `--list` was opened (or the person was told how to open it).
- Any link made in section 5 came from `03_Prototype/artifact/`, never from the root prototype.
- With the Instant Expert pack, the quiz question in section 6 has an answer.

## 8. Done: the final tour

```
dc stage handover done --note "every check passed, <n> files delivered<, quiz taken | , quiz still to do>"
```

Then the final tour, as the `handover` row of `../build-demo/references/visual-moments.md`
(from this skill's base directory) describes, extended to the research wall and the pack. One
stop at a time, the picture first and one plain line beside it, numbers from the tools, never a
path or a tool name in the line:

1. **The Demo Studio.** `python _tools/studio/build_studio.py`, then open it in the browser pane
   (the build-demo skill's section 7). "Everything is ready. This page has an Open button for
   every file."
2. **The research wall.** In the pane, `navigate` to the same address with `#research-wall` on
   the end; send `python _tools/studio/card.py research` with `SendUserFile` (`display: "render"`).
   "What we learnt about <customer>: <sources> sources and <themes> themes. Anyone on the team
   can browse it here." Counts come from `01_Research/board.json` when it exists, otherwise from
   what the card shows.
3. **The Solution Blueprint** (when made). `navigate` to `#blueprint`; send
   `python _tools/studio/card.py blueprint`. "How we would build it: <components> pieces on
   <platform>, internal to PhoenixDX." Counts come from the `Contents:` line of
   `python _tools/blueprint/build_blueprint.py --check-only` or the card.
4. **The Instant Expert pack** (when made). `navigate` to `#expert`; send
   `python _tools/studio/card.py expert`. "Your Instant Expert pack: <processes> processes,
   <words> words you will hear and a <questions> question quiz." Counts come from
   `04_Demo/expert/summary.json`; add the quiz result from section 6 when there is one.
5. **Everything, ready.** `python _tools/studio/card.py handover` (every deliverable with Ready,
   Needs a refresh or Not made yet), or the handover widget when the inline visual tool is
   offered.

If a card fails, skip that picture silently. Without the browser pane the cards alone are the
tour. A stop the Studio has no section for yet is skipped.

Then tell the person, verdict first, in plain words:

1. One line: everything passed its final checks and is open on their screen and in the Studio.
2. A table of every deliverable: what it is, and its full path (from `--list`; the Instant
   Expert pack and the Solution Blueprint marked internal; never a review copy). This table is the
   one place a table follows the picture.
3. Up to four short notes from `references/gate.md` ("Notes for the handover"): open decisions
   still waiting on the customer, the Instant Expert quiz when it is still to do, motion
   findings in the plugin's own pages, the sizing workbook calculating when opened in Excel,
   the For PDX briefing being internal (close it before sharing a screen), captions without
   voice when no voice consent was given, anything left frozen with a known defect.
4. What is next: their own final look, the quiz if it is still to do, then the demo on the day.
   Add: "After the meeting, tell me how it went (say 'debrief'): it takes a minute and makes the
   next demo better."
