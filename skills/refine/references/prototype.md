# Refining the prototype (checkpoint `prototype`)

The demo app is the pitch, so this loop runs the most rounds. The prototype skill calls it at
its "look at it" checkpoint (its step 7), after every build. Its own rules still hold: read
`../prototype/references/build-method.md` and `quality-bars.md` (from this skill's base
directory) before the first change of the session.

## Open it

`review --artefact prototype --stage prototype --hash "<screen>"`

| They want to see | `--hash` |
|---|---|
| the opening story (first build, or no screen named) | `welcome` |
| one person's home | `<home screen>?role=<role id>` (roles and homes: `ROLES` in the file, or `03_Prototype/qa/hashes.json`) |
| a demo moment | the scene link from `02_Requirements/reqs.json` (`scene`) or `hashes.json`, without its `#/` |
| where they were last round | the `route` of their newest pin, without its `#/` |

Say, for example: "The demo app is open on the right, signed in as the Dispatcher. Click
Feedback to pin a note on anything, or just tell me here." On the first round add one line on
what to try ("Start on the opening page and press Step inside.").

## From a note to the change

- A pin's `route` is the screen and the person (`#/board?role=dispatcher`); its `text` is what
  the element says. Find that text in the fragments under `03_Prototype/src/` (or extract the
  region it lives in: `python _tools/prototype/splice.py --list`, then `--extract <region>`).
- A pin with `viewport.w` under 500 was dropped on a phone layout: check and compare at 375 x 812.
- Wording, roles, fit and language notes usually apply everywhere: search the whole file for the
  same problem and fix every place (say "also fixed in 3 other places" at the verdict).
- Colours: keep the picked design (`02_Requirements/design/chosen.json`). A small change goes
  through `python _tools/prototype/tokens.py --set <token>=<colour>`; it refuses anything under
  4.5:1. "Change the look" or "use design 3 instead" is the design direction again
  (`demo-builder:design-direction`), never a mix made here. Without a picked design: `tokens.py
  --from 01_Research/palette.json` with the new palette. Ask with swatch previews when there is a choice.
- Numbers on screen stay computed from the seed; a note asking for "a bigger number" changes
  the seed, never a typed figure.
- AI moments (an Agentic OutSystems or AI-first engagement): a note on what the agent suggests
  changes the scripted suggestion written from the seed. It stays marked "Illustrative", a person
  still approves before anything changes, and undo stays. A note asking for "real AI" gets the
  nearest honest thing (a richer scripted moment) and one line at the verdict: the prototype is
  offline and never calls a model.

## Apply, check, stamp

1. `refine snapshot --stage prototype` first (the whole file is kept).
2. Change through fragments and `splice.py` (region splices, find and replace, or a round plan
   `--plan 03_Prototype/src/round-<n>.json` so a bad anchor writes nothing). `splice.py` runs
   `check_proto.py` and puts the file back if it fails: fix the fragment, splice again.
3. `python _tools/prototype/check_proto.py --scenes` must PASS. For a layout or fit note also
   `python _tools/qa/shots.py --probe` and fix what it measures.
4. Stamp: `dc set prototype.version <n+1>`, then
   `python _tools/prototype/splice.py --label "version <n+1>" --stamp`.
5. A renamed or removed scene breaks other links: once they exist, run
   `python _tools/script/build_runsheet.py --check-only` and `python _tools/expert/check_expert.py`
   and mention any break at the verdict (their own stages bring them back in line).
6. When `02_Requirements/blueprint.json` exists, the Solution Blueprint draws its gallery with
   the prototype's own styles: `python _tools/blueprint/build_blueprint.py --shots`, then
   `python _tools/blueprint/check_blueprint.py`. A gallery failure names the class the change
   removed: put the class back, or update that component in blueprint.json.

## Before and after

`python _tools/refine/compare.py --stage prototype --hash "<pin's screen>&shot=1" --pins <pins file>`
(`welcome?shot=1` for the opening; `&shot=1` hides presenter-only buttons and stills
animation, and pins still match the screen). Phone notes: add `--viewport 375x812`. One
picture per screen that changed, at most three.

## Verdict and hand back

Perfect: `refine approve --stage prototype`, then hand back to the prototype skill at its step
8 (invoke it with args `after prototype` if it is not in this conversation): the stage is marked
done with its note and `build-demo` carries on to testing by itself. Undo restores the
whole file (with its old version stamp); run `check_proto.py --scenes` again and put the record
back to match: `dc set prototype.version <the version before the round>`.
