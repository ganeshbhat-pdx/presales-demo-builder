# Writing `01_Research/input-digests.md`

Load this in step 6 of the intake skill. The consolidated digest is what the research, plan,
prototype and BRD stages read instead of the customer's files, so it must be complete, exact and
traceable. Aim for 1,000 to 3,000 words; tables where they help.

## Sources of facts

- Per-file digests in `01_Research/digests/` (the customer's files).
- `.demo-creator/project.json`: projectType, releaseModel, demoDate, audience, notes (what the
  salesperson told us at the start).
- `.demo-creator/feedback.md`: corrections the salesperson has made.
- `00_Inputs/_extracted/manifest.json` `summary`: counts, screenshots, logos, what to ask for.
  Every number in the file comes from here or from counting digest bullets; none typed from memory.

## Rules

- Keep every reference: `(Brief.pdf p3)`, `(Kickoff deck.pptx slide 4)`, `(Roster.xlsx sheet
  "Drivers" row 12)`, `(Bundle.zip > notes.txt)`. Several sources for one fact: list them all.
- Exact names in quotes as the customer wrote them. Do not merge two different names into one;
  if two files name the same thing differently, keep both and add a contradiction.
- People by role only. No names, emails, phone numbers or addresses.
- Ideas from us (PDX) are not facts from the customer; leave them out of this file.
- No em or en dashes. Australian English. Dates as DD Month YYYY.
- Later updates: mark added facts "(new, DD Month YYYY)"; when a changed file drops a fact,
  remove it; when a removed file was a fact's only source, remove the fact.

## Skeleton (the 12 section headings are checked by the tools; keep them exactly)

```markdown
# What we learned from the customer's files

Prepared <DD Month YYYY> from <n> files (<r> read in full, <p> pages read as pictures,
<s> screenshots of the current system). Updated <DD Month YYYY> when files were added.
(A new build: "Prepared <DD Month YYYY> from <n> files (<r> read in full, <p> pages read as
pictures)." It has no current system, so never "screenshots of the current system".)

## What you gave us

| File | What it is | How we read it | Notes |
|---|---|---|---|
| Discovery notes.md | notes from the discovery call | text | |
| Run sheet.pdf | 2 page signed run sheet, scanned | pages read as pictures | |
| Bundle.zip | 3 files: readme, a screenshot, a nested archive | unpacked and read | |
| Kickoff recording.mp4 | recording of the kickoff call | not read | transcript asked for |
| Old procedure.doc | old Word format | not read | newer copy asked for |
| logo.png | the customer's logo | noted only | never used |

## What you told us

- <project type, release model, demo date, audience roles, notes> (onboarding answers)
- <each correction from feedback.md> (your feedback, <DD Month YYYY>)

## Roles

| Role | Can do | Cannot do or needs approval | Source |
|---|---|---|---|

## Screens

- "<Screen name>": <purpose>; fields "<Field>", "<Field>"; statuses "<A>", "<B>" (<ref>)

## Rules

1. <rule with its numbers> (<ref>)

## Integrations

| System | Direction | How often | What moves | Source |
|---|---|---|---|---|

## Success criteria

- <measurable goal or pain to remove, in their words> (<ref>)

## Non-goals

- <out of scope, later phase or parked idea> (<ref>)

## Branding cues

- <colours, fonts, tone, imagery from the files> (<ref>)
- The customer's logo appears in <files>. It is never used in anything we make.

## Legacy screenshots

Modernisation:

| Picture | Shows | Real data in it? | Source |
|---|---|---|---|
| 00_Inputs/Current screen.png | "Job Board": columns "Job", "Driver", "Status" | no | (Current screen.png) |

(Give each picture's path from the project root so the prototype can use the real screenshot.)

New build: keep the heading (the check looks for it) with exactly this one line, and nothing that
calls anything old or current: "Not applicable: this is a new build, so there is no current system
to show. Pictures in the files are listed under What you gave us." A product a new build adds to
(`existingSystem`) is described under Integrations, never here.

## Contradictions

- <file A> says <x> (<ref>); <file B> says <y> (<ref>). Ask: <question>.

## Open questions

1. <question> (<ref>). Who can answer: <role>.
```

Write `None found in the files.` under a section with nothing in it; never drop a heading.
