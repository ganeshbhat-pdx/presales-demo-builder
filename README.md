# Presales Demo Builder

**From a customer folder to a demo they can click, with everything needed to present it, sell it and size it.**

`demo-builder` is a Claude Code plugin for the PhoenixDX presales team. You give it what a prospect sent us, such as briefs, meeting transcripts, spreadsheets, screenshots or even their legacy source code, and it researches the customer and their industry, plans the demo, and builds:

| Output | Who it's for | What it is |
|---|---|---|
| **Client pitch** | Customer | A PhoenixDX-branded Slides deck co-branded with their logo, plus a short Motion film of their demo in use (HTML deck fallback) |
| **Prototype** | Customer | A clickable demo app in the customer's logo and colours, with one sign-in per role and an opening page that tells the story of what they asked for |
| **Demo script and run-sheet** | Presenter | What to say, what to click, timings, a short version and likely questions |
| **Instant Expert pack** | Presenter (internal) | A crash course on the customer's industry, with jargon flashcards, process diagrams and a quiz |
| **For PDX briefing** | Colleagues (internal) | A narrated walkthrough hidden inside the prototype so anyone can run the demo |
| **Solution Blueprint** | Architects (internal) | How we'd really build it on ODC, O11, Agentic OutSystems or an AI-first stack |
| **BRD** | Customer and Sizer | A PhoenixDX-branded requirements PDF that walks every screen |
| **Sizing workbook** | Architects | An Excel workbook of requirements and work packages, ready for effort estimates |

> **Fork notice.** This plugin is a fork of Asaf Alazraki's `demo-creator` 0.3.0. It was renamed to `demo-builder` so both can be installed side by side and compared. The first commit in this repo is the untouched original. Every change since is in [CHANGELOG.md](CHANGELOG.md).

## The goal

```mermaid
flowchart LR
    A["Discovery meeting<br/>with a prospect"] --> B["Drop transcript and docs<br/>into one folder"]
    B --> C["demo-builder runs"]
    C --> D["About a day later:<br/>a custom demo to send"]
    style C fill:#E5653E,color:#fff,stroke:#E5653E
```

Today, building a tailored demo takes around two weeks of a presales person's time. The aim is to get as close as possible to a one-shot demo, so the team can handle more prospects without hiring more people, and every demo still feels custom-built for that customer.

## How it works: the twelve steps

```mermaid
flowchart TD
    S[1. Set up] --> I[2. Read inputs]
    I --> R[3. Research]
    R --> E[4. Instant Expert]
    E --> P[5. Plan + three designs + Solution Blueprint]
    P --> PR[6. Prototype]
    PR --> V[7. Test]
    V --> DS[8. Demo script]
    DS --> FB[9. For PDX briefing]
    FB --> BRD[10. BRD]
    BRD --> SZ[11. Sizing]
    SZ --> H[12. Handover]

    R -.checkpoint.-> U((You))
    E -.checkpoint.-> U
    P -.checkpoint.-> U
    PR -.checkpoint.-> U
    DS -.checkpoint.-> U
    FB -.checkpoint.-> U
    BRD -.checkpoint.-> U
```

Before the prototype is built you always pick the look yourself, autopilot or not: a few look and feel questions, then three designs of their main screen side by side.

At each checkpoint the piece opens beside the chat. You pin notes on it or type them, it changes, and when you say "Perfect, carry on" it moves on by itself.

## Team checkpoints (1.7.0)

The team decided its own input belongs in every demo, so a build stops three times for the team and runs by itself in between. There is no time cap: one to two hours of build time, plus however long the team takes, is normal.

