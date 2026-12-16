# Visual moments: the one picture each stage ends with

Load this at the end of every stage, at every checkpoint and refine round, and whenever the
salesperson asks "where are we", "show me" or presses Open studio. The rule is **show, don't tell**: every stage
ends with one picture of what was made, and at most **three plain lines** of text beside it
(verdict, what it means for them, what happens next). Numbers in those lines and in any card come
from tool output, never typed from memory.

## The four ways to show something

### 1. Rebuild the Demo Studio (every stage, silently)

```
python _tools/studio/build_studio.py
```

Run it after every `dc stage <id> done`, after every checkpoint answer and after any correction
that changes a file, and while research runs after each batch of findings (see "Research: watch
it fill in" below). It takes about a second, needs no browser and never fails a stage: if it
prints an error, carry on and mention nothing. It prints `In the browser pane: <url>` (use that
url below), a `Research wall:` line once the research board exists, and `Note:` lines for files
it could not read (fix the file if it is ours).

### 2. A PNG card in the chat (SendUserFile)

```
python _tools/studio/card.py <kind> [--stage <id>] [--facts "..." "..." "..."]
```

It prints `Card: <path>`. On autopilot add `--detach`: it returns at once with the path it will
write and renders in the background (see `autopilot.md` section 5). Send exactly that file:
`SendUserFile` with `files: ["<path>"]`, `display: "render"`, `status: "normal"` (`"proactive"`
when they were away), and no caption or a caption of a few words. Kinds:

| kind | shows | reads |
|---|---|---|
| `palette` | five swatches in use, each with its measured contrast verdict | `01_Research/palette.json` |
| `research` | the research wall: six counts, the top three themes (the newest findings while research runs) and each angle against its minimum | `01_Research/board.json` + `board.jsonl` (`research.md` when there is no board) |
| `expert` | the Instant Expert cover, readiness ring, words you will hear | `04_Demo/expert/expert.json` + the page |
| `plan` | journey map: hero journeys x roles, requirement mix, open questions | `plan.md`, `reqs.json`, `counts.json` |
| `blueprint` | the Solution Blueprint: platform, pieces and states, apps, work packages | `02_Requirements/blueprint.json`, `qa/blueprint-1440.png` |
| `prototype` | three screens (opening plus two different people on different screens) | `03_Prototype/qa/matrix/` |
| `brd` | a fan of the document's first pages, page count | `05_BRD/qa/page-NN.png` (else the PDF) |
| `handover` | every deliverable with Ready / Needs a refresh / Not made yet | the project root |
| `stage` | step n of 12 with a labelled journey strip and up to three facts | `project.json` + `--facts` |

`--facts` are three short facts in quotes, each under about 60 characters, numbers taken from the
stage's own tool output ("6 files read", "4 roles named", "3 questions to ask"; a modernisation may
say "2 screenshots of today's system", a new build never does).
Without `--facts` the stage card uses the stage note and the next step. Every kind draws a calm
"comes next" card when its inputs are missing, so it is always safe to run. If the card command
fails (no Chrome or Edge), skip the picture and say nothing about it.

### 3. The inline visual (only when the host offers it)

If `mcp__visualize__show_widget` is in your tool list (load it and `mcp__visualize__read_me` with
ToolSearch `select:mcp__visualize__read_me,mcp__visualize__show_widget` when they are listed as
deferred), call `read_me` once per session, silently, with `modules: ["mockup"]`, then use
`show_widget` **instead of** the PNG card for the data cards: `stage`, `plan`, `palette`,
`handover`. Keep the PNG card for `research`, `blueprint`, `prototype`, `brd` and `expert`, and the
refine loop's before and after: the widget cannot load files from the computer, and those are
pictures. Never send both for the same moment.

