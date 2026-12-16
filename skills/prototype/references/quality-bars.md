# Quality bars, traps and the pre-show checklist

Every bar here comes from a correction the user made on an earlier demo. Breaking one is a
defect even if nothing else is wrong.

## The bars

1. **One offline file.** Classic `<script>` only, no CDN, webfonts, `@import`, `type=module` or
   network call. System font stacks only. Opens from a double-click and as an Artifact.
2. **Honest.** "Prepared by PhoenixDX for <Customer>", the PROTOTYPE chip and "All data is
   fictional" are always visible (top bar chip, credit line under every screen, opening
   footer). Never say or imply it was built on OutSystems, ODC or any platform. The
   customer's own logo appears in the brand mark when research fetched it (`embed_logo.py`), so
   it feels like theirs. Otherwise the starter's neutral mark in the accent colour is used. It is a
   private PhoenixDX concept for that customer, never published publicly.
2b. **Wow, not just working.** At least three interactive moments that make the room lean in,
   each tied to their problem rather than decoration. Examples: a before and after the presenter
   drags, a record that visibly travels through the flow as they click, numbers that count up from
   today's pain to the new outcome, an AI step that streams its answer, or a map or board that
   updates live when an action lands. Use transforms and opacity only, so it stays smooth at 60 fps.
   Keep durations from 200 to 900 ms with the starter's easing tokens, and respect
   `prefers-reduced-motion`. Every moment must work offline and survive a refresh.
3. **The customer's colours as an accent.** About 5% of the screen: primary buttons, the active
   nav item, a few highlights. Measured WCAG AA (4.5:1 for text) through `tokens.py`.
