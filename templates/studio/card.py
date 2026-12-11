#!/usr/bin/env python
"""Small PNG summary cards (1200 x 630) for the chat, rendered headless (docs/DESIGN-v2.md B.3).

  python _tools/studio/card.py <kind> [--project <root>] [--out <file.png>]
  python _tools/studio/card.py stage --stage research --facts "6 sources" "Palette passes AA" "Next: the plan"

Kinds:
  palette    the measured colours with their contrast verdicts         (01_Research/palette.json)
  research   the research wall: themes, angle coverage and counts     (01_Research/board.json, board.jsonl;
             research.md's top findings when there is no board yet)
  expert     the Instant Expert cover and readiness score              (04_Demo/expert/expert.json + the page)
  plan       journey map: hero journeys x roles, requirement mix       (02_Requirements/plan.md, reqs.json)
  blueprint  the Solution Blueprint: how we would build it              (02_Requirements/blueprint.json,
             qa/blueprint-1440.png from build_blueprint.py --shots, else the page itself)
  prototype  three screens of the prototype                            (03_Prototype/qa/matrix, else live)
  brd        the requirements document's pages                         (05_BRD/qa/page-NN.png, else the PDF)
  handover   every deliverable with its status                         (the project root)
  stage      any stage: its name and up to three facts from --facts    (project.json)

Every kind degrades gracefully: when its inputs are missing it draws an invitation card saying
what will appear and when, never an error picture. The PNG goes to .demo-builder/studio/cards/
<kind>.png unless --out is given; the script prints its path for SendUserFile (display "render").
"""
from __future__ import annotations

import os
import sys

sys.dont_write_bytecode = True

import argparse
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import studiolib as L  # noqa: E402
import wall as RW  # noqa: E402
from studiolib import esc, plural  # noqa: E402
from common import browser, dcstate  # noqa: E402

KINDS = ("palette", "research", "expert", "plan", "blueprint", "prototype", "brd", "handover", "stage")
W, H = 1200, 630
DOT = " \u00b7 "

ICON = {
    "check": '<path d="M20 6 9 17l-5-5"/>',
    "x": '<path d="M6 6l12 12M18 6 6 18"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "palette": '<path d="M12 3a9 9 0 1 0 0 18c1.3 0 2-1 1.6-2.1-.5-1.3.4-2.4 1.8-2.4H18a3 3 0 0 0 3-3c0-5.6-4-10.5-9-10.5z"/><circle cx="7.5" cy="11" r="1.2"/><circle cx="10.5" cy="7" r="1.2"/><circle cx="15" cy="7.5" r="1.2"/>',
    "book": '<path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5v-15z"/><path d="M4 20.5A2.5 2.5 0 0 0 6.5 23H20v-5"/>',
    "spark": '<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/>',
    "route": '<circle cx="6" cy="19" r="2.5"/><circle cx="18" cy="5" r="2.5"/><path d="M8.5 19H16a3.5 3.5 0 0 0 0-7H8a3.5 3.5 0 0 1 0-7h7.5"/>',
    "screen": '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/>',
    "doc": '<path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z"/><path d="M14 3v6h6"/><path d="M8 13h8M8 17h5"/>',
    "folder": '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    "users": '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c.8-3.6 3.4-5.5 6.5-5.5s5.7 1.9 6.5 5.5"/><path d="M16 4.6a3.5 3.5 0 0 1 0 6.8"/><path d="M18 14.8c1.8.7 3 2.4 3.5 5.2"/>',
    "question": '<circle cx="12" cy="12" r="9"/><path d="M9.6 9.3a2.5 2.5 0 0 1 4.8 1c0 1.7-2.4 2.2-2.4 3.7"/><path d="M12 17.2v.01"/>',
    "alert": '<path d="M12 3 2 20h20L12 3z"/><path d="M12 10v4"/><path d="M12 17.5v.01"/>',
    "grid": '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
    **RW.WALL_ICONS,
}


def ico(name: str) -> str:
    return f'<svg class="ico" viewBox="0 0 24 24" aria-hidden="true">{ICON[name]}</svg>'


def uri(p: Path) -> str:
    return Path(p).resolve().as_uri()


# ---------------------------------------------------------------- frame

