# Changelog

All notable changes to `demo-builder` are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

Planned:
- Show "Autopilot" on the progress band, and a Decisions card in the Demo Studio.
- Add the client pitch to the Demo Studio, and let a private link cover the pitch as well as the prototype.
- A model choice per agent.

## [1.8.0] - 2026-12-16

### Changed
- New demo panel: the company is the one required answer and carries a red `*`; every other field is marked optional by the section line.
- Their files now sit in section 2 (The need). Paste a folder or one file such as a zip; the panel says what it holds ("2 zip files, 3 documents, 1 screenshot") and saves that as `brief.inputsSeen`.
- Section 4 is now Notes only, with no check: Continue goes straight to the summary.
- `scaffold.py --inputs-from` accepts a single file (for example a zip) as well as a folder.

## [1.7.0] - 2026-12-16

Lessons from two recent test builds, and five additions the team asked for.

### Changed
- **Team checkpoints are the normal flow.** New mode `checkpoints`, the default for new projects (panel and chat). It runs by itself like autopilot and stops at three team review moments only: **1. First look** (about 10 minutes in, does not stop research; only the plan waits for the answer), **2. The look** (the three designs with the plan summary), **3. The demo** (the prototype refine loop with the pitch and script opening beside it). Everything else is batched into those moments. New reference `skills/build-demo/references/team-checkpoints.md`. `autopilot` and `guided` still exist ("just run it", "switch to guided").
- **No time cap.** The one-hour hard cap is gone (the team decided its input matters more; one to two hours is normal). The fast lane stays, but nothing may be skipped or hand-made to save time.
- **People are role labels.** Personas and seed people are "Admin 1", "Consultant A" and so on, never invented names. The starter, the For PDX showcase and every example were changed to match.

### Added
- **First look** (`templates/design/first_look.py`): one rough concept screen in the customer's colours and logo with what we think they need, two other readings, roles, the day and every open question; `--answer` and `--status` record the team's reply, which the plan reads.
- **Pattern library** (`templates/library/library.py`): save screens, flows, animations, openings and components from a demo as reusable building blocks (customer name replaced by a placeholder; refused if a real name, email or phone number is in it), search them (won demos first, then most used), and record each use. Saved at handover (handover 6b); the prototype and the three designs start from the best fits. The library lives in `Documents/Demo Builder Library` unless `DEMO_BUILDER_LIBRARY` or `dc set library "<folder>"` points it at a shared folder.
- **Debrief** (new skill `debrief`): after the client meeting, record won, lost, open or no decision, what landed, what missed and what to do next. Lessons feed the next demo's plan, designs and pitch, and mark that demo's library pieces with the outcome.
- **Time and cost readout** (`templates/scaffold/usage.py`, `prices.json`): per stage, build time apart from time waiting on the team, tokens and an estimated cost at Claude API list prices, read locally from Claude Code's transcripts for the project folder (subagents included). `dc timings` adds the totals; the handover gives them in one line.
- **Screenshot name masking** (`templates/qa/mask_names.py`): flag, grid, box, apply, check. Intake checks every customer picture (step 5b); masked copies go to `.demo-builder/masked/`; `embed_shot.py` uses the masked copy and refuses a picture that was never checked; the input digester reports where names appear (never the names).
- **Sweep checks**: `vendor` (a platform or vendor the customer never named, in a client deliverable or the script, unless the passage marks it "to confirm" or `.demo-builder/confirmed-systems.txt` lists it with a source), `madeup` (a persona with a personal name), `masks` (an unmasked screenshot with names, or a BRD source pointing at the original). Intake writes the confirmed systems list (step 5c).
- **Deliverables only from their skills.** `build_brd.py` and `build_workbook.py` stamp what they write (`.demo-builder/built-by.json`); `freshness.py --gate` fails a BRD or workbook made any other way (`provenance`). A workbook changed after it was built is a note, since the architects type into it.

### Not run here
- `claude plugin test .`: hook modules are disabled in cloud sessions. The panel change is small (`mode` is now `checkpoints` by default, `teamCheckpoints: false` gives autopilot) and its tests were updated; they need a run on a real machine.
- The new Python tools were run on a scratch project: sweep (vendor, madeup, masks), mask_names (flag to apply, embed refusal and swap), library (tag, save, search, outcome, lessons), usage (sample transcripts), first_look (build, screenshot checked by eye).