Compact stage summary template (fill every value from tool output; colours only through the
host's CSS variables, except colour specimens in a palette widget, which are data):

```html
<h2 class="sr-only">Research done for Harbourline Freight, step 3 of 12.</h2>
<div style="display:flex;flex-direction:column;gap:12px">
  <div style="display:flex;align-items:baseline;gap:10px;flex-wrap:wrap">
    <span style="font-size:12px;letter-spacing:.08em;text-transform:uppercase;color:var(--text-muted)">Step 3 of 12</span>
    <span style="font-size:18px;font-weight:500;color:var(--text-primary)">Research done</span>
  </div>
  <div style="display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px">
    <div style="background:var(--surface-1);border-radius:var(--radius);padding:1rem">
      <div style="font-size:13px;color:var(--text-secondary)">Sources</div>
      <div style="font-size:24px;font-weight:500;color:var(--text-primary)">6</div></div>
    <div style="background:var(--surface-1);border-radius:var(--radius);padding:1rem">
      <div style="font-size:13px;color:var(--text-secondary)">Colour pairs passing AA</div>
      <div style="font-size:24px;font-weight:500;color:var(--text-primary)">9 of 9</div></div>
    <div style="background:var(--surface-1);border-radius:var(--radius);padding:1rem">
      <div style="font-size:13px;color:var(--text-secondary)">Next</div>
      <div style="font-size:16px;font-weight:500;color:var(--text-primary)">Instant Expert</div></div>
  </div>
  <div aria-hidden="true" style="display:grid;grid-template-columns:repeat(12,minmax(0,1fr));gap:3px">
    <!-- one <i> per stage, in dcstate.STAGES order: done, current, then to do -->
    <i style="height:6px;border-radius:3px;background:var(--text-primary)"></i>
    <i style="height:6px;border-radius:3px;background:var(--text-danger)"></i>
    <i style="height:6px;border-radius:3px;background:var(--border)"></i>
  </div>
  <div style="display:flex;gap:8px;flex-wrap:wrap">
    <button onclick="sendPrompt('Continue building my demo')">Continue &#8599;</button>
    <button onclick="sendPrompt('Open my demo studio')">Open the studio &#8599;</button>
  </div>
</div>
```

A palette widget is the same frame with five specimen tiles (`background:<hex>`, "Aa" in its
measured text colour, the ratio and AA verdict under it, copied from `palette.json`).

### 4. The Demo Studio in the browser pane

The Studio is `.demo-builder/studio/index.html`: the whole demo on one page (countdown, the 12
steps with notes, numbers, decisions waiting, colours, screens, documents with Open buttons).
Open it:

1. In the Claude Code Desktop app (the `mcp__Claude_Browser__*` preview tools exist, perhaps
   deferred: load `preview_list`, `preview_start` and `navigate` with ToolSearch):
   - `preview_list`. If a server from this project is already running (configuration
     `prototype` or `studio`), reuse it.
   - Otherwise `preview_start` with `name: "studio"` (the scaffold wrote it into
     `.claude/launch.json`; if it is missing, run the scaffold refresh in `SKILL.md` section 1).
   - `navigate` to the url `build_studio.py` printed:
     `http://127.0.0.1:<preview port>/.demo-builder/studio/index.html`.
   - After a rebuild, `navigate` to the same url again; the page refreshes itself only while
     research runs (below).
2. Anywhere else (terminal, VS Code), or if `preview_start` fails:
   `python _tools/studio/build_studio.py --open` opens it in their default browser.
3. Say one line: "The Demo Studio is open: everything made so far, on one page."

Open it (not just rebuild it) at these moments only: after setup (the first look), when research
starts (the Research wall fills in live), at a stop with no refine loop, just before the freeze
question, at handover, and whenever they ask. At a checkpoint the pane shows the piece the refine
loop is polishing (for research and the plan, a review copy of a Studio page). Never use the
browser pane for testing; QA has its own browsers.

While the research stage is `doing`, the Studio page reloads itself every 20 seconds whenever
nobody is scrolling or clicking, so the Research wall fills in by itself (numbers count up from
where they were, new findings slide in, a "Learn while you wait" line teaches one word or fact at
a time). Navigating again after a rebuild is harmless. Once the stage is done the page is still.

## Research: watch it fill in

Research is the longest stage and the one people most want to watch. Make it visible from the
first minute, and keep the chat quiet while it runs.

1. **At the start** (straight after `dc stage research doing`): rebuild the Studio and **open it**
   (section 4). Before any finding lands, the Research wall shows every angle waiting and what
   each one looks for. Say one line, for example: "Researching Harbourline Freight now. Watch it
   fill in on the Research wall; the research board beside this chat shows it live too."
2. **The research board (the mod)** opens beside the chat by itself while research or expert is
   under way, when the window is wide enough. If it is not showing, the band has an **Open
   research board** button; tell them once, in plain words: "Press Open research board on the
   band (or type /demo-builder research) to watch the findings arrive." Never mention panes, files or
   board.json.
3. **While the angles report back**: after each batch of findings is appended to
   `01_Research/board.jsonl` and `python _tools/research/board.py` has collated it, run
   `python _tools/studio/build_studio.py` again. No card per angle and no wall of text: at most
   one plain line when about half the angles are done ("Halfway: 27 sources so far, the industry
   and their own files are done."), numbers from `board.py` or the `Research wall:` line.
4. **The checkpoint** (DESIGN 16.1), once every angle is done and `board.py` has written the
   final `board.json`: the research skill runs the refine loop (checkpoint `research`). It opens a
   review copy of the research wall beside the chat, sends `python _tools/studio/card.py research`
   and asks with AskUserQuestion "Here is what we learnt about <customer>. Anything wrong or
   missing?" with the top themes as the preview (below). Corrections are recorded with
   `dc.py feedback`, fixed on the board, and shown again as a before and after.
5. **The end of the stage**: after "Looks right" (or "Perfect, carry on") and
   `dc stage research done`, no second picture: the research card at the checkpoint was the
   picture (the palette is on it and on the wall). Three plain lines, then straight on.

The checkpoint question, previews copied from `board.json` (themes cut at a word to fit 44
characters, ASCII only):

```
43 sources, 9 angles, 7 themes
1 Paper proof of delivery is slowest
2 Clashes are found too late
3 Customers want to see their freight
4 Driver hours shape every plan
```

Options (the exact wording is in `../../research/references/checkpoint.md`): "Looks right
(Recommended)" with the preview above; "Something is wrong" (preview: the words found, so they can
say which is off); "Something is missing" (preview: the angles with the fewest sources, for example
`Technology  4 of 5 sources`). The description of each says what happens next ("I carry on and
build your crash course", "I take it off the board and fix anything built on it", "I research it
and add it to the board").

## The refine loop: look at it together (every checkpoint)

Every checkpoint runs the `refine` skill (DESIGN 17.2): research, the Instant Expert, the plan, the
Solution Blueprint, the prototype, the demo script, the For PDX briefing and the BRD. What the
person sees, and what you send:

1. **It opens beside the chat.** A review copy of the piece opens in the browser pane, with a small
   Feedback button: click anything, type a note, and a numbered pin stays on the page. The BRD is a
   PDF, so its pages come as pictures instead. One or two lines say what to look at.
2. **The band changes to a Refine band** while the loop is open: the piece, "Round n", how many
   pins are open and done, and three buttons that submit exactly "Read my review notes", "Perfect,
   carry on" and "Undo the last round" (Undo only when there is a round to undo). Typing works the
   same; "Here are my notes" means "Read my review notes". "Pause" closes the loop for now.
3. **Every round ends with a before and after**: `python _tools/refine/compare.py` prints
   `Compare: <png>`; send exactly that file with `SendUserFile` (`display: "render"`,
   `status: "normal"`), one picture per changed screen (at most three), the pins it addressed
   ticked. At most three lines beside it: what changed, anything not done and why.
4. **The verdict** is one AskUserQuestion, header "This round": "Perfect, carry on
   (Recommended)" with the round's changes as its preview, "Another round", and "Undo the last
   round". The plan words it as the go-ahead ("Yes, build it").
5. **"Perfect, carry on"** locks it in, rebuilds the Studio, says "Locked in. Next: <step>." and
   the demo carries on to the next stage by itself, no Continue needed.

## Solution blueprint (inside the plan stage)

After "Yes, build it", the plan works out how we would build it (the `solution-design` skill).
The picture: open the page in the browser pane (the `In the browser pane:` address
`build_blueprint.py` prints) and send `02_Requirements/qa/blueprint-1440.png` with `SendUserFile`
(`display: "render"`). Three lines, for example: "Here is how we would build Dispatch Hub on
OutSystems Developer Cloud: 3 apps, 27 pieces in 86 states, every one shown live in Harbourline's
colours. Pin anything you would change, or tell me here." Then its refine loop (checkpoint
`blueprint`). Later, "where are we" may show `card.py blueprint` instead.

## Make everyone an expert: the quiz

The `/demo-builder:quiz-me` skill asks a short quiz in the chat from the Instant Expert pack
(four options per question) and records the score as readiness, which the Studio shows on the
Instant Expert card. Offer it, in one line and never as a wall of text, at two moments:

- **End of `expert`**, after its refine loop: "Want a five minute quiz to lock it in? Say quiz me."
- **Handover**, as part of the final checks: when `04_Demo/expert/summary.json` holds no `quiz`
  result yet, ask "Has the presenter taken the quiz?" (the handover skill's section 6 has the
  options), and invoke `demo-builder:quiz-me` on "Quiz me now".

## Stage by stage

| # | stage | at the end of the stage | the picture | three lines, for example |
|---|---|---|---|---|
| 1 | setup | rebuild, then **open the Studio** | the Studio's welcome page | "Your demo folder is ready. This page fills in as we go." Then straight on to reading their files (with nothing in 00_Inputs yet: "Put the customer's files in 00_Inputs, then press Continue."). |
| 2 | intake | rebuild | `card.py stage --stage intake --facts "<n> files read" "<n> screenshots of today's system" "<n> questions to ask"`; a new build: `--facts "<n> files read" "<n> roles named" "<n> questions to ask"` | "I have read their files. 2 screenshots of their current system will appear in the opening. Researching them next." (New build: "I have read their files: 4 roles and how their day runs today. Researching them next.") |
| 3 | research | at the start: rebuild, **open the Studio**; while it runs: rebuild after each batch; the checkpoint is its refine loop (section "Research: watch it fill in") | `card.py research` at the checkpoint, the only picture of the stage | "Research done: 43 sources across 9 angles. Their colours pass the readability check. Building your Instant Expert pack next." |
| 4 | expert | rebuild; its refine loop opens the pack beside the chat | `card.py expert` before the loop, then offer the quiz in one line ("Make everyone an expert") | "Your Instant Expert pack is ready: <full path>. The ten minute self-test at the end gives you a readiness score. Planning the demo next." |
| 5 | plan | the go-ahead is its refine loop on the Studio's plan; then the Solution Blueprint and its loop; at the end: rebuild | `card.py plan` at the end (the blueprint's picture came at its own loop) | "The plan is locked and the blueprint agreed: 4 hero journeys, 35 minutes, built on OutSystems Developer Cloud. 2 questions are waiting for the customer. Building the prototype now." |
| 6 | prototype | after the first build: its refine loop opens the demo app beside the chat; each round: rebuild | `card.py prototype` after the first build; each round, the before and after | "Version 3 is ready, open on the right. Click through it as the customer would and pin anything to change, or say perfect." |
| 7 | verify | rebuild | `card.py stage --stage verify --facts "<n> pages at <n> sizes" "<n> problems found and fixed" "0 left"` | "Every screen tested at 6 sizes; 4 problems fixed, none left. Writing the demo script next." |
| 8 | script | rebuild; its refine loop opens the run-sheet | `card.py stage --stage script --title "Demo script ready to read" --facts "<n> minute run, <n> minute cut" "<n> parts, <n> roles" "<n> likely questions answered"` before the loop | "The demo script is ready: <full path>. The run-sheet is open on the right: pin any line you would say differently, or say perfect." |
| 9 | briefing | rebuild; its refine loop opens the demo app with the player | `card.py stage --stage briefing --facts "<n> chapters, <n> minutes" "Narrated" or "Captions only" "Inside the prototype, bottom left"` at the end | "The For PDX briefing is inside the prototype, bottom left. It is internal: close it before you share your screen." |
| 10 | brd | rebuild; its refine loop sends the key pages as pictures | `card.py brd` at the end | "The requirements document is ready: <n> pages, <full path>. Every requirement is traced to its source." |
| 11 | sizing | rebuild | `card.py stage --stage sizing --facts "<n> work packages" "<n> small, <n> medium, <n> large" "Ready for the architects"` | "The sizing workbook is ready: <full path>." |
| 12 | handover | rebuild, **open the Studio** | `card.py handover`; then "Has the presenter taken the quiz?" when no readiness shows | "Everything is ready. The Studio has an Open button for each file." Then the table of full paths that `SKILL.md` section 6 asks for (the one place a table follows the picture). |

