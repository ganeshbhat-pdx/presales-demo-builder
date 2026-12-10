# Showcase: two complete For PDX briefings (fictional)

`briefing.json` is the briefing for the fictional Harbourline Freight "Dispatch Hub" demo that
ships as the prototype starter's sample, a **modernisation**. It follows
`skills/pdx-briefing/references/outline.md`: 25 chapters, about 15 minutes, one `steps` chapter
per part of its presenter script (parts p1 to p5), screens captured with `"image": "auto"` and
pins by selector.

`coastal-briefing.json` is the briefing for the fictional Coastal Community Health "Shorelink"
demo (`docs/fixtures/coastal`), a **new build**: 24 chapters, about 13 minutes, four demo parts,
the day chapter ("Their day today, and with Shorelink", a `process` with `today` and `withApp`
that matches the brief's 8, 3, 3 against 5, 3, 1), the three Instant Expert chapters drafted by
`expert_chapters.py`, `day.*` counts, and no kept or fixed anywhere. Its demo steps carry deep
links but no captured pictures, because the fixture has no prototype; a real project gives each
step `"image": "auto"` and a `pin`, as the Harbourline one does.

Read them as worked examples of the shape and the tone. Never copy their words, names or
numbers into a real project.