## [1.6.0] - 2026-12-14

### Changed
- **A slim New demo sidebar.** Narrower pane (62 columns) with no boxes: a header with "1 of 4", a four-segment progress bar, the section's title and one line under it, then its fields. Research-filled fields say "✦ found". A checked section shows one verdict line and "Filled in: ...". One main button (Check, then Approve), a small ← for back.
- **The review is one line per section** with **Edit** beside it; Continue from an edited section comes straight back to the review.
- **`/demo`** opens the same panel as `/demo-builder`.
- **Shorter, faster replies.** Section checks take about 30 seconds (at most two searches, run together) and say at most five lines. Every stage's messages are capped at about six lines, with no greetings or recaps.

## [1.5.0] - 2026-12-14

### Changed
- **The New demo panel is a step-by-step questionnaire.** It shows one section at a time (01 About them, 02 The need, 03 The room, 04 Files and notes), then one page with every answer and **Build my demo**. Each section has **Check this section**: Claude checks the answers, researches anything left blank, says what it found in the chat, and the panel shows the verdict and fills the blank fields with what research found (marked "found by research", and never over anything the salesperson typed). **Approve and continue** shows the next section; **Back** goes to the one before. Approving in the chat ("looks good") works too.
  - The panel saves the answers to `.demo-builder/onboarding/answers.json`; Claude records each check with the new `templates/scaffold/onboard.py` in `.demo-builder/onboarding/review.json`, which the panel reads. A check written for an older press is ignored.
  - A part-filled panel comes back where it was left in a new session.
  - Answers research found go into `brief.researched` in project.json (field and where it came from), and the research stage builds on the onboarding checks instead of asking again.
  - The "company or what they need" rule now stops section 02, not Build.
- **The chat way in follows the same four sections**, each checked, researched, shown and approved before the next, then one summary to approve before the project is made.
- **The look of the app is always the salesperson's call, on autopilot too.** After the plan's go-ahead, the new `design-direction` skill asks four look and feel questions (feel, how strongly their brand shows, how the main screen is laid out, the main device), shows **three designs** of their main screen side by side, and the demo app is built from the one they pick. New `templates/design/` (`design_options.py`: seed, build with a contrast gate, pictures, choose; `preview.html`). `tokens.py --from` applies a picked design (`chosen.json`, marked final) exactly, corners and heading face included. The prototype, the Solution Blueprint and the refine rounds keep to the picked design.

### Not run here
- `claude plugin test .`: hook modules are disabled in this environment. The pane tests were rewritten for the step-by-step form and type-check; the new pure functions were run against sample inputs. Both need a run on a real machine.

## [1.4.0] - 2026-12-11

### Added
- **A four-role review panel** that reviews the demo while it is being built (`skills/build-demo/references/autopilot.md` section 8):
  - **Supervisor**: the main session, on Opus. It holds all the research, writes a one-page panel brief, decides which findings to act on, and double-checks everything at handover.
  - **Sales pitcher** (new agent `sales-pitcher`, Opus): asks whether we can present it and whether the client will like it.
  - **Designer** (new agent `designer`, Opus): flow, visual system, motion with purpose, the Motion and Slides pitch, and accessibility.
  - **Client** (new agent `client-persona`): builds a private persona of the person you present to, on Sonnet, then judges each piece as that person, on Opus.
- Three panel rounds run in parallel with the build: the plan, the prototype (during Test, alongside QA), and the pitch. The supervisor fixes every "must", records each finding in `.demo-builder/panel/log.md`, and the handover gives each role's score.
- New demo panel: **Presenting to** (name, kept private) and **Their position** in "03 The room". "Presenting to (roles)" becomes "Also in the room". Scaffold flags `--person-name` and `--person-role` write `brief.presentingTo`.

### Privacy
- The client persona uses public, professional information only: their role, public talks and posts, the company bio and press. It never logs in (from LinkedIn it uses only what a public search result shows), and it leaves out personal life, contact details and every sensitive attribute, with no inference. With little public material it falls back to the role. The persona file stays in `.demo-builder/private/`, and the person's name goes into `private-names.txt` so the sweep blocks it from every client deliverable.