def frame(m: dict, kick: str, title: str, sub: str, main: str, focus: str | None = None,
          rail_on: bool = True) -> str:
    css = (HERE / "card.css").read_text(encoding="utf-8")
    logo = HERE / "assets" / "pdx-logo-negative.png"
    rail = []
    focus_stage = None
    for s in m["stages"]:
        cls = s["status"] + (" focus" if s["id"] == focus else "")
        rail.append(f'<i class="{esc(cls)}" title="{esc(s["label"])}"></i>')
        if s["id"] == focus:
            focus_stage = s
    if focus_stage is None:
        focus_stage = m["current"]
    if focus_stage:
        word = {"done": "done", "doing": "in progress", "blocked": "waiting on you", "skipped": "not chosen",
                "todo": "next" if m["current"] and m["current"]["id"] == focus_stage["id"] else "to come"}[focus_stage["status"]]
        st = f'Step {focus_stage["index"]} of {len(m["stages"])}: <b>{esc(focus_stage["label"])}</b> {esc(word)}'
    else:
        st = f'<b>All {m["activeCount"]} steps done</b>'
    who = esc(m["customer"] + (DOT + m["app"] if m["app"] and m["app"] != m["customer"] else DOT + m["project"]))
    return f"""<!doctype html><html lang="en-AU"><head><meta charset="utf-8"><title>{esc(title)}</title>
<style>{css}</style></head><body><div class="card">
<div class="top"><img src="{uri(logo)}" alt="PhoenixDX"><span class="sep"></span><span class="eb">Demo Studio</span><span class="who">{who}</span></div>
<div class="head"><span class="kick">{esc(kick)}</span><h1>{esc(title)}</h1>{f'<p>{esc(sub)}</p>' if sub else ''}</div>
<div class="main">{main}</div>
<div class="foot">{f'<div class="rail">{"".join(rail)}</div>' if rail_on else ""}<span class="st">{st}</span>
<span class="pdx">{m["doneCount"]} of {m["activeCount"]} steps done</span></div>
</div></body></html>"""


def invite(icon: str, title: str, text: str) -> str:
    return (f'<div class="invite"><span class="ii">{ico(icon)}</span><div><b>{esc(title)}</b>'
            f'<p>{esc(text)}</p></div></div>')


# ---------------------------------------------------------------- kinds

def k_palette(m: dict) -> tuple:
    p = m["palette"]
    if not p:
        tiles = "".join('<div class="sw ph"><div class="c"></div><div class="m"><b>&nbsp;</b><span>&nbsp;</span></div></div>'
                        for _ in range(5))
        return ("Research", "The customer's colours come next",
                "Inspired by their brand, never their logo, and measured so every word stays readable.",
                f'<div class="sws">{tiles}</div>', "research")
    pairs = {q.get("pair"): q for q in p["_pairs"]}

    def verdict(pair_key):
        q = pairs.get(pair_key)
        if not q:
            return ""
        ok = bool(q.get("pass"))
        return (f'<span class="v{"" if ok else " bad"}">{ico("check" if ok else "x")}'
                f'{q.get("ratio")}:1 {"AA" if ok else "fails"}</span>')
    surface = p.get("surface") or "#FFFFFF"
    on_accent = p.get("onAccent") or "#FFFFFF"
    # (name, background, text colour, measured pair, hex shown, a small sample of the colour in use)
    tiles = [
        ("Accent", p["accent"], on_accent, "onAccent on accent", p["accent"],
         f'<span class="smp btn" style="color:{esc(p["accent"])};background:{esc(on_accent)}">Button</span>'),
        ("Links", surface, p.get("accentText"), "accentText on surface", p.get("accentText"),
         '<span class="smp link">Track a delivery</span>'),
        ("Body text", surface, p.get("ink"), "ink on surface", p.get("ink"),
         '<span class="smp lines"><i></i><i></i><i></i></span>'),
        ("Secondary", surface, p.get("muted"), "muted on surface", p.get("muted"),
         '<span class="smp">Updated 2 minutes ago</span>'),
        ("Tint", p.get("subtle"), p.get("accentText") or p.get("ink"), "accentText on subtle", p.get("subtle"),
         '<span class="smp chip">Selected</span>'),
    ]
    html = []
    for name, bg, fg, key, hexv, sample in tiles:
        if not bg or not fg:
            continue
        html.append(f'<div class="sw"><div class="c" style="background:{esc(bg)};color:{esc(fg)}">{sample}<span>Aa</span></div>'
                    f'<div class="m"><b>{esc(name)}</b><span>{esc(hexv)}</span>{verdict(key)}</div></div>')
    n, ok = len(p["_pairs"]), p["_passing"]
    sub = (f"All {n} text and colour pairs pass WCAG AA." if n and ok == n else
           f"{ok} of {n} pairs pass WCAG AA; the rest need another colour." if n else "Contrast not measured yet.")
    title = ("A calm neutral palette, checked for readability" if p.get("neutral") else
             f"{m['customer']}'s colours, checked for readability")
    return ("Colours", title, sub,
            f'<div class="sws">{"".join(html)}</div>', "research")


