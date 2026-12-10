# Checks before the user sees the script

## 1. The builder (automatic)

```
python _tools/script/build_runsheet.py --shot --pdf     build, screenshots, print copy
python _tools/script/build_runsheet.py --check-only     the same checks, writes nothing
python _tools/script/build_runsheet.py --dump-demo      the prototype's roles, screens, scenes
python _tools/script/build_runsheet.py --draft-md       first Demo Script draft from the JSON
```

Exit 0 means every check passed. Exit 2 means problems were found and nothing was written;
each is listed in plain words with where it is (Part, step). Exit 1 means it could not run
(no project, no presenter script, or a Demo Script already exists for `--draft-md`).

What it checks:

| Check | Fails when |
|---|---|
| JSON | the file is not valid JSON (line, column and a plain hint are given) |
| Shape | a required field is missing or the wrong type, a step is empty, two parts share an id |
| Minutes | the parts do not add up to `minutes`, or the kept parts do not add up to `cut.minutes` |
| Dashes | any em dash or en dash, including their HTML entities and escape codes, in the JSON or the Demo Script |
| Roles | a part's `role` is not a role in the prototype |
| Links | a deep link opens a screen, role or scene the prototype does not have (read live from `window.DEMO`) |
| Targets | a step's `target` is not a valid CSS selector, or matches nothing on the step's own screen (each link is opened through `DEMO.go`; a hidden match is a warning) |
| Optional fields | `viewport` is not `phone` or `desktop`, `live` or `short` is not true or false, a live step has no link |
| Leaks | a SAY line or Note (30 characters or more) appears inside the prototype |
| Drift | the Demo Script is missing a SAY, DO, Note, question, answer, recovery row or checklist item from the JSON, has one the JSON does not, or a part heading or its minutes differ |
| Unfinished | the Demo Script still has a `WRITE` comment, a `{{placeholder}}` or the template notes |
| Stale (`--check-only`) | the run-sheet was built from an older script or for an older prototype |

Warnings ("Worth a look") do not stop the build. Read each one: a link that signs in as a
role that cannot see that screen is fine only if the step is about the refusal.

### "Links: NOT checked"

Not a pass. Causes and fixes:

| Reason given | Fix |
|---|---|
| the prototype file is not there yet | the prototype stage is not finished; finish it first |
| no Chrome or Edge was found | run `python _tools/scaffold/doctor.py`; the toolchain needs a browser |
| the prototype has no window.DEMO | the prototype does not follow the runtime contract; that is a prototype defect, send it back |
| DEMO.ready stayed false | the prototype fails to finish loading; open it in the browser and read the console |
| --no-browser | only for quick re-checks; run once without it before you finish (the run-sheet's checks card then says "Not checked" in amber) |

## 2. Your own read-through (the builder cannot judge these)

Work through every line. Fix what you find; do not report a list of defects to the user.

- [ ] Every number said aloud is visible on that screen, computed by the prototype, or
      labelled illustrative. Compare against `DATA` and the screen, not memory.
- [ ] Every DO line matches a real label or control on that screen (open the deep link if
      unsure).
- [ ] The opening says what this is, that the data is invented, and keeps time for questions.
- [ ] Every role in the prototype has a part, or a stated reason for not having one.
- [ ] Every open question in `reqs.json` is asked in the close.
- [ ] Later-phase and AI items are called options wherever they appear.
- [ ] No platform claim (no OutSystems, ODC or any product name for how it was built).
- [ ] No real person's name (check `.demo-builder/private-names.txt`); personas are the
      prototype's fictional ones.
- [ ] No cost or price talk, no estimates, no headcounts, no competitor names, no claims
      about what their current systems cannot do.
- [ ] Australian English; dates as DD Month YYYY; no AI speak.
- [ ] "What this is", "Staying credible" and "What is deliberately not in here" are true of
      this prototype.
- [ ] Anything marked "Internal only" is in the Demo Script, never in a SAY line.
- [ ] With an Instant Expert pack: every industry term in a SAY line is used the way the pack's
      "Words you will hear" uses it, none from its "avoid" list; every likely question that is
      also one of its tough questions has the same answer in both; every industry figure said
      aloud carries its basis (sourced, or "typically" for an illustrative one).
- [ ] After step 6b: `python _tools/expert/check_expert.py` printed `Result: PASS`, so every
      link in the pack opens a real screen of this prototype.

## 3. Look at it

- `04_Demo/qa/runsheet-1440x900.png` and `04_Demo/qa/runsheet-1920x1080.png`: rail fits,
  the clock bar is one row, the current step is obvious, nothing clipped or cut with an
  ellipsis, Before you start shows the run order once (rail) plus the pictures.
- Motion: `python _tools/qa/check_motion.py --gate` must pass on the run-sheet (every
  animation 120 to 900 ms, toasts held for reading time, nothing moves under reduced motion).
- `04_Demo/qa/thumbs/`: one picture per link, viewport and target. Open two: a ringed one
  (the ring sits on what the DO points at) and, when the script has phone steps, a phone one
  (390 x 844, the real phone layout). A ring on the wrong thing means the `target` is too broad.
- `04_Demo/qa/runsheet-print.pdf`: render a few pages with PyMuPDF
  (`page.get_pixmap(dpi=70)`) and look for orphaned headings or cut-off text.
- If a browser you can drive is available (never the user's shared browser pane while they
  are using it), open the run-sheet over the project's preview server, click two step
  links and check they drive the same prototype window on the right screen.

## 4. After the user's review, and after any prototype change

Run `--check-only`. It must pass before the stage is marked done again, and again at
handover. With an Instant Expert pack, `python _tools/expert/check_expert.py` must pass too
(its deep links are checked against the prototype); if it fails on a link, run SKILL.md step 6b.
