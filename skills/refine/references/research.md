# Refining the research (checkpoint `research`)

The research is seen on the Demo Studio's research wall: themes, angles, sources, personas,
processes and the palette. Only `board.py` writes the board and `research.md`; your own words
go in `01_Research/research-notes.md` (`../research/SKILL.md`, "One writer"). The research skill
calls this loop at its step 11, once every angle is in.

## Open it, and ask the first question at once

1. `python _tools/studio/build_studio.py` (the review copy is made from the Studio page).
2. `review --artefact research --stage research --hash "#research-wall"`, then open it in the
   pane (the skill's step 2).
3. The picture: `python _tools/studio/card.py research` and send the PNG it prints with
   `SendUserFile` (`display: "render"`, caption "What we learnt about <customer>").
4. In the same message, the research checkpoint question from
   `../research/references/checkpoint.md` (themes, coverage and words as previews, from
   `python _tools/research/board.py --previews --json`), after one line such as: "Here is what we
   learnt about <customer>, on the right. Pin anything that is wrong or missing, or answer here."

| their answer | means |
|---|---|
| "Looks right" | Perfect: approve straight away (step 6 of the skill) |
| "Something is wrong" / "Something is missing", pins, or typed notes | a round: steps 3 to 6 of the skill |

## From a note to the change

| Note | Change (the research skill's own method) |
|---|---|
| a finding is wrong | `python _tools/research/board.py --drop "<words from its title>"`, then `dc feedback "<their words>"`; add what they told you as an `inputs` line (`checkpoint.md`, "Acting on the answer") |
| an angle is thin or missing | research it again with one researcher for that angle, append through `board.py` as the research skill does |
| a theme is worded badly | rewrite its `theme` line (`01_Research/inbox/themes.jsonl`, appended again) or the words in `research-notes.md` |
| the colours | `python _tools/research/contrast.py propose <hex> <hex>`, ask with swatch previews, then update `palette.json` the way the research skill does and `board.py --import-palette` |

## Apply and check

1. `refine snapshot --stage research` (keeps research.md, board.json, palette.json,
   site-colours.json and the Studio page).
2. Make the changes as above, then `python _tools/research/board.py` (rebuilds research.md).
3. `python _tools/research/check_research.py` must pass.
4. `python _tools/studio/build_studio.py`, then rebuild the review copy (step 2 of the skill).

## Before and after

`python _tools/refine/compare.py --stage research --hash "#research-wall"` (palette notes:
`--hash "#palette"`). The research card (`python _tools/studio/card.py research`) is the
alternative when the wall barely moved.

## Verdict and hand back

Perfect: `refine approve --stage research`; hand back to the research skill at its step 12
(invoke it with args `after research` if it is not in this conversation), which closes the stage
with no second picture; `build-demo` then carries on to the Instant Expert (or the plan) by
itself.
