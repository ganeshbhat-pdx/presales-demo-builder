# Choosing the brand colours and running the palette

Load this in step 8 of the research skill (and step 4 if the website could not be read).

## Which colours to pass to `contrast.py palette --brand`

Evidence, strongest first:
1. A public brand guide, media kit or press page with hex values (the brand angle), or colours the
   salesperson supplied, or colours in the customer's own files ("Branding cues").
2. `theme-color` and brand-named CSS variables (`--brand-primary`, `--color-accent`) in
   `01_Research/site-colours.json`.
3. Colours that are both used often in the CSS and visibly painted on the first screen.
4. The most used chromatic colours in the CSS.

Then:
- Drop third-party colours: cookie banners, chat widgets, maps, payment and social icons, ad
  slots. The brand angle says which are which; when unsure, a colour used only once or twice is
  not brand.
- Order them most recognisable first. The first one becomes the fill accent even if it fails as
  text (a bright yellow is fine: dark text goes on it). Pass up to three.
- `--ink`: the brand's own near-black text colour if it clearly has one (for example #181C1F);
  otherwise leave it out and the tool tints a near-black to the accent.
- `--font`: the brand font name if the brand angle found one. It is recorded with the nearest system font
  stack; no webfont is ever embedded.
- `--source`: plain words with the date, for example
  "Measured on harbourline.example home page CSS and the public media kit, 08 October 2026".

## Reading the result

| role | used for | bar |
|---|---|---|
| accent | fills: primary button, active tab, selected chip (about 5% of the screen) | none as text; labels on it use onAccent |
| onAccent | text and icons on the accent | 4.5:1 on accent |
| accentText | links and coloured text | 4.5:1 on surface and subtle |
| accentUi | borders, focus rings, icons, large coloured text | 3:1 on surface and subtle |
| ink / muted | body and secondary text | 4.5:1 on surface and subtle |
| surface / subtle | page and cards / tinted bands, hovers, chips | |

`derivedFrom` says which brand colour each text and UI colour came from; `brand` lists each
input colour with its ratio on white and its nearest passing variants (with the change, delta-E;
about 2 is just noticeable side by side). Then run `python _tools/research/board.py
--import-palette`: the board shows the measured colours, and `research.md` gets the
`contrast.py table` under "Brand and accessibility" automatically. Any other colour or ratio you
mention in research-notes.md must be one of the measured values in `palette.json` or
`site-colours.json`, or a colour a cited source publishes on the board (the self-check enforces
this).

Quick checks while writing: `python _tools/research/contrast.py ratio "<fg>" "<bg>"` and
`python _tools/research/contrast.py propose <hex> <hex>`.

## Fallback when the home page cannot be read

`site_colours.py` reports "NOT read" when the site blocks scripts (403) or builds its styles in
JavaScript. Then, read only, with the built-in browser (load its skill if needed): open the home
page, accept nothing, click nothing, and run this in the page:

```js
(() => {
  const c = {};
  const add = (v, w) => {
    const m = v && v.match(/rgba?\(([^)]+)\)/);
    if (!m || !w) return;
    const p = m[1].split(/[\s,/]+/).filter(Boolean).map(Number);
    if (p.length > 3 && p[3] < 0.5) return;
    const hex = '#' + p.slice(0, 3).map(x => Math.round(x).toString(16).padStart(2, '0')).join('').toUpperCase();
    c[hex] = (c[hex] || 0) + w;
  };
  for (const el of document.querySelectorAll('body *')) {
    const r = el.getBoundingClientRect();
    if (!r.width || !r.height || r.top > innerHeight * 2) continue;
    const s = getComputedStyle(el);
    add(s.backgroundColor, Math.min(r.width * r.height, 200000) / 1000);
    add(s.color, (el.textContent || '').trim() ? 1 : 0);
    add(s.borderTopColor, s.borderTopWidth !== '0px' ? 1 : 0);
  }
  return Object.entries(c).sort((a, b) => b[1] - a[1]).slice(0, 20);
})()
```

It returns colours weighted by painted area. Colours given as `oklab()` or `color-mix()` are
skipped; that is fine. Do not save pictures here; the logo is fetched separately with `fetch_logo.py`. Say in the
`--source` of `contrast.py palette` that the colours came from the rendered page, with the date.