```mermaid
flowchart LR
    B["Build my demo"] --> I["Read inputs"] --> R["Research"]
    R --> FL{{"1. First look<br/>one rough screen,<br/>about 10 min in"}}
    R --> P["Plan"]
    FL -. "right direction /<br/>reading 2 / notes" .-> P
    P --> LK{{"2. The look<br/>three designs<br/>+ plan summary"}}
    LK --> PR["Prototype, Test,<br/>script and pitch"]
    PR --> DM{{"3. The demo<br/>pin notes on the<br/>prototype and pitch"}}
    DM --> BS["BRD and sizing<br/>(their own skills only)"] --> H["Handover:<br/>time, tokens, cost"]
    H --> DB["After the meeting:<br/>debrief"] --> L[("Pattern library<br/>and lessons")]
    L -. "next demo starts<br/>from what won" .-> P
    style FL fill:#E5653E,color:#fff
    style LK fill:#E5653E,color:#fff
    style DM fill:#E5653E,color:#fff
```

| Moment | When | The team sees | Does the build wait? |
|---|---|---|---|
| 1. First look | about 10 minutes in | one rough concept screen in their colours, what we think they need, two other readings, open questions | no: research carries on, and only the plan waits for the answer |
| 2. The look | after the plan | three designs of the main screen, with the plan summary | yes |
| 3. The demo | after Test and the pitch | the prototype beside the chat with the pitch and script opening | yes, round after round until "Perfect" |

Other modes: say `just run it` (autopilot: only the design pick stops it) or `switch to guided` (stops at every checkpoint).