def k_research_board(m: dict) -> tuple:
    """The research wall in one picture: counts, the top themes (or the newest findings while the
    research runs) and how far each angle got against its minimum."""
    b = m["board"]
    c = b["counts"]
    live = b["live"]
    tiles = [("sources", "sources"), ("facts", "facts"), ("terms", "words"), ("processes", "processes"),
             ("personas", "personas"), ("questions", "questions")]
    counts = "".join(f'<div><b>{int(c.get(k) or 0)}</b><span>{esc(lab)}</span></div>' for k, lab in tiles) if c else ""
    left = ""
    if b["themes"]:
        rows = []
        for i, t in enumerate(b["themes"][:3], 1):
            src = f'<em>{ico("link")}{plural(t["sources"], "source")}</em>' if t["sources"] else ""
            det = f'<p>{esc(t["detail"])}</p>' if t["detail"] else ""
            rows.append(f'<li data-n="{i}"><b>{esc(t["title"])}</b>{src}{det}</li>')
        left = f'<ol class="rc-themes">{"".join(rows)}</ol>'
    elif b["latest"]:
        rows = []
        for x in b["latest"][:4]:
            kind = x["kind"] if x["kind"] in L.KIND_WORD else "fact"
            kicker = L.dot_join(L.KIND_WORD[kind], RW.short(x["lens"], b) if x["lens"] else "")
            rows.append(f'<li><span class="k">{ico(RW.KIND_ICON.get(kind, "info"))}</span><div><small>{esc(kicker)}</small>'
                        f'<b>{esc(x["title"])}</b></div></li>')
        left = f'<ol class="rc-feed">{"".join(rows)}</ol>'
    elif len(b["lenses"]) > 2:
        rows = "".join(f'<li><span class="k">{ico(RW.lens_icon(x["id"]))}</span><div><b>{esc(x["label"])}</b>'
                       f'<small>{esc(RW.LENS_WHAT.get(x["id"], ""))}</small></div></li>' for x in b["lenses"][:5])
        left = f'<ol class="rc-feed what">{rows}</ol>'
    else:
        left = invite("book", "Research from the customer's own files",
                      "Web research is off, so everything comes from the files they gave us. Themes, words and the "
                      "people who use it appear here as they are found.")
    lenses = b["lenses"]
    scale = max([x["sources"] for x in lenses] + [x["minimum"] for x in lenses] + [1])
    cov = []
    for x in lenses:
        few = x["status"] == "done" and x["minimum"] and x["sources"] < x["minimum"]
        cls = "few" if few else x["status"]
        tick = f'<em style="left:{100 * x["minimum"] / scale:.1f}%"></em>' if x["minimum"] else ""
        mark = ico("check") if x["status"] == "done" and not few else ico("alert") if few else ""
        cov.append(f'<li class="{cls}"><span class="l">{ico(RW.lens_icon(x["id"]))}{esc(x["label"])}</span>'
                   f'<span class="bar"><i style="width:{100 * x["sources"] / scale:.1f}%"></i>{tick}</span>'
                   f'<b>{x["sources"]}</b><span class="s">{mark}</span></li>')
    done = sum(1 for x in lenses if x["status"] == "done")
    web = [x["minimum"] for x in lenses if x["id"] != "inputs"]
    foot = f"minimum {max(web)} dated sources each" if web else "web research off: their own files only"
    few_rows = ' style="justify-content:flex-start;gap:16px;padding-top:10px"' if len(lenses) < 6 else ""
    right = (f'<div class="rc-cov"><h3><span>Where we {"are looking" if live else "looked"}</span>'
             f'<span>{done} of {len(lenses)} done</span></h3><ol{few_rows}>{"".join(cov)}</ol>'
             f'<p><i></i>{foot}</p></div>')
    if b.get("starting"):
        title, sub = f"Researching {m['customer']}: just started", ""
    elif live:
        title, sub = f"Researching {m['customer']}", ""
    else:
        title, sub = f"What we learnt about {m['customer']}", ""
    if not web:   # web research off: one angle (their files) needs no coverage chart
        right = ""
    strip = f'<div class="rc-counts">{counts}</div>' if counts else ""
    main = f'<div class="rc">{strip}<div class="rc-row">{left}{right}</div></div>'
    return ("Research" + (" under way" if live else ""), title, sub, main, "research")


