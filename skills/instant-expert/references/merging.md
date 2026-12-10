# From the research board into `expert.json`

Load this in step 3. The shape and limits are in `expert-json.md`; this file is how to fill it
well. Write the file at `04_Demo/expert/expert.json` (create the folder if needed). Start from
`01_Research/expert-seed.json` (written by `board.py --expert-seed`): it already holds the
board's findings in expert.json's field names.

## 1. Sources first

1. Copy each seed source you cite into `sources` as it is: the ids (`S1`, `S7`, `S38`) are the
   board's and research.md's, so the pack, the board and research.md always agree. Gaps in the
   numbering are fine; never renumber. Leave out sources nothing in the pack cites (at most 60).
2. The customer's own files are already sources (`"file"`, `"publisher": "The customer
   (...)"`). If you cite a file the board does not hold yet (`02_Requirements/reqs.json`, say),
   add it to the board first as an `inputs` source line, then copy the id it gets.
3. Every seed source already has `title`, `publisher`, `url` and `accessed` (and `date` when the
   researcher found one). A publisher that is only a web address came from a researcher who gave
   none: replace it with the organisation's name.

## 2. Basis: sourced, or illustrative

- Seed items carry `sourceIds` or `"illustrative": true` already. A board finding with low
  confidence and a source is unconfirmed: search once more, or make it `"illustrative": true`
  with a `"note"`, or leave it out. No `unverified` key may remain (the check fails).
- Two sources disagree: use the more authoritative or more recent one, and mention the other
  in a `note`.
- Map seed shapes to the pack: seed `processes[].lanes` are names, so give each lane an `id`
  and point each step's `actor` at it; `facts` with `topic` `valueChain`, `makesMoney`,
  `force`, `regulation` and `trend` become the matching `industry` lists; `customer` facts with
  `news`, `strategy` and `scale` become `theirWorld` and `customer60` items; `personas` and
  `themes` shape `insider`, `tough` and the quiz.
- The seed leaves out what the board does not know. Write a `sentence` for every word that has
  none (the word used the way their staff would say it), and `howPrototypeMoves` for every
  measure (before a prototype exists: what the screen will show), and a `typicalRange` (marked
  illustrative unless sourced) for any measure without one.

## 3. Choose, do not pile up

- **Processes**: 3 to 6 that the demo actually touches. Use the customer's role names for
  lanes, keep step names under 44 characters (they sit in diagram boxes), and make sure each
  process has at least one step with `whatGoesWrong` from their own pains where possible.
- **Jargon**: 15 to 30 terms. Their own words from the inputs first (cite their file), then
  the industry's. One category set of five or six.
- **Measures**: 4 to 7. Their own success measures first (cite their file).
- **Their world**: put systems from `reqs.json` integrations and the inputs (direction as seen
  from the new app). Merge dated facts and news; newest matters most.
- **Customer in 60 seconds**: `oneLiner` in one or two sentences that a presenter could say as
  the opening line of a conversation.

## 4. The parts only you write

These are advice, written from everything above. Plain words, no hype.

- **insider.use** (4 to 6): their words and the phrases that show you understand the stakes.
  **insider.avoid** (4 to 6): the wrong words for this industry, overclaims (compliance,
  real-time), anything that runs down their current systems. **insider.askThem** (4 to 6):
  include every decision in `reqs.json` with no answer, phrased as a question for the room.
- **tough** (6 to 10): always "Is this our data?", "Is this the real system?" (a hand-built
  prototype prepared by PhoenixDX; never claim a platform) and "How long will it take and what
  will it cost?" (no estimates in the room; the requirements document sizes it). Then the
  objections this audience will raise (from their roles and pains), each with a short, honest
  answer. Later-phase items are "options", never promises.
- **quiz** (12 to 15): about a third jargon, a third their world (their pains, rules, success
  measures, systems), a third industry and safe behaviour in the room. 4 options each,
  plausible wrong answers, `answer` as the exact option text, `why` in one or two sentences
  that teach something. Never a trick question.
- **cheatSheet**: `headline` (their situation in one sentence), `openWith` (the opening line
  for the meeting, in their words), `remember` (4), `numbers` (4 to 6, each sourced or
  illustrative), `words` (10 to 12 exact jargon terms, most-used first), `ask` (3), `avoid`
  (3 or 4). Short lines: the whole sheet must print on one A4 page.

## 4b. The platform's words (the kind of engagement)

So the presenter can speak to how it would be built, add the platform's own vocabulary for the
engagement in project.json (`engagement.type`; inferred before the plan, confirmed after it):
4 to 8 jargon terms in one category named "Platform", each sourced to the platform's public
documentation on the board or marked illustrative, plus one tough question ("What would you build
it on?") answered as a proposal, never as how the prototype was made.

| engagement | words worth knowing (only those a source supports, or illustrative) |
|---|---|
| OutSystems Developer Cloud | ODC, app, library, OutSystems UI pattern, entity, service action, ODC Portal |
| OutSystems 11 | O11, module, Service Studio, Architecture Canvas (End-user, Core, Foundation), LifeTime |
| Agentic OutSystems | the ODC words above plus AI agent, tool, human in the loop, guardrail, evaluation |
| AI-first | agent, model, tool, MCP (Model Context Protocol), retrieval, evaluation, guardrail, human in the loop |

Keep the industry first: platform words never push the customer's own words out, and the whole
jargon list stays inside its limit. Use "Platform" as one of the five or six categories. Never
claim what a platform or model can do beyond its source. Before the plan confirms the type, the
tough question's answer says "likely".

## 5. Before you build

- Every factual item has `sourceIds` or `illustrative`.
- No names of people, no contact details, no em or en dashes.
- `prototypeScene`, `scene` and `bridge` stay empty until the prototype exists (step 4 of the
  skill).
