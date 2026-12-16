---
name: status
description: Where is my demo up to? Shows each of the twelve steps of the demo, what is done, what comes next and where the finished files are, with a picture of the progress. Use for "status", "where are we", "where is my demo up to", "what's left", "what's next", "where are my files" or the Status button.
user-invocable: false
---

# Demo status

Tell the salesperson where their demo stands. Read only; change nothing in the project and do not
start the next step unless they ask. (Rebuilding the Demo Studio page and its picture is fine: it
only writes inside `.demo-builder/studio/`.)

## 1. Read it

Run from the folder Claude Code was opened in:

- No `.demo-builder/project.json` here: say "There's no demo in this folder yet. Say 'start a new
  demo' to set one up." and stop.
- Otherwise: `python _tools/scaffold/dc.py status`
- If that fails because `_tools` is not there yet (setup has not run), use the plugin's copy. The
  plugin folder is two levels above this skill's base directory (Claude Code printed "Base
  directory for this skill" when it loaded): `python "<plugin>/templates/scaffold/dc.py" status
  --project .` (forward slashes).
- If it fails for any other reason, do not show the error. Read `.demo-builder/project.json`
  yourself and build the same list from `stages`, in this order: Set up, Read inputs, Research,
  Expert, Plan, Prototype, Test, Demo script, For PDX, BRD, Sizing, Handover (`python
  _tools/scaffold/dc.py next` still names the next step). Count only steps that are not "not
  chosen" (skipped).

The output is already plain: the customer and project, the kind of engagement (confirmed, or
still to confirm with the evidence count), one line per step with a mark (done, in progress, to
do, not chosen, waiting on you), the next step, and the finished files with their full paths.
Add the internal pieces when they exist and are not on that list: the Instant Expert pack
(`python _tools/scaffold/dc.py name instantExpert --path`) and the Solution Blueprint
(`python _tools/scaffold/dc.py name solutionBlueprint --path`).

Also `python _tools/refine/refine_log.py status --json` (skip it if `_tools/refine/` is missing):
`"open": true` means a piece is being polished with them (`label`, `round`, `pins.open`).

## 2. Show it

Follow the "Where are we?" part of `../build-demo/references/visual-moments.md` (from this
skill's base directory):

1. `python _tools/studio/build_studio.py` (quietly; if it fails, carry on without it).
2. One picture: `python _tools/studio/card.py stage` (it picks the step finished most recently)
   and send the path it prints with `SendUserFile`, `display: "render"`; or, when the inline
   visual tool is offered, the stage widget that file describes. Never both. If the card command
   fails, skip the picture and say nothing about it.
3. When they pressed Open studio or asked to see everything, also open the Demo Studio in the
   browser pane (the build-demo skill's section 7).

## 3. Relay it

Keep it under about 6 lines:

1. Verdict first, for example: "Your Harbourline demo is at the prototype step: 5 of 12 steps done."
   (Steps they did not choose do not count: "4 of 11" when one extra is off.)
2. The steps, as the short marked list from the output (keep the marks; drop nothing).
3. The next step in one line, ending with "Press Continue when you're ready" (or "say continue"
   where there is no Continue button).
4. If a step is waiting on them, say what it needs, from its note, in plain words. While a
   refine loop is open: "<label> is open for your review, round <n>, <open pins> notes still
   open. Say perfect when it's right, or tell me what to change."
5. The kind of engagement in one line, from the output ("Built on OutSystems 11, confirmed." or
   "Looks like OutSystems Developer Cloud; I'll check it with you when we plan.").
6. Every finished file with its full path, exactly as printed. These are the only paths you
   show.
7. If a demo date is set, the countdown in one line ("The demo is on 20 October 2026, in 12
   days."). If the Instant Expert pack exists, remind them in the same line to take its quiz.
8. When they ask how long it took or what it cost (or a stage is done): one line from
   `python _tools/scaffold/usage.py --json` `totals` ("So far: 52 minutes of build, 18 minutes
   with the team, about 4.1 million tokens, about US$9 at API list prices.").

No other paths, no tool or file names, no stage ids, no jargon. If the prototype is frozen, say so
in one line ("The prototype is frozen, so it won't change before the demo.").