def k_research(m: dict) -> tuple:
    if m.get("board"):
        return k_research_board(m)
    r = m["research"]
    if not r:
        return ("Research", "Research comes next", "",
                invite("book", "What we learn about the customer",
                       "Their brand, their users and their industry: the few things worth saying out loud, each with a source."),
                "research")
    items = []
    for i, h in enumerate(r["highlights"][:3], 1):
        src = r["sources"].get(h["refs"][0]) if h["refs"] else None
        items.append(f'<li data-n="{i}">{esc(h["text"])}{f"<small>{esc(src)}</small>" if src else ""}</li>')
    side = [f'<div class="stat navy"><b>{len(r["sources"])}</b><span>{"source" if len(r["sources"]) == 1 else "sources"}, each cited</span></div>']
    p = m["palette"]
    if p:
        strip = "".join(f'<i style="background:{esc(p[k])}"></i>' for k in ("accent", "accentText", "ink", "muted", "subtle") if p.get(k))
        n, ok = len(p["_pairs"]), p["_passing"]
        side.append(f'<div class="stat"><span style="margin-top:0">Colours</span><div class="mini-pal">{strip}</div>'
                    f'<span>{ok} of {n} pairs pass AA</span></div>')
    if r["gaps"]:
        side.append(f'<div class="stat"><b>{len(r["gaps"])}</b><span>{"gap" if len(r["gaps"]) == 1 else "gaps"} noted, with what we did instead</span></div>')
    return ("Research", f"What we learned about {m['customer']}", "",
            f'<ul class="facts tight">{"".join(items)}</ul><div class="side">{"".join(side)}</div>', "research")


def ring_svg(pct: int) -> str:
    r, c = 25, 2 * 3.14159 * 25
    fg = f'<circle class="fg" cx="29" cy="29" r="{r}" stroke-dasharray="{c * pct / 100:.1f} {c:.1f}"/>' if pct > 0 else ""
    return (f'<svg class="ring" viewBox="0 0 58 58"><circle class="bg" cx="29" cy="29" r="{r}"/>{fg}'
            f'<text x="29" y="34" text-anchor="middle">{pct}%</text></svg>')


def k_expert(m: dict) -> tuple:
    ex = m["expert"]
    if not ex:
        return ("Instant Expert", "Your Instant Expert pack comes next", "",
                invite("spark", "Walk in sounding like an insider",
                       "Their industry in five minutes, the words you will hear, the core processes and a quick self-test."),
                "expert")
    title = ex["title"].replace("Instant Expert:", "").replace("Instant Expert", "").strip(" :") or m["customer"]
    if ex["html"]:
        cover = f'<div class="cover"><iframe src="{uri(ex["html"])}" scrolling="no" tabindex="-1"></iframe></div>'
    else:
        cover = (f'<div class="cover"><div class="made"><small>Instant Expert</small><b>{esc(title)}</b><i></i>'
                 f'<span>Internal preparation, not for the customer</span></div></div>')
    rd = ex["readiness"]
    if rd:
        ready = (f'<div class="ready">{ring_svg(rd["percent"])}<div><b>Readiness {rd["percent"]}%</b>'
                 f'<span>{esc(rd["label"])} on the self-test</span></div></div>')
    else:
        ready = ('<div class="ready"><div><b>How ready are you?</b><span>Take the self-test at the end of the pack;'
                 ' the score shows in the Studio.</span></div></div>')
    chips = "".join(f'<span><b>{c["n"]}</b> {esc(c["label"])}</span>' for c in ex["counts"])
    terms = ""
    if ex.get("terms"):
        terms = ('<div class="chips">' + "".join(f'<span>{esc(t)}</span>' for t in ex["terms"][:8]) + "</div>")
    right = f'<div class="col" style="flex:1">{ready}{f"<div class=chips>{chips}</div>" if chips else ""}{terms}</div>'
    return ("Instant Expert", f"{title}: walk in sounding like an insider", "Internal preparation, not for the customer.",
            cover + right, "expert")