### Changed
- Time target: about 35 minutes with the panel, and never over one hour.

## [1.3.1] - 2026-12-11

### Changed
- The per-stage pictures are back on autopilot without slowing the build. Each stage again ends with its card (research wall, Instant Expert, plan, blueprint, prototype, BRD, handover, or the step card). It renders in a separate process (`card.py --detach`) while the next stage starts, and is sent to the chat at the next pause. Background stages get their card when their agent reports back.
- Every card is kept, numbered and timestamped, in `.demo-builder/studio/cards/timeline/`, so the whole build can be looked back over.
- The Demo Studio is rebuilt after every stage again. It takes about a second and needs no browser.

## [1.3.0] - 2026-12-10

Goal: the one-click build in about a fifth of the time (about 25 minutes instead of about 2 hours
for a vague brief), with nothing taken away from the finished pack.

### Added
- **Fast lane** (autopilot): independent stages run at the same time as background agents. The Instant Expert builds while the plan and the prototype are made. The For PDX briefing records while the pitch is made. The BRD content and the sizing workbook are prepared while the script is written, and the BRD's screenshots wait for the briefing so they match the final prototype. See `skills/build-demo/references/autopilot.md` section 7.
- **A model per step.** Researchers, solution architects and prototype QA run on Sonnet, and the file digester on Haiku (Sonnet for screenshots, spreadsheets and long PDFs). Background stages run on Sonnet. The main session (Opus) keeps the brief readings, the plan, the prototype, the script, the pitch and every fix.
- **Research budget.** Each researcher gets at most 6 searches and 10 page reads (4 and 6 on a second pass), and stops once the minimum of strong sources is met.
- `dc timings` shows how long each stage took and the start-to-end time. The handover message gives the build time.
- `dc stage <id> doing --background`: `dc next` passes over a stage a background agent is running, and says `wait` when only handover is left.
- A project lock around every `dc` write, so parallel stages never lose each other's updates (tested with 12 concurrent writers).
- One final cross-check at handover: the plan, the prototype opening, the script, the pitch and the BRD must tell the same story.

### Changed (the redundancies removed, and why each is safe)
- Model self-reviews only for the plan, the prototype and the pitch. Research, the Instant Expert, the blueprint, the run-sheet wording, the briefing and the BRD pass their scripted checks and then a light checkpoint. Their checks already cover facts, citations, names, dashes and layout, and the handover cross-check reads them all once.
- No pictures, cards or Studio rebuilds after each stage on autopilot. The Studio is built at setup, after research and at handover. Research rebuilds it twice, not after every angle.
- Research follow-ups only for the angles the demo is built on (customer, users, processes, brand), and only when an angle has fewer than 3 sources. Other angles with 3 or 4 good sources are marked thin.
- The Instant Expert uses at most two gap researchers on autopilot.
- Verify still measures every page at all six screen sizes. The eye-check now covers three (laptop, big monitor, phone), read by Sonnet QA agents in parallel with the browser pass. After fixes, only the changed pages are re-shot.

## [1.2.0] - 2026-12-10

### Changed
- Redesigned the New demo panel. It is now one clean column of four quiet bordered sections (01 About them, 02 The need, 03 The room, 04 Files and notes), with each label stacked above a full-width field.
- Removed the "next" button beside every text field. What you type is kept as you type it, and Enter moves to the next field in the order they're drawn, then to Build.
- Company size is now a scale of chips (<50, 50–250, 250–1k, 1k–5k, 5k+). Starting point and Used by are chips too. Press a chip again to go back to "not sure". Why now and Platform stay as dropdowns.
- Wide panes put pairs side by side (Company and Website, Why now and Platform, Presenting to and Demo date). Narrow panes stack everything in one column.
- "What they need" is two lines tall and Notes is three. Demo date is back, and optional. A strong "Build my demo →" button sits beside a quiet "Not now", with the PhoenixDX red used only for the section numbers and the mark.

## [1.1.2] - 2026-12-10

