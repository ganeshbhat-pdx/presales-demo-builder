"""Three design options for the demo app, built side by side, and the one the salesperson picks.

    python _tools/design/design_options.py --seed          # options.json from the palette and the plan (once)
    python _tools/design/design_options.py --build         # option-1..3.html and compare.html, with a contrast check
    python _tools/design/design_options.py --shots         # option-N.png at the main device size, and compare.png
    python _tools/design/design_options.py --choose 2      # chosen.json: the tokens the prototype is themed from
    python _tools/design/design_options.py --status        # which option is chosen, if any

Everything lives in 02_Requirements/design/. options.json holds the screen the options show
(the customer's own screen names and a fictional cast), the salesperson's answers to the
design questions, and three options. Each option has a name, a one-line idea, a composition
(overview, worklist or board: how the main screen is laid out), a heading face (serif, sans
or a font stack) and token values with the prototype starter's names (accent, ink, bar,
canvas, radius, radius-sm ...). Tints are derived exactly as tokens.py derives them, and an
option is refused if any text pair falls below 4.5:1 (3:1 for status marks), unless --force.

--choose writes chosen.json with the full, checked token set marked final, so
`python _tools/prototype/tokens.py --from 02_Requirements/design/chosen.json` themes the
prototype with exactly what was picked.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(TOOLS / "prototype"))
sys.path.insert(0, str(TOOLS / "common"))
import tokens as tk  # noqa: E402  (the prototype's token rules: derive, ratio, pairs, heads)

STARTER = TOOLS / "prototype" / "starter.html"
TEMPLATE = HERE / "preview.html"
COMPOSITIONS = ("overview", "worklist", "board")
DEVICES = {"desktop": (1440, 900), "tablet": (1024, 768), "phone": (390, 844)}
LENGTH_RE = re.compile(r"^\d+(\.\d+)?(px|rem)$")
LENGTHS = ("radius", "radius-sm")
DASHES = re.compile("[\u2012\u2013\u2014\u2015\u2212]")


def project_root(arg: str | None) -> Path:
    start = Path(arg or ".").resolve()
    for p in (start, *start.parents):
        if (p / ".demo-builder" / "project.json").is_file():
            return p
    raise SystemExit("No demo project here: run this from the project folder.")


def design_dir(root: Path) -> Path:
    d = root / "02_Requirements" / "design"
    d.mkdir(parents=True, exist_ok=True)
    return d


def read_json(path: Path, fallback=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return fallback


def write_json(path: Path, data) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def starter_tokens() -> dict:
    text = STARTER.read_text(encoding="utf-8")
    m = re.search(r"/\* dc:region tokens \*/(.*?)/\* dc:end tokens \*/", text, re.S)
    if not m:
        raise SystemExit("The prototype starter has no tokens region.")
    return tk.parse_tokens(m.group(1))


def no_dashes(value):
    if isinstance(value, str):
        return DASHES.sub("-", value)
    if isinstance(value, list):
        return [no_dashes(v) for v in value]
    if isinstance(value, dict):
        return {k: no_dashes(v) for k, v in value.items()}
    return value


# ------------------------------------------------------------------ seed

def seed(root: Path) -> int:
    d = design_dir(root)
    path = d / "options.json"
    if path.exists():
        print(f"Kept: {path.relative_to(root)} already exists. Edit it, then --build.")
        return 0
    project = read_json(root / ".demo-builder" / "project.json", {}) or {}
    palette = read_json(root / "01_Research" / "palette.json", {}) or {}
    base = starter_tokens()
    brand = tk.from_palette(palette, base) if palette else {}
    accent = brand.get("accent", base["accent"])
    ink = brand.get("ink", base["ink"])
    deep = tk.mix(accent, "#000000", 0.42)
    # The palette's own text colours on and beside the accent travel with it into every option.
    paired = {k: brand[k] for k in ("accent-text", "accent-ink") if k in brand}
    data = {
        "schema": 1,
        "customer": project.get("customer", ""),
        "appName": project.get("appName") or project.get("project", ""),
        "device": "desktop",
        "answers": [],
        "content": {
            "todo": "Replace this content with the hero screen from the brief: their screen names, a fictional cast, real statuses.",
            "nav": ["Home", "Work", "People", "Reports"],
            "screen": "Today",
            "screenEm": "",
            "subtitle": "",
            "search": "Search",
            "user": {"name": "Sam Lee", "role": "Team lead"},
            "action": "New",
            "kpis": [{"label": "Open", "value": "24"}, {"label": "Due today", "value": "9"}, {"label": "Late", "value": "2"}],
            "tableTitle": "",
            "columns": ["Ref", "Name", "Status", "Due"],
            "rows": [["A-101", "Example", "Open", "Today"]],
            "statuses": {"Open": "info", "Done": "good", "Waiting": "warn", "Late": "bad"},
            "lanes": [],
            "aiHint": "",
        },
        "options": [
            {"id": 1, "name": "Their brand, calm", "idea": "Their colours on a quiet page; serif headings; soft corners.",
             "composition": "overview", "head": "serif",
             "tokens": {"accent": accent, "ink": ink, "radius": "10px", "radius-sm": "6px", **paired}},
            {"id": 2, "name": "Brand forward", "idea": "Their colour carries the top bar; modern sans; rounder cards.",
             "composition": "worklist", "head": "sans",
             "tokens": {"accent": accent, "ink": ink, "bar": deep, "radius": "14px", "radius-sm": "8px", **paired}},
            {"id": 3, "name": "Crisp and quiet", "idea": "Neutral charcoal frame; their colour only for actions; sharp corners.",
             "composition": "board", "head": "sans",
             "tokens": {"accent": accent, "ink": "#1B1F24", "bar": "#14171B", "radius": "4px", "radius-sm": "3px", **paired}},
        ],
    }
    write_json(path, data)
    print(f"Seeded {path.relative_to(root)} from {'the measured palette' if palette else 'the starter colours (no palette yet)'}.")
    print("Next: fill content from the brief, shape the three options from the answers, then --build.")
    return 0


# ------------------------------------------------------------------ build

def final_tokens(option: dict, base: dict) -> tuple[dict, list[str]]:
    """The option's full token set: its own values, the tints derived from them, checked."""
    problems: list[str] = []
    changes: dict = {}
    for k, v in (option.get("tokens") or {}).items():
        name = k[2:] if k.startswith("--") else k
        v = str(v).strip()
        if name not in base:
            problems.append(f"no token called --{name}")
        elif name in LENGTHS:
            if LENGTH_RE.match(v):
                changes[name] = v
            else:
                problems.append(f"--{name} needs a length like 10px, got {v}")
        elif tk.HEX_RE.match(v):
            changes[name] = v.upper()
        else:
            problems.append(f"--{name} needs a hex colour, got {v}")
    head = option.get("head") or "sans"
    try:
        changes.update(tk.head_tokens(head))
    except Exception as e:  # splice.SpliceError: a bad stack
        problems.append(str(e))
    derived = tk.derive({**base, **changes}, set(changes))
    final = {**base, **derived, **changes}
    if "bar" in changes:
        final["bar-2"] = tk.mix(final["bar"], "#FFFFFF", 0.88)
        if "accent-bright" not in changes:
            final["accent-bright"] = tk.lift_until(final["accent"], final["bar"], 4.6)
        for t in ("bar-text", "bar-muted"):
            if t not in changes and tk.ratio(final[t], final["bar"]) < 4.6:
                final[t] = tk.lift_until(final[t], final["bar"], 4.6)
    return final, problems


