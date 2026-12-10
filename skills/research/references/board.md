# The research board

Load this whenever you add to the board or read it: the research skill, the intake skill (the
`inputs` angle) and the instant-expert skill (gap research). The board is how research becomes
visible: the mod's Research board pane, the insight line in the progress band, the Studio's
Research wall and the research card all read `01_Research/board.json`.

## One line per finding: `01_Research/board.jsonl`

```json
{"ts": "2026-10-09T10:02:11+10:00", "lens": "industry", "kind": "fact",
 "title": "Standard hours cap a solo driver at 12 hours of work in any 24 hours",
 "detail": "With at least 7 continuous hours of stationary rest in the same 24 hours.",
 "sourceId": "S3", "confidence": "high", "data": {"topic": "regulation", "short": "Std hrs"}}
```

| field | rule |
|---|---|
| `ts` | when it reached the board; `board.py` stamps it |
| `lens` | `inputs`, `customer`, `users`, `industry`, `processes`, `peers`, `technology`, `ux`, `brand` |
| `kind` | `source`, `fact`, `quote`, `term`, `process`, `kpi`, `colour`, `persona`, `question`, `theme` |
| `title` | one plain claim that reads alone on a card, under 120 characters (the word for a `term`, the measure for a `kpi`, the role for a `persona`, the page title for a `source`) |
| `detail` | one or two sentences; for a `source`, its url (or, for the customer's files, the path such as `00_Inputs/Discovery notes.md`) |
| `sourceId` | a `source` line's own id (`S1`, `S2`, ... given by `board.py`); any other line names the source it rests on, or `null` |
| `confidence` | `high`, `medium` or `low` (unconfirmed, or general practice with no source) |
| `date`, `publisher` | optional, on a source: publication date (`YYYY-MM-DD`, `YYYY-MM`, `YYYY`) and organisation |
| `data` | optional object for the Instant Expert: `term` {sentence, pronounce, tts, notToConfuse, category}; `kpi` {typicalRange, better, min, max, low, high, unit}; `process` {trigger, outcome, lanes, steps: [{name, actor, whatGoesWrong, whoFeelsIt}]}; `persona` {jobs, pains, where}; `fact` {topic: makesMoney, valueChain, force, regulation, trend, news, strategy, scale, system, pain, rule, success; plus short, forUs, horizon, watch where they apply} |

When you append, give each new source a local id (`L1`, `L2`, ...) and point other lines at it;
`board.py` renumbers them to board ids, keeps the first id when a url is already on the board,
and drops exact repeats. Lines may also cite an `S` id already on the board (`board --sources`).

## Commands (`python _tools/research/board.py ...`)

| command | does |
|---|---|
| (none) | collate: rewrite `board.json` and `research.md`, print each angle's sources against its minimum |
| `--append-file PATH` | add lines from a file: JSON lines, a JSON array, or a researcher's reply with a json block (repeatable) |
| `--append '<json>'` | add one line or an array given inline (`-` reads standard input) |
| `--lens ID` | the angle for appended lines that do not name one |
| `--status <ids or web or all> running\|done\|waiting [--note "..."]` | mark angles under way, finished, or finished thin with a plain reason |
| `--category "dispatch boards for freight operators"` | the kind of app, used in research.md's "What good looks like for ..." |
| `--import-palette` | put the measured palette (palette.json, site-colours.json) on the board as colour lines |
| `--drop "words from a title"` or `--drop S12` | take a wrong finding (or a source) off the board; refuses when more than 8 lines match |
| `--sources` | the numbered sources, to cite as `[n]` in research-notes.md |
| `--previews [--json]` | ASCII sketches (themes, coverage, words) for AskUserQuestion previews |
| `--expert-seed` | write `01_Research/expert-seed.json` for the Instant Expert, and print its gaps |
| `--json` | a machine-readable summary; `--quiet` prints one summary line |

Every append is validated: a line with no title, an unknown angle or kind, a source with no url,
an email address, a phone number or a private name is skipped with a "Note:" saying why; dashes
are replaced; overlong text is shortened. A line pointing at a source that is not on the board is
kept with no source and low confidence. The command exits 1 only when nothing could be added.

## What `board.json` holds (read by the mod, the Studio and the cards)

`schema, updatedAt, customer, project, research ("web" or "offline"), lenses [{id, label,
sources, minimum, facts, findings, status (waiting, running or done), thin, note}], counts
{sources, facts, terms, processes, kpis, personas, questions, themes}, themes [{title, detail,
lenses, sourceIds, count, auto}], latest (the last 12 lines, oldest first), terms, processes,
questions (board lines), palette [hex], insights [one-liners under 90 characters for the band],
sources [{id, title, url, lens, date, publisher}], lines, skipped, notes`. Your `theme` lines
come first in `themes`; the rest are clustered automatically from findings that share words
across angles (`auto: true`).