4. **Provenance opening.** What you gave us, what you told us, how the work moves, kept /
   fixed / new, animated, brisk, all numbers computed (see `opening.md`). Every source is a file
   in `00_Inputs`; paraphrases are tagged as paraphrased, never put in quote marks; anything not
   from their material (an illustrated old screen, the old way's steps) says "Illustrative, to
   confirm".
5. **Computed numbers.** Every figure on any screen is computed from the store or `DATA`, or
   labelled with its source. Dashboards say "Counted from job records in this prototype".
   Anything invented is labelled illustrative. No hand-typed totals anywhere.
6. **Real legacy screenshots**, never redraws.
7. **Role-true.** Roles from the sources; each role carries only its own screens, its own
   framing (`LENS`), its own home; one labelled persona per role; `can()` in render and
   `guard()` in every handler; signing in as a persona lands as them.
8. **Later phases and AI as chips only.** The seed tells one story that never breaks a rule
   the app enforces (no double booking in a system that refuses double bookings).
9. **Fit** at 1366x768, 1440x900, 1920x1080, 2560x1440, 768 and 375 wide: no overlap,
   clipping, double scrollbars or needless inner scroll; sticky bars never overlap; refresh
   keeps your place.
10. **Audiences apart.** Opening = client story; app = product only; For PDX = internal;
    requirements and scope = the BRD. No presenter wording, requirement ids, scope tooling or
    internal notes on any screen the customer can see.
11. **Measured, not assumed.** Test in a real browser and measure before reporting. Fix
    every defect found instead of offering a menu.
12. **Language.** No em or en dashes anywhere, ever, including file names (use "to" for
    ranges: "09:30 to 11:00"). Australian English (organise, colour, licence as a noun). Dates
    DD Month YYYY. No AI speak, no contract speak, no cost or price framing, no claims about
    what the customer's systems cannot do, no headcounts, competitors genericised.
13. **Motion that feels right (DESIGN 16.4).** Durations come from the tokens (`--dur-micro`
    160 ms, `--dur-ui` 240 ms, `--dur-move` 420 ms, `--dur-story` 700 ms; `--ease-out` arriving,
    `--ease-move` moving): nothing under 120 ms or over 900 ms, count-ups 900 to 1400 ms, every
    story beat on screen for at least 2.5 s plus 230 ms a word (capped at 14 s; a beat that needs
    more is split or trimmed), the story under a minute, and reduced motion lands everything at
    its end state. `check_motion.py --gate` passes.
14. **Readable everywhere.** No visible text under 11.5 px at the 15 px root (`.77rem` is the
    floor, including avatar initials, chips, axis labels and the PROTOTYPE chip, which stays
    visible, compact, on a phone). A skip link is the first Tab stop on every page, the opening
    included.
15. **The clock agrees with itself.** Anything done during the demo is stamped at the pinned
    minute (`DATA.nowMin`), so no request, event or photo is later than the board's now line.
    Totals on an illustrated old screen match the live data (the same job count as the band).
16. **People by role.** Personas and seed people are role labels ("Admin 1", "Consultant A"),
    never invented personal names and never a real person from the inputs (check
    `.demo-builder/private-names.txt`). No contact details anywhere, even fictional emails or
    phone numbers. Customer screenshots only as masked copies (`qa/mask_names.py`).
17. **Nothing unconfirmed named.** No platform, product or vendor the customer has not
    confirmed (`.demo-builder/confirmed-systems.txt`); say it generically and list it as an open
    question.

## CSS and layout traps (each one has bitten before)

- An `overflow: hidden` ancestor disables `position: sticky`.
- Setting overflow on `html` or `body` gives a double scrollbar. The starter lets the document
  scroll and keeps panes unscrolled; keep it that way.
- An SVG with only a `viewBox` renders about 1000 px tall: always give `width` and `height`
  (or CSS width with `height: auto`).
- Toasts must sit above every overlay (the starter's `#toasts` is outside `#app` at z-index 200).
- Height media queries come last so they win over width rules.
- Flex and grid children need `min-width: 0` or long text pushes the layout wider than the screen.
- A `padding` shorthand inside a media query wipes the side gutters; set only what changes
  (`padding-top`, `padding-bottom`).
- `hidden` loses to any author `display` rule; hide with `style.display = "none"`.
- The app's layout uses container queries on `.app`, so the opening's scaled live preview lays
  out as a desktop at any viewport. Write app breakpoints as `@container app (...)` in rem (px
  divided by 15), not `@media` and not px: a still's layout grows with the root font on a big
  screen, and px breakpoints would flip it to another layout there. Overlays (`.overlay`,
  `.signing`) must stay outside `.app`, because a container is a containing block for fixed
  elements; style a dialog for a phone with `@media`, since `@container app` never reaches it.
- A label measured with `getBoundingClientRect` inside a scaled preview measures the scaled
  box: measure fit in layout pixels (`offsetWidth`, `clientWidth`, `scrollWidth`), as `fitLabels`
  does.
- A scene's `run()` calls real handlers, which render: the router holds those renders back
  (`UI.norender`), so anything that scrolls or rings after a render does it once, on the final page.
- A visually hidden element placed after the app at the page bottom adds 1 px of scroll; pin
  `.vh` elements with `top: 0`.
- `getComputedStyle` returns `oklab()` for `color-mix()`: check contrast through `tokens.py`,
  not by reading computed colours.
- Local midnight shifts dates by a day east of UTC: use the starter's UTC helpers only.
- Text written through an edit that contains `\2713` style escapes can double-escape: use an
  `icon()` instead of a CSS escape for ticks and crosses.
- `location.hash` routing: never use `href="#section"` for in-page links (it changes the
  route); use buttons that scroll.
- A new class name can collide with a generic one: `.now` is the board's now line (absolute, 2 px
  wide), so a "current" step elsewhere is `.cur`. Search the file for a class before reusing it.
- A still in a short, wide box pulls in content above its frame: `framePreview` lifts the top
  edge to a clean line, but look at every story beat at 1366, 1440, 1920 and 768 wide anyway.
- A process lane's initials must differ per person (`whoInitials` makes Client and Clinician CT
  and CN): check the lanes when two roles start with the same letter.

## Pre-show checklist (all must be true before the salesperson sees it)

- [ ] `check_proto.py --scenes` prints PASS with no starter warnings.
- [ ] Every scene in `reqs.json` opens on the right screen as the right person and shows the
      moment it names.
- [ ] Each role: sign in from the opening, land on its home, its nav has only its screens, the
      lens describes its job, a forbidden action from the palette or console is refused with
      a reason.
- [ ] Each hero moment works by mouse, by keyboard (Tab, Enter, Esc) and on a phone layout.
- [ ] Every reversible action offers Undo; every refusal says why in a sentence.
- [ ] No number on screen that is not computed or labelled.
- [ ] Fit measured at all six sizes; contact sheets read; nothing clipped, overlapping or
      scrolling inside a box; every story beat read at 1366, 1440 and 1920.
- [ ] Each role has its own picture of its own work (the Team Lead's decisions, not the
      operations dashboard with another title).
- [ ] Refresh on any screen returns to the same screen as the same person.
- [ ] Nothing from the sample domain remains (search the file for the sample's words).
- [ ] No dashes, no private names, no platform claims, no presenter wording.
- [ ] `python _tools/qa/check_motion.py --gate` passes; every story beat read at its own pace.
- [ ] Each role has at least two screens of its own work, and the main role has a keyboard path.
- [ ] A new build: the opening tells what you told us, the day today and the day with the app;
      nothing is labelled kept or fixed; the counts match the brief; illustrative steps say so.
