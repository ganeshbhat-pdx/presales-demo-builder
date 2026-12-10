# Web research switched off

Load this in step 2 when `consents.webResearch` is false. Never search the web and never
start the industry-expert agents. Tell the salesperson in one line that the crash course is
built from the customer's files and general knowledge, and that they can say "research their
industry" to switch web research on (`dc set consents.webResearch true`, then run this skill
again).

1. Set `"research": "offline"` in `expert.json`.
2. Sources are the customer's own files only (`"file"`, no url): the input documents, the
   digests and `reqs.json`. Everything that came from them is cited. `expert-seed.json` holds
   them already (the board's `inputs` angle, same `S` ids), with the general knowledge the
   research stage put on the board marked illustrative.
3. Industry knowledge from your own training (how the industry works, its value chain,
   common jargon, typical measures, regulation you are confident about) goes in with
   `"illustrative": true` and a `"note"`, for example "General industry knowledge; not checked
   against a current source". Regulation that may have changed recently says so in its note.
4. Never give a dated news item or a benchmark number as fact. `theirWorld.news` may be empty
   (the check warns, which is fine offline); `typicalRange` values are illustrative.
5. Everything else (processes, jargon, quiz, cheat sheet) follows `merging.md` as usual.
6. Add "web research off" to the stage note.