def k_plan(m: dict) -> tuple:
    j, c = m["journeys"], m["counts"]
    classes = m.get("classes") or L.CLASSES
    if not j and not c:
        what = ("what we keep, fix and add" if len(classes) == 3 else
                f"the day today against the day with {m['app'] or 'the new app'}")
        return ("Plan", "The plan comes next", "",
                invite("route", "The stories the demo tells",
                       f"Hero journeys, the roles in each, and {what}. You approve it before anything is built."),
                "plan")
    roles = {r["id"]: r for r in m["roles"] or []}
    main = []
    if j:
        cols = j["roles"][:6]
        head = "".join(
            f'<th><span class="av s{(i % 4) + 1}">{esc((roles.get(x) or {}).get("initials") or L.initials(x))}</span>'
            f'{esc((roles.get(x) or {}).get("name") or x)}</th>' for i, x in enumerate(cols))
        rows = []
        for x in j["journeys"][:5]:
            cells = "".join(
                '<td class="c"><span class="dot lead"></span></td>' if r == x["lead"] else
                '<td class="c"><span class="dot"></span></td>' if r in x["roles"] else
                '<td class="c"><span class="none"></span></td>' for r in cols)
            rows.append(f'<tr><td><b>{esc(x["title"])}</b></td>{cells}</tr>')
        main.append(f'<table class="jm"><thead><tr><th>{"Journey" if not j["derived"] else "Area"}</th>{head}</tr></thead>'
                    f'<tbody>{"".join(rows)}</tbody></table>')
    side = []
    if c:
        by = c.get("byClass") or {}
        tot = max(1, sum(int(by.get(k) or 0) for k in classes))
        bar = "".join(f'<i class="c-{k}" style="width:{100 * int(by.get(k) or 0) / tot:.1f}%"></i>' for k in classes if by.get(k))
        leg = "".join(f'<span><i class="c-{k}"></i>{int(by.get(k) or 0)} {k}</span>' for k in classes)
        side.append(f'<div class="stat"><b>{int(c.get("requirements") or 0)}</b><span>requirements, '
                    f'{int(c.get("demoed") or 0)} shown in the demo</span><div class="stack">{bar}</div><div class="legend">{leg}</div></div>')
        d = c.get("decisions") or {}
        if d.get("open"):
            side.append(f'<div class="stat"><b>{int(d["open"])}</b><span>{"question" if d["open"] == 1 else "questions"} for the customer</span></div>')
    n = len(j["journeys"]) if j else 0
    title = (f"The plan: {plural(n, 'hero journey')}" if j and not j["derived"] else "The plan so far")
    sub = f"{plural(len(j['roles']), 'role')} across {plural(n, 'journey')}." if j else ""
    return ("Plan", title, sub, "".join(main) + (f'<div class="side">{"".join(side)}</div>' if side else ""), "plan")


def k_blueprint(m: dict) -> tuple:
    bp = m.get("blueprint")
    if not bp:
        return ("Solution Blueprint", "How we would build it comes next", "",
                invite("grid", "What we would build it on, and how",
                       "The design system, every component in their colours with its states, the architecture and the "
                       "build approach. Made once you approve the plan; internal."),
                "plan")
    if bp["cover"]:
        cover = f'<div class="cover shot"><img src="{uri(bp["cover"])}" alt=""></div>'
    elif bp["html"]:
        cover = f'<div class="cover shot"><iframe src="{uri(bp["html"])}" scrolling="no" tabindex="-1"></iframe></div>'
    else:
        cover = ('<div class="cover"><div class="made"><small>Solution Blueprint</small>'
                 f'<b>{esc(m["app"] or m["project"])}</b><i></i><span>Internal: solution design</span></div></div>')
    chips = "".join(f'<span><b>{c["n"]}</b> {esc(c["label"])}</span>' for c in bp["counts"][:6])
    fit = "".join(f'<span><b>{f["n"]}</b> {esc(f["label"])}</span>' for f in bp["fit"])
    eng = m.get("engagement")
    platform = bp["platform"] or (eng["label"] + ("" if eng["confirmed"] else " (to confirm)") if eng else "Platform still to choose")
    side = [f'<div class="stat navy"><span style="margin:0 0 6px">Built on</span><b style="font-size:26px;line-height:1.15">'
            f'{esc(platform)}</b></div>']
    if chips:
        side.append(f'<div class="chips">{chips}</div>')
    if fit:
        side.append(f'<div class="col" style="gap:8px"><span class="lbl">Platform fit</span><div class="chips">{fit}</div></div>')
    sub = "Internal: the design system, the components, the architecture and the build approach."
    if bp["stale"]:
        sub = "Needs a refresh: " + bp["stale"][0][:1].lower() + bp["stale"][0][1:] + "."
    return ("Solution Blueprint", f"{m['app'] or m['project']}: how we would build it", sub,
            cover + f'<div class="col" style="flex:1">{"".join(side)}</div>', "plan")


