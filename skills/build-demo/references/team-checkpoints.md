# Team checkpoints: the normal way a demo is built (mode `checkpoints`)

The presales team decided that the team's own input is part of every demo, so a build is not a
race to finish untouched. New projects start in `checkpoints` mode (`dc mode`). It runs by itself
exactly like autopilot (`autopilot.md`: recommended answers logged with `dc decide`, scripted
checks as the gate, the fast lane, the review panel), except that it gathers everything the team
needs to look at into **three review moments**. Nothing else stops it.

There is no time cap. A typical build is one to two hours of build time plus however long the team
takes at the three moments, and that is fine. Speed still matters, so keep the fast lane, but
never cut a stage short, skip a skill or hand-make a deliverable to save time (section 5).

## 1. The three review moments

| # | moment | when | what the team sees | what they answer |
|---|---|---|---|---|
| 1 | **First look** | about 10 minutes in, inside research, while the eight angles run | one rough concept screen in their colours and logo, what we think they need (and the two other readings), the roles and the day the demo would tell, and every open question, including each system or vendor not yet confirmed | "right direction", "build reading 2", or notes |
| 2 | **The look** | in the plan stage, after the plan is written | the three designs of the main screen (`design-direction`), beside the plan's one-page summary | which design, plus any notes on the plan |
| 3 | **The demo** | after Test and the client pitch are made | the prototype (refine loop with pins) with the pitch and script opening beside it | notes, round after round, then "Perfect, carry on" |

After moment 3 the BRD, the sizing workbook and the handover run by themselves; the team then
reviews the finished pack once, as on autopilot. Asking more often than this wastes the team's
time: batch any other question into the next moment, never send it on its own.

## 2. Moment 1: the first look (does not stop the build)

Inside the research stage (its step 5a), as soon as the eight angles are started:

1. Read the intake digests and the company's own site (the colours and logo from steps 4 and
   4a are already measured). Decide the first reading of what they most likely need, with two
   alternatives, as `autopilot.md` section 4a does, but from what is known so far.
2. `python _tools/design/first_look.py --seed`, fill `02_Requirements/first-look.json`: the app
   name, the one screen that best shows the reading, its nav, two to four tiles, five to eight
   rows in the customer's own words, the roles, the day, and the questions. People are role
   labels ("Admin 1", "Consultant A"), never names. A system or vendor nobody has confirmed goes
   in the questions as "to confirm", never on the screen as fact.
3. `python _tools/design/first_look.py --build`, then `--shot`, and send the PNG
   (`SendUserFile`, `display: "render"`) with three lines: "First look, rough: this is the
   direction I am building. Say 'right direction', 'build reading 2', or tell me what to
   change. I'm carrying on with the research meanwhile."
4. **Do not end the turn**: carry on with research. Their answer arrives between steps (or at
   the next stop); record it at once with `python _tools/design/first_look.py --answer "<their
   words>"` and fold it into the readings (`interpretation.md`) and the plan. "Build reading 2"
   makes reading 2 the chosen one, logged with `dc decide`.
5. The plan stage needs the answer before its direction is final. If the plan is ready to be
   written and `python _tools/design/first_look.py --status` still says `waiting`, stop there
   with one line ("Before I plan: is the first look the right direction?") and end the turn. That
   is the only time moment 1 waits.

## 3. Moment 2: the look

The plan stage writes the plan as on autopilot (questions with a recommended answer become
`dc decide`; the plan gets its self-review and the panel round), then runs `design-direction`
as usual. Send the three designs **with** the plan's summary in the same stop: "Pick one of the
three designs. The plan is beside it; tell me anything to change there too." Apply plan notes
with the plan's own method before the Solution Blueprint is made. The `plan` checkpoint is then
approved with the note "Team: <their words>".

## 4. Moment 3: the demo

Run verify, the script and the client pitch (and start the briefing in the background) as on
autopilot. Then open the `prototype` refine loop the guided way: the prototype beside the chat,
the panel's "What the panel said" lines first, the pitch's first slides and the script's opening
attached as pictures, and wait for the team's notes. Every round follows the refine skill. On
"Perfect, carry on", fix anything the notes changed in the pitch and the script, then carry on.
The BRD freeze question is answered on their behalf (freeze, recommended) once they approved
moment 3, and logged with `dc decide`.

## 5. Every deliverable through its own skill

A recent test build showed what happens when the clock wins: the BRD and the workbook were
written by hand outside the plugin. Never again:
- The BRD is made only by the `demo-builder:brd` skill (`build_brd.py`), the workbook only by the
  `demo-builder:sizing` skill (`build_workbook.py`). Both stamp what they write, and the handover
  gate (`freshness.py --gate`) fails a BRD or workbook that was made any other way.
- The same holds for every deliverable: run its stage skill, never a hand-written stand-in.
- Short on time? Say so in one line and ask whether to carry on later. Never drop a step quietly.

## 6. The time readout

`dc timings` gives each stage's time and the time spent waiting on the team; `python
_tools/scaffold/usage.py` adds tokens and an estimated cost per stage from Claude Code's own
transcripts on this computer. The handover message gives one line: build time, team time,
tokens and estimated cost. Use it to see where the time goes, never as a reason to skip work.

## 7. Switching

- "Just run it", "no stops", "autopilot": `dc set mode autopilot` (only the design pick stops it).
- "Stop at every step", "guided": `dc set mode guided`.
- "Use the team checkpoints", "normal mode": `dc set mode checkpoints`.
One line to confirm, then carry on.
