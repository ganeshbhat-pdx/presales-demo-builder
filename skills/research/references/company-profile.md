# The company background check

When a company name is known, the `customer` angle runs a full background check, so the demo,
the pitch and the Instant Expert feel made for this company and nobody else. It runs from public
sources only, at the business level. Its output is an internal profile,
`01_Research/company-profile.md`, plus board lines tagged `"topic": "profile"`.

## What it covers (each with a source and a date, or flagged as not found)

| Section | What to find | Where it usually is |
|---|---|---|
| **Look and feel** | Visual style (photography, illustration, density, light or dark), tone of voice, how their own apps and site feel. The colours are measured separately (`site_colours.py`). | Their site, app store screenshots, campaigns |
| **What they sell and build** | Products, services, brands. Customer-facing digital tools (apps, portals, calculators), and internal platforms they have talked about. | Their site, app stores, media releases, job ads (for the stack) |
| **Who they serve** | Customer segments, markets and channels. *Published* audience figures such as customer numbers, age bands or a gender split, only where the company or a reputable report states them as aggregates. | Annual report, investor deck, sustainability report |
| **Money and scale** | Revenue, profit or growth, market share and headcount, from filings or the annual report, with the year. A private company with no public numbers: say "not public". | Annual report, ASX or ASIC filings, registers |
| **Leadership and priorities** | Who runs what, **by role** (chief executive, CIO, head of claims), and what they have said publicly about strategy, technology and AI. | Their site, annual report letters, interviews |
| **Workforce** | Size, locations, and any *published aggregate* workforce figures, such as a gender split in a WGEA report or their sustainability report. | WGEA (Australia), sustainability report |
| **Technology and change** | Platforms they run on, digital or AI programmes, partners named in their own releases, recent transformation news. | Media releases, job ads, case studies |
| **Pressure points** | Regulation, complaints, competitors' moves (genericised), anything in the news that makes this project urgent. | Regulators, reputable news |
| **Angle for the demo** | Three to five plain lines on how to make the demo land for *this* company: the words they use, the outcomes they measure, and the style they expect. | Your synthesis of everything above |

## Privacy limits (these never bend)

- **Business-level, public facts only.** Never log in, and never use a paywalled, leaked or
  scraped-personal source.
- **People by role.** Leaders appear by title and public statement. No personal details: no
  contact details, home locations, family, health, politics or religion.
- **No inference about individuals.** Never guess anyone's gender, age, ethnicity or other
  personal attribute. Demographics appear only as aggregate figures that the company or a
  reputable body has published, quoted with their source and year. If there are none, write
  "not published".
- **Money stays internal.** Revenue and headcount live in the profile, the Instant Expert and the
  Solution Blueprint. The customer-facing prototype and pitch never quote the customer's own
  revenue or headcount back to them. They can name the outcome that matters ("faster claims")
  without the numbers.

## The profile file

`01_Research/company-profile.md`, internal only, never handed to the customer. It has one heading
per section above, each with three to six short lines. Every line ends with its source id from
the board (`[S12]`), or "not found". Write it in step 9 of the research skill from the `customer`,
`users`, `brand` and `technology` board lines. The plan, prototype, pitch and Instant Expert read
it.