def k_prototype(m: dict) -> tuple:
    g, proto = m["gallery"], m["proto"]
    names = {r["id"]: (r["persona"] + ", " + r["name"]) if r["persona"] else r["name"] for r in m["roles"] or []}
    picks = []
    if g and g["items"]:
        items = g["items"]
        opening = [i for i in items if i["kind"] == "opening"][:1]
        rest = ([i for i in items if i["kind"] == "scene" and "welcome" not in (i["hash"] or "")]
                + [i for i in items if i["kind"] == "screen" and i.get("screen") != "welcome"])
        picks = list(opening)
        seen_roles, seen_screens = set(), set()
        for it in rest:          # different people on different screens first
            scr = (it["hash"] or "").split("?")[0]
            if it["role"] not in seen_roles and scr not in seen_screens and len(picks) < 3:
                picks.append(it)
                seen_roles.add(it["role"])
                seen_screens.add(scr)
        for it in rest + items:  # then anything else, to fill three
            if len(picks) < 3 and it not in picks:
                picks.append(it)
    widths = [361, 361, 361]
    th = []
    if picks:
        for n, it in enumerate(picks):
            sub = names.get(it["role"], "") if it["role"] else ("Before anyone signs in" if it["kind"] == "opening" else "")
            th.append(f'<div class="th"><div class="f"><img src="{uri(it["file"])}" alt=""></div>'
                      f'<b>{esc(it["title"])}</b><span>{esc(sub)}</span></div>')
    elif proto:
        # No screenshots yet: the live prototype itself, at the opening and two requirement scenes
        # (different people on different screens first), each captioned with its requirement title.
        live = [("#/", "The opening page")]
        seen_roles, seen_screens = set(), set()
        scenes = [q for q in (m["reqs"] or {}).get("requirements") or [] if isinstance(q, dict) and q.get("scene")]
        for q in scenes:
            scr, role = q["scene"].split("?")[0], L._scene_role(q["scene"])
            if role not in seen_roles and scr not in seen_screens and len(live) < 3:
                live.append((q["scene"], L.clean(q.get("title") or scr[2:])))
                seen_roles.add(role)
                seen_screens.add(scr)
        for q in scenes:
            if len(live) < 3 and q["scene"] not in [h for h, _ in live]:
                live.append((q["scene"], L.clean(q.get("title") or q["scene"])))
        for n, (h, label) in enumerate(live):
            src = uri(proto) + h + ("&" if "?" in h else "?") + "shot=1"
            scale = widths[n] / 1440
            role = L._scene_role(h)
            th.append(f'<div class="th"><div class="f"><iframe src="{esc(src)}" scrolling="no" '
                      f'tabindex="-1" style="height:1008px;transform:scale({scale:.4f})"></iframe></div>'
                      f'<b>{esc(label)}</b>'
                      f'<span>{esc(names.get(role, "") if role else "Before anyone signs in")}</span></div>')
    if not th:
        return ("Prototype", "The prototype comes next", "",
                invite("screen", "A clickable prototype of their app",
                       "One file that opens anywhere, with each role signing in as an invented person. Screens appear here."),
                "prototype")
    c = m["counts"] or {}
    bits = []
    if c.get("screens"):
        bits.append(plural(int(c["screens"]), "screen"))
    if c.get("roles"):
        bits.append(plural(int(c["roles"]), "role"))
    if g and g["items"]:
        bits.append(f'{len(g["items"])} views checked')
    app = m["app"] or m["project"]
    ver = m["protoVersion"]
    return ("Prototype", f"{app}: the prototype" + (f", version {ver}" if ver else ""), ", ".join(bits) + ("." if bits else ""),
            f'<div class="thumbs">{"".join(th)}</div>', "prototype")


def brd_pages(m: dict, tmp: Path) -> list[Path]:
    b = m["brd"]
    if b and b["pages"]:
        return b["pages"]
    pdf = L.dcstate.deliverable_path(m["root"], m["data"], "brd")
    if not L.is_file(pdf):
        return []
    try:
        import fitz  # PyMuPDF
    except ImportError:
        return []
    out = []
    with fitz.open(str(L.xp(pdf))) as doc:
        for i in range(min(5, doc.page_count)):
            p = tmp / f"page-{i + 1:02d}.png"
            doc[i].get_pixmap(dpi=60).save(str(p))
            out.append(p)
    return out


