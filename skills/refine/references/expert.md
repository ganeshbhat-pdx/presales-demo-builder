# Refining the Instant Expert pack (checkpoint `expert`)

The pack is internal preparation for whoever runs the demo. Its content lives in
`04_Demo/expert/expert.json`; the page is built from it, so notes become JSON edits, never
edits of the HTML. Rules and limits: `../instant-expert/references/expert-json.md`.

## Open it

`review --artefact expert --stage expert [--hash "#<section>"]`

Sections: `#customer`, `#industry`, `#processes`, `#jargon`, `#measures`, `#world`,
`#insider`, `#bridge`, `#tough`, `#quiz`, `#cheat`. These are places on one long page, not
screens: pins stay on whatever section they were dropped in, wherever the page is scrolled.

Say, for example: "Your Instant Expert pack is open on the right. Pin anything that reads
wrong or is missing, or tell me here." Suggest one thing to try ("Try the flashcards in the
jargon decoder.").

## From a note to the change

- A pin's `text` is what the page says: search `expert.json` for it (a term's `term`, `plain`
  or `sentence`; a process step; a tough question; a quiz option).
- A wrong fact: correct it with a source (`sourceIds`) or mark it `illustrative: true`; never
  leave `unverified`. A fact the person knows from the customer goes in as their input, by
  role, never by name.
- "Add a word", "explain X": add the jargon entry with `pronounce`, `tts` and `notToConfuse`
  inside the 8 to 40 limit; the briefing reads `tts` later.
- A note about the prototype link ("See it in the prototype" goes to the wrong place) means a
  scene changed: `python _tools/expert/build_expert.py --scenes` lists the real ones.

## Apply and check

1. `refine snapshot --stage expert` (keeps expert.json, expert.md, summary.json and the page).
2. Edit `04_Demo/expert/expert.json` with the Write or Edit tool.
3. `python _tools/expert/build_expert.py` (validates first; fix every plain message it prints).
4. `python _tools/expert/check_expert.py` until it ends `Result: PASS`.

## Before and after

`python _tools/refine/compare.py --stage expert --hash "#<section of the note>"` (the capture
opens the page at that section; pins are not drawn on section views, the page itself shows
them ticked). One picture per section that changed, at most three.

## Verdict and hand back

Perfect: `refine approve --stage expert`; hand back to the instant-expert skill at its step 7
(invoke it with args `after expert` if it is not in this conversation), which finishes the stage
and offers the quiz in one line; `build-demo` then carries on to the plan by itself. If the
pack's words changed, the For PDX briefing and demo script pick them up when their stages run;
say so in one line only if they are already made.
