# Research with web research switched off

Load this in step 3 of the research skill when `consents.webResearch` is false. Nothing leaves
the machine: no web search, no fetching the customer's website, no researchers, no headless
browser visit. The board still fills (from their files and general knowledge), so the research
board, the insight line and the Instant Expert still work.

1. The `inputs` angle is already on the board (step 2 of the skill).
2. Add what you know with confidence as general knowledge, in one file
   `01_Research/inbox/general.jsonl`, `"sourceId": null` and `"confidence": "low"` on every line
   (they show as "general knowledge, not checked against a source"):
   - `industry`: how the industry works, 10 to 20 words their staff use (kind `term`), 3 to 5
     measures (kind `kpi`, ranges described as indicative);
   - `processes`: the 2 to 4 processes the app touches, from their files where they say how the
     work is done (cite the file's `S` id then), general practice otherwise;
   - `ux`: 6 to 8 well-established patterns for this kind of app, each "In the prototype: ...";
   - `brand`: the accessibility bar every prototype meets (text 4.5:1, interface parts 3:1,
     colour never alone).
   Never a dated news item, a statistic or a benchmark as fact. Then
   `python _tools/research/board.py --append-file 01_Research/inbox/general.jsonl`.
3. Palette from colours in the customer's own files ("Branding cues" in input-digests.md):
   - Colours found: `python _tools/research/contrast.py palette --brand <hex> <hex> --font "<font if named>" --source "From the customer's own files (<file names>), <DD Month YYYY>"`
   - None found: `python _tools/research/contrast.py palette --neutral --source "Neutral palette: web research was switched off and the files name no brand colours, <DD Month YYYY>"`
   Then `python _tools/research/board.py --import-palette`.
4. `python _tools/research/board.py --status web done --note "Web research is off"`
5. Write `01_Research/research-notes.md` (references/research-md.md), the first In short bullet
   saying web research was off, then run `board.py`.
6. Go on to the self-check (step 10). `check_research.py` knows web research is off: it does not
   ask for web links or for the web angles' minimums.
