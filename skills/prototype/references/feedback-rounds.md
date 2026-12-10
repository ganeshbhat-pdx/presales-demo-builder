# The checkpoint: show it, take feedback, fix, repeat

Both earlier projects needed many rounds on layout, palette and role views. Expect them. The
salesperson is not technical: make looking easy and make every correction stick.

## Showing it

1. Open the prototype for them in their default browser (Windows: `start "" "<full path>"`,
   macOS: `open "<full path>"`) and give the full path in the message.
2. Send the prototype card (SKILL.md step 7): three real screens, so they see it even before
   they switch windows.
3. Tell them, in three short lines, what to try. For example:
   - "Start on the opening page and press Step inside."
   - "Sign in as the Dispatcher and drag a job onto a driver; try the Undo."
   - "Then switch to the Team Lead from the name at the top right."
4. Ask for feedback with AskUserQuestion when the choices are known, the consequence beside
   each option, for example: "Looks right, carry on (next: testing at every screen size)" /
   "I have changes (tell me what to change)" / "Show me a specific screen first". Otherwise ask
   one plain open question: "What would you change?" When a round's choice is between two
   layouts, give each option a tiny wireframe `preview` ("Layout direction" in
   `../../build-demo/references/visual-moments.md`).

Never send a menu of defects you found; fix them before showing.

## Each round

1. Record every point the moment it is given, in their words, one line each:
   `python _tools/scaffold/dc.py feedback "<their words>"`.
   Re-read `.demo-creator/feedback.md` before starting the fixes: it holds every earlier
   correction, and a new fix must not undo an old one.
2. If a point is ambiguous, ask once with AskUserQuestion and record the answer as feedback.
   ("Snap to the page" means fit the screen, not scroll-snap.)
3. Fix everything in the round through fragments and splices (`build-method.md`).
4. Re-run the checks and look again (SKILL.md step 6). Re-read their points against the new
   build: is each one visibly done?
5. Bump the version and stamp it:
   `python _tools/scaffold/dc.py set prototype.version <n+1>` then
   `python _tools/prototype/splice.py --label "version <n+1>" --stamp`.
6. Show it again with a short table: what they asked, what changed, where to see it.

## Rules that hold in every round

- Do only what was asked. A feedback round is not the moment to redesign other screens.
- When they say stop ("stop making edits", "let's not touch anything"), stop. If they want it
  frozen, run `python _tools/scaffold/dc.py freeze` and say what that means: no more changes
  until they ask.
- A correction about wording, roles, fit or language usually applies everywhere: search the
  whole file for other places with the same problem and fix those too.
- If they ask for something that breaks a quality bar (a real logo, a real person's name, an
  invented number shown as real, a platform claim), say why in one line and offer the nearest
  honest alternative.
- Keep the demo deterministic: every change to data goes through `DATA` and `buildStore()`,
  and every scene still replays the same picture.
- A change that renames or removes a scene breaks links that point at it (the demo script, the
  Instant Expert pack). Before the round is shown, `python _tools/script/build_runsheet.py
  --check-only` (once a script exists) and `python _tools/expert/check_expert.py` (once the
  pack has prototype links) say which; the demo-script stage, or the instant-expert skill's
  refresh, brings them back in line.

## Done

The stage is done when they say it is right (or ask to move on), `check_proto.py --scenes`
passes, the version is stamped, and `dc.py stage prototype done --note "..."` has run.