A stage that ends `blocked` gets no card: say what is needed in one or two lines (the Studio
shows it under "Waiting on you" after the rebuild). A skipped stage gets nothing. After a stage's
picture and lines, the demo carries straight on to the next stage (one progress line), unless a
refine loop is waiting.

## Checkpoints: AskUserQuestion with previews

At a checkpoint the picture goes into the question itself: give options a `preview`, a small
monospace sketch shown beside the option. Keep each preview under 12 lines and 44 characters,
ASCII only (`+ - | # > o`), no em or en dashes, values copied from tool output. The usual rules
still hold: recommended option first with " (Recommended)", the consequence in `description`.

**Palette choice** (research, when two brand colours could lead): one option per candidate, the
preview from `contrast.py propose` output.

```
Accent     ######  #0B7A75
 on it     Aa white          5.17:1  AA
Links      Aa #0B7A75        5.17:1  AA
Body text  Aa #14202B       16.51:1  AA
Tint       ######  #EBF8F7
```

**Engagement** (plan, before round 1): the evidence for the inferred type, from project.json.

```
Their files point to: OutSystems 11
Build Plan.pdf p4  "extend our O11 estate"
Sizing.xlsx        effort in OutSystems AOs
Research           2 public O11 case studies
Confidence: high
```

**Layout direction** (plan rounds, prototype refine rounds): a tiny wireframe per option.

