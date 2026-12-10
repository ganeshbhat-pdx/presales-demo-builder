# Fixing what the checks find

Change the prototype only with `python _tools/prototype/splice.py` (see the prototype skill):
edit the fragment in `03_Prototype/src/`, then splice it in with a short `--label`. One round of
fixes = one `--plan` file = one snapshot. Re-measure after every round.

Search the prototype for the selector the probe reported (class names and ids are in it); the
`detail` gives the measured size of the problem.

## By defect type

| type | usual cause | fix |
|---|---|---|
| `pageOverflow`, `offViewport` (left/right) | a fixed `width` or `min-width` wider than the window; a flex or grid child without `min-width: 0`; a long unbroken string (an id, an address); a table with many columns; a `100vw` element plus a scroll bar | `max-width: 100%`; `min-width: 0` on flex and grid children; `overflow-wrap: anywhere` on long values; wrap wide tables in a box with `overflow-x: auto` (phones only) or drop low-value columns at narrow sizes; use `100%` not `100vw` |
| `offViewport` (top/bottom) | a fixed panel or dialog taller than the window | `max-height: calc(100vh - 32px)` and let the dialog body scroll, or make the content shorter |
| `overlap`, `covered` | absolute positioning; negative margins; a toast or fixed bar above controls; a toast under a `<dialog>` backdrop | lay out with flex or grid and `gap`; give the page bottom padding equal to the fixed bar's height; move toasts into the open dialog |
| `clippedText` | a fixed height or width on a text box with `overflow: hidden`; `white-space: nowrap`; ellipsis on a label that carries meaning | let the box grow (`min-height` instead of `height`); allow wrapping; shorten the words instead of cutting them; never shrink text under 14 px to make it fit |
| `pageCut` | `overflow: hidden` on html or body | remove it; let the page scroll, or make the app shell fill the window with one inner scroller |
| `doubleScrollbar` | html/body scroll and an inner panel scrolls too; `height: 100vh` panels inside a page that also scrolls | pick one scroller: either the page scrolls (panels grow with their content) or the shell is exactly the window (`height: 100vh; overflow: hidden` on the shell, never on text) with one main scroller |
| `nestedScroll` | a `max-height` set a little too small; a list capped "to be safe" | remove the cap or raise it so the content fits; a box that scrolls for 20 px should not scroll at all |
| `stickyOverlap` | two bars both `top: 0`; a fixed header with no padding under it | stack them (`top:` the first bar's height for the second); add `padding-top` equal to the fixed header; `scroll-padding-top` for jump links |
| `stickyBroken` | an ancestor with `overflow: hidden` or `auto` between the sticky element and the scroller | remove that overflow, or move the sticky element out of it |
| `contrast` | brand accent used for text; grey on grey; white on a translucent tint; text over a gradient | use the darker token from `01_Research/palette.json` (they are measured); accent only for fills and borders (about 5% of pixels); darken the tint; put text on a solid band |
| `imgNoAlt` | missing `alt` | describe what the image shows for the customer, or `alt=""` if it is decoration |
| `unnamedControl` | icon-only buttons; inputs with a placeholder but no label | `aria-label` in plain words ("Close", "Filter jobs"); a real `<label for>` |
| `dash` | typed em or en dashes | rephrase: a comma, a colon, a full stop or "to" for ranges ("9 to 5"). A plain hyphen only inside words |
| `leak` | presenter notes, "For PDX", "internal", BRD or work package ids on a product screen | remove it from the product; presenter guidance belongs in the demo script, scope in the BRD |
| `externalResource`, `externalLink` | web fonts, CDN scripts, a link to the customer's site | system font stack; inline everything; remove outside links (an offline demo cannot follow them) |
| `jsError` | an exception while rendering that page | read the message, fix the code path; keep the role guard checks in render and handlers |
| `navigation` | `DEMO.go` never resolved for that hash | the route or scene id is wrong, or the render threw; fix the scene list or the route |

## Traps that caused real defects before

- An `overflow: hidden` ancestor silently disables `position: sticky`.
- html and body both without `overflow: hidden` while an inner shell also scrolls: double scroll bar.
- An SVG with only a `viewBox` and no width or height renders about 1000 px tall.
- Toasts appended to body sit under a modal `<dialog>` backdrop; re-parent them into the open dialog.
- Height media queries must come after width media queries or they lose.
- Flex and grid children need `min-width: 0` or long content pushes them wider than the column.
- A `padding` shorthand inside a media query wiped the side gutters set elsewhere.
- `getComputedStyle` reports `oklab()` for `color-mix`; the probe composites through a canvas, so
  trust its ratio over a hand calculation.
- Local-midnight dates shift a day in Australian time zones: date maths stays in UTC.
- 1920x1080 looking clean does not mean 2560x1440 is: people present on big monitors.

## Never

- Weaken a role guard, add a bypass, or change seed data so a check passes.
- Hide content, shrink text below 14 px, or add `overflow: hidden` over text to silence `clippedText`.
- Add `data-qa-ignore` anywhere except the For PDX launcher, or `data-qa-scroll-ok` anywhere except
  a wide data table on a phone.
- Type a number into the page. Counts come from the data or `02_Requirements/counts.json`.