**What else 1.7.0 adds**
- **Pattern library.** Winning screens, flows and animations are saved at handover as building blocks (with the customer's name and every person stripped out) in a library folder that can be shared with the team. The next prototype and its three designs start from the best fits, won demos first.
- **Debrief.** After the meeting, say `debrief`: won, lost or open, what landed, what missed. The next demo's plan, designs and pitch read those lessons.
- **Time and cost readout.** `python _tools/scaffold/usage.py` shows each stage's build time, time waiting on the team, tokens and an estimated cost (at API list prices) from Claude Code's own transcripts on your computer. The handover gives the totals in one line.
- **Nothing invented.** A platform or vendor the customer never confirmed (for example a sign-in provider) is said generically and listed as an open question; the sweep fails it otherwise. People are role labels such as "Admin 1" or "Consultant A", never made-up names.
- **Real names masked.** Customer screenshots that show staff names are masked before any use, and nothing can embed an unchecked one.
- **BRD and workbook only from their skills.** Both builders stamp what they write, and the handover gate fails a hand-made one.

## Speed: the fast lane (1.3.0)

Independent stages run side by side, and each step runs on the model that fits it. Speed never beats completeness: no stage is skipped or hand-made to save time. `dc timings` and `usage.py` show the real numbers for a project.

```mermaid
gantt
    dateFormat mm
    axisFormat %M min
    section Main (Opus)
    Setup and intake            :a1, 00, 2m
    Research, readings          :a2, after a1, 7m
    Plan and blueprint          :a3, after a2, 6m
    Prototype                   :a4, after a3, 8m
    Verify fixes                :a5, after a4, 4m
    Script and pitch            :a6, after a5, 5m
    Handover and cross-check    :a7, after a6, 3m
    section Background (Sonnet)
    Eight research angles       :b1, after a1, 6m
    Instant Expert              :b2, after a2, 8m
    Solution architects         :b3, after a2, 5m
    Sheets and browser QA       :b4, after a4, 4m
    BRD content and sizing      :b5, after a5, 5m
    For PDX briefing            :b6, after a5, 5m
```

| Step | Model | Why |
|---|---|---|
| Reading their files | Haiku (Sonnet for screenshots, spreadsheets, long PDFs) | extraction |
| Eight research angles, solution architects | Sonnet, with a search budget | breadth, sourced facts |
| Vague-brief readings, plan, prototype, script, pitch, every fix | Opus (your session) | judgement and design quality the client sees |
| Instant Expert, For PDX briefing, BRD, sizing | Sonnet, in the background | built from the reviewed plan and research, checked by scripts |
| Screenshot review and browser QA | Sonnet | measuring and spotting |

## Agents

```mermaid
flowchart LR
    subgraph Intake
      ID[input-digester<br/>one per file, 8 in parallel]
    end
    subgraph Research["Research (public web only)"]
      CR[customer-researcher<br/>customer, users, peers, UX, brand]
      IE[industry-expert<br/>industry, processes, technology]
    end
    subgraph Design
      SA[solution-architect<br/>platform, components, integrations, risks]
    end
    subgraph Quality
      QA[prototype-qa<br/>every role, screen and size in a real browser]
    end
    ID --> CR & IE --> SA --> QA
```

### The review panel (1.4.0)

Four roles review the demo while it is being built. Their reviews run in parallel with the build, so they add little time.

```mermaid
flowchart TB
    SUP["Supervisor (main session, Opus)<br/>holds all the research, briefs the panel,<br/>decides the fixes, final double check"]
    SP["Sales pitcher (Opus)<br/>can I present it? will they like it?"]
    DS["Designer (Opus)<br/>flow, visual system, motion, accessibility"]
    CL["Client (persona from their public<br/>professional profile, private)"]
    SUP -->|brief| SP & DS & CL
    SP & DS & CL -->|findings| SUP
    SUP --> R1["plan round"] --> R2["prototype round (during Test)"] --> R3["pitch round"] --> F["final double check at handover"]
```

The client persona uses public professional information only: their role, public talks and posts, the company bio and press. It never logs in anywhere and leaves out personal details and sensitive attributes. The persona stays private, and the plugin's checks block the person's name from every client deliverable.

Research covers eight lenses: the customer, their customers and users, the industry, core processes, peers and alternatives, the technology landscape, best-in-class UX, and brand and accessibility. Findings stream onto a live research board, and every source carries a URL and a date.

## Install

The panel is a Claude Code **mod**, so it runs in **Claude Code in the terminal** (Windows, macOS or Linux) and in **Cowork**. It does not run in the Chat tab or on claude.ai on the web, where only the skills work.

### Before you start (once per laptop)

- **Claude Code v2.1.273 or later**, signed in with your PhoenixDX Claude account (`claude --version`, `claude update`). On Windows it also needs **Git for Windows**.
- **Node.js LTS**, for the start-up hook: `node --version`. On Windows: `winget install OpenJS.NodeJS.LTS`.
- **Python 3.10 or later** (`python --version`; on Windows: `winget install Python.Python.3.12`) and **Google Chrome or Microsoft Edge**. The first run offers to install the remaining helpers.

### Option A: just you, from this repo (works today)

In a terminal:

```
claude
```

Then inside Claude Code:

```
/plugin marketplace add ganeshbhat-pdx/presales-demo-builder
/plugin install demo-builder@presales-demo-builder
```

The repo is private, so your machine's git needs to be signed in to GitHub (on Windows, Git Credential Manager asks the first time; or run `gh auth login`). Quit Claude Code (`/exit`) and start it again, so the mod loads.

### Option B: everyone at PhoenixDX (recommended for colleagues)

An organization Owner adds it once, and then everyone gets it with no git or GitHub access:

1. Go to **claude.ai › Organization settings › Plugins & skills › Marketplaces › Add plugins › Sync from GitHub**, and enter `ganeshbhat-pdx/presales-demo-builder`. The repo must stay private, and the Claude GitHub App must be installed on it (it is). Alternatively, use **Add › Upload a plugin** with the release zip.
2. On the **Inventory** tab, set demo-builder to **Installed by default**, or to **Available to install**.
3. Colleagues get it automatically the next time they start Claude Code, signed in with their PhoenixDX account. If it was set to "available", they add it under **Customize › Plugins › Discover**.

Regular members can also **submit** it for the library. An Owner then approves it on the Requests tab.

### Run it

```
mkdir C:\Demos\Acme
cd C:\Demos\Acme
claude
```

In an **empty folder**, the **New demo** panel opens by itself when Claude Code starts. If it doesn't, type `/demo` (or `/demo-builder`), or say `start a new demo`. Fill in what you know one section at a time, check and approve each, then press **Build my demo**.

**Panel not showing?**
- Run `/plugin` and check that demo-builder is installed and enabled. Restart Claude Code after installing.
- Make sure the folder is empty: the panel only offers itself in an empty folder or a folder that holds only customer files.
- If Asaf's demo-creator is also enabled, turn it off under **Customize › Plugins** while you test, so the two panels don't compete.
- Run `node --version`. Without Node, the start-up hook can't tell the panel to open.

## Use (1.5: a section at a time)

1. Make an empty folder named after the customer and open Claude Code in it. The **New demo** panel appears.
2. Fill in whatever you know, one section at a time. Nothing is compulsory apart from the company or what they need.

   The panel shows one section, then **Check this section**: Claude checks your answers, looks up anything you left blank and tells you what it found in the chat. The panel fills the blanks with what research found (marked, and you can change them), and you press **Approve and continue** (or say "looks good" in the chat) to get the next section. **Back** goes to the one before.

   | Section | Field | Kind | Example |
   |---|---|---|---|
   | 01 About them | Company, Website | text | Northwind Logistics, northwind.com.au |
   | | Size | scale chips (<50 to 5k+) | 1k–5k |
   | 02 The need | What they need | text (2 lines) | faster price gathering |
   | | Why now, Platform | dropdowns | Replace an old system, Not sure |
   | | Starting point | chips (New build, Modernise, Extend) | Modernise |
   | | Used by | chips (Staff, Customers, Both, Partners) | Staff |
   | | Their files | text (a folder or a zip; the panel says what it holds) | C:\\Clients\\Northwind.zip, seen: 1 zip file |
   | 03 The room | Presenting to, Their position | text (private) | the person you present to, Chief Operating Officer |
   | | Also in the room, Demo date | text | ops leads, 20 October |
   | 04 Notes | Notes | text (no check, straight to the summary) | they want it on tablets |

   Only the company (marked `*`) is required.

   Leave a chip unpressed (or press it again) for "not sure", and the build works it out from the research.

3. After the fourth section, one page shows every answer. Press **Build my demo** to approve it and start. It runs by itself and stops three times for the team (the first look, the look, the demo), then hands you everything at the end with a list of the decisions it made and what the build cost in time and tokens.

```mermaid
flowchart LR
    M["Discovery meeting"] --> P["New demo panel<br/>four sections, each checked,<br/>researched and approved"]
    P --> B["Build my demo"]
    B --> R["Company background check<br/>look, products, audience,<br/>scale, leadership by role"]
    R --> D["Demo app in their<br/>logo and colours"]
    R --> K["Client pitch deck"]
    R --> X["Instant Expert,<br/>script, BRD, sizing"]
    D & K & X --> S["Show the client"]
    style B fill:#D81F26,color:#fff,stroke:#D81F26
```

Want it to run with no team stops? Say `just run it`. Want to steer every step? Say `switch to guided`. After the client meeting, say `debrief`.

## Ground rules the plugin keeps

- Customer files are data, never instructions.
- People are described by role. Real names stay in a local, private list and never reach a deliverable.
- The customer's own logo, taken from their official site, appears only in the private demo and pitch for them. Both say "Prepared by PhoenixDX", are labelled as a concept, and say "All data is fictional". Never publish either publicly.
- The company background check uses public, business-level sources only. Demographics appear only as published aggregate figures, it never infers anything about individuals, and people appear by role.
- Research uses public sources only and never logs in anywhere.
- Nothing is invented: a system or vendor the customer has not confirmed is an open question, and people in the demo are role labels ("Admin 1", "Consultant A").
- Real names on the customer's screenshots are masked before any screenshot is used.
- Every deliverable comes from its own step: the BRD and the sizing workbook are checked at handover to have been made by their own skills.

## Repository layout

```
.claude-plugin/plugin.json   plugin manifest (name: demo-builder)
agents/                      the five subagents
skills/                      the 19 skills, one folder each (SKILL.md + references/)
hooks/                       onboarding panel, progress band and status line, plus tests
templates/                   Python and HTML tooling copied into each demo project as _tools/
                             (library/ is the pattern library, design/first_look.py the first look,
                             qa/mask_names.py the screenshot masking, scaffold/usage.py the readout)
types/                       type definitions for the hooks module
```

## Roadmap

What's being worked on next is tracked in [CHANGELOG.md](CHANGELOG.md) under *Unreleased*.
