# Their files on the research board (the `inputs` angle)

Load this in step 8 of the intake skill (and from step 2 of the research skill when the files
were read before the board existed). The research board is what the salesperson watches during
research; the customer's own files are its first angle, `inputs`, so the board starts with what
the customer told us and every later finding can cite their files.

The line format and every board command are in `../research/references/board.md` (from the
intake skill's base directory). Only `board.py` writes the board.

## What to add, from `01_Research/input-digests.md`

Write the lines to `01_Research/inbox/inputs.jsonl` (one JSON object per line, Write tool), every
line with `"lens": "inputs"`:

1. **One `source` line per input file that was read**: title the file name, detail its path from
   the project root (`00_Inputs/Discovery notes.md`; for a file inside an archive, the
   `00_Inputs/_extracted/...` path), `"publisher": "The customer (<kind of document>)"`,
   `"sourceId": "L1"`, `"L2"`, ... and `"confidence": "high"`. Leave out logos, unreadable files
   and recordings that were not transcribed.
2. **Key facts** (kind `fact`), 8 to 25: the pains, wants, rules with their numbers, systems and
   integrations, success criteria and non-goals that matter most. Title one plain claim under
   120 characters in their words ("Jobs are double-booked when two dispatchers edit the roster at
   once"); detail the reference ("Discovery notes.md, bullet 2"). Add `"data": {"topic": "pain"}`
   (or `rule`, `system`, `success`, `scale`) so the Instant Expert can find them. Each piece of
   engagement evidence (intake step 7) is a fact too, with `"data": {"topic": "stack"}` ("They want
   to extend their OutSystems 11 estate").
3. **Roles** (kind `persona`): title the role exactly as they name it, detail what it does and
   what it may approve.
4. **Their words** (kind `term`): the screen names, statuses, documents and abbreviations they
   use, detail what each means in their files.
5. **Measures** (kind `kpi`): their success measures, with `"data": {"typicalRange": "<their
   target>", "better": "higher" | "lower"}`.
6. **Open questions** (kind `question`): each open question from the digest, detail why it matters.
7. Quotes (kind `quote`) only when a file states something memorable in a customer's own words,
   never with a person's name.

Every non-source line cites the file it came from (`"sourceId": "L1"` and so on). People by
role only; `board.py` refuses lines that name anyone in `.demo-creator/private-names.txt` or
hold contact details. No em or en dashes.

## Add them

`python _tools/research/board.py --append-file 01_Research/inbox/inputs.jsonl`

Read the "Added ..." line and any "Note:" lines; repair and append again if lines were skipped
(repeats are ignored). When files are added later, write `inputs-<DD-Month-YYYY>.jsonl` with
only the new facts; take facts from a removed or replaced file off with
`board.py --drop "<words from the title>"`.