def k_brd(m: dict, tmp: Path) -> tuple:
    pages = brd_pages(m, tmp)
    if not pages:
        return ("BRD", "The requirements document comes later", "",
                invite("doc", "A PhoenixDX-branded BRD",
                       "Screen by screen, every requirement traced to its source, with screenshots from the frozen prototype."),
                "brd")
    show = pages[:5]
    tiles = []
    step = 0 if len(show) == 1 else min(168, (780 - 196) // (len(show) - 1))
    for i, p in enumerate(show):
        left = 8 + i * step
        rot = (-4, -1.5, 1, 3, 5)[i % 5]
        top = (14, 4, 0, 6, 16)[i % 5]
        tiles.append(f'<div class="pg" style="left:{left}px;top:{top}px;transform:rotate({rot}deg);z-index:{10 - i}">'
                     f'<img src="{uri(p)}" alt=""></div>')
    total = (m["brd"] or {}).get("count") or len(pages)
    c = m["counts"] or {}
    side = [f'<div class="stat navy"><b>{total}</b><span>pages, PhoenixDX branded</span></div>']
    if c.get("requirements"):
        side.append(f'<div class="stat"><b>{int(c["requirements"])}</b><span>requirements, each traced to its source</span></div>')
    return ("BRD", "Business Requirements Document", f"{m['customer']}{DOT}{m['project']}",
            f'<div class="pages">{"".join(tiles)}</div><div class="side">{"".join(side)}</div>', "brd")


def k_handover(m: dict) -> tuple:
    rows = [d for d in m["deliverables"] if d["chosen"]]
    colours = {"HTML": "var(--navy)", "PDF": "var(--red)", "Markdown": "var(--slate)", "Excel": "var(--ok)"}
    tl = {"HTML": "HTML", "PDF": "PDF", "Markdown": "TEXT", "Excel": "XLSX"}
    tiles = []
    for d in rows:
        if d["exists"] and not d["stale"]:
            status = f'<span class="pill pill-ok">{ico("check")}Ready</span>'
        elif d["exists"]:
            status = f'<span class="pill pill-warn">{ico("clock")}Needs a refresh</span>'
        else:
            status = '<span class="pill pill-grey">Not made yet</span>'
        tiles.append(f'<div class="file{"" if d["exists"] else " off"}"><span class="t" style="--tc:{colours.get(d["type"], "var(--faint)")}">'
                     f'{tl.get(d["type"], "LINK")}</span><div class="n"><b>{esc(d["label"])}</b><span>{esc(d["note"])}</span></div>{status}</div>')
    ready = sum(1 for d in rows if d["exists"] and not d["stale"])
    if rows and ready == len(rows):
        title, sub = "Everything is ready", "Each one is at the top of the project folder, and opens from the Demo Studio."
    elif ready:
        title, sub = f"{ready} of {len(rows)} ready", "Each one is at the top of the project folder, and opens from the Demo Studio."
    else:
        title, sub = "Your files, as they are made", "Each one appears here, and in the Demo Studio, the moment it is ready."
    return ("Handover", title, sub, f'<div class="files">{"".join(tiles)}</div>', "handover")


def k_stage(m: dict, stage_id: str | None, facts: list[str], title: str | None) -> tuple:
    stages = {s["id"]: s for s in m["stages"]}
    if stage_id and stage_id not in stages:
        raise SystemExit(f"Unknown stage '{stage_id}'. Stages: {', '.join(stages)}")
    s = stages.get(stage_id) if stage_id else None
    if s is None:
        done = [x for x in m["stages"] if x["status"] == "done" and x["updatedAt"]]
        s = max(done, key=lambda x: (x["updatedAt"].timestamp(), x["index"])) if done else (m["current"] or m["stages"][0])
    word = {"done": "done", "doing": "under way", "blocked": "waiting on you", "skipped": "not chosen", "todo": "next"}[s["status"]]
    facts = [L.clean(f) for f in facts if L.clean(f)][:3]
    if not facts:
        facts = [x for x in (s["note"], ) if x]
        nxt = next((x for x in m["stages"] if x["index"] > s["index"] and x["status"] not in ("done", "skipped")), None)
        if nxt:
            facts.append(f"Next: {nxt['label']}. {L.NEXT_TEXT.get(nxt['id'], '')}".strip())
        if not facts:
            facts = [L.STAGE_MAKES.get(s["id"], s["label"])]
    items = "".join(f'<li data-n="{i}">{esc(f)}</li>' for i, f in enumerate(facts, 1))
    if s["status"] == "todo":
        is_next = bool(m["current"] and m["current"]["id"] == s["id"])
        head = title or (f"Next: {s['label']}" if is_next else f"Coming up: {s['label']}")
    else:
        head = title or f"{s['label']} {word}"
    when = L.fmt_when(s["updatedAt"]) if s["updatedAt"] and s["status"] != "todo" else ""
    medal = (f'<div class="medal"><small>Step</small><b>{s["index"]}</b><span>of {len(m["stages"])}</span>'
             f'<em>{esc(s["label"])}</em><i>{esc(L.STATUS_WORD.get(s["status"], ""))}{(", " + esc(when)) if when else ""}</i></div>')
    strip = []
    for x in m["stages"]:
        cls = x["status"] + (" focus" if x["id"] == s["id"] else "")
        strip.append(f'<span class="s {esc(cls)}"><i></i><small>{esc(x["label"])}</small></span>')
    main = (f'<div class="col" style="flex:1;gap:20px"><div class="row">'
            f'<ul class="facts">{items}</ul>{medal}</div><div class="strip">{"".join(strip)}</div></div>')
    return (f"Step {s['index']} of {len(m['stages'])}", L.clean(head), "", main, s["id"])


# ---------------------------------------------------------------- main

def build(kind: str, m: dict, tmp: Path, args) -> str:
    if kind == "palette":
        parts = k_palette(m)
    elif kind == "research":
        parts = k_research(m)
    elif kind == "expert":
        parts = k_expert(m)
    elif kind == "plan":
        parts = k_plan(m)
    elif kind == "blueprint":
        parts = k_blueprint(m)
    elif kind == "prototype":
        parts = k_prototype(m)
    elif kind == "brd":
        parts = k_brd(m, tmp)
    elif kind == "handover":
        parts = k_handover(m)
    else:
        parts = k_stage(m, args.stage, args.facts or [], args.title)
    kick, title, sub, main, focus = parts
    if args.title and kind != "stage":
        title = L.clean(args.title)
    return frame(m, kick, title, sub, main, focus, rail_on=kind != "stage")


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    ap = argparse.ArgumentParser(prog="card.py", description="Render a 1200 x 630 PNG summary card for the chat.")
    ap.add_argument("kind", choices=KINDS)
    ap.add_argument("--project", help="project root (default: found from the current folder)")
    ap.add_argument("--out", help="PNG to write (default .demo-builder/studio/cards/<kind>.png)")
    ap.add_argument("--stage", help="stage card: which stage (default: the one finished most recently)")
    ap.add_argument("--facts", nargs="+", help="stage card: up to three short facts, each in quotes")
    ap.add_argument("--title", help="replace the card's title")
    ap.add_argument("--scale", type=float, default=1.5, help="device pixels per CSS pixel (default 1.5)")
    ap.add_argument("--keep-html", action="store_true", help="also write the card's HTML next to the PNG")
    ap.add_argument("--detach", action="store_true",
                    help="render in the background and return at once; prints the PNG path it will write")
    a = ap.parse_args(argv)
    if a.detach:
        return detach(a, sys.argv[1:] if argv is None else list(argv))
    if a.facts and len(a.facts) == 1 and "|" in a.facts[0]:
        a.facts = [f.strip() for f in a.facts[0].split("|")]
    root = Path(a.project).resolve() if a.project else dcstate.require_root()
    if not dcstate.state_path(root).is_file():
        raise SystemExit(f"Not a Demo Builder project: no .demo-builder/project.json in {root}.")
    m = L.gather(root)
    out = Path(a.out).resolve() if a.out else root / dcstate.STATE_DIR / "studio" / "cards" / f"{a.kind}.png"
    with tempfile.TemporaryDirectory(prefix="dc-card-") as d:
        tmp = Path(d)
        page = build(a.kind, m, tmp, a)
        if L.DASHES.search(page):
            raise SystemExit("Refusing to render: the card text contains an em or en dash.")
        html = tmp / "card.html"
        html.write_text(page, encoding="utf-8")
        if a.keep_html:
            out.parent.mkdir(parents=True, exist_ok=True)
            out.with_suffix(".html").write_text(page, encoding="utf-8")
        browser.screenshot(browser.file_url(html), out, W, H, scale=a.scale, budget_ms=6000)
    print(f"Card: {out}")
    print(f"  {a.kind}, {W} x {H} at {a.scale:g}x, {L.fmt_size(out.stat().st_size)}")
    for w in m["warnings"]:
        print(f"  Note: {w}")
    return 0


def detach(a, argv: list[str]) -> int:
    """Start this same card in a separate process and return at once (autopilot keeps building).
    Every detached card is kept, numbered, in .demo-builder/studio/cards/timeline/."""
    import subprocess
    import time
    root = Path(a.project).resolve() if a.project else dcstate.require_root()
    timeline = root / dcstate.STATE_DIR / "studio" / "cards" / "timeline"
    timeline.mkdir(parents=True, exist_ok=True)
    n = len(list(timeline.glob("*.png"))) + len(list(timeline.glob("*.pending"))) + 1
    label = a.stage or a.kind
    out = Path(a.out).resolve() if a.out else timeline / f"{n:02d}-{label}-{time.strftime('%H%M%S')}.png"
    rest = [x for x in argv if x != "--detach"]
    if not a.out:
        rest += ["--out", str(out)]
    if not a.project:
        rest += ["--project", str(root)]
    pending = out.with_suffix(".pending")
    pending.write_text("rendering\n", encoding="utf-8")
    log = open(out.with_suffix(".log"), "w", encoding="utf-8")
    kwargs = {"stdout": log, "stderr": subprocess.STDOUT, "stdin": subprocess.DEVNULL, "cwd": str(root)}
    if os.name == "nt":
        kwargs["creationflags"] = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    code = (f"import runpy,sys,pathlib;sys.argv={[str(Path(__file__).resolve())] + rest!r};"
            f"p=pathlib.Path({str(pending)!r})\n"
            f"try:\n runpy.run_path(sys.argv[0],run_name='__main__')\n"
            f"finally:\n p.unlink(missing_ok=True)")
    subprocess.Popen([sys.executable, "-c", code], **kwargs)
    print(f"Card (rendering in the background, ready in a few seconds): {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