### Fixed
- Started from a Claude Project thread (a cloud session), the plugin used to drop silently into chat questions. Mods, and so the panel, only load in Claude Code on your own computer. `/demo-builder:new-demo` now detects a cloud session and says where the panel opens (desktop app, Code tab, local folder, `/demo-builder`).

## [1.1.1] - 2026-12-10

### Fixed
- After 1.1.0 hid every skill, nothing showed in the slash menu when the panel's mod did not load. `/demo-builder:new-demo` is visible again as the one fallback entry, so there is always a way in, with or without the panel.

### Changed
- The chat fallback now matches the panel: one message for whatever you know (nothing compulsory), then one card of four quick picks (why now, size, who uses it, platform), each with "Not sure" first. Then it builds on autopilot.

## [1.1.0] - 2026-12-10

### Changed
- **One command: `/demo-builder`.** All 17 internal skills are now hidden from the slash menu (`user-invocable: false`). Claude still runs them as the pipeline needs them, and plain words still work ("status", "quiz me", "I have feedback"). `/demo-builder` opens the panel in an empty folder, or shows where the demo is up to in a demo folder.

## [1.0.1] - 2026-12-10

### Added
- **The vague-brief path** (`autopilot.md` section 4a). From a company name and one vague line, it reads the line against the company profile and industry research, writes three readings with evidence and scores to `02_Requirements/interpretation.md`, builds the whole demo on the strongest, and folds in the runner-up's best idea. It says "What we think you need" on the pitch and the opening page, with an invitation to correct it. At handover it offers "build reading 2 instead".

## [1.0.0] - 2026-12-10 - v1: the one-click presales builder

### Changed
- **The onboarding panel is one minimal screen.** It has Company, Website, They need, Why now, Size, Used by, Starting point, Platform, Presenting to, Their files and Notes. Nothing is compulsory apart from the company or a line on what they need. Wherever possible it offers a dropdown, and "Not sure" is always the default. There is one **Build my demo** button. The toggles and the demo date are gone from the form: every extra is on (For PDX briefing, Instant Expert, sizing workbook, client pitch), web research is on, autopilot is on, and anything can be changed later by asking.
- An empty company becomes "Prospect" and an empty project becomes "<Company> demo". New-build-or-modernisation and the release approach are worked out from the files and research, then logged as autopilot decisions (`infer` in project.json).
- **The customer's own logo is now used.** It comes from their official website (`fetch_logo.py`, own domain only, SVGs cleaned) and is embedded in the prototype's brand mark and the pitch (`embed_logo.py`). It appears only in private materials for that customer, labelled as a PhoenixDX concept and never published publicly. The QA sweep, the research check and the private-link check now allow it when it is embedded this way, and still flag any other logo.
- The research agent may now report published revenue, growth and headcount, for the internal profile only. They never appear in the client-facing prototype or pitch.

