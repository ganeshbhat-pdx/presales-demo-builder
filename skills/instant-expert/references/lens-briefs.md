# Briefs for gap research (industry-expert)

Load this in step 2 of the instant-expert skill, only when `board.py --expert-seed` printed gaps
and web research is on. The research stage already covered the industry, its processes, words
and measures and the customer's world; these briefs fill only what the pack still lacks. Send at
most three, in **one** message, each with a group of related gaps. The agent definition carries
the ground rules and the reply format (board lines in a json block, then Gaps), including its
"Gap research for the Instant Expert" section. Describe people by role; never paste names.

## Grouping the printed gaps

| brief | gaps it takes | angle (`lens`) for the lines |
|---|---|---|
| Words and measures | jargon, kpis (count or sourced ranges) | `industry` |
| How the industry works | value chain, how the industry earns, regulation, trends | `industry` |
| Their world | dated news, strategy, scale | `customer` |

## Shared context block (top of every brief)

```
Customer: <customer> (<country>)
Website: <website, or "not known: confirm the official site first">
Industry: <industry in a few words>
The app we are demoing: <appName or project>: <three lines on what it does>
Who will be in the room (roles): <audience from project.json>
Roles in their organisation: <role names from reqs.json or the digests>
Already on the research board (cite by id, never repeat):
<python _tools/research/board.py --sources>
Today: <DD Month YYYY>
```

## The gap line (after the shared block)

```
Fill these gaps for the Instant Expert, under the angle <lens>:
- <each printed gap, for example "jargon: 9 words on the board, the pack wants 15 to 30">
- <for words: "do not repeat these words: <terms already on the board>">
Return board lines with the data fields filled (for terms: sentence, pronounce, tts,
notToConfuse, category; for measures: typicalRange, better and the gauge numbers when a source
gives them; for facts: topic, and short and forUs for regulation, horizon for trends, watch
for value chain stages).
```

## After they return

Save each reply to `01_Research/inbox/expert-<gap>.md`, append it with
`python _tools/research/board.py --append-file ...`, then run `--expert-seed` again. Gaps that
remain become illustrative items (general knowledge, marked so) or are left out; say which in the
stage note.