def css_block(tokens: dict) -> str:
    return "\n".join(f"  --{k}:{v};" for k, v in tokens.items())


def build(root: Path, force: bool) -> int:
    d = design_dir(root)
    data = read_json(d / "options.json")
    if not isinstance(data, dict):
        raise SystemExit("No 02_Requirements/design/options.json: run --seed first.")
    data = no_dashes(data)
    options = data.get("options") or []
    if len(options) != 3:
        raise SystemExit(f"options.json needs exactly three options, found {len(options)}.")
    content = data.get("content") or {}
    if content.get("todo"):
        print("Warning: content still has its 'todo' line. Fill it from the brief and remove the line before showing anyone.")
    base = starter_tokens()
    template = TEMPLATE.read_text(encoding="utf-8")
    failed = 0
    for opt in options:
        oid = opt.get("id")
        if opt.get("composition") not in COMPOSITIONS:
            print(f"Option {oid}: composition must be one of {', '.join(COMPOSITIONS)}.")
            failed += 1
            continue
        final, problems = final_tokens(opt, base)
        rows = tk.table(final)
        bad = [r for r in rows if r[2] < r[3]]
        print(f"Option {oid}, {opt.get('name', '')}: {opt['composition']}, {opt.get('head', 'sans')} headings, "
              f"accent {final['accent']}, bar {final['bar']}")
        for p in problems:
            print(f"  FAIL {p}")
        for fg, bg, r, need, what in bad:
            print(f"  FAIL {fg} on {bg} {r:.2f} (needs {need}): {what}")
        if problems or bad:
            failed += 1
            if not force:
                continue
        payload = {"customer": data.get("customer", ""), "appName": data.get("appName", ""),
                   "content": {k: v for k, v in content.items() if k != "todo"},
                   "option": {k: opt.get(k) for k in ("id", "name", "idea", "composition", "head")}}
        blob = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
        page = template.replace("/*TOKENS*/", css_block(final)).replace("/*DATA*/", blob)
        page = page.replace("<title>Design option</title>",
                            f"<title>{html.escape(str(data.get('appName', '')))} - option {oid}</title>")
        (d / f"option-{oid}.html").write_text(page, encoding="utf-8")
        opt["_final"] = final
    write_compare(d, data, options)
    if failed and not force:
        print(f"Not built: {failed} option(s) failed. Adjust their colours (darker ink or bar, lighter tints) and run again.")
        return 1
    print(f"Built {len(options)} options and the comparison page in 02_Requirements/design/.")
    return 0


