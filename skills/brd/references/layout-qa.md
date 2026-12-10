# Looking at the BRD and fixing its layout

The build measures what it can and fails on it. You still look at every page, because a measured
check cannot see an ugly page.

## What the build already checks (and fails on)

From `05_BRD/qa/report.json`:

Anything listed in `problems` fails the build. The fields:

| Field | Means |
|---|---|
| `contents` | page of every section and screen heading: where its contents link lands (the PDF's named destination), else the heading text found in the PDF (spans over 13pt) |
| `figurePages` | page of every figure, from the `fig-N` destination its List of Figures link lands on (never the storyboard's "Fig. N" labels) |
| `figurePagesBad` | (problem) a List of Figures page that is not the page the figure's caption is on, or a screenshot listed before the screen specifications start |
| `passes` | renders until every number and layout choice stopped changing (2 to 12 is normal, at most 24) |
| `footerBad` | interior pages whose footer is not "N    Confidential" and "PhoenixDX®" with the right N |
| `iconMissing` | interior pages without the PhoenixDX icon top right |
| `emptyPages` | interior pages with nothing on them |
| `dashPages` | pages with an em or en dash |
| `smallText` | (problem) pages with visible text under 7.5pt. Usually something is wider than the page and Chrome shrank every page to fit it (a long chip or code in a narrow column); otherwise a size set below the floor. The 1pt screen-reader words are not counted |
| `privateNames` | real names from `private-names.txt` found in the text |
| `orphanHeadings` | (problem) a heading left alone at the foot of a page; the build moves it on its own first |
| `sparsePages` | (problem) a page under 40 percent full that does not end a section: something was pushed over and left a hole |
| `nearlyEmptyPages` | (problem) any body page under 10 percent full, wherever it falls, a section's end included: a few lines (the last List of Figures lines, a table's last rows) ran onto a page of their own |
| `textOverlaps` | (problem) words printed over other words on a page: a heading too long for its column ran into the next one (the requirements-by-screen matrix with many screens), or a label sits over a figure. Long words in the matrix headings break at a soft hyphen ("appoint-ments"); shorten a screen title that still collides |
| `sizeClaims` | (problem) printed text naming a capture size ("390 by 844", "captured at 375 px", "375 pixels wide") that no figure was captured at |
| `contentsTight` | the contents and List of Figures ran a few lines onto a page of their own, so they were set closer to fit page 4 |
| `glanceLevel` | 0 when At a glance fits one page; 1 to 3 when it ran over and was set closer (1: tighter spacing and a shorter screen mosaic; 2: the open decisions without their recommendation; 3: the first two decisions only, the rest named in a line) |
| `screensReopened` | flowed screens whose header and facts would have been stranded at a page foot, so they open a page instead |
| `thinPages` | (warning) a page that ends a section and is under a fifth full; look at it on the contact sheet |
| `fills` | how far down each page the content reaches, 0 to 1 (the cover and closing page are not listed) |
| `figuresTagged`, `figuresWithoutAlt` | tagged figures in the PDF structure tree, and how many lack alternative text (any is a problem) |
| `links` | internal and external links (every register id, figure, screen and section reference is a link) |
| `flowed` | sections that follow on from a page under 70 percent full (a screen specification from one under half full) instead of opening a new one; Appendix B follows on after a page under half full, so the last rows of the traceability matrix never sit alone; `scr:<id>` is a screen specification, `unkeep:<key>` a short section that was let split because it still did not fit whole |
| `figuresFitted` | figure number to printed image height in mm, for figures shrunk into a gap (never below three quarters of their natural height, so a wide screenshot keeps at least 72 mm, about 115 mm wide, and a phone at least 87 mm; a screen's main figure never below 72 mm) |
| `partsFirst` | screens whose named parts (or, with no parts, their specification) print above a main screenshot that would not fit below the header |
| `pageOpened` | follow-on sections moved to open a page so they share it with a short section after them, instead of leaving that page nearly empty |
| `storyboardRegions` | figures whose scene's place to look was measured in the prototype (storyboard thumbnails crop to it) |
| `storyboardTrimmed` | journey steps whose detail could not avoid text at an edge: `{"<journey> / <step>": {"figure", "edges", "words", "icons", "dimmed"}}`; those words (with the rest of their phrase and their icon) are left out of the detail in the colour around them, so no half word shows and every card keeps one shape. Look at them; a `focus` on the step may find a cleaner detail |
| `storyboardFaded` | always empty now (nothing fades); kept so older reports compare |
| `fonts` | should be Arial (plus Courier New for routes); anything else means a symbol fell back to another font |
| `bytes` | over 15 MB fails; screenshots must be JPEG |

## What to look at

1. Every contact sheet `05_BRD/qa/contact-N.png` (12 pages each). Look for: a near-empty page, a
   heading alone at the bottom of a page, one table row alone at the top of a page, a figure pushed to
   the next page leaving a large gap, text running into the margin, a very long cell, a screenshot
   that is mostly empty space.
2. Then these pages at full size (`05_BRD/qa/page-NN.png`): the cover (page 1), document control
   (page 2), the contents page, one screen specification with a figure, Appendix A, and the closing
   page (the last one). On the cover check the title fits on two lines and, with screenshots on it, the
   browser and phone frames sit on navy with nothing of the photograph showing around them; without
   screenshots, the band image sits at the bottom with no seam. The date on the cover, on page 2 (in
   document control and in the version history) and on the closing page is the same one.
3. Compare the contents page numbers with the pages they point to on the sheets.

## Fixes, in order of preference

| Problem | Fix (in `brd.json` unless stated) |
|---|---|
| Cover title wraps to three lines | shorten `coverTitle` to two short lines |
| One table row alone at the top or foot of a page | it should not happen: a long table keeps its first two rows and its last two or three together, so it breaks with at least two rows each side |
| A short section's last row orphaned | short follow-on sections and tables of six rows or fewer are kept whole automatically; for longer ones tighten the wording so the table ends sooner, or split it into two tables with an h3 between |
| A screen's specification table starts at the bottom of a page and spills | shorten the screen's `intro`, or move a figure: list fewer `figures` on that screen and put the rest in an adjacent screen only if it really belongs there |
| Big gap before a figure | the build shrinks a figure into a gap that holds three quarters of it, and prints a screen's parts above a main figure that still will not fit; if a gap remains, reduce the `intro` above it, or order `figures` so the shorter one comes first |
| Two storyboard steps show the same detail | give one step a `focus` selector (brd-json.md, Journeys) |
| A storyboard detail shows the wrong part of the screen | the scene's `look` selector in the prototype points elsewhere; name the step's `focus` instead. A step that names a toast, dialog or notice crops to it on its own when its figure shows one |
| A storyboard detail cuts text at an edge | it should not happen: the crop moves to fall between words, measured in the prototype at the screenshots' scale, and any word no crop of the card's shape avoids is left out (`storyboardTrimmed`). If the prototype changed, rebuild (the regions are measured again). If a trimmed detail loses something that matters, try a `focus` on a smaller element |
| A storyboard detail ends on a heading over a sliver of a map or chart | it should not happen: a title in the lower half of the detail over a picture the edge cuts costs more than a cut word, so the crop ends on the controls above it or grows to hold the card. If one remains, give the step a `focus` on the controls it is about |
| Dated screenshots read as records from after the document date | section 8 opens with the "Sample day" note from the prototype's `DATA.today`; if it is missing, the prototype has no pinned day (`figures_from_scenes.py` prints "sample day") |
| At a glance runs onto a second page | the build sets it closer on its own (`glanceLevel`); if level 3 still runs over, shorten the open decisions' questions in the register |
| The day today or the day with the app splits awkwardly | keep each `step` to one short sentence; five or fewer app steps print in one row |
| A phone shown as a small phone drawn on a wide page | run `python _tools/brd/figures_from_scenes.py` (it sizes every phone-only screen at the phone's size) and `python _tools/qa/shots.py`; the build fails on a phone-only screen captured wide. Phone figures in a row print side by side, three to a row (four print as two pairs) |
| A screenshot that is mostly blank | the scene is wrong or the page needs scrolling; fix the scene in the prototype only if the user unfreezes it, otherwise pick a better scene and recapture |
| Very long cells in the requirement table | the statement is too long in the register; ask the plan stage owner to shorten it (fix `reqs.json`, run `reqs_check.py`) |
| A symbol font in `fonts` | remove the symbol (ticks, arrows, emoji) from the text; the build draws its own ticks |
| Heading text wrong in the contents | headings come from section titles and screen titles; fix the screen `title` |

Never edit `brd.css`, `build_brd.py` or the HTML in `05_BRD/build/` to fix one document: the next build
overwrites it. If the template itself is wrong, say so in one line to the salesperson and carry on.

Rebuild after each round of fixes (`python _tools/brd/build_brd.py`) and look again. Stop when every
sheet is clean and the report has no problems.
