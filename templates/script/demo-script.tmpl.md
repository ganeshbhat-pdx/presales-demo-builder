<!-- TEMPLATE NOTES (removed from the draft)
The merged outline of the two original demo scripts. `build_runsheet.py --draft-md` fills
every {{PLACEHOLDER}} from 04_Demo/presenter-script.json and the running prototype, and
keeps each WRITE comment for Claude to replace with plain prose. The finished file must have
no {{ and no WRITE comment left; the builder refuses it otherwise.

Conventions the builder relies on (do not change them by hand):
  - one "## Part N. Title (M minutes)" heading per part, in the JSON order
  - a step is an optional "**N.n Title**" line, then "**DO:** ...", then "*On screen: ...*"
    (what the room should notice: the step's "look", else the prototype scene's notes), then a
    "> **SAY:** ..." blockquote (one paragraph per SAY line, separated by a ">" line), then
    "*Note: ...*". A step whose link signs in as someone else gets a "*Change of person: ...*"
    line, and a step left out of the short version a "*Skip this step in the short version.*"
    line, both under its title.
  - questions are "**question**" followed by a "> answer" blockquote
  - recovery is a two-column table: If this happens | Do this
Every SAY, DO and Note in the Parts must also be in the JSON, and the other way round.
No em dashes or en dashes anywhere. Australian English. People by role, never by name.
-->
# {{TITLE}}

{{FOR_LINE}}

{{FILE_LINE}}

**How to read this.** Lines marked **SAY** are the words for the room. Lines marked **DO**
are the clicks. Lines marked *Note* are for you only and are never said out loud. You do
not have to read the SAY lines word for word; they are there so you can if the room goes
quiet.

**Running time.** {{RUNNING_TIME}}

**The run-sheet.** {{RUNSHEET_LINE}}

---

## Before you start

{{BEFORE}}

---

## What this is

<!-- WRITE: What this is, for the presenter, in 4 to 8 plain sentences or a short list.
What the file is (one offline prototype, fictional data, nothing connects to the
customer's systems). What it shows (the roles, the main job each one does). What it is
for in this meeting (confirm and shape scope). For a new build there is no current system
on screen: say how the work is done today in words, never "the old system". For a
modernisation, say what was kept, fixed and new. The one line to say at the very start
belongs in Part 1 as a SAY line, not here. Internal context the room must never hear goes
in a line that starts with "Internal only. Never say this on screen." -->

---

## Timing

{{TIMING}}

---

{{PARTS}}

---

## Questions you will get

{{QUESTIONS}}

---

## Staying credible

<!-- WRITE: a two-column table "Rule | Why", 4 to 6 rows, from what is true of this
prototype. Typical rows: the sample data is invented and the page says so; later-phase
and AI features are options, marked with chips; any assumption we made is flagged on
screen; illustrative figures are labelled as illustrative; no estimates in the room, the
requirements document comes first; it is a hand-built prototype prepared by PhoenixDX,
not a finished product and not built on any platform. -->

## What is deliberately not in here

<!-- WRITE: a short list of what the prototype does not do, said plainly, so the presenter
can be straight about the edges. Typical items: no live connection to the customer's
systems (integrations are simulated); nothing is sent or saved; later-phase and AI items
are shown as options only; anything the customer said was out of scope. -->

## Recovery

{{RECOVERY}}

---

## Reference card

### Sign-ins

{{SIGNINS}}

### Deep links

Each link opens the prototype on that screen, signed in as that role, with the scene
replayed. The run-sheet has the same links as buttons.

{{DEEPLINKS}}
