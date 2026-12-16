# The handover gate in detail

All seven checks (plus the Instant Expert check when `artefacts.instantExpert` is true and the
Solution Blueprint check when `02_Requirements/blueprint.json` exists) run every time, in this
order, and the gate passes only when one full run is clean. Fix everything a run finds, then run them all
again (a fix in one place can break another).

## 1. `python _tools/prototype/check_proto.py --scenes`

The prototype's own contract: scripts parse, no outside addresses, no dashes, the three briefing
slots, the credit line, the PROTOTYPE chip, "All data is fictional", under 16 MB, no private
names, and every scene boots without a script error. Fix through the prototype skill's splice
method. Warnings: read them; "starter content not replaced" at handover is a real problem.

## 2. `python _tools/plan/reqs_check.py`

Validates `02_Requirements/reqs.json` and rewrites `02_Requirements/counts.json`. The register is
the truth for every count in every deliverable. When it fails, fix the register (plan skill), then
everything built from it is stale (check 4 will say so) and must be rebuilt.

## 3. `python _tools/qa/sweep.py`

Reads the root deliverables (the Instant Expert and the Solution Blueprint among them),
`03_Prototype` (not snapshots, qa, artifact or review), `04_Demo` (not its review folders) and
`05_BRD/build`, including PDF, xlsx and docx text, plus every file and folder name in the project
(except `00_Inputs`, `_superseded`, `_tools`). Review copies made by the refine loop are never read:
they are never handed over. `--json` gives the same findings as data.

