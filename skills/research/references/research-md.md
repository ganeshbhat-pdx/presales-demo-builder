# `research.md` and your notes

Load this in step 9 of the research skill. `board.py` builds `01_Research/research.md` from the
board every time it runs; you never edit that file. Your own words go in
`01_Research/research-notes.md`, which `board.py` merges in. The plan stage quotes research.md in
the build brief, so every line must be specific, sourced and safe to repeat: people by role,
competitors genericised, no headcounts, no cost framing, no claims about what the customer's
systems cannot do.

## What `board.py` writes (headings checked by `check_research.py`)

```
# Research: <Customer>, <Project>
Prepared <DD Month YYYY> from <n> public sources and <m> files from the customer, across 9 angles.
## In short                              <- from research-notes.md (until then: picked from the board)
## Themes                                <- your theme lines first, then clustered ones
## From the customer's files             <- the inputs angle
## The customer
## Their customers and users
## The industry
## Core processes and where they fail
## Peers and alternatives
## Technology landscape
## What good looks like for <category>   <- board --category
## Brand and accessibility               <- the measured palette table, then the brand findings
## Words to know                         <- every term, A to Z
## Measures that matter
## Open questions
## What this means for the prototype     <- from research-notes.md
## Gaps                                  <- thin angles and unsourced findings, then your Gaps
## Sources                               <- [n] title, publisher, url, published, accessed
```

Every finding is a bullet with its source number and date: `- **Title**: detail. [3] (found 09
October 2026)`, or `(general knowledge, not checked against a source)` when it has none. Source
numbers are the board's ids (`S3` is `[3]`) and never change, so citations in your notes stay
right as more findings arrive.

## `01_Research/research-notes.md` (you write this)

Run `python _tools/research/board.py --sources` first and cite those numbers.

```markdown
# Research notes: <Customer>

## In short

- <five bullets: the customer's situation in one line, the two or three findings that matter
  most for the demo, the accessibility bar and their colours in one line> [n]

## What this means for the prototype

- <specific, buildable point tied to a finding: what the screen does, says or blocks> [n]
- <5 to 8 points; each one a builder could act on without asking>

## Gaps

- <what could not be found or reached (from the researchers' Gaps lists), and what we did instead>
```

- In short: the Studio's research highlights and the research card show these bullets, so
  each stands alone in one line and cites at least one source.
- What this means for the prototype: concrete ("The board refuses a dangerous goods job for a
  driver without the licence, quoting the rule [1][5]"), never vague ("Improve efficiency").
- Gaps: only what the board does not already say (it lists thin angles itself).
- Never type a colour or a contrast ratio: the palette table comes from `contrast.py`, and the
  check fails any hex or ratio that is not measured.

## Web research switched off

`board.py` writes "Prepared ... from the customer's files; web research was switched off." The
web angles hold general knowledge (`"sourceId": null`, low confidence), shown as "general
knowledge, not checked against a source". In your notes, say in the first In short bullet that
web research was off; "What this means" may lean on well-established general practice.