```
+------------------------------------+
| Dispatch Hub          [Dispatcher 1] |
+--------+---------------------------+
| Board  | Today: 26 jobs, 6 drivers |
| Jobs   | +-----+-----+-----+-----+ |
| Drivers| |06:00|08:00|10:00|12:00| |
|        | | ### |  ## |     | ### | |
+--------+---------------------------+
```

**Demo order and length** (plan round 1 "Length", script review): a timeline per option.

```
0      5        15        25     35 min
|------|---------|---------|------|
 Open   Dispatch  Team Lead  Driver
        board     approves   phone
```

**Freeze** (brd): the consequence as a sketch.

```
Prototype v3 --> frozen --> 14 screenshots --> BRD
(no more changes after this point)
```

**Roles to show** (plan round 1, multiSelect): one line per role, persona and what they see.

```
o Dispatcher 1, Dispatcher
  plans the day on the board
```

## "Where are we?" and the Open studio button

1. Rebuild the Studio.
2. One picture: `card.py stage` (it picks the step finished most recently) or the stage widget.
   While research is under way, `card.py research` instead: it shows the research as it stands.
   While a refine loop is open, say which piece is being polished and which round, and that
   "Perfect, carry on" moves the demo on.
3. Open the Studio in the browser pane (section 4) when they pressed Open studio or asked to see it.
4. Up to three lines: where we are, what is waiting on them (if anything), what happens next.