| check | what it found | how to clear it |
|---|---|---|
| `dash` | an em or en dash: the character, a `\u2014` / `\u2013` escape, `&mdash;` `&ndash;` `&#8212;` `&#8211;`, CSS `\2014`, or one in a file or folder name | rephrase in the source (comma, colon, full stop, "to"); rename the file (`dc name <kind>` gives the right name) |
| `phrase` (AI speak) | delve, seamless, leverage, cutting-edge, robust, unlock value, game-changer, elevate, empower, world-class and similar | say the plain thing ("use", "works without re-keying", "reliable") |
| `phrase` (contract speak) | hereby, herein, whereas, notwithstanding, pursuant to, indemnify, binding commitment | plain English; the BRD describes, it does not contract |
| `phrase` (price framing) | "cost drivers" anywhere; in documents also prices, dollar amounts, day rates, person-days, FTE, headcount, pricing | "considerations"; relative S/M/L size only; no money and no effort numbers in client documents (the sizing workbook's own input cells are the one exception and are not flagged) |
| `personal` | an email address or an Australian phone number | remove it; refer to the role. Fictional seed data may use `@<name>.example` addresses and the reserved fictional numbers (0491 570 xxx, 0491 571 xxx, 0491 572 xxx, (0x) 5550 xxxx, (0x) 7010 xxxx) |
| `name` | a name from `.demo-builder/private-names.txt` (real people found in the inputs) | describe the person by role, in every copy (BRD, script, narration, prototype) |
| `leak` | presenter, internal or scope wording on a customer-visible prototype screen (presenter notes, talk track, internal, For PDX, BRD, work package ids, Build Plan, Success Agreement), or a codename from `.demo-builder/codenames.txt` | take it out of the product; presenter text belongs in the demo script, scope in the BRD. The For PDX briefing slots are internal by design and are not checked for this |
| `external` | an http(s) address in the prototype | inline it or remove it: the prototype must run offline |
| `counts` | "<n> requirements / roles / work packages / decisions / open questions / rules / integrations / screens / areas" where n is not a count in the register (any total or per-area, per-class, per-phase, per-role, per-screen, per-work-package count is accepted) | the number was typed by hand or the register changed: rebuild the file from the register, or write the sentence so the number is computed |
| `unreadable` | a file the sweep could not open | rebuild it; a broken PDF or workbook cannot be handed over |
| `overlay` | a deliverable carries the refine loop's review overlay | rebuild it from its source (check 7 says the same) |
| `vendor` | a named platform, product or vendor (Okta, Entra ID, Salesforce, SAP, SharePoint and so on) that the customer's files never name, in a client deliverable or the script | say it generically ("your sign-in", "your records system") and add it to the BRD's open questions. If a public source shows this customer really uses it, add a line `<Name> \| <url or file reference> \| <date>` to `.demo-builder/confirmed-systems.txt` and the finding clears. A passage that already says "to confirm" or "open question" is not flagged |
| `madeup` | a prototype persona with a made-up personal name | use a role label: "Admin 1", "Consultant A", "Centre Manager 2"; initials follow the label ("A1", "CA") |
| `masks` | a customer screenshot flagged as showing real names with no masked copy, or `05_BRD/figures.json` / `brd.json` still using the unmasked original | `python _tools/qa/mask_names.py grid`, `box`, `apply`, look at the result, then point the source at `mask_names.py masked <file>` and rebuild |

## 4. `python _tools/qa/freshness.py --gate`

| finding | means | do |
|---|---|---|
| missing: a deliverable | its artefact is on but the file is not at the root | run that stage's skill |
| missing: figure shot | a figure in `05_BRD/figures.json` was never captured | `python _tools/qa/shots.py` |
| stale: figure shots older than the prototype | the prototype changed after the BRD figures were taken | `python _tools/qa/shots.py`, then rebuild the BRD |
| stale: run-sheet | the presenter script or the prototype changed after it was built | rebuild it (demo-script skill) |
| stale: BRD | `reqs.json`, `brd.json` or a figure shot changed after it was built | rebuild it (brd skill) |
| stale: sizing workbook | `reqs.json` changed after it was built | rebuild it (sizing skill) |
| provenance: BRD or sizing workbook | the file at the root was not written by `build_brd.py` / `build_workbook.py` (for example made by hand to save time), or changed after they built it | rebuild it with the `brd` or `sizing` skill; never hand over a hand-made one |
| stale or missing: briefing | `briefing.json` changed after it was embedded, or the slot is still empty | embed it again (pdx-briefing skill) |
| stale: Instant Expert | `expert.json` changed after the page was built | `python _tools/expert/build_expert.py --shots`, then check 8 |
| stale or missing: Solution Blueprint | `blueprint.json`, `reqs.json` or the prototype changed after it was built (it is expected once `blueprint.json` exists) | `python _tools/blueprint/build_blueprint.py --shots`, then check 9 |

Order when several are stale: prototype, shots, BRD, workbook, run-sheet, briefing embed, then the
Instant Expert and the Solution Blueprint (both read the prototype). The embed changes the
prototype file, so if the briefing is re-embedded after the shots, run `python _tools/qa/shots.py`
once more and rebuild the BRD only if its figures changed.

## 5. `python _tools/qa/shots.py --probe`

The same six-size measurement as the Test step (see the verify skill's `references/checks.md`).
Anything above zero: fix it like the Test step does, then the shots and the BRD are stale again.

## 6. `python _tools/qa/check_motion.py --gate`

The motion check from docs/DESIGN.md 16.4 ("animations can't be too fast or too slow"). It reads
every HTML deliverable (the prototype with its For PDX player, the run-sheet, the Instant Expert
pack, the Demo Studio), runs each in a headless browser with reduced motion switched on, and
ends `Result: PASS` or `Result: FAIL` (exit 1). With `--gate` only the prototype's own screens
can fail it; the bounds, the report and every fix are in the verify skill's
`references/motion.md`.

| failure | means | do |
|---|---|---|
| `too slow (over 900 ms)` / `too fast to see (under 120 ms)` | a transition, animation or script tween outside 120 to 900 ms | use the shared tokens (`--dur-micro` 160ms, `--dur-ui` 240ms, `--dur-move` 420ms, `--dur-story` 700ms); split a long draw into steps |
| `a count-up of N ms` | a number counts up faster than 900 ms or slower than 1400 ms | 1200 ms |
| `story beat ... shows for N s; its W words need M s` | the opening story moves on before it can be read | hold that beat for the time given, or show fewer words; never speed the story up |
| `story beat ... over the 14 s cap` | a beat drags | split it or cut what is on screen |
| `with reduced motion on, ... still moves` | the page ignores the person's "less motion" setting | cover it with the reduced-motion rule; script tweens check `reduced()` first |
| `the page moves ... but never checks prefers-reduced-motion` | no reduced-motion handling at all | add it (the starter's rule is the model) |

Fix through the prototype skill's splice method, then run the whole gate again: a prototype
change makes the shots and the BRD figures stale (check 4).

`Template motion` lines (For PDX player, run-sheet, Instant Expert, Demo Studio) never block:
those pages are rebuilt from the plugin's own templates, so an edit here would be undone. Put
one line about them in the notes (below) and leave the pages alone.

## 7. `python _tools/refine/make_review.py --check`

The refine loop (DESIGN 17.2) reviews HTML pieces through review copies in `review/` folders
(`03_Prototype/review/`, `04_Demo/review/`, `04_Demo/expert/review/`, `02_Requirements/review/`,
`.demo-builder/studio/review/`), each carrying a Feedback overlay. Those copies never leave the
machine. This check fails (exit 1, `Result: FAIL`, naming the file) when a deliverable at the
root, in `_superseded/` or the Demo Studio page carries the overlay. Clear it by rebuilding that
deliverable with its own stage's build (the prototype from its fragments and `splice.py`, the
pack with `build_expert.py`, the blueprint with `build_blueprint.py`, the run-sheet with
`build_runsheet.py`); never strip the overlay by hand. Review folders are left out of the handover
table and the tidy.

## 8. `python _tools/expert/check_expert.py` (Instant Expert pack only)

Run it when `artefacts.instantExpert` is true. It prints one OK, WARN or FAIL line per check and
ends `Result: PASS` or `Result: FAIL` (exit 1).

| failure | means | do |
|---|---|---|
| the page or `expert.md` is missing or older than `expert.json` | content changed after the build | `python _tools/expert/build_expert.py --shots`, then check again |
| a deep link is not a scene in the prototype | the prototype changed after the pack was linked | the instant-expert skill's refresh (`references/refresh.md` in that skill) |
| a fact without a source, a dash, a name, contact details | a content slip | fix `04_Demo/expert/expert.json`, build, check again |
| the cheat sheet prints on more than one page | too much on it | shorten the `cheatSheet` lines; never smaller text |

`sweep.py` already reads it (a root deliverable, and everything under `04_Demo/expert/`): a
`phrase` finding about prices or dollar amounts in its industry economics is fixed in
`expert.json` by saying it without the amount, then build and check again. Prototype changes made
to clear checks 1, 5 or 6 can break its links, so this check runs after them.

## 9. `python _tools/blueprint/check_blueprint.py` (Solution Blueprint only)

Run it when `02_Requirements/blueprint.json` exists (the plan's solution design; the salesperson
may have said "not now"). It prints PASS, WARN, NOTE or FAIL lines per check and ends `Result:
PASS` or `Result: FAIL` (exit 1).

| failure | means | do |
|---|---|---|
| `gallery`: a class the prototype does not have | the prototype changed after the blueprint was built | `python _tools/blueprint/build_blueprint.py --shots`; still failing: change that component's kind or markup in blueprint.json (solution-design skill) |
| `page`: missing or older than blueprint.json or the prototype | content or the prototype changed after the build | `python _tools/blueprint/build_blueprint.py --shots`, then check again |
| `ids`: a screen, role, integration or work package not in the register | the register changed after the blueprint | update blueprint.json to the register, rebuild |
| `estimates`: hours, days or money | an estimate slipped in | relative S, M, L only |
| `engagement`: the platform disagrees with the confirmed engagement | the engagement changed after the blueprint | redo the platform parts (solution-design skill), rebuild |
| `sources`, `names`, `dashes`, `agents` | a content slip, or an agent that changes data with no person checking it | fix blueprint.json, rebuild, check again |

It runs last: a prototype change made for an earlier check can break its gallery.

## Notes for the handover

Pick the ones that apply, at most four, in plain words:

- Open decisions: "<n> questions are still waiting on <customer>; they are listed in the BRD."
  (`counts.json` and `reqs.json` decisions without an answer.)
- Sizing workbook: "The workbook's totals calculate when you open it in Excel."
- For PDX briefing: "The For PDX briefing inside the prototype is internal. Close it before you
  share your screen; the private link leaves it out."
- No voice consent: "The briefing plays as timed captions without a voice."
- Instant Expert quiz, when the answer in SKILL.md section 6 was "Later": "Take the quiz before
  the demo, here in the chat (say quiz me) or at the end of your Instant Expert pack; aim for 80
  per cent." The pack is internal: never on a shared screen.
- Solution Blueprint: "The Solution Blueprint is internal to PhoenixDX: share it with the
  architects, never with the customer."
- Motion in the plugin's own pages, when check 6 listed `Template motion` failures: "A few
  animations in the internal pages (<which: the For PDX briefing, the run-sheet, the Instant
  Expert or the Studio>) are not yet within the motion guidelines. They are not in the
  customer's prototype and do not affect the demo."
- Frozen with a known defect: say what and where, in one line.
