---
name: debrief
description: After the client meeting, record how the demo went - won, lost or still open, what landed, what missed and what to do differently - so the next demo's plan, design and pitch learn from it, and save the pieces that worked to the pattern library. Use for "debrief", "the meeting went well", "we won", "we lost", "they loved the dashboard", "how did the demo go", "log the outcome" or "save this screen to the library".
---

# After the meeting: the debrief

A one-minute debrief after each client meeting. What it records goes into the shared pattern
library (`python _tools/library/library.py where`): the lessons steer the next demo's plan
(`plan` step 2), the three designs (`design-direction`) and the pitch (`demo-script`), and the
pieces from a won demo rank first when the next prototype is built.

Commands run from the project folder. `python` means `toolchain.python` from
`.demo-builder/project.json`.

## Talking to them

Plain words, under about 6 lines a message, no paths or tool names. People in the room are
described by role, never by name, even when they say a name: write the role into the record.
Keep the debrief internal: nothing from it goes into a client deliverable.

## Steps

1. No `.demo-builder/project.json` here: ask which demo folder the meeting was about and stop.
2. If the demo is not tagged yet (`.demo-builder/library.json` missing), tag it from the research:
   `python _tools/library/library.py tag --industry "<industry>" --app "<kind of app>"`.
3. Ask in one AskUserQuestion (skip anything they already said):
   - "How did it go?" with "Won", "Lost", "Still open" (Recommended when they do not know yet),
     "No decision".
   - Then, in their own words (one free-text question or the chat): what landed, what missed, and
     one thing to do differently next time.
4. Record it, one `--landed`, `--missed` and `--next` per point, in plain words, people as roles:
   `python _tools/library/library.py outcome <won|lost|open|no-decision> --landed "..." --missed "..." --next "..."`
   It also marks the pieces this demo saved to the library with the outcome.
5. If they name a screen, flow or animation that landed and it is not in the library yet, save it
   the way the handover skill's section 6b says (code with placeholders, role labels, its
   screenshot), with the outcome already known.
6. A correction that should hold for every future demo ("never open on the dashboard for CFOs")
   is also a standing rule: `python _tools/scaffold/dc.py feedback "<their words>"` for this demo,
   and the `--next` line carries it to the next ones.
7. Reply in two or three lines: what was recorded, and that the next demo will read it. For a
   still open deal, add: "Say debrief again when you hear back."

## Rules

- Never record a person's name, contact details, or anything personal or sensitive about anyone
  in the meeting. Roles only.
- Never copy one customer's confidential facts into the library; lessons are about what worked,
  not about the customer's business.
- The library is shared with whoever can open its folder. If they ask to share it with the team,
  tell them to point it at a shared folder: `python _tools/scaffold/dc.py set library "<folder>"`
  (or set DEMO_BUILDER_LIBRARY on each computer).
