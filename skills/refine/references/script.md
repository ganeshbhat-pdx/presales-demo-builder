# Refining the demo script and run-sheet (checkpoint `script`)

Both come from one source, `04_Demo/presenter-script.json`; the Demo Script (plain words) and
the presenter run-sheet (the page the presenter keeps open) are built from it, so a change made
in one place cannot drift (`../demo-script/SKILL.md`). The run-sheet shows every part and step,
so it is the page people pin.

## Open it

`review --artefact runsheet --stage script [--hash "#part-<part id>"]`

Say, for example: "The run-sheet is open on the right: every step and what to say. Pin any line
you would say differently, or tell me here." The Demo Script itself is plain text; for its
wording the chat is fine, and its full path is `dc name demoScript --path`.

## From a note to the change

- A SAY line, a step, a timing, a question and answer, a recovery line: its entry in
  presenter-script.json, and the same change in the Demo Script (edit it directly; never
  `--draft-md --force` on a script the person has read).
- "Shorter": change `minutes` and the cut, and ask which parts go with AskUserQuestion and a
  timeline preview.
- With an Instant Expert pack, SAY lines use its words the way its sentences do and never a
  word on its avoid list.
- A link that opens the wrong screen: the step's `at` must be a real scene
  (`python _tools/script/build_runsheet.py --dump-demo` lists them).

## Apply and check

1. `refine snapshot --stage script` (keeps the JSON, the Demo Script and the run-sheet).
2. Edit the JSON and the Demo Script with the Write or Edit tool.
3. `python _tools/script/build_runsheet.py`, then `--check-only`, until both are clean
   (`../demo-script/references/checks.md` explains every message).
4. Questions or scene links changed: run the instant-expert refresh as the demo-script skill
   says.

## Before and after

`python _tools/refine/compare.py --stage script --hash "#part-<part id>"` (or no hash for the
top of the page).

## Verdict and hand back

Perfect: `refine approve --stage script`; hand back to the demo-script skill at its step 8
(invoke it with args `after script` if it is not in this conversation), which closes its stage;
`build-demo` then carries on to the For PDX briefing (or the BRD) by itself.
