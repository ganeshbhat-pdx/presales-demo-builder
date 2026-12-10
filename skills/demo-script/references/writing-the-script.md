# Writing the talk track

The script is a separate, plain, readable document ("nothing fancy"). The presenter does
not have to read it word for word; it is written so they can if the room goes quiet. Merge
of the two scripts that worked in real engagements: one ran 45 minutes as 5 / 25 / 15 with
a role-by-role walkthrough, the other ran 35 minutes with a 15 minute cut and SAY / DO /
Note lines throughout.

## Conventions

| Mark | Who it is for | How to write it |
|---|---|---|
| SAY | the room | Spoken sentences, 8 to 25 words each, one idea per line. Talk about their work, not the software. Do not read the screen out. |
| DO | the presenter | The click or gesture, with the on-screen label in **bold**. "Click **Fixed**, then **New**." |
| Note | the presenter only | A trap, a fact to have ready, an open question to raise. Never said aloud. |

A SAY line may be a question to the room ("Is that still how it works for your team?").
Those are the most valuable lines in the script: they shape scope.

## The parts, in order

### 1. The opening (role `null`, about 5 minutes; 2 in the short version)

- First SAY line, before anything is clicked: what this is, who made it, that it is
  clickable, that the data is invented, and that the last part is for their questions.
  "This is a working prototype of <App>, prepared by PhoenixDX from everything your team
  gave us. It is not slides: you can click anything."
- Then the opening page, which tells the story from `DATA.opening`. Read `projectType` in
  `.demo-builder/project.json`:
  - **modernisation**: what they gave us, what they told us, and what we kept, fixed and made
    new;
  - **new build**: what they told us, the day in the life today (how the work is done now,
    in words: there is no old screen to show), then the day in the life with the new app.
    Never say "the old system", "legacy" or "kept" for a new build.
  Point at it; let the page carry the numbers. Only quote a number that the page itself shows.
- Last step: sign in as the first role (the deep link of Part 2 does this).
- Note on the first step: "If someone asks what it is built in, it is a hand-built
  prototype. Do not name a platform."

### 2. One part per role (about 25 minutes in total)

- Order: the role that does the daily work first (it is the part to keep if time runs
  short), then the roles that approve, then the roles that only look.
- Each part signs in as that role's persona. Say the persona's role, not a real person.
- Three to six steps per part. One step is one screen state: one deep link, one DO, one to
  three SAY lines. Walk the job the person does, in the order they would do it.
- Show each role's guard at least once: a refusal that says why ("Now it is refused, and it
  says why in a sentence.").
- Tie steps to what the customer told us (their pains, their rules), in their words.
- Later-phase and AI items: say "option" every time, and show them only as the chips the
  prototype already has.

### 3. Questions and close (about 15 minutes; 6 in the short version)

- Ask every open question from `reqs.json` (`decisions` with no `answer`, and each
  `openQuestion`), in plain words, in the SAY lines.
- Note: "Write every answer down. When they ask for something new, do not promise it; say
  it will be covered in the requirements."
- Last SAY line, the close: thanks, and that everything said today goes into the
  requirements document.

## Sounding like an insider (from the Instant Expert pack)

When `04_Demo/expert/expert.md` exists (the `expert` stage made it), the script talks the
industry's language, so the presenter does too.

- **Words.** SAY lines use the customer's own words first, then the industry's terms from
  "Words you will hear", each the way its "use it in a sentence" line does. Never a word on the
  "avoid" list of "Talk like an insider" ("orders" when they say "jobs"). Do not explain a term
  to the room that the room uses every day; a Note may give the presenter its plain meaning.
