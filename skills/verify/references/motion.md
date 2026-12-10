# Motion: what the check measures and how to fix each finding

`python _tools/qa/check_motion.py` judges motion against docs/DESIGN.md section 16.4, the user's
own words: "Animations can't be too fast or too slow, and everything just needs to be beautiful
and run right."

```
python _tools/qa/check_motion.py                  every HTML deliverable in the project
python _tools/qa/check_motion.py --gate           block only on the prototype's own screens
python _tools/qa/check_motion.py <page.html>      one page (any HTML file)
python _tools/qa/check_motion.py --json           the same as data
python _tools/qa/check_motion.py --no-browser     read the files only (no reduced-motion run,
                                                  no story beat word counts)
python _tools/qa/check_motion.py --quiet          failures and score lines only
```

## Reading the report

One block per page:

```
Harbourline Freight Dispatch Hub - Prototype.html  (prototype with the For PDX player)
  Score 89%: 123 of 137 timings in range, story beats 0 of 5 hold long enough, briefing
  chapters 25 of 25 hold long enough. Reduced motion: respected.
  FAIL  1.1 s is too slow (over 900 ms): animation "flash" on .flash (line 308, and 1 more)
  FAIL  story beat "Before and after" shows for 9.0 s; its 140 words need 14.0 s
  WARN  the shared motion tokens are missing: --dur-micro, --dur-ui, --dur-move, --dur-story
  NOTE  could not tell: a timed sequence in journeyPlay() (line 3996): it runs on its own clock ...
```

- **Score** is the share of judged timings and holds that are in bounds. Reduced motion is a
  pass or fail of its own, never averaged in.
- **FAIL** breaks a bound. **WARN** is worth a look (a missing token, a script tween that does not
  seem to check reduced motion, a message that disappears in under 2.5 s). **NOTE** is what the
  check could not measure, said plainly instead of guessed.
- `line` is the line in the HTML file; search the prototype or `03_Prototype/src/` for the
  selector or function name to find the source.
- With `--gate`: `Project motion` counts failures in the prototype's own screens (these block),
  `Template motion` counts failures in pages built from the plugin's templates (the For PDX
  player, run-sheet, Instant Expert, Demo Studio). Those are listed for the handover notes,
  because a project edit would be undone by the next rebuild.

## The bounds

| finding | bound | where the number comes from |
|---|---|---|
| too fast | under 120 ms | CSS `transition` / `animation` durations (custom properties resolved), CSS written by scripts, `element.animate()`, a `dur...` number in a `requestAnimationFrame` tween, a `setInterval` step that changes the page |
| too slow | over 900 ms | the same |
| count-up | 900 to 1400 ms | a script tween that writes a number into the page, or CSS marked `/* motion: count-up */` |
| loop flicker | a looping cycle under 120 ms | `infinite` animations (a spinner, a pulse); their cycle is not otherwise judged |
| story beat or chapter too short | under 2.5 s + 230 ms per word, the need capped at 14 s | the starter's `storyBeats()` (each beat's `ms`) with the words of `storyBeatHTML()` (previews marked `aria-hidden` or `inert` not counted); the For PDX player's chapters (narration time) with the words in each chapter's picture |
| story beat too long | over 14 s | the same; narrated briefing chapters run at the voice's pace and have no upper bound |
| reduced motion | nothing moves, loops or draws | headless browser with reduced motion on: every element's computed transitions and animations, and any animation still running. Opacity and colour fades are allowed |

Zero durations are "no motion" and are not judged. Delays are choreography and are not judged.
The story's own progress clock is a clock, not a motion (CSS for it can be marked
`/* motion: story-clock */`).

## Fixing, finding by finding

Every fix goes through the prototype skill's splice method. Use the shared motion tokens from
16.4 rather than new numbers:

| token | value | use |
|---|---|---|
| `--dur-micro` | 160ms | hover, press |
| `--dur-ui` | 240ms | panels, toasts, tabs |
| `--dur-move` | 420ms | route changes, morphs |
| `--dur-story` | 700ms | story transitions |
| entrance easing | `cubic-bezier(.2,.7,.2,1)` | things arriving |
| move easing | `cubic-bezier(.4,0,.2,1)` | things moving |

- **Too slow: a highlight, flash or pulse** (`flash 1.1s`, a pulse repeated twice at 1.8 s): one
  cycle of `--dur-story` or less; repeat it if it must be seen twice. Attention comes from
  contrast, not from length.
- **Too slow: a line that draws itself, a scan, a route** (1 to 2.6 s): `--dur-story` for the draw;
  if the story needs a longer journey, split it into steps of at most 900 ms with delays between
  them (delays are not judged, each step is).
- **Too slow: a before and after wipe or a camera drift**: the move itself at most 900 ms, then
  hold still. A hold is reading time, not motion.
- **Too fast** (under 120 ms): `--dur-micro` at least. A change that should be instant gets no
  transition at all (zero), never a 50 ms one.
- **Count-up out of range** (for example 700 ms): 1200 ms is a good default. A bar or ring that
  fills with the number may share the count-up length; mark its CSS rule
  `/* motion: count-up */` only when it really moves with a number.
- **Story beat too short**: raise that beat's hold to the reading time the line gives, or put
  fewer words on screen in that beat. When the story then runs over its overall cap, cut words
  or drop the weakest beat; never speed it up past reading time.
- **Story beat too long** (over 14 s): split it into two beats or cut what is on screen.
- **Still moves with reduced motion on**: the element needs to be covered by the page's
  `@media (prefers-reduced-motion: reduce)` rule (the starter's own rule switches every
  transition and animation off; something with `!important` or an inline style can escape it).
  A script tween checks `reduced()` first and jumps straight to its end state.
- **WARN: a script tween does not seem to check reduced motion**: follow the call; if no caller
  checks either, add the check at the start of the tween.
- **WARN: goes away after under 2.5 s**: keep the message up for reading time, or until it is
  dismissed.
- **WARN: shared motion tokens missing or different**: define `--dur-micro`, `--dur-ui`,
  `--dur-move` and `--dur-story` on `:root` with the values above and use them.

## Never

- switch an animation off, or set it to zero, only to pass the check (zero is right only where
  no motion is the better design);
- mark something `motion: count-up` or `motion: story-clock` that is not one;
- remove or narrow a reduced-motion rule;
- slow everything down or speed everything up across the board: fix each finding at its cause;
- edit the For PDX player, run-sheet, Instant Expert or Demo Studio pages, or `_tools/`, to clear
  a template finding.

## For page builders: declaring holds

A page that plays its own beats can publish them so the check reads them exactly:

```js
window.DC_MOTION = { holds: [
  { id: "intro", label: "Prepared for the customer", ms: 6000, text: "the words on screen" },
  { id: "c03", label: "Words you will hear", ms: 32000, words: 48, narrated: true }
] };
```

`words` or `text` gives the reading need; `narrated: true` lifts the 14 s ceiling (the voice sets
the pace). `holds` may also be a function returning the list. Without it the check falls back to
the starter's `storyBeats()` and the For PDX player's `DCBrief.chapters()`.
