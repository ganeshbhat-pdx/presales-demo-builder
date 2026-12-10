# What the checks measure

`_tools/qa/qa_probe.js` runs inside the page. `DC_QA.probe()` measures the page as it is now;
`DC_QA.walk()` waits for `window.DEMO.ready`, then for each page calls `DEMO.go(hash)`, waits
two frames plus 120 ms with transitions and animations switched off, and probes. `shots.py
--probe` runs the same walk headlessly with the page in an iframe of exactly the size asked for
(headless Chrome's own window cannot go below about 500 px wide and lays out smaller than asked).

Every defect carries `type`, `selector` (a CSS path you can search the prototype for), `detail`
(plain measurement) and, where useful, `rect` / `box` / `scroll` sizes in CSS px.

| type | what it means | how it is measured |
|---|---|---|
| `pageOverflow` | the whole page scrolls sideways | `scrollingElement.scrollWidth > clientWidth + 1` |
| `offViewport` | an element runs past the left or right edge (outermost one reported), or a fixed element or dialog runs past the top or bottom where it cannot be scrolled to | bounding rect against the viewport; skipped when a scrolling or clipping ancestor inside the viewport holds it; elements wholly off screen (closed drawers) are ignored |
| `overlap` | two controls (links, buttons, inputs, tabs...) overlap by more than 2x2 px | pairwise rect intersection, parent/child pairs skipped |
| `covered` | the middle of a control is covered by something else (a toast, a fixed bar, an overlay) | `elementFromPoint` at the control's centre |
| `clippedText` | text cut off by a box with `overflow: hidden` or `clip`, including ellipsis and line clamp | each text node's range rect against the box's inner edges (1 px across, 2 px down tolerance) |
| `pageCut` | page scrolling is switched off but the content is taller or wider than the window | `overflow: hidden` on html/body with `scrollHeight > innerHeight` |
| `doubleScrollbar` | the page scrolls and a panel at least half the window tall scrolls too; a big scrolling panel inside another; or `overflow-y: scroll` drawing an empty track | scroll containers with `scrollHeight > clientHeight + 1` |
| `nestedScroll` | a box scrolls when it does not need to: under 24 px of extra content, content that would fit on screen if the box grew, a scroller inside a scroller, or sideways scrolling for under 16 px | as above, per scroller |
| `stickyOverlap` | a sticky or fixed bar covers content at rest, or two bars overlap after scrolling 400 px | rect intersection plus `elementFromPoint`, before and after scrolling each big scroller |
| `stickyBroken` | `position: sticky` that scrolls away (an ancestor with `overflow` other than visible stops it) | top edge after scrolling against its `top` value |
| `contrast` | text below WCAG AA (4.5:1, or 3:1 at 24 px or 18.66 px bold) | text and background colours composited through a 1x1 canvas, including translucent layers, opacity and gradient stops (worst stop wins); self-test black on white must read 21:1 or the check reports itself as failed; text over images is counted in `contrastUnknownBackground`, not judged |
| `imgNoAlt` | an image with no `alt` (decoration needs `alt=""`), or `role="img"` without a name | attribute check |
| `unnamedControl` | a button, link, tab or form field with no accessible name | text, `aria-label`, `aria-labelledby`, label, `title`, inner `img alt` |
| `dash` | an em or en dash in visible text, the page title or `title`/`aria-label`/`alt`/`placeholder` | text nodes of visible elements |
| `leak` | presenter, internal or scope wording on screen (presenter, talk track, internal, For PDX, BRD, work package, Build Plan, Success Agreement, codename...) | visible text against `DC_QA.LEAK_TERMS` (walk passes `leakTerms: true`) |
| `externalResource` | anything loaded from another site (fonts, scripts, images, CSS `@import` or `url()`) | resource timing plus `src`/`href`/`srcset`/`style`/stylesheet rules |
| `externalLink` | a link to an outside site | `a[href]` with an http(s) address off this page's origin |
| `jsError` | a script error while that page rendered | window `error` and `unhandledrejection` during the walk |
| `navigation` | `DEMO.go(hash)` did not settle within 10 s | timeout |

Regions skipped on purpose: anything inside `[data-qa-ignore]`, the briefing slots and the For
PDX launcher (`#dcb-...`, `[id^=dc-briefing]`), `inert` content, content behind an open modal
dialog (only the dialog is measured), `aria-hidden` text for contrast, disabled controls for
contrast, and visually hidden (screen-reader-only) text.

Numbers worth knowing: viewports are measured with classic scroll bars, as on Windows, so a
1366 px window has about 1351 px of page; a defect at 1366 that is gone at 1440 is still a defect.

## Looking at the sheets

The probe cannot judge these; you can. On every tile, look for:

- Empty space: big screens (1920, 2560) with content in a narrow column and the rest blank, or a
  panel that stops halfway down the window.
- Layout that jumped: things stacked that should sit side by side, ragged alignment, uneven gaps,
  a card grid with one orphan, buttons wrapping onto two lines.
- Text: placeholder or lorem text, "undefined", "NaN", "[object Object]", raw ids, dates not in
  DD Month YYYY, American spelling, labels that do not match the customer's own words.
- Roles: a role seeing a carbon copy of another role's page, actions shown that the role cannot
  perform, the persona name not matching the role.
- Numbers: counts that disagree between pages, totals that do not add up, invented figures with
  no "illustrative" label.
- Images: broken image icons, a redrawn legacy screen where the customer's real screenshot
  should be, any logo not embedded with `embed_logo.py` (only the customer's own, from their site, is allowed), and a logo that is stretched or unreadable on its background.
- Phone and tablet: tap targets smaller than a fingertip, text under 14 px, a table squashed into
  unreadable columns, a menu with no way to open it.
- The opening page: tells the provenance story visually (what you gave us, what you told us,
  kept / fixed / new), with no internal documents or codenames.

Each tile's label names the page id; the deep link under it opens that exact state.