- **Pains in their order.** Each role part walks its process the way "Core processes" lays it
  out, and stops on the steps where "what goes wrong" names a pain the prototype fixes. When the
  pack already has a "Demo bridge" (a refreshed pack), each row is one step of the script: its
  `scene` is the step's `at`, its `pain` sets up the step, its `say` is the spirit of the SAY
  line (the script's wording wins; step 6b brings the pack back in line).
- **Questions.** "Tough questions" join the bank below: copy each one this customer is likely
  to ask into `questions`, with the same answer in substance. Never two different answers to
  the same question across the script and the pack.
- **Smart questions to ask them.** "Talk like an insider" lists questions worth asking; use the
  ones that match an open decision in the close.
- **Facts said aloud.** An industry figure from the pack is said only with its basis: "the
  regulator's standard hours allow 12", or "typically 90 to 98 per cent" for an illustrative
  range. Never present an illustrative figure as the customer's.

## Timing patterns

| Length | Full | Short version |
|---|---|---|
| 45 min (default) | opening 5, roles 25, close 15 | 15: opening 2, main role 7, close 6 |
| 35 min | opening 4, roles 21, close 10 | 15: opening 2, main role 8, close 5 |
| 60 min | opening 5, roles 40, close 15 | 20: opening 3, main role 10, close 7 |

Split the role minutes by how much each role has to show. Never cut the questions.

## Questions you will get (start from this bank, then add the customer's own)

| Question | Answer, in substance |
|---|---|
| Is this our data? | No. Invented sample data. Nothing connects to your systems. |
| Is this the finished product? / What is it built in? | A hand-built prototype prepared by PhoenixDX to confirm the shape with you. Do not name a platform. |
| Does it connect to <system>? | Not in the prototype. The connection is in the requirements (name what flows which way, from `reqs.json` integrations). |
| Can it do <later-phase item>? | Shown as an option for a later phase; say why it is not in the first release. |
| How long will it take? | The requirements document sizes it once today's answers are in. No guesses in the room. |
| What about our existing data? (modernisation) | Migration is in the requirements; what moves is an open question for them. |
| Does it work on a phone or tablet? | Only claim what the prototype does at those widths. A role that works on a phone gets `"viewport": "phone"` on its part, so the run-sheet pictures it as a phone. |
| Is it accessible? | Only claim what was measured in the verify stage. |
| Can we keep a copy? | Yes. It is one file: email it and double-click it. |

## Before you start (default checklist, adjust to the prototype)

1. Open the prototype from the **Open the prototype** button on the run-sheet, so every
   step link drives the same window.
2. Drag that window to the shared screen and press `F11` for full screen. Keep the
   run-sheet on your own screen.
3. Press `F5` once in the prototype so it starts clean.
4. Zoom at 100% (`Ctrl+0`), shared screen at least 1440 by 900.
5. Close the For PDX briefing if it is open. Never share it.
6. Have a notepad ready for their answers. Nothing in the prototype records them.

## Recovery (default rows, adjust to the prototype)

| If this happens | Do this |
|---|---|
| A screen looks wrong after free clicking | Press `R` on the run-sheet, then **Rebuild this screen**. It reloads the prototype at that step from scratch. |
| A live drag or click does not work | Press `F` on the run-sheet (**Do it for me**). The prototype shows the result and you carry on. |
| The prototype opened in a new tab instead of the shared window | Close the extra tab, use **Open the prototype** on the run-sheet once, and drag that window to the shared screen. |
| The page is blank | Press `F5`; you return to the same screen. |
| The For PDX briefing is open on the shared screen | Press `Esc` to close it. |
| You are running out of time | Press `S` on the run-sheet for the short version and jump to the close with its number key. |

## The sections only the Demo Script has

- **What this is**: four to eight sentences for the presenter. What the file is, what it
  shows (roles and their jobs), what the meeting is for. Context the room must never hear
  goes on a line starting "Internal only. Never say this on screen."
- **Staying credible**: a Rule / Why table, four to six rows, all true of this prototype.
- **What is deliberately not in here**: a short list of what the prototype does not do,
  said plainly (no live connections, nothing sent, later-phase items as options only,
  anything they said was out of scope).
- The reference card (sign-ins and deep links) is generated; check it reads right.

## Language

- No em dashes or en dashes. Use a comma, a colon or a full stop.
- Australian English: organise, colour, centre, licence (noun), favour, programme only for
  events (software is a program). Dates as DD Month YYYY.
- No AI speak: seamless, leverage, unlock, robust, cutting-edge, delve, empower,
  game-changer, streamline (as filler).
- No contract speak, no cost or price framing ("considerations", never "cost drivers"), no
  estimates, no headcounts ("your dispatchers", not a number of them), competitors
  genericised ("an off-the-shelf product").
- No claims about what their current systems cannot do. Describe how the work happens
  today ("proof of delivery is paper, scanned at the end of the day"), not what is wrong
  with a product.
- People by role. Fictional persona names only, from the prototype.
