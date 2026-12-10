# PhoenixDX brand tokens (for PhoenixDX-branded pieces)

Use these on everything that is PhoenixDX's own voice: the client pitch deck's frame, the BRD, the
run-sheet, the For PDX briefing, the Instant Expert pack, the Solution Blueprint and the Demo Studio.
The **prototype** and the **demo film** wear the customer's brand instead, because they show
*their* app. When the `anthropic-skills:phoenixdx-brand` skill is available, it is the source of
truth: load it, and it wins over this summary.

| Token | Hex | Use |
|---|---|---|
| PDX Navy | `#051327` | titles, important text, cover, chapter-divider and closing backgrounds |
| PDX Red | `#D81F26` | the single sharp accent: buttons, highlights (sparingly) |
| Slate | `#3F4F67` | body text on light backgrounds |
| White | `#FFFFFF` | default background; text on navy |
| Light Grey | `#F3F3F3` | neutral cards and dividers |
| Footer Grey | `#9E9E9E` | footer text only |
| Light Blue | `#8CC6ED` | highlights and subtitles on navy (not red) |
| Link Blue | `#3574E3` | links: italic and underlined |

- **Type:** Arial throughout, titles bold. In the Slides type, use the system font Arial (it needs
  no `faces` entry).
- **Shapes:** rounded corners, about 8% of the smaller side. No accent stripes or single-edge borders.
- **Icons:** outline (line) icons only, never filled, with a consistent stroke and rounded caps.
- **Furniture:** a footer on interior slides with the page number and "Confidential" bottom left,
  "PhoenixDX®" bottom right, and the small brand mark top right. The cover and close show the full
  negative logo (`_tools/studio/assets/pdx-logo-negative.png`) on navy.
- **Sandwich:** a navy cover, light content slides, navy chapter dividers between sections, and a
  navy close.
- **Co-branding (v1):** on the cover, the customer's logo sits beside the PhoenixDX logo. On slides
  about them, their accent colour may replace Light Blue for highlights. Navy stays dominant.
- Australian English, dates as DD Month YYYY.
