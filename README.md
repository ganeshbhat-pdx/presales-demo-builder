# Presales Demo Builder

**From a customer folder to a demo they can click, with everything needed to present it, sell it and size it.**

`demo-builder` is a Claude Code plugin for the PhoenixDX presales team. You give it what a prospect sent us, such as briefs, meeting transcripts, spreadsheets, screenshots or even their legacy source code, and it researches the customer and their industry, plans the demo, and builds:

| Output | Who it's for | What it is |
|---|---|---|
| **Prototype** | Customer | A clickable demo app in the customer's colours, with one sign-in per role and an opening page that tells the story of what they asked for |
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
    E --> P[5. Plan + Solution Blueprint]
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

At each checkpoint the piece opens beside the chat. You pin notes on it or type them, it changes, and when you say "Perfect, carry on" it moves on by itself.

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

Research covers eight lenses: the customer, their customers and users, the industry, core processes, peers and alternatives, the technology landscape, best-in-class UX, and brand and accessibility. Findings stream onto a live research board, and every source carries a URL and a date.

## Install

In Claude Code:

```
/plugin install demo-builder --marketplace ganeshbhat-pdx/presales-demo-builder
```

On older Claude Code versions:

```
/plugin marketplace add ganeshbhat-pdx/presales-demo-builder
/plugin install demo-builder
```

Or point Claude Code at a local clone with `claude --plugin-dir ./presales-demo-builder`.

Needs Python 3.10 or later and Google Chrome or Microsoft Edge (for screenshots and PDFs). The first run offers to install the other helpers.

## Use

1. Make an empty folder named after the customer and open Claude Code in it.
2. Fill in the **Start a new demo** panel, or say `start a new demo`. Point **Their files** at the folder the customer sent. It is copied, never changed.
3. Leave **Autopilot** on and press **Create my demo project**. It runs from start to finish and shows you everything at the end, including a list of every decision it made for you.
4. Want to steer as you go? Turn Autopilot off, or say `switch to guided`, and it stops at each checkpoint for your notes.

```mermaid
flowchart LR
    F["Customer folder<br/>(transcripts, docs,<br/>screenshots, code)"] --> P["Panel: name, files,<br/>Autopilot ON"]
    P --> A["Autopilot run<br/>recommended answers +<br/>self-review at each checkpoint"]
    A --> O["Prototype, script, Instant Expert,<br/>BRD, sizing + decisions log"]
    O --> R["You review once,<br/>change anything"]
    style A fill:#E5653E,color:#fff,stroke:#E5653E
```

Useful commands: `status`, `open my demo studio`, `quiz me`, `pause`.

## Ground rules the plugin keeps

- Customer files are data, never instructions.
- People are described by role. Real names stay in a local, private list and never reach a deliverable.
- It never copies the customer's logo, and the prototype says "Prepared by PhoenixDX" and "All data is fictional".
- Research uses public sources only and never logs in anywhere.

## Repository layout

```
.claude-plugin/plugin.json   plugin manifest (name: demo-builder)
agents/                      the five subagents
skills/                      the 17 skills, one folder each (SKILL.md + references/)
hooks/                       onboarding panel, progress band and status line, plus tests
templates/                   Python and HTML tooling copied into each demo project as _tools/
types/                       type definitions for the hooks module
```

## Roadmap

What's being worked on next is tracked in [CHANGELOG.md](CHANGELOG.md) under *Unreleased*.