### Added
- **Company background check** (`skills/research/references/company-profile.md`). It covers look and feel, products and digital tools, who they serve (with published aggregate demographics), money and scale, leadership by role and their stated priorities, workforce (published aggregate figures only), technology and change, pressure points, and the angle for the demo. It is written to `01_Research/company-profile.md`. It uses public, business-level sources only, never infers anyone's gender, age or other personal attributes, and keeps people by role.
- **Client pitch** (`<Customer> <App> - Client Pitch.html`): a self-contained, 10 to 12 slide deck in the customer's look and logo that tells their story and ends with a button into the live prototype. It is made in the demo-script step and has its own checker (`check_pitch.py`) for the credit and concept lines, fictional data, no money or headcount, no names or contact details, no web loads, and under 16 MB.
- **The pitch is built as artifacts when it can be.** The deck is a **Slides** artifact in PhoenixDX branding (navy sandwich, Arial, outline icons, footer, co-branded with the customer's logo), and the film is a 20 to 40 second **Motion** artifact of their demo app in use, in their look. Both are private, and their links are recorded as `pitch.deckUrl` and `pitch.filmUrl`. With no artifact tools, it falls back to the self-contained HTML deck. The handover gate skips the local file check when the deck is an artifact.
- **PhoenixDX brand tokens** (`skills/demo-script/references/pdx-brand.md`) for every PhoenixDX-branded piece. When the `anthropic-skills:phoenixdx-brand` skill is available, it wins.
- **A "wow" quality bar for the prototype:** at least three interactive moments tied to the customer's problem, such as a drag-to-compare, a record travelling through the flow, count-ups or a streaming AI step. They stay smooth, work offline and respect reduced motion.
- The one-click brief (`brief.need`, `brief.driver`, `brief.companySize`, `brief.users`) is passed to every research brief, the plan and the pitch. Scaffold flags: `--need`, `--driver`, `--size`, `--users`, and `--type unsure` / `--release unsure`.

### Checked
- Scaffold with brief flags, CLAUDE.md rows, `dc set brief.*` and `infer.*`: all pass.
- `buildProject` and `problemWith` (through a stub harness): an empty form is refused, company-only and need-only are accepted, and the brief, infer, mode and artefacts are written as expected.
- `check_pitch.py` flags web loads and dollar figures. `embed_logo.py` is idempotent. `fetch_logo.py` cleans SVG scripts, handlers and links, and refuses other domains.
- Not run here: `claude plugin test .`, because hook modules are disabled in this environment. The pane tests were rewritten for the new form. A live logo fetch was not tested either, because this environment can't reach customer sites. Both need a run on a real machine.
- Offer two or three solution options and let the presenter pick one before the build.
- Infer the release approach from the documents instead of asking up front.
- A model choice per agent.
- A cleaner onboarding panel.

## [0.5.0] - 2026-12-10

### Added
- **Autopilot mode**, the default for new projects. The run goes from intake to handover without waiting. Each question that has a recommended answer is answered automatically and logged with its evidence in `.demo-builder/decisions.md` (`dc decide`). Each checkpoint becomes one self-review round instead of waiting for "Perfect, carry on". The salesperson reviews everything once at handover and can still open any piece in the normal refine loop. Autopilot still stops to install helper programs, before sending anything off the computer that wasn't allowed at onboarding, and when a stage is blocked. Rules: `skills/build-demo/references/autopilot.md`.
- **Files folder in the onboarding panel** ("Their files"). Point it at the folder the customer sent. At setup the scaffold copies it into `00_Inputs/` once, skips version-control, build and OS clutter, never overwrites, and never changes the original (`--inputs-from` on the command line).
- **Run choice in the panel and in `new-demo`**: Autopilot (on by default) or step by step (`--mode autopilot|guided`, `dc set mode ...`).
- **No-files path on autopilot**: with an empty inputs folder and web research allowed, it builds from the onboarding answers and the research instead of stopping, and records each assumption as a decision.
- `dc mode` and `dc decide` commands. A test covers `buildProject` writing `mode` and `inputsFrom`.

### Changed
- Projects made before 0.5.0, which have no `mode`, read as guided, so they behave exactly as before.
- The slash command is now `/demo-builder` (and `/demo-builder research`) instead of `/demo`, so it doesn't clash with Asaf's `demo-creator` when both are installed.

### Checked
- Scaffold: copied a sample folder (it skipped `.git`, `node_modules` and `Thumbs.db`), and a second run copied nothing new. `dc mode`, `dc decide` and `dc set mode` were checked, including rejecting a bad value.
- Panel: `register.tsx` and its tests compile, and `buildProject` returns `autopilot`, `guided` and the cleaned folder path. The full mod test suite still needs a machine where hook modules are allowed: run `claude plugin test .`.

## [0.4.0] - 2026-12-10

### Changed
- Forked from `demo-creator` 0.3.0 and renamed to `demo-builder` so both plugins can be installed side by side. Skills are now `demo-builder:*`, a demo project's state lives in `.demo-builder/`, and the panel and band IDs are renamed so they don't clash.
- Version set to 0.4.0.

### Added
- `README.md` with diagrams of the pipeline and agents.
- `CHANGELOG.md`.
- `.claude-plugin/marketplace.json` so the repo installs as a plugin marketplace.

### Checked
- Created a demo project with the renamed scaffold, and `dc next` returned `setup`. The hook tests were not run.

## [0.3.0] - baseline

- The original `demo-creator` plugin by Asaf Alazraki, imported unchanged as the first commit.
