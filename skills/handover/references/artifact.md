# A private link to the prototype

A private Artifact lets the person open the prototype in a browser from a link instead of a
file. It is private when made; the person decides whether to share it.

## When it may be offered

Only when `python _tools/qa/sweep.py --artifact` prints `Artifact check: ready`. That check
requires, in the prototype's customer-visible content:

- the PROTOTYPE chip;
- the credit line "Prepared by PhoenixDX for <customer>";
- "All data is fictional";
- no logo or brand mark other than the customer's own, embedded with `embed_logo.py`. The link
  stays private: tell the person it is a concept for that customer only, to share with them
  directly and never to post publicly;
- no real person's name, no contact details, no dashes, no internal or presenter wording, no
  outside web addresses;
- a size under 16 MB.

When it is ready it writes a shareable copy to `03_Prototype/artifact/<prototype name>` with the
For PDX briefing slots emptied, because the briefing is internal and a link can travel further
than a file. Publish that copy, never the root prototype.

When the check is not ready, tell the person in one plain line what is missing (for example
"The prototype has no 'All data is fictional' line yet, so I won't make a link") and do not offer.

## Asking

One AskUserQuestion, with the consequence beside each option:

- **Make a private link** - "Only you can open it until you choose to share it. The internal For
  PDX briefing is left out."
- **No link, just the files** - "You share the prototype file yourself."

Say plainly, before they answer, that the link can be refused if the page looks like it is
pretending to be the customer's own product; the PROTOTYPE chip, the PhoenixDX credit and the
fictional-data line are there so it reads as what it is.

## Publishing

On yes: publish `03_Prototype/artifact/<prototype name>` with the Artifact tool, following that
tool's own rules (it reads a page before publishing it). Give it a short title such as
"<App> prototype" and a generic icon word. Later updates publish the same copy path again so the
link stays the same. Never publish from the root file, never add the briefing back, and never
publish anything else from the project (BRD, script, run-sheet) as an Artifact unless the person
asks for that file by name. The Instant Expert pack is internal preparation, like the briefing:
never publish it; if asked, say so in one line and offer the file itself.

If the tool refuses, tell the person in one line that the link could not be made and that the
file itself is ready to share; do not try other ways to host it.

Record the link in the stage note (`dc stage handover done --note "... link: <url>"`) so a later
session can update the same link.
