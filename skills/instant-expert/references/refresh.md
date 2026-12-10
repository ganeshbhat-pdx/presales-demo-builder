# Refreshing the Instant Expert (after the prototype, during the demo script)

Load this when `04_Demo/expert/expert.json` already exists and the prototype or the demo
script has changed: the demo-script stage sends you here, or the salesperson asks to update
the crash course. Do not research again unless they ask; change only what moved. If the
`expert` stage is already done, leave its status alone (the demo-script stage owns the
current stage); just rebuild and check.

1. `python _tools/expert/build_expert.py --scenes`
   Lists the prototype's scenes (hash, title, role). Use only these hashes.
2. Link the processes: set `prototypeScene` on each step a scene shows (a step may share a
   scene with another). Clear any `prototypeScene` whose scene no longer exists.
3. Measures: set `scene` on each measure a screen visibly moves, and write `howPrototypeMoves`
   as what the presenter will point at.
4. Demo bridge: one row per pain the demo answers (5 to 8 rows), in the order of the demo.
   `pain` in their words, `processStep` the step where it happens, `scene` the hash the demo
   uses, `say` a line that matches the demo script's SAY lines in spirit (read
   `04_Demo/presenter-script.json` when it exists, so the two never contradict).
5. Tough questions: add the questions in `presenter-script.json` `questions` that are not
   already there (same answers, never different ones), and any new objections from feedback.
6. Quiz: add or swap two or three questions about what the demo shows (still 10 to 15 in
   total).
7. The kind of engagement: if the plan confirmed a different type from the one the pack's
   "Platform" words assumed, swap them as `merging.md` ("The platform's words") says, and drop
   "likely" from the "What would you build it on?" answer.
8. `python _tools/expert/build_expert.py --shots`, then `python _tools/expert/check_expert.py`
   until `Result: PASS` (every deep link is now checked against the prototype).
9. Tell the salesperson in one line what changed ("The crash course now links each process
   step to the matching prototype screen, with 7 demo talking points.") and, if they have not
   yet, to take the quiz again.
