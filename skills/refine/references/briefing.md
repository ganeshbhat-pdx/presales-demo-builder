# Refining the For PDX briefing (checkpoint `briefing`)

The briefing is the narrated, internal walk-through that plays inside the prototype from the
small For PDX button, bottom left. Its source is `04_Demo/briefing/briefing.json`; the player,
the script and the voice are embedded into the prototype by `embed_briefing.py`
(`../pdx-briefing/SKILL.md`). It is internal: remind them to close it before sharing a screen.

## Open it

`review --artefact briefing --stage briefing --hash "welcome"`

This review copy is the demo app with the briefing inside, kept separate from the prototype's
own review notes. Say, for example: "Press For PDX, bottom left, to play the briefing. Pin
anything in it you would change, or tell me here. I cannot hear audio: tell me if a word
sounds wrong." Pins work inside the player; a pin's `text` is the chapter's words.

## From a note to the change

- A sentence: the chapter's `say` lines in briefing.json. A picture: the chapter's `visual`.
- A word that sounds wrong: add it to `pronounce`; only the sentences with that word are
  recorded again.
- Too long: shorter chapters or fewer of them; every chapter still holds for reading time.
- Never a person's name, in words or in the voice.

## Apply and check

1. Before the change, picture the chapter the note is about:
   `python _tools/briefing/check_briefing.py --shot <chapter id>` and copy the picture it saves
   in `04_Demo/briefing/qa/` to `.demo-creator/refine/briefing/before-<chapter id>.png`.
2. `refine snapshot --stage briefing` (keeps briefing.json and the prototype it is inside).
3. Edit `04_Demo/briefing/briefing.json`.
4. Voice consent given (`consents.neuralVoice`): `python _tools/briefing/tts_gen.py`.
   Then `python _tools/briefing/embed_briefing.py` and
   `python _tools/briefing/check_briefing.py --shot <chapter id>` until it passes.

## Before and after

`python _tools/refine/compare.py --stage briefing --before .demo-creator/refine/briefing/before-<chapter id>.png --after 04_Demo/briefing/qa/<the new picture>`
(two pictures side by side, changed areas outlined).

## Verdict and hand back

Perfect: `refine approve --stage briefing`; hand back to the pdx-briefing skill at its step 9
(invoke it with args `after briefing` if it is not in this conversation), which closes its
stage; `build-demo` then carries on to the BRD by itself. Undo puts back both briefing.json and
the prototype it was embedded in.
