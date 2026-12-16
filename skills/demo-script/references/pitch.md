# The client pitch

The presentation you show the customer, made in step 6c once the prototype and the demo script are
settled. It tells their story, then hands over to the live demo, and replaces the PowerPoint deck.
It comes in two pieces, plus a fallback:

| Piece | Made with | Brand |
|---|---|---|
| **The deck** | the **Slides** artifact type, 16:9 | PhoenixDX (`pdx-brand.md`), co-branded with the customer's logo on the cover and their accent colour on their slides |
| **The demo film** | the **Motion** artifact type, 20 to 40 seconds | the customer's look, because it shows *their* demo app in use |
| Fallback when no artifact tool is available | one self-contained HTML deck, `dc name clientPitch --path` | as the deck |

## Which way to build it

1. **Look for the artifact tools.** Is there an `Artifact` tool, or the `claude-artifacts` MCP
   tools (`list_types`, `create_from_type`, `publish_files`, `upload_asset`, `db_write`)? Load
   them with ToolSearch if they are deferred. Call `list_types` and find **Slides** and **Motion**.
2. **Slides is there:** create one deck with `create_from_type`, titled
   "<Customer>: <App> - pitch". Then follow the type's own instructions exactly, since they win on
   format: slide files under `project/`, `deck.css`, pictures uploaded with `upload_asset` (never
   `data:` URIs), and fonts only as the type allows. Upload the customer's logo
   (`01_Research/brand/logo.*`), the PhoenixDX logo (`_tools/studio/assets/pdx-logo-negative.png`)
   and the prototype screenshots, and use the returned urls. Artifacts start private. Never share
   or publish it; the salesperson decides who sees it.
3. **Motion is there:** create one film with `create_from_type`, titled "<App>: a day with it".
   Follow that type's instructions. They ask about style, colours and length, and on autopilot
   you take the recommended picks and log them with `dc decide`. The film shows the prototype's
   real screens in use, following one record through the flow (the opening page's `flow`), with
   the customer's logo uploaded as their asset. Keep it free of real people's names and of
   anything presented as fact that isn't.
   Put its link on the deck's "Let's see it" slide and in the run-sheet.
4. **Neither type is available:** write the HTML fallback below, run `embed_logo.py` on it, then
   check it with `check_pitch.py`.
5. Record the links: `dc set pitch.deckUrl "<url>"`, `dc set pitch.filmUrl "<url>"`. The handover
   lists them first.

## How it should feel

- **Made for them.** Their logo beside ours on the cover, their accent colour on the slides about
  them, their words for things (from the digests and the Instant Expert's jargon), and the look in
  `01_Research/company-profile.md`. It should never look like a template with the colours swapped.
- **PhoenixDX underneath.** Use the navy "sandwich" from `pdx-brand.md`: a navy cover with both
  logos, light content slides, navy chapter dividers and a navy close. Include "A PhoenixDX concept
  for <customer>" and "Prepared by PhoenixDX for <customer>". The deck and film are private to this
  customer and never published publicly.
- **Motion that lands.** Every slide arrives with staged motion: rises and fades of 200 to 600 ms,
  numbers that count up, diagrams that draw themselves, and one striking moment per section.
  Within the Slides type, use its motion rules (CSS animations, fragments for the speaker's pace).
  The "wow" comes from the film and the live prototype, so the deck stays clean.

## The slides (10 to 12, in this order; drop one only if there is truly nothing to say)

1. **Cover.** The app's name, one line on what it does for them, "Prepared by PhoenixDX for
   <customer>", and the demo date if one is set.
2. **We understand your world.** Three or four facts about their business that show we did our
   homework: who they serve, what they are investing in, and what leadership has said publicly
   (by role). From the company profile. Never their revenue, headcount or anything personal.
3. **What you told us** (or **What we think you need**, when the brief was vague: the reading from
   `02_Requirements/interpretation.md`, why we think so, and an invitation to correct us). The problem in their words, from the brief, the notes and the files
   (paraphrased unless verbatim), plus why now (`brief.driver`).
4. **What it costs you today.** The day in the life today, or the current system's pain, from the
   opening page's journey. Mark it illustrative where the prototype does.
5. **The idea.** The solution in one sentence and three outcomes they care about (the measures
   from the Instant Expert).
6. **Meet the app.** Two or three of the best prototype screenshots, one per role, with a caption
   each. Take them from the Test step's screenshots, or capture them with
   `python _tools/qa/shots.py` at 1440x900.
7. **How it works.** The flow of one record through its stages (the prototype's `flow`), drawn
   simply.
8. **Built for your stack.** The platform from the Solution Blueprint and how it fits their
   systems, in customer words, without technical detail. No claims that the blueprint flags as
   unconfirmed.
9. **How we'd deliver it.** The releases or phases and the first milestones, in relative terms. No
   prices or day counts unless the salesperson has confirmed a sizing.
10. **Why PhoenixDX.** Three short proof points about how we work (the accelerated delivery that
    made this demo, our platform depth, a partnership way of working). No invented client names
    or numbers.
11. **Let's see it live.** A big button that opens the prototype (a relative link to the
    prototype file next to this one), with "All data in the demo is fictional".
12. **Next steps.** Two or three concrete next steps, such as a discovery workshop, confirming
    scope, or a pilot, and "Prepared by PhoenixDX for <customer>" again.

## The HTML fallback

One self-contained file: inline CSS, JS and pictures, no web fonts or CDN, under 16 MB, and it opens offline. It follows the same slides and the same PhoenixDX look. Slides reveal on arrow keys or scroll (scroll-snap), with a progress bar and `prefers-reduced-motion` respected. Put the logo on with `python _tools/prototype/embed_logo.py --file "<the pitch>"` and draw it from `window.CUSTOMER_LOGO` as `<img class="customer-logo" data-customer-logo>`.

## Rules

- Before writing, read `python _tools/library/library.py lessons` (what landed and missed in
  past meetings like this one) and lean into what landed. Never carry another customer's facts.
- Every fact about the customer comes from the research board or their files. Never invent a
  number, a quote or a client. Never name a platform, product or vendor they have not confirmed
  (`.demo-builder/confirmed-systems.txt`): say it generically and list it under the questions.
- People appear by role, never by name. No contact details.
- No em or en dashes. Use Australian English.
- Speaker notes: put a short `<aside class="notes">` on each slide that is hidden on screen. The
  run-sheet can link to it. Keep notes free of anything internal that would embarrass if seen.

## Check

Run `embed_logo.py` on the pitch, then `python _tools/pitch/check_pitch.py` until it prints `Pitch OK`. Then look at it: open it in the
browser pane, or take screenshots of slides 1, 2, 6 and 11 with headless Chrome. Fix anything
cut off, overlapping or hard to read.
