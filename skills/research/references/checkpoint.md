# The research checkpoint: show it, then ask

The refine loop's research checkpoint (`../refine/references/research.md`) asks this question in
its first message; the research skill's step 11 runs that loop. Without the refine skill, follow
this file yourself in step 11. The salesperson knows the customer better than any web page: this
is where they catch what is wrong and say what is missing, after seeing a picture of what was
learnt.

## 1. The picture

1. `python _tools/studio/build_studio.py` (the Studio gains its Research wall).
2. `python _tools/studio/card.py research` and send the PNG it prints with `SendUserFile`
   (`display: "render"`, caption "What we learnt about <customer>"). If the card fails, skip
   the picture silently; the question below still carries the themes.

## 2. The question

`python _tools/research/board.py --previews --json` prints `previews.themes`,
`previews.coverage` and `previews.words`: ASCII sketches of at most 12 lines of 44 characters,
made from the board (never typed by hand). Then one AskUserQuestion:

- question: "Here is what we learnt about <customer>. Anything wrong or missing?"
- header: "Research"
- multiSelect: false
- options, recommended first:

| label | description | preview |
|---|---|---|
| Looks right | I carry on and build your crash course on their industry (or "plan the demo with you" when the Instant Expert is off). You can still correct anything later. | `previews.themes` |
| Something is wrong | Tell me which finding; I take it off the board and fix anything built on it. | `previews.words` |
| Something is missing | Tell me what to look into; I research it and add it to the board. | `previews.coverage` |

The themes sketch looks like this (Harbourline, the test project):

```
What we learnt: the top themes
1. Planning without double bookings
   Their files, Processes, 3 findings
2. Driver hours are a legal duty, not...
   5 angles, 9 findings
3. Proof of delivery is the slowest link
   4 angles, 5 findings
4. Fast for experts, accessible for everyone
   Best UX, Brand, 6 findings
5. Dangerous goods
   3 angles, 5 findings
38 sources, 57 facts, 15 words
```

## 3. Acting on the answer

- **Looks right**: that is "Perfect, carry on": the loop approves and hands back to step 12 of
  the research skill.
- **Something is wrong** (or they typed a correction): ask in one plain line which finding and
  what is right, if they have not said. Then:
  1. `python _tools/scaffold/dc.py feedback "<their words>"`
  2. `python _tools/research/board.py --drop "<words from the wrong finding's title>"`
     (it lists what it took off; refuses when the words match more than 8 lines).
  3. Add what they told you as a line on the `inputs` angle, detail "From <role of the
     salesperson's contact, or 'the account team'>, <DD Month YYYY>", `"sourceId": null`,
     `"confidence": "high"`, through `board --append`.
  4. If a theme or a line in research-notes.md rested on it, rewrite that.
- **Something is missing**: one researcher on the closest angle with a brief for exactly that
  (`lenses.md`, shared block plus one focused angle line), appended as `<angle>-extra.md`.
- Then steps 9.3 to 10 again (notes, `board`, `check_research.py`), the before and after the
  refine loop sends, and one line saying what changed ("Taken off: the pricing claim. Added: their
  two depots, from what you told me."). Then the loop's verdict: "Perfect, carry on", "Another
  round" or "Undo the last round".
