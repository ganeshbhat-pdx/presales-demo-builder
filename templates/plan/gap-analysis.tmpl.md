# {{Customer}} {{App}}: gap analysis

**What was assessed:** {{one of: the existing prototype (file name) / the colleague's reference app (file name) / the legacy app, from its screenshots and source / the plan itself, because nothing exists yet (a new build) / the plan itself, beside the existing product it extends (a new build)}}
**Against:** `02_Requirements/reqs.json` ({{counts.requirements}} requirements) and the sources listed below.
**Date:** {{DD Month YYYY}}

<!-- guide: How to fill this template.
- Replace every {{...}} and delete every guide comment, including this one.
- Some parts come in two versions, each between a marker line naming its kind ("variant: modernisation" or "variant: new-build") and an "end variant" marker line. Keep the version for projectType in .demo-builder/project.json (a project that extends an existing product is a new build), delete the other, then delete every marker line.
- Measure, do not guess: line counts, contrast ratios, viewport overflow, keyboard paths. Give the number.
- Every gap traces to requirement ids and to a source document and place.
- When nothing exists yet (a new build from an empty folder), the question becomes "does the plan cover everything the sources ask for?": the Coverage table checks every source want, pain, rule, role and success criterion has a requirement, a screen and, if it is demoed, a scene. Drop the sections that only apply to existing software.
- No em or en dashes. Australian English. Roles, never people's names. -->

## Context

<!-- guide: What exists today, where it lives in 00_Inputs, and its measured size and shape (for example "one HTML file, 2,012 lines, script from line 502"). A new build with nothing to assess says so in one line ("Nothing is built yet; the customer's work runs on phone calls and spreadsheets today."). Then the governing sources, each read in full, and the requirement ids each contributes. -->

{{What exists and its measured shape, or that nothing exists yet.}}

| Source | What it is | Requirements it contributes |
|---|---|---|
| `{{00_Inputs/...}}` | {{plain description}} | {{ID range}} |

<!-- variant: modernisation -->
## Verdict: does it do what it is supposed to do?

<!-- guide: Open with the verdict in bold: **Yes.**, **Mostly yes.**, **Partly.** or **No.** Then two or three sentences: what genuinely works (implemented, not faked) and what does not. Then one bold line that counts the problems by kind. -->

**{{Mostly yes.}}** {{What genuinely works, with ids.}}

**But there are {{n}} functional gaps{{, n accessibility defects, n design drifts}}.**
<!-- end variant -->
<!-- variant: new-build -->
## Verdict: does the plan cover everything they asked for?

<!-- guide: Open with the verdict in bold: **Yes.**, **Yes, once the gaps below were closed.**, **Partly.** Then two or three sentences: what the plan covers, which of their words had no requirement until this check (and what was added), and what stays an open question. Count the Coverage rows; never type the number from memory. -->

**{{Yes, once the gaps below were closed.}}** {{What the plan covers, with ids, and what this check added.}}

## Coverage: every want, pain, rule, role and success measure

<!-- guide: One row per thing a source says: a want, a pain, a rule, a role, a success measure or something they put out of scope. Requirements names the ids that answer it (a rule names its BR id too). Screen and Scene say where the prototype shows it, or "not shown" with the reason (an integration, a later phase, out of scope). A row with no id is a gap: fix the register first, then list it under Functional gaps with what was added. -->

| # | They said (short quote) | Kind | Source | Requirements | Screen | Scene |
|---|---|---|---|---|---|---|
| 1 | {{quote}} | {{want / pain / rule / role / success / out}} | {{doc, ref}} | {{IDs}} | `{{screen}}` | `{{scene, or not shown}}` |
<!-- end variant -->

## Functional gaps

<!-- guide: Modernisation: what the existing software does wrong or not at all. New build: what the Coverage check found uncovered, and the requirement added or changed to close it ("fixed in the register"). -->

| # | Gap | Requirements | Source | Fix in this build |
|---|---|---|---|---|
| 1 | {{what is missing or wrong, measured}} | {{IDs}} | {{doc, ref}} | {{the change}} |

## Accessibility and fit defects

<!-- guide: Measured: click-only elements with no keyboard path, focus visibility and return, aria-live for toasts, contrast (state both colours and the measured ratio), target size, overflow or clipping at 1366x768, 1440x900, 1920x1080, 2560x1440, 768 and 375 wide. Omit when nothing exists to assess. -->

- {{defect, where, measured value}}

## Design and brand drift

<!-- guide: Drift from the customer-inspired palette in 01_Research/palette.json, off-palette colours, webfonts or CDN links, decoration the design language does not use, any customer logo, any platform claim. Each with the measured value and the fix. Omit when nothing exists to assess. -->

- {{drift, measured value, fix}}

## Audience and honesty problems

<!-- guide: Anything that breaks audience separation or honesty: presenter wording, scope tooling or requirement ids on customer screens; internal document names or codenames; hand-typed counts; invented figures not labelled illustrative; real people's names; a missing PROTOTYPE chip, credit line or "All data is fictional"; later-phase or AI features working instead of shown as chips. A new build with nothing built yet writes the risks the build must avoid instead (for example a "day today" step that is general knowledge and must be marked illustrative). -->

- {{problem, where, fix}}

## Intended outcome

<!-- guide: One paragraph: close every gap above, and name the signature improvement that makes the prototype a clear upgrade (from the hero journeys in brief.md). New build: the day in the life with the app against the day today, in steps, hand-offs and waits, from brief.md section 2. -->

{{Close every gap, and ...}}

## Decisions taken with the user

<!-- guide: Copied from plan.md after the direction rounds, one numbered line each. Until then write "To be agreed in the direction rounds." -->

1. {{decision}}

## Existing work to reuse, not reinvent

<!-- guide: Named functions, fragments, seed data, wording or assets in the existing prototype or reference app that the build keeps unchanged. Omit when nothing exists. -->

- {{name and where it is}}

## Verification

<!-- guide: How the build proves each gap closed: the scene link, the role, and the measured check the test step will run. -->

| Gap | Proven by | Scene |
|---|---|---|
| {{#}} | {{measured check}} | `{{#/screen?role=roleId&scene=sceneId}}` |