def write_compare(d: Path, data: dict, options: list) -> None:
    """One page: the three options side by side, each its picture (after --shots), name, idea and swatches."""
    cards = []
    for opt in options:
        final = opt.get("_final") or {}
        sw = "".join(f'<i style="background:{html.escape(final.get(k, "#ccc"))}" title="{k}"></i>'
                     for k in ("accent", "bar", "ink", "canvas", "accent-soft"))
        cards.append(
            f'<article><div class="shot"><img src="option-{opt.get("id")}.png" alt="Design option {opt.get("id")}"></div>'
            f'<h2><span>{opt.get("id")}</span>{html.escape(str(opt.get("name", "")))}</h2>'
            f'<p>{html.escape(str(opt.get("idea", "")))}</p>'
            f'<p class="m">{html.escape(str(opt.get("composition", "")))} layout, {html.escape(str(opt.get("head", "sans")))} headings</p>'
            f'<div class="sw">{sw}</div>'
            f'<a href="option-{opt.get("id")}.html">Open option {opt.get("id")}</a></article>')
    answers = "".join(f"<li><b>{html.escape(str(a.get('q', '')))}</b> {html.escape(str(a.get('a', '')))}</li>"
                      for a in data.get("answers") or [] if isinstance(a, dict))
    page = f"""<!doctype html><html lang="en-AU"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(str(data.get('appName', '')))} - three designs</title>
<style>
body{{margin:0;font-family:"Segoe UI",system-ui,-apple-system,Arial,sans-serif;background:#F3F4F6;color:#15202B}}
header{{padding:28px 36px 8px}} h1{{margin:0;font-size:26px}} header p{{margin:6px 0 0;color:#4B5563}}
ul{{margin:10px 0 0;padding:0;list-style:none;display:flex;flex-wrap:wrap;gap:6px 18px;color:#374151;font-size:14px}}
main{{display:grid;grid-template-columns:repeat(3,1fr);gap:22px;padding:18px 36px 36px}}
article{{background:#fff;border:1px solid #E5E7EB;border-radius:14px;overflow:hidden;display:flex;flex-direction:column}}
.shot{{background:#E5E7EB;aspect-ratio:16/10;overflow:hidden}} .shot img{{width:100%;display:block}}
h2{{margin:14px 18px 4px;font-size:18px;display:flex;align-items:center;gap:10px}}
h2 span{{display:inline-grid;place-items:center;width:28px;height:28px;border-radius:50%;background:#15202B;color:#fff;font-size:14px}}
article p{{margin:0 18px 6px;color:#374151;font-size:14px}} article p.m{{color:#6B7280;font-size:13px}}
.sw{{display:flex;gap:6px;margin:6px 18px 12px}} .sw i{{width:26px;height:26px;border-radius:6px;border:1px solid rgba(0,0,0,.12)}}
article a{{margin:auto 18px 16px;font-size:14px;color:#1F5FA6}}
</style></head><body>
<header><h1>{html.escape(str(data.get('appName', '')))}: three designs to build from</h1>
<p>The same screen in three directions. Pick one; the demo app is built from it.</p><ul>{answers}</ul></header>
<main>{''.join(cards)}</main></body></html>"""
    (d / "compare.html").write_text(page, encoding="utf-8")


