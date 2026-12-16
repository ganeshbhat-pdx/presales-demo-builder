---
name: sizing
description: Make the sizing workbook that goes with the BRD. A blank Excel workbook listing every requirement and work package, ready for the solution architects to type in effort and a day rate, with the totals worked out for them. Use after the BRD, or when you say "make the sizing workbook", "the architects need the spreadsheet" or "update the sizing workbook".
user-invocable: false
---

# Sizing workbook (stage `sizing`)

One file at the project root: `<Customer> <Project> - Sizing Workbook.xlsx`, built by
`python _tools/sizing/build_workbook.py` from the same requirement register as the BRD, so the two
cannot disagree.

| Sheet | Holds |
|---|---|
| README | what the workbook is, the two input cells (day rate, contingency) and how to use it |
| Requirements | every requirement with class, phase, priority, size, work package, screens, source, decision; yellow "Workshop decision" and "In estimate" columns |
| WorkPackages | one row per package: requirement count (formula), yellow low / likely / high effort in days, expected days (three-point average), cost (blank until every input is filled), totals per phase, a register check |
| Decisions | every decision, with yellow cells for the customer's answer, the date and the owner's role |
| Rules, Integrations | for reference |

It opens **blank**: no effort, rate or cost is ever filled in. The architects type the numbers; Excel
does the arithmetic. openpyxl cannot calculate, so the formulas only show results once the file is
opened in Microsoft Excel (they recalculate on open).

Commands run from the project root. `python` means `toolchain.python` from `.demo-builder/project.json`.

## Talking to the salesperson

- Plain words. Never show tool names, JSON or sheet formulas. Give only the workbook's full path.
- Open with the verdict, under about 6 lines.
- Record any correction at once: `python _tools/scaffold/dc.py feedback "<their words>"`.

## Steps

### 1. Start

1. `python _tools/scaffold/dc.py stage sizing doing`
2. Read `.demo-builder/feedback.md` and `.demo-builder/project.json`. If `artefacts.sizingWorkbook` is
   false: `python _tools/scaffold/dc.py stage sizing skipped --note "workbook switched off"`, say so in
   one line, stop.
3. The BRD should be built first (`05_BRD/brd.json` gives the workbook its version line, package
   descriptions and decision notes). If the BRD stage is not done, build the workbook anyway from the
   register and say the version line will appear once the BRD exists.

### 2. Build

1. `python _tools/sizing/build_workbook.py`
2. If it stops because the workbook at the root **already has figures typed into it**, do not
   overwrite it. Ask with AskUserQuestion:
   - "Keep their figures (Recommended)": nothing changes; the architects carry on in the current file.
   - "Start a fresh blank workbook": their filled copy is kept in the superseded folder and a new
     blank one replaces it.
   Only on the second answer run `python _tools/sizing/build_workbook.py --force`.
3. If it reports a register problem, fix `02_Requirements/reqs.json` (plan stage rules), run
   `python _tools/plan/reqs_check.py`, and build again.

### 3. Self-check

- The build printed `DELIVERED:` and "inputs blank".
- Its counts (requirements, work packages, decisions) match `02_Requirements/counts.json` and the BRD.
- Nothing in it names a person; owners are roles.

### 4. Deliver and finish

1. `python _tools/sizing/build_workbook.py --open-only` opens the workbook at the root as it is.
2. `python _tools/scaffold/dc.py stage sizing done --note "<n> requirements, <n> work packages, blank"`
3. Show it, as the `sizing` row of `../build-demo/references/visual-moments.md` (from this
   skill's base directory) says: `python _tools/studio/build_studio.py`, then
   `python _tools/studio/card.py stage --stage sizing --facts "<n> work packages" "<s> small, <m> medium, <l> large" "Ready for the architects"`
   (numbers from `02_Requirements/counts.json` `workPackagesBySize`), sent with `SendUserFile`
   (`display: "render"`), or the stage widget when the inline visual tool is offered. If the
   card fails, skip the picture silently.
4. Beside it, two or three plain lines, for example: "The sizing workbook is ready for
   the architects: 11 requirements in 6 work packages, with yellow cells for effort and a day rate. It
   works out the totals once it is opened in Excel. C:\...\Harbourline Freight Dispatch Modernisation -
   Sizing Workbook.xlsx"

## Notes

- Made only here: `build_workbook.py` stamps the workbook it writes, and the handover gate fails
  one made any other way. Never write a stand-in workbook to save time.
- The workbook gives the architects a structure, not an estimate. Never type effort, rates or costs
  into it, and never quote a figure from it in any document.
- If the salesperson says another tool does the sizing, keep the workbook switched off
  (`python _tools/scaffold/dc.py set artefacts.sizingWorkbook false`) and mark the stage skipped.
- After the register or the BRD changes, rebuild it so the two stay in step.
- The Solution Blueprint (`02_Requirements/blueprint.json`, when it was made) describes how each
  work package would be built; the workbook's sizes always come from the register (S, M, L), and
  its package ids must match the blueprint's. A mismatch is fixed in the register or the blueprint,
  never in the workbook.
- When this stage is done, the demo carries on to the handover by itself.
