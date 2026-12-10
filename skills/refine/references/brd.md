# Refining the BRD (checkpoint `brd`)

The Business Requirements Document is a PDF, so it takes no pins: people see its pages as
pictures and give notes in the chat, by page ("page 7, the second table"). It is built from
`05_BRD/brd.json`, `02_Requirements/reqs.json` and screenshots of the frozen prototype
(`../brd/SKILL.md`). Never unfreeze the prototype for a BRD note unless they ask.

## Show it

1. The page pictures: `05_BRD/qa/page-NN.png` (written by `build_brd.py`). Send the cover and
   the two or three pages most worth a look with `SendUserFile` (`display: "render"`), or the
   BRD card (`python _tools/studio/card.py brd`) for the whole document at a glance.
2. Give the full path (`dc name brd --path`); `python _tools/brd/build_brd.py --open-only` opens
   it in their PDF viewer.
3. Say, for example: "Here are the key pages of the requirements document. Tell me what to
   change, with the page number if you can."

## From a note to the change

- Wording of a requirement, its class, phase, priority or acceptance: `reqs.json` (then
  `python _tools/plan/reqs_check.py`), so the prototype, the BRD and the sizing agree.
- Anything else in the document: `05_BRD/brd.json` (`../brd/references/brd-json.md`).
- A screenshot: it comes from the frozen prototype and its figure list; a wrong picture means
  the figure's scene in `05_BRD/figures.json`.
- Sizes stay relative (S, M, L), never days or dollars; no cost framing.

## Apply and check

1. `refine snapshot --stage brd` (keeps brd.json, figures.json and the PDF).
2. Edit the source files with the Write or Edit tool.
3. `python _tools/brd/build_brd.py`, then `python _tools/brd/build_brd.py --check`, until clean.

## Before and after

`python _tools/refine/compare.py --stage brd --pdf-pages <pages the notes named>`: one picture
per page, changed areas outlined. If the change moved content to other pages, say so in one
line and compare by the new page numbers too.

## Verdict and hand back

Perfect: `refine approve --stage brd`; hand back to the brd skill at its step 9 (invoke it
with args `after brd` if it is not in this conversation), which closes its stage; `build-demo`
then carries on to sizing or handover by itself.
