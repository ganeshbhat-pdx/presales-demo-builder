# Stops, resuming and progress wording

Load this when you reach a stop, resume after a break, or need plain words for a stage. The demo
drives itself: it stops only at a checkpoint, a blocked stage, missing files, a pause or the end.

## What a stop looks like

**At a checkpoint** the refine loop has already opened the piece beside the chat, sent its
picture and said in one or two lines what to look at and how to answer. Add nothing; end the turn.
The person answers with the band's buttons ("Read my review notes", "Perfect, carry on", "Undo the
last round") or in their own words.

**Anywhere else** (blocked, files missing, a question left open), the stage's picture or the Studio
is beside the chat (`SKILL.md` section 7). End the turn with three parts, under about 8 lines:

1. The verdict: what just got made, or what stopped (one line, numbers from the tools, never typed
   by hand).
2. What they need to do, as one plain instruction.
3. How to go on: "Press Continue when you're ready." (In VS Code or any window without the
   Continue button: "say continue".) The first time the Studio opens, add: "The Open studio button
   brings this page back at any time." (Without the button: "Say 'open my demo studio' to bring
   this page back at any time.")

## Stop wording by stage

| stage | when | say (adapt; keep it plain) |
|---|---|---|
| intake | no files yet | "Put the customer's files in the 00_Inputs folder in this project, then press Continue." (New build: "anything that describes how they work today".) |
| research, expert, plan, prototype, script, briefing, brd | the refine loop is waiting | nothing more: the loop's own lines ("Pin anything you would change, or tell me here. Say perfect when it's right.") |
| research or plan | checkpoints mode, the first look still unanswered when the plan needs it | "Before I plan: is the first look the right direction? Say 'right direction', 'build reading 2', or tell me what to change." |
| plan | checkpoints mode, the look | the three designs and the plan summary in one stop: "Pick one of the three designs. Tell me anything to change in the plan too." |
| plan | "Not yet" at the go-ahead | "The plan stays as it is. Press Continue when you're ready to go ahead." |
| brd | "Not yet" at the freeze | "The BRD waits until the prototype is frozen. Press Continue when you're ready." |
| handover | done | section 6 of the skill: all deliverables, full paths |
| any | paused | "Paused after <the step>. Press Continue when you're ready." |
| any | blocked | "<what is needed, from the stage note>. Once that's sorted, press Continue." |

## Resuming after a break

- A refine loop that was open (`python _tools/refine/refine_log.py status --json` says
  `"open": true`) picks up where it was: the person's next words go to the refine skill, which
  reopens the piece and reads any pins they left.
- A stage shown as `doing` with no open loop was interrupted or paused (a closed window, a new
  session). Invoke its skill again; stage skills pick up from their own files, and a checkpoint
  skill whose piece is already built goes straight to its refine loop. Do not mark it `todo` first.
- The setup stage is re-checked quietly each time (section 1 refreshes the folder). If the helpers
  check fails later (for example a new computer): `dc stage setup todo`, then section 2.
- Before any stage, re-read `.demo-builder/feedback.md`; it may have grown since the last session.

## Plain names for the stages

Use these words with the salesperson, never the stage ids.

| id | say |
|---|---|
| setup | getting the folder ready |
| intake | reading the customer's files |
| research | researching the customer |
| expert | building your Instant Expert pack (a crash course on their industry) |
| plan | planning the demo, then working out how we would build it (the Solution Blueprint) |
| prototype | building the prototype |
| verify | testing the prototype |
| script | writing the demo script |
| briefing | making the For PDX briefing |
| brd | writing the requirements document (BRD) |
| sizing | making the sizing workbook |
| handover | final checks and handover |

## Progress lines while you work

One short line as each stage starts, for example "Reading the customer's files (6 files)...", then
the stage's picture with its "Done" line, then straight on: "Researching Harbourline Freight now."
For a modernisation the intake line can say "2 screenshots of the current system found"; a new
build never mentions screenshots or a current system ("6 files read, 4 roles named"). Numbers come
from tool output. The "Done" line sits beside the stage's picture; it never replaces it.

## Stage notes

The progress band above the prompt shows the current stage's note, and a stage's note becomes the
toast when it finishes ("Research done: 38 sources, colours pass the readability check"). So every
`dc stage <id> done --note "..."` note is short (under about 90 characters), plain and free of
paths, ids and jargon, with numbers from tool output.
