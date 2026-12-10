# Briefs for the eight research angles

Load this in steps 5 to 7 of the research skill. The agent definitions carry the ground rules,
what each angle must find and the reply format (board lines in a json block, then Gaps); the
brief gives the context and the angle. Describe people by role in the brief too, and never paste
names from the inputs.

| angle (`lens`) | agent type | the brief's focus line |
|---|---|---|
| `customer` | `demo-builder:customer-researcher` | the full company background check (`company-profile.md`: paste its table into the brief), strategy and dated news |
| `users` | `demo-builder:customer-researcher` | the people who use the app and the people it serves, as personas by role |
| `industry` | `demo-builder:industry-expert` | economics, value chain, regulation, trends, 15 to 30 words, 4 to 7 measures |
| `processes` | `demo-builder:industry-expert` | the 3 to 5 processes the app touches, step by step, and where they fail |
| `peers` | `demo-builder:customer-researcher` | how others do this work now, genericised |
| `technology` | `demo-builder:industry-expert` | systems, integrations, standards, privacy and security duties, and evidence of the platform this would be built on |
| `ux` | `demo-builder:customer-researcher` | 8 to 12 patterns and 3 to 5 anti-patterns for this kind of app |
| `brand` | `demo-builder:customer-researcher` | which measured colours are the brand, type, tone, accessibility duties |

## Shared context block (top of every brief)

```
Customer: <customer> (<country, if known>)
Website: <website, or "not known: confirm the official site first">
Project: <project>; the app: <appName or project>
What the app does: <three lines from input-digests.md>
Kind of app: <for example "a dispatch board for a freight operator">
Industry: <industry in a few words>
New build or modernisation: <projectType>; <for a new build: how the work is done today>
Likely platform (from their files, not confirmed): <engagement label, confidence, one line of
evidence; or "not worked out yet">
Who will watch the demo (roles): <audience>
The one-click brief: they need <brief.need or "not given">; why now <brief.driver or "not sure">;
size <brief.companySize or "not sure">; used by <brief.users or "not sure">
What we already know from their files (cite as the S ids below, never as web sources):
- Pains: <two to four lines>
- Roles: <role names>
- Systems they named: <names and what each does>
Already on the research board (cite by id):
<the output of board --sources, or "nothing yet">
Today: <DD Month YYYY>
Return: board lines for the angle below, in one json block, then Gaps. Nothing else.
```

## The eight angle lines (one per brief, after the shared block)

```
Angle: customer. <customer>'s public world: what they do, for whom and where, their scale in
words, how they are organised, what leadership says about plans, and dated news from the last
two years that touches <project>.
```
```
Angle: users. The people who will use <app> (<role names>) and the people it serves: personas
by role with their jobs, pains and working conditions, and what they say in public reviews or
forums (no names).
```
```
Angle: industry. How <industry> works in <country>: how it earns its revenue, the value chain,
forces and trends, the rules that shape this work (with recent changes), 15 to 30 words their
staff use, and 4 to 7 measures their managers report.
```
```
Angle: processes. The 3 to 5 processes <app> touches (<hint from the screens, for example
"planning tomorrow's runs", "proof of delivery to invoice">), with lanes from these roles:
<role names>. For each step, what goes wrong and who feels it. <For a new build: how the work is
done today without the app.>
```
```
Angle: peers. How comparable organisations do this work now and what their customers have come
to expect, genericised (never name one), plus trends the demo could show as later options.
```
```
Angle: technology. The systems an organisation like <customer> usually runs around this work,
the ones they named (<systems>), how they connect, the industry standards, and the privacy,
security and records duties that touch <app>. Then the stack: public evidence of what
<customer> builds on and plans to (OutSystems Developer Cloud or OutSystems 11 case studies or
announcements, other low-code platforms, AI or agent programmes, the cloud and identity platforms
they use), each as a fact with "data": {"topic": "stack", "engagement": "<the type it points to:
outsystems-odc, outsystems-o11, outsystems-agentic, ai-first or other>"}. Their files point to:
<engagement label, or "nothing yet">; confirm or contradict it, never assume it.
```
```
Angle: ux. What best in class <kind of app, plural> do now: 8 to 12 patterns (each with "In
the prototype: ...") and 3 to 5 anti-patterns, for these screens and moments: <screen names
and hero moments from input-digests.md>, used by <roles>.
```
```
Angle: brand. Colours we measured on their home page (uses in the CSS, painted share of the
first screen): <candidates, theme-color, brand-named variables and painted shares from
site-colours.json, or "the home page could not be read">. Branding cues in their own files:
<the "Branding cues" section of input-digests.md>. Say which colours are the brand and which
are third-party, the colour people recognise them by first, any dark text colour, the brand
font, tone and imagery, and their accessibility statement and duties.
```

## Checking a reply (step 6)

- One json block that parses, holding an array of lines; a Gaps list after it.
- At least one `source` line with an http or https url; for the minimum, five or more.
- Every other line cites a source in the same reply (`L` id), an `S` id from the brief's list,
  or is `"sourceId": null` with `"confidence": "low"`. `board.py` keeps a line that points at an
  unknown id but strips its source; better to fix the id.
- No person's name, no contact details, no named competitor, no em or en dashes (`board.py`
  replaces dashes, and refuses names and contact details).
- Titles read as plain claims ("Drivers confirm delivery with a photo"), not headings
  ("Delivery").

## Follow-up (step 7, an angle below its minimum)

Same shared block, then:

```
Angle: <angle>, second pass. The board has <n> sources for this angle; it needs 5 independent,
dated public sources. Do not repeat these: <the urls already on the board for this angle>.
Look further: <two or three specific places, for example "state regulator pages", "industry
association reports", "public tender documents", "trade press from the last two years">. If
there genuinely are no more, return what you found and say so under Gaps.
```