# ------------------------------------------------------------------ shots

def shots(root: Path) -> int:
    import browser  # noqa: E402  (_tools/common/browser.py)
    d = design_dir(root)
    data = read_json(d / "options.json", {}) or {}
    w, h = DEVICES.get(str(data.get("device", "desktop")), DEVICES["desktop"])
    made = []
    try:
        for opt in data.get("options") or []:
            page = d / f"option-{opt.get('id')}.html"
            if not page.is_file():
                print(f"Missing {page.name}: run --build first.")
                return 1
            out = d / f"option-{opt.get('id')}.png"
            browser.screenshot(browser.file_url(page), out, width=w, height=h, scale=1, budget_ms=5000)
            made.append(out.name)
        browser.screenshot(browser.file_url(d / "compare.html"), d / "compare.png", width=1600, height=680, scale=1, budget_ms=5000)
        made.append("compare.png")
    except (RuntimeError, OSError) as e:
        print(f"No pictures: {e}. Open compare.html in the browser pane instead.")
        return 1
    print("Pictures: " + ", ".join(f"02_Requirements/design/{m}" for m in made))
    return 0



# ------------------------------------------------------------------ choose

def choose(root: Path, which: int, note: str) -> int:
    d = design_dir(root)
    data = read_json(d / "options.json")
    if not isinstance(data, dict):
        raise SystemExit("No options.json: run --seed and --build first.")
    opt = next((o for o in data.get("options") or [] if o.get("id") == which), None)
    if opt is None:
        raise SystemExit(f"There is no option {which}.")
    final, problems = final_tokens(opt, starter_tokens())
    bad = [r for r in tk.table(final) if r[2] < r[3]]
    if problems or bad:
        raise SystemExit(f"Option {which} does not pass its checks yet: run --build and fix it first.")
    chosen = {
        "schema": 1,
        "final": True,
        "option": which,
        "name": opt.get("name", ""),
        "idea": opt.get("idea", ""),
        "composition": opt.get("composition"),
        "head": opt.get("head", "sans"),
        "device": data.get("device", "desktop"),
        "answers": data.get("answers") or [],
        "note": DASHES.sub("-", note or ""),
        "chosenAt": date.today().isoformat(),
        "tokens": final,
    }
    write_json(d / "chosen.json", chosen)
    print(f"Chosen: option {which}, {chosen['name']} ({chosen['composition']} layout, {chosen['head']} headings).")
    print("The prototype is themed from it: python _tools/prototype/tokens.py --from 02_Requirements/design/chosen.json")
    return 0


def status(root: Path) -> int:
    chosen = read_json(root / "02_Requirements" / "design" / "chosen.json")
    if not isinstance(chosen, dict):
        print("No design chosen yet.")
        return 1
    print(f"Chosen {chosen.get('chosenAt')}: option {chosen.get('option')}, {chosen.get('name')} "
          f"({chosen.get('composition')} layout, {chosen.get('head')} headings).")
    return 0


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Three design options for the demo app, and the one picked.")
    ap.add_argument("--project")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--seed", action="store_true")
    g.add_argument("--build", action="store_true")
    g.add_argument("--shots", action="store_true")
    g.add_argument("--choose", type=int, metavar="N")
    g.add_argument("--status", action="store_true")
    ap.add_argument("--note", default="", help="with --choose: what they said, in their words")
    ap.add_argument("--force", action="store_true", help="with --build: write options that fail contrast")
    a = ap.parse_args()
    root = project_root(a.project)
    if a.seed:
        return seed(root)
    if a.build:
        return build(root, a.force)
    if a.shots:
        return shots(root)
    if a.choose is not None:
        return choose(root, a.choose, a.note)
    return status(root)


if __name__ == "__main__":
    sys.exit(main())
