#!/usr/bin/env python
"""Build the Instant Expert page from 04_Demo/expert/expert.json (docs/DESIGN-v2.md section C).

  python _tools/expert/build_expert.py                 validate, then build the page, expert.md, summary.json
  python _tools/expert/build_expert.py --check-only    validate only (plain messages), build nothing
  python _tools/expert/build_expert.py --scenes        print the prototype's scenes (deep links to use)
  python _tools/expert/build_expert.py --shots         also save cover pictures to 04_Demo/expert/qa/
  python _tools/expert/build_expert.py --no-browser    do not open the prototype to read scene titles

Writes, when expert.json is valid:
  <Customer> <App> - Instant Expert.html   the deliverable (dcstate kind "instantExpert"), one offline file
  04_Demo/expert/expert.md                 the same content as sourced plain text, for the For PDX
                                           narration and the demo script to draw on
  04_Demo/expert/summary.json              counts and the readiness storage key, for the Demo Studio;
                                           the chat quiz's "readiness" and "quiz" keys are kept

Exit code 0 when built (warnings never fail), 1 when expert.json has errors.
"""
from __future__ import annotations

import argparse
import base64
import html
import io
import json
import math
import random
import re
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))   # the _tools folder
from common import dcstate, browser  # noqa: E402
from expert import expertlib as X  # noqa: E402

SECTIONS = [
    ("customer", "The customer", "The customer in 60 seconds"),
    ("industry", "The industry", "The industry in 5 minutes"),
    ("processes", "Core processes", "Core processes"),
    ("jargon", "Jargon decoder", "Jargon decoder"),
    ("measures", "Measures", "Measures that matter"),
    ("world", "Their world", "Their world"),
    ("insider", "Talk like an insider", "Talk like an insider"),
    ("bridge", "Demo bridge", "Demo bridge"),
    ("tough", "Tough questions", "Tough questions and objections"),
    ("quiz", "Self-test quiz", "Self-test quiz"),
    ("cheat", "Cheat sheet", "One-page cheat sheet"),
]

LANE_COLOURS = ["#051327", "#3F4F67", "#24507F", "#5E7290", "#1D3A5F", "#7D8CA3"]

I = {  # small inline icons, 24 x 24, drawn with the current colour
    "building": '<path d="M4 21V5l8-3 8 3v16M9 21v-4h6v4M8 8h2M14 8h2M8 12h2M14 12h2"/>',
    "scale": '<path d="M4 20h16M7 20V11M12 20V5M17 20v-7"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "hand": '<path d="M3 12l5-5 4 2 4-2 5 5-7 7z"/><path d="M8 12l3 3M11 10l3 3"/>',
    "play": '<path d="M7 5l12 7-12 7z" fill="currentColor" stroke="none"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/>',
    "cards": '<rect x="3" y="6" width="14" height="14" rx="2"/><path d="M7 3h12a2 2 0 0 1 2 2v12"/>',
    "print": '<path d="M7 9V3h10v6M7 18H4v-8h16v8h-3M7 14h10v7H7z"/>',
    "check": '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    "cross": '<path d="M6 6l12 12M18 6L6 18"/>',
    "ask": '<path d="M9.2 9a3 3 0 1 1 4.3 2.7c-.9.5-1.5 1.2-1.5 2.3M12 18h.01"/>',
    "arrow": '<path d="M5 12h14M13 6l6 6-6 6"/>',
    "up": '<path d="M12 19V5M6 11l6-6 6 6"/>',
    "down": '<path d="M12 5v14M6 13l6 6 6-6"/>',
    "bolt": '<path d="M13 2L4 14h7l-1 8 9-12h-7z"/>',
    "signal": '<path d="M4 20l5-6 4 3 7-9M15 8h5v5"/>',
    "cal": '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
    "book": '<path d="M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2z"/><path d="M4 19V5"/>',
    "chev": '<path d="M6 9l6 6 6-6"/>',
    "doc": '<path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4M9 12h6M9 16h6"/>',
}


STEP_SEP = "  " + chr(0x203A) + "  "   # a single right-pointing angle
ELLIPSIS = chr(0x2026)


def icon(name: str, cls: str = "") -> str:
    c = f' class="{cls}"' if cls else ""
    return (f'<svg{c} viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
            f'stroke-linejoin="round" aria-hidden="true" focusable="false">{I[name]}</svg>')


def e(s) -> str:
    return html.escape(str(s if s is not None else ""), quote=True)


# ------------------------------------------------------------------ text measuring for SVG labels

_W = {}
for _c in "ijl.,:;'!|":
    _W[_c] = 0.24
for _c in "ftrI()[]/ -":
    _W[_c] = 0.31
for _c in "mwMW%":
    _W[_c] = 0.86
for _c in "ABCDEFGHJKLNOPQRSTUVXYZ&":
    _W[_c] = 0.68


def text_w(s: str, px: float, bold: bool = False) -> float:
    return sum(_W.get(c, 0.56) for c in s) * px * (1.07 if bold else 1.0)


def wrap(s: str, max_px: float, px: float, bold: bool = False, max_lines: int = 3) -> list[str]:
    words, lines, cur = (s or "").split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if text_w(t, px, bold) <= max_px or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        last = lines[-1]
        while last and text_w(last + ELLIPSIS, px, bold) > max_px:
            last = last[:-1]
        lines[-1] = last.rstrip() + ELLIPSIS
    return lines


def tspans(lines: list[str], x: float, y0: float, lh: float) -> str:
    return "".join(f'<tspan x="{x:.1f}" y="{y0 + i * lh:.1f}">{e(t)}</tspan>' for i, t in enumerate(lines))


def mix(c1: str, c2: str, t: float) -> str:
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02X}" for x, y in zip(a, b))


# ------------------------------------------------------------------ shared bits

class Ctx:
    def __init__(self, ex: dict, project: dict, root: Path, scenes: dict, proto_found: bool, proto_name: str):
        self.ex = ex
        self.project = project
        self.root = root
        self.sources = {s["id"]: s for s in ex.get("sources", []) if isinstance(s, dict) and s.get("id")}
        self.scenes = scenes            # scene_key -> title
        self.proto_found = proto_found
        self.proto_name = proto_name
        self.proto_href = quote(proto_name)
        self.app = project.get("appName") or project.get("project") or "the new app"

    def chips(self, item) -> str:
        if not isinstance(item, dict):
            return ""
        out = []
        for sid in item.get("sourceIds") or []:
            s = self.sources.get(sid)
            if s:
                out.append(f'<a class="src" href="#src-{e(sid)}" title="{e(s.get("publisher"))}: {e(s.get("title"))}">{e(sid)}</a>')
        rs = item.get("rangeSource")
        if rs and rs in self.sources and rs not in (item.get("sourceIds") or []):
            s = self.sources[rs]
            out.append(f'<a class="src" href="#src-{e(rs)}" title="{e(s.get("publisher"))}: {e(s.get("title"))}">{e(rs)}</a>')
        if item.get("illustrative") is True:
            note = item.get("note") or "Indicative only: not taken from a source"
            out.append(f'<span class="illus" title="{e(note)}">Illustrative</span>')
        return "".join(out)

    def scene_title(self, h: str) -> str:
        k = X.scene_key(h)
        t = self.scenes.get(k) or self.scenes.get(k[:2])
        if t:
            return t
        screen, scene, _ = k
        return f"{screen.capitalize()}" + (f": {scene}" if scene else "")

    def proto_btn(self, h: str | None, label: str = "See it in the prototype", titled: bool = True) -> str:
        if not h:
            return ""
        title = self.scene_title(h)
        if not self.proto_found:
            text = f"Planned: {e(title)}" if titled else "Planned scene"
            return (f'<span class="btn btn-line" aria-disabled="true" title="The prototype has not been built yet">'
                    f'{text}</span>')
        return (f'<a class="btn btn-red proto" target="dc-demo" href="{e(self.proto_href + h)}" '
                f'title="Opens {e(title)} in the prototype window">{icon("play")}<span>{e(label)}</span></a>')


def sec_head(n: int, sid: str, kicker: str, title: str, lede: str, time: str) -> str:
    return (f'<header class="sec-h"><span class="sec-n" aria-hidden="true">{n:02d}</span><div>'
            f'<p class="kicker">{e(kicker)}</p><h2 id="{sid}-h">{e(title)}</h2>'
            f'<p class="lede">{e(lede)}</p></div><span class="time">{e(time)}</span></header>')


def words_in(*objs) -> int:
    n = 0
    for o in objs:
        for _, s in X.walk_strings(o):
            n += len(s.split())
    return n


def read_time(*objs) -> str:
    mins = max(1, math.ceil(words_in(*objs) / 200))
    return f"{mins} min read"


# ------------------------------------------------------------------ 1. customer

def render_customer(c: Ctx) -> str:
    c60 = c.ex["customer60"]
    tiles = [("whatTheyDo", "What they do", "building"), ("scale", "Scale", "scale"),
             ("whyNow", "Why now", "clock"), ("wantFromUs", "What they want from us", "hand")]
    out = [f'<section class="sec" id="customer" aria-labelledby="customer-h">',
           sec_head(1, "customer", "60 seconds", "The customer in 60 seconds",
                    "Who they are, how big, why this is happening now, and what they want from PhoenixDX.",
                    read_time(c60)),
           f'<p class="quote">{e(c60["oneLiner"]["text"])}{c.chips(c60["oneLiner"])}</p><div class="tiles">']
    for key, label, ic in tiles:
        items = c60.get(key) or []
        if not items:
            continue
        lis = "".join(f'<li>{e(f["text"])}{c.chips(f)}</li>' for f in items)
        out.append(f'<div class="tile"><div class="tile-h"><span class="ico">{icon(ic)}</span><h3>{e(label)}</h3></div>'
                   f'<ul>{lis}</ul></div>')
    out.append("</div></section>")
    return "".join(out)


# ------------------------------------------------------------------ 2. industry

def value_chain_svg(stages: list[dict]) -> str:
    n = len(stages)
    W, H, d, gap = 1000.0, 104.0, 22.0, 6.0
    w = (W + (n - 1) * (d - gap)) / n
    out = [f'<svg class="vc-svg" viewBox="0 0 {W:.0f} {H:.0f}" role="group" aria-label="Value chain, {n} stages">']
    for i, s in enumerate(stages):
        x0 = i * (w + gap - d)
        x1 = x0 + w
        fill = mix("#051327", "#4E6282", i / max(1, n - 1))
        left_notch = f"L{x0 + d:.1f} {H / 2:.1f}" if i else ""
        if i == n - 1:
            path = f"M{x0:.1f} 0H{W - 12:.1f}Q{W:.1f} 0 {W:.1f} 12V{H - 12:.1f}Q{W:.1f} {H:.1f} {W - 12:.1f} {H:.1f}H{x0:.1f}{left_notch}Z"
            x1 = W
        else:
            path = f"M{x0:.1f} 0H{x1 - d:.1f}L{x1:.1f} {H / 2:.1f}L{x1 - d:.1f} {H:.1f}H{x0:.1f}{left_notch}Z"
        if i == 0:
            path = path.replace(f"M{x0:.1f} 0", f"M{x0 + 12:.1f} 0", 1).replace(
                f"H{x0:.1f}Z", f"H{x0 + 12:.1f}Q{x0:.1f} {H:.1f} {x0:.1f} {H - 12:.1f}V12Q{x0:.1f} 0 {x0 + 12:.1f} 0Z")
        cx = (x0 + (d if i else 0) + (x1 - (d if i < n - 1 else 0))) / 2
        lines = wrap(s["name"], w - d * 1.6 - 10, 16, True, 2)
        y0 = H / 2 + 6 - (len(lines) - 1) * 9.5 + 8
        out.append(f'<g class="stage" data-vc="{e(s["id"])}" tabindex="0" role="button" '
                   f'aria-label="Stage {i + 1}: {e(s["name"])}"><title>{e(s["name"])}</title>'
                   f'<path d="{path}" fill="{fill}"/>'
                   f'<text x="{cx:.1f}" y="{y0 - 22:.1f}" text-anchor="middle" fill="#9FB3D1" font-size="12" '
                   f'font-weight="700" letter-spacing="1.5">{i + 1:02d}</text>'
                   f'<text text-anchor="middle" fill="#fff" font-size="16" font-weight="700">{tspans(lines, cx, y0, 19)}</text></g>')
    out.append("</svg>")
    return "".join(out)


def render_industry(c: Ctx) -> str:
    ind = c.ex["industry"]
    out = [f'<section class="sec" id="industry" aria-labelledby="industry-h">',
           sec_head(2, "industry", "5 minutes", f"The industry in 5 minutes: {ind['name']}",
                    "How the industry makes money, how work flows through it, and what is pushing on it right now.",
                    read_time(ind)),
           f'<p class="lead">{e(ind["summary"]["text"])}{c.chips(ind["summary"])}</p>',
           '<h3>How it makes money</h3><div class="money">']
    for i, m in enumerate(ind["makesMoney"]):
        out.append(f'<div class="money-c"><span class="k">{i + 1}</span><div>{e(m["text"])}{c.chips(m)}</div></div>')
    out.append('</div><h3>The value chain</h3><p class="muted">Click a stage to highlight it.</p>')
    vc = ind["valueChain"]
    out.append(value_chain_svg(vc))
    cols = len(vc) if len(vc) <= 6 else 4
    out.append(f'<div class="vc-cards" style="grid-template-columns:repeat({cols},minmax(0,1fr))">')
    for i, s in enumerate(vc):
        watch = f'<div class="watch"><b>Watch for:</b> {e(s["watch"])}</div>' if s.get("watch") else ""
        out.append(f'<div class="vc-card" data-vc="{e(s["id"])}"><div class="vn"><i>{i + 1}</i>{e(s["name"])}</div>'
                   f'{e(s["what"])}{c.chips(s)}{watch}</div>')
    out.append('</div><h3>Forces pushing on it</h3><div class="grid3">')
    for f in ind["forces"]:
        out.append(f'<div class="card force"><h4>{icon("bolt")}{e(f["name"])}</h4><p>{e(f["effect"])}{c.chips(f)}</p></div>')
    out.append('</div><h3>Rules of the road</h3><div class="grid2">')
    for r in ind["regulation"]:
        badge = r.get("short") or "".join(w[0] for w in r["name"].split()[:3]).upper()
        out.append(f'<div class="card reg"><span class="badge">{e(badge)}</span><h4>{e(r["name"])}</h4>'
                   f'<p>{e(r["what"])}{c.chips(r)}</p><div class="forus"><b>In the demo:</b> {e(r["forUs"])}</div></div>')
    out.append('</div><h3>Trends</h3><div class="trends">')
    for hz, label in X.HORIZONS.items():
        items = [t for t in ind["trends"] if t.get("horizon") == hz]
        if not items:
            continue
        cards = "".join(f'<div class="card"><h4>{e(t["name"])}</h4><p>{e(t["what"])}{c.chips(t)}</p></div>' for t in items)
        out.append(f'<div class="trend-col {hz}"><h4><i></i>{e(label)}</h4>{cards}</div>')
    out.append("</div></section>")
    return "".join(out)


# ------------------------------------------------------------------ 3. processes

def swimlane_svg(c: Ctx, p: dict) -> str:
    lanes, steps = p["lanes"], p["steps"]
    n = len(steps)
    LABEL_W = 150.0
    COL_W = 168.0 if n <= 6 else 150.0
    BOX_W, BOX_H, LANE_H, TOP = COL_W - 30, 76.0, 112.0, 14.0
    W = LABEL_W + n * COL_W + 10
    H = TOP + len(lanes) * LANE_H + 10
    lane_ix = {ln["id"]: i for i, ln in enumerate(lanes)}
    col = {ln["id"]: LANE_COLOURS[i % len(LANE_COLOURS)] for i, ln in enumerate(lanes)}
    pid = e(p["id"])
    out = [f'<svg class="lane-svg" data-proc="{pid}" viewBox="0 0 {W:.0f} {H:.0f}" role="group" '
           f'aria-label="{e(p["name"])}: {n} steps across {len(lanes)} lanes. Choose a step for detail.">',
           f'<defs><marker id="ah-{pid}" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="7" markerHeight="7" '
           f'orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="#8D9BB0"/></marker></defs>']
    for i, ln in enumerate(lanes):
        y = TOP + i * LANE_H
        out.append(f'<rect x="0" y="{y:.1f}" width="{W:.0f}" height="{LANE_H:.0f}" fill="{"#F7F9FC" if i % 2 == 0 else "#FFFFFF"}"/>')
        if i:
            out.append(f'<path d="M0 {y:.1f}H{W:.0f}" stroke="#E1E6EE" stroke-dasharray="4 4"/>')
        out.append(f'<rect x="0" y="{y + 10:.1f}" width="4" height="{LANE_H - 20:.0f}" rx="2" fill="{col[ln["id"]]}"/>')
        lines = wrap(ln["name"], LABEL_W - 34, 13.5, True, 3)
        ly = y + LANE_H / 2 - (len(lines) - 1) * 8 + 5
        out.append(f'<text font-size="13.5" font-weight="700" fill="#22324D">{tspans(lines, 18, ly, 16)}</text>')
    out.append(f'<path d="M{LABEL_W - 8:.0f} {TOP:.0f}V{H - 10:.0f}" stroke="#E1E6EE"/>')
    pos = []
    for j, s in enumerate(steps):
        x = LABEL_W + j * COL_W + (COL_W - BOX_W) / 2
        y = TOP + lane_ix[s["actor"]] * LANE_H + (LANE_H - BOX_H) / 2
        pos.append((x, y))
    for j in range(n - 1):
        (x1, y1), (x2, y2) = pos[j], pos[j + 1]
        x1 += BOX_W
        y1 += BOX_H / 2
        y2 += BOX_H / 2
        if abs(y1 - y2) < 1:
            dpath = f"M{x1:.1f} {y1:.1f}H{x2 - 2:.1f}"
        else:
            mx = (x1 + x2) / 2
            r = min(10.0, abs(y2 - y1) / 2, (x2 - x1) / 4)
            sy = 1 if y2 > y1 else -1
            dpath = (f"M{x1:.1f} {y1:.1f}H{mx - r:.1f}Q{mx:.1f} {y1:.1f} {mx:.1f} {y1 + sy * r:.1f}"
                     f"V{y2 - sy * r:.1f}Q{mx:.1f} {y2:.1f} {mx + r:.1f} {y2:.1f}H{x2 - 2:.1f}")
        out.append(f'<path d="{dpath}" fill="none" stroke="#8D9BB0" stroke-width="1.8" marker-end="url(#ah-{pid})"/>')
    for j, s in enumerate(steps):
        x, y = pos[j]
        lane_name = lanes[lane_ix[s["actor"]]]["name"]
        bad = bool(s.get("whatGoesWrong"))
        sc = s.get("prototypeScene")
        lab = f"Step {j + 1}, {lane_name}: {s['name']}." + (" Something often goes wrong here." if bad else "") + \
              (" Shown in the prototype." if sc else "")
        lines = wrap(s["name"], BOX_W - 22, 13.5, True, 3)
        ty = y + BOX_H / 2 - (len(lines) - 1) * 8 + 5
        g = [f'<g class="step" data-step="{e(s["id"])}" tabindex="0" role="button" aria-label="{e(lab)}"><title>{e(s["name"])}</title>',
             f'<rect class="box" x="{x:.1f}" y="{y:.1f}" width="{BOX_W:.1f}" height="{BOX_H:.1f}" rx="12" fill="#fff" '
             f'stroke="#C3CDDB" stroke-width="1.5"/>',
             f'<circle cx="{x + 14:.1f}" cy="{y:.1f}" r="11" fill="{col[s["actor"]]}" stroke="#fff" stroke-width="2"/>',
             f'<text x="{x + 14:.1f}" y="{y + 4.2:.1f}" text-anchor="middle" font-size="11.5" font-weight="700" fill="#fff">{j + 1}</text>',
             f'<text text-anchor="middle" font-size="13.5" font-weight="700" fill="#051327">{tspans(lines, x + BOX_W / 2, ty, 16)}</text>']
        if bad:
            g.append(f'<circle cx="{x + BOX_W - 4:.1f}" cy="{y:.1f}" r="9.5" fill="#D81F26" stroke="#fff" stroke-width="2"/>'
                     f'<text x="{x + BOX_W - 4:.1f}" y="{y + 4.5:.1f}" text-anchor="middle" font-size="12.5" font-weight="700" fill="#fff">!</text>')
        if sc:
            cx, cy = x + BOX_W - 4, y + BOX_H
            g.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="9.5" fill="#051327" stroke="#fff" stroke-width="2"/>'
                     f'<path d="M{cx - 2.8:.1f} {cy - 4.2:.1f}L{cx + 4.4:.1f} {cy:.1f}L{cx - 2.8:.1f} {cy + 4.2:.1f}Z" fill="#fff"/>')
        g.append("</g>")
        out.append("".join(g))
    out.append("</svg>")
    return "".join(out)


def render_processes(c: Ctx) -> str:
    procs = c.ex["processes"]
    nsteps = sum(len(p["steps"]) for p in procs)
    out = [f'<section class="sec" id="processes" aria-labelledby="processes-h">',
           sec_head(3, "processes", "How the work flows", "Core processes",
                    "The few processes the whole business runs on. Each step shows what goes wrong, who feels it, "
                    "and where the prototype shows the fix.", f"{len(procs)} processes, {nsteps} steps"),
           '<div class="tabs" role="tablist" aria-label="Processes">']
    for i, p in enumerate(procs):
        out.append(f'<button class="tab" role="tab" id="tab-{e(p["id"])}" data-proc="{e(p["id"])}" '
                   f'aria-controls="panel-{e(p["id"])}" aria-selected="{"true" if i == 0 else "false"}" '
                   f'tabindex="{0 if i == 0 else -1}"><i>{i + 1}</i>{e(p["name"])} <small>{len(p["steps"])} steps</small></button>')
    out.append("</div>")
    for i, p in enumerate(procs):
        lane_name = {ln["id"]: ln["name"] for ln in p["lanes"]}
        lane_col = {ln["id"]: LANE_COLOURS[k % len(LANE_COLOURS)] for k, ln in enumerate(p["lanes"])}
        out.append(f'<div class="proc-panel" role="tabpanel" id="panel-{e(p["id"])}" data-proc="{e(p["id"])}" '
                   f'aria-labelledby="tab-{e(p["id"])}"{"" if i == 0 else " hidden"}>')
        out.append(f'<div class="proc-sum"><p>{e(p["summary"])}{c.chips(p)}</p>'
                   f'<span class="endpt"><b>Starts</b>{e(p["trigger"])}</span><span class="endpt-arrow">{icon("arrow")}</span>'
                   f'<span class="endpt"><b>Ends</b>{e(p["outcome"])}</span></div>')
        out.append('<div class="legend"><span><i class="lg-bad">!</i>Something often goes wrong here</span>'
                   '<span><i class="lg-play"></i>Shown in the prototype</span>'
                   '<span class="lg-hint">Choose a step to see the detail</span></div>')
        out.append(f'<div class="lane-wrap">{swimlane_svg(c, p)}</div>')
        out.append(f'<div class="step-detail" data-proc="{e(p["id"])}" aria-live="polite"></div>')
        out.append('<ol class="stepper">')
        for j, s in enumerate(p["steps"]):
            flags = ""
            if s.get("whatGoesWrong"):
                flags += '<i class="lg-bad flag" title="Something often goes wrong here">!</i>'
            if s.get("prototypeScene"):
                flags += '<i class="lg-play flag" title="Shown in the prototype"></i>'
            more = ""
            if s.get("whatGoesWrong"):
                more += f'<div class="sd-wrong"><b>What goes wrong:</b> {e(s["whatGoesWrong"])}</div>'
            if s.get("whoFeelsIt"):
                more += f'<p><b>Who feels it:</b> {e(s["whoFeelsIt"])}</p>'
            if s.get("prototypeScene"):
                more += c.proto_btn(s["prototypeScene"])
            if not more:
                more = '<p class="muted">This step usually runs smoothly.</p>'
            out.append(f'<li><span class="num" style="background:{lane_col[s["actor"]]}">{j + 1}</span>'
                       f'<button class="sbtn" aria-expanded="false">{flags}<span class="sname">{e(s["name"])}</span>'
                       f'<span class="sactor" style="background:{lane_col[s["actor"]]}">{e(lane_name[s["actor"]])}</span></button>'
                       f'<div class="more">{more}</div></li>')
        out.append("</ol></div>")
    out.append("</section>")
    return "".join(out)


# ------------------------------------------------------------------ 4. jargon

def render_jargon(c: Ctx) -> str:
    J = c.ex["jargon"]
    cats = []
    for j in J:
        k = j.get("category") or "Other"
        if k not in cats:
            cats.append(k)
    out = [f'<section class="sec" id="jargon" aria-labelledby="jargon-h">',
           sec_head(4, "jargon", "Sound like you belong", "Jargon decoder",
                    "The words you will hear in the room: what they mean, how to use them, and what not to mix them up "
                    "with. Then test yourself with the flashcards.", f"{len(J)} words"),
           '<div class="toolbar"><label class="search"><span class="sr">Search the words</span>'
           f'{icon("search")}<input id="jq" type="search" placeholder="Search {len(J)} words" autocomplete="off"></label>'
           f'<button class="btn btn-primary" id="flashBtn" aria-pressed="false">{icon("cards")}<span>Practise with flashcards</span></button>'
           '<span class="count" id="jcount" aria-live="polite"></span></div>']
    if len(cats) > 1:
        out.append('<div class="cats toolbar" role="group" aria-label="Filter by kind">'
                   '<button class="cat" data-cat="all" aria-pressed="true">All</button>' +
                   "".join(f'<button class="cat" data-cat="{e(k)}" aria-pressed="false">{e(k)}</button>' for k in cats) +
                   "</div>")
    out.append('<div id="jgrid"><div class="terms">')
    for i, j in enumerate(J):
        say = f'<span class="say" title="How to say it">say: {e(j["pronounce"])}</span>' if j.get("pronounce") else ""
        ntc = f'<p class="ntc"><b>Not to be confused with:</b> {e(j["notToConfuse"])}</p>' if j.get("notToConfuse") else ""
        cat = f'<span class="cat-l">{e(j["category"])}</span>' if j.get("category") else ""
        out.append(f'<article class="term" data-i="{i}"><span class="known-dot" title="You know this one"></span>{cat}'
                   f'<div class="term-h"><b>{e(j["term"])}</b>{say}</div><p>{e(j["plain"])}{c.chips(j)}</p>'
                   f'<p class="term-use">{e(j["sentence"])}</p>{ntc}</article>')
    out.append('</div><p class="empty" id="jempty" hidden>No words match. Clear the search to see them all.</p></div>')
    out.append('<div class="flash" id="flash"><div class="tally" aria-live="polite">'
               '<span><i style="background:var(--ok)"></i>Known <b id="tk">0</b></span>'
               '<span><i style="background:#D99A1E"></i>Still learning <b id="tl">0</b></span>'
               '<span><i style="background:var(--line2)"></i>Not seen <b id="tleft">0</b></span></div>'
               '<div class="tbar"><span class="k" id="tbk"></span><span class="l" id="tbl"></span></div>'
               '<div id="fbox"></div><div id="fctl"><div class="fctl">'
               '<button class="btn btn-learn" id="fLearn">Still learning <kbd>L</kbd></button>'
               '<button class="btn btn-line" id="fFlip">Flip <kbd>Space</kbd></button>'
               '<button class="btn btn-know" id="fKnow">I know it <kbd>K</kbd></button>'
               '<button class="btn btn-line" id="fShuffle">Shuffle <kbd>S</kbd></button></div>'
               '<p class="fkeys">Keys: Space flips, K or right arrow for known, L or left arrow for still learning, '
               'S shuffles, Esc goes back to the list.</p></div></div>')
    out.append("</section>")
    return "".join(out)


# ------------------------------------------------------------------ 5. measures

def render_measures(c: Ctx) -> str:
    K = c.ex["kpis"]
    out = [f'<section class="sec" id="measures" aria-labelledby="measures-h">',
           sec_head(5, "measures", "What they are judged on", "Measures that matter",
                    "The numbers their managers watch, what a typical range looks like, and how the prototype moves "
                    "each one.", read_time(K)),
           '<div class="kpis">']
    for k in K:
        better = ""
        if k.get("better"):
            better = (f'<span class="better">{icon("up" if k["better"] == "higher" else "down")}'
                      f'{"Higher is better" if k["better"] == "higher" else "Lower is better"}</span>')
        gauge = ""
        g = k.get("gauge")
        if g:
            span = float(g["max"] - g["min"])
            left = (g["low"] - g["min"]) / span * 100
            width = max(2.0, (g["high"] - g["low"]) / span * 100)
            unit = g.get("unit") or ""
            gauge = (f'<div class="gauge" role="img" aria-label="Typical range {g["low"]}{e(unit)} to {g["high"]}{e(unit)} '
                     f'on a scale of {g["min"]} to {g["max"]}"><span class="band" style="left:{left:.1f}%;width:{width:.1f}%">'
                     f'</span></div><div class="gauge-l"><span>{g["min"]}{e(unit)}</span><span>{g["max"]}{e(unit)}</span></div>')
        basis = {"sourceIds": k.get("sourceIds") or [], "rangeSource": k.get("rangeSource"),
                 "illustrative": k.get("illustrative"), "note": k.get("note") or
                 ("Typical range is indicative only, not taken from a source" if k.get("illustrative") else None)}
        scene = f'<div>{c.proto_btn(k["scene"], "Show it")}</div>' if k.get("scene") else ""
        out.append(f'<article class="kpi"><div class="kpi-h"><h4>{e(k["name"])}</h4>{better}</div>'
                   f'<div class="range{" long" if len(k["typicalRange"]) > 26 else ""}"><small>Typical range</small>'
                   f'{e(k["typicalRange"])}{c.chips(basis)}</div>{gauge}'
                   f'<p class="def">{e(k["definition"])}</p>'
                   f'<div class="moves"><b>How the prototype moves it</b>{e(k["howPrototypeMoves"])}{scene}</div></article>')
    out.append("</div></section>")
    return "".join(out)


# ------------------------------------------------------------------ 6. their world

def rect_edge(cx: float, cy: float, hw: float, hh: float, tx: float, ty: float) -> tuple[float, float]:
    """Point where the line from a rectangle's centre towards (tx, ty) leaves the rectangle."""
    dx, dy = tx - cx, ty - cy
    if dx == 0 and dy == 0:
        return cx, cy
    s = min(hw / abs(dx) if dx else 1e9, hh / abs(dy) if dy else 1e9)
    return cx + dx * s, cy + dy * s


SYS_TAGS = {"in": ("Feeds the app", "#EAF0F8", "#24507F"), "out": ("Fed by the app", "#EAF0F8", "#24507F"),
            "both": ("Both ways", "#EAF0F8", "#24507F"), "replace": ("Replaced by the app", "#FDECEC", "#A3141A"),
            "none": ("Alongside", "#F1F3F6", "#55647B")}


def systems_svg(c: Ctx, systems: list[dict]) -> str:
    W, H = 1100.0, 450.0
    hx, hy, hw, hh = W / 2, H / 2, 128.0, 46.0
    nw, nh = 118.0, 48.0
    n = len(systems)
    out = [f'<svg class="sys-svg" viewBox="0 0 {W:.0f} {H:.0f}" role="img" aria-label="Systems around {e(c.app)}: '
           f'{e(", ".join(s["name"] for s in systems))}">',
           '<defs><marker id="sa" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="8" markerHeight="8" '
           'orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="#3F4F67"/></marker></defs>']
    edges, boxes = [], []
    for k, s in enumerate(systems):
        ang = math.radians(-90 + 360 * k / max(1, n))
        nx, ny = hx + 395 * math.cos(ang), hy + 168 * math.sin(ang)
        p1 = rect_edge(nx, ny, nw + 5, nh + 5, hx, hy)
        p2 = rect_edge(hx, hy, hw + 7, hh + 7, nx, ny)
        d = s.get("direction")
        if d == "replace":
            style = ' stroke="#D81F26" stroke-dasharray="7 6"'
        elif d == "none":
            style = ' stroke="#8D9BB0" stroke-dasharray="3 5"'
        else:
            style = ' stroke="#3F4F67"'
        mk = {"in": ' marker-end="url(#sa)"', "out": ' marker-start="url(#sa)"',
              "both": ' marker-start="url(#sa)" marker-end="url(#sa)"'}.get(d, "")
        edges.append(f'<path d="M{p1[0]:.1f} {p1[1]:.1f}L{p2[0]:.1f} {p2[1]:.1f}" stroke-width="2" fill="none"{style}{mk}/>')
        tag, bg, fg = SYS_TAGS.get(d, SYS_TAGS["none"])
        tw = text_w(tag.upper(), 10, True) + 16 + len(tag) * 0.9
        top = ny - nh
        name = wrap(s["name"], 2 * nw - 24, 15, True, 1)
        role = wrap(s["role"], 2 * nw - 24, 12.5, False, 2)
        boxes.append(f'<g><title>{e(s["name"])}: {e(s["role"])}</title><rect x="{nx - nw:.1f}" y="{top:.1f}" '
                     f'width="{2 * nw:.0f}" height="{2 * nh:.0f}" rx="13" fill="#fff" stroke="#C3CDDB" stroke-width="1.5"/>'
                     f'<rect x="{nx - tw / 2:.1f}" y="{top + 9:.1f}" width="{tw:.1f}" height="18" rx="9" fill="{bg}"/>'
                     f'<text x="{nx:.1f}" y="{top + 21.8:.1f}" text-anchor="middle" font-size="10" font-weight="700" '
                     f'letter-spacing=".9" fill="{fg}">{e(tag.upper())}</text>'
                     f'<text text-anchor="middle" font-size="15" font-weight="700" fill="#051327">{tspans(name, nx, top + 47, 17)}</text>'
                     f'<text text-anchor="middle" font-size="12.5" fill="#55647B">{tspans(role, nx, top + 65, 15)}</text></g>')
    hub_name = wrap(c.app, 2 * hw - 24, 20, True, 1)
    out += edges + boxes
    out.append(f'<rect x="{hx - hw:.0f}" y="{hy - hh:.0f}" width="{2 * hw:.0f}" height="{2 * hh:.0f}" rx="16" fill="#051327"/>'
               f'<rect x="{hx - hw + 16:.0f}" y="{hy + hh - 4:.0f}" width="{2 * hw - 32:.0f}" height="4" fill="#D81F26"/>'
               f'<text text-anchor="middle" font-size="20" font-weight="700" fill="#fff">{tspans(hub_name, hx, hy + 2, 20)}</text>'
               f'<text x="{hx:.0f}" y="{hy + 23:.0f}" text-anchor="middle" font-size="11" fill="#B9C4D6" '
               f'letter-spacing="1.4">THE NEW APP</text>')
    out.append("</svg>")
    return "".join(out)


def render_world(c: Ctx) -> str:
    tw = c.ex["theirWorld"]
    items = [("news", n["date"], n["headline"], n.get("whyItMatters"), n) for n in tw.get("news") or []]
    items += [("fact", f["date"], f["text"], None, f) for f in tw.get("facts") or []]
    items.sort(key=lambda t: X.date_key(t[1]), reverse=True)
    out = [f'<section class="sec" id="world" aria-labelledby="world-h">',
           sec_head(6, "world", "Their world", "Their world",
                    "Public facts with dates, what their leaders are signalling, the systems around the new app, "
                    "and recent news.", read_time(tw)),
           '<div class="world"><div><h3 class="first">Timeline</h3><ol class="tl">']
    for kind, d, text, why, obj in items:
        why_html = f'<p class="tl-why">{e(why)}</p>' if why else ""
        out.append(f'<li class="{kind}"><span class="when">{e(X.fmt_date(d))}</span>'
                   f'<span class="kind">{"News" if kind == "news" else "Fact"}</span>'
                   f'<p class="what">{e(text)}{c.chips(obj)}</p>{why_html}</li>')
    out.append('</ol></div><div><h3 class="first">Strategy signals</h3>')
    for s in tw.get("strategySignals") or []:
        when = f' <span class="muted">({e(X.fmt_date(s["date"]))})</span>' if s.get("date") else ""
        out.append(f'<div class="signal">{icon("signal")}<div>{e(s["text"])}{when}{c.chips(s)}</div></div>')
    if not tw.get("strategySignals"):
        out.append('<p class="muted">No public strategy statements were found.</p>')
    out.append("</div></div>")
    systems = tw.get("systems") or []
    if systems:
        out.append(f'<h3 id="world-systems">Systems around {e(c.app)}</h3><div class="sys-wrap">{systems_svg(c, systems)}</div>'
                   '<ul class="sys-list">')
        names = {"in": "In", "out": "Out", "both": "Both ways", "replace": "Replaced", "none": "Alongside"}
        for s in systems:
            out.append(f'<li><span class="dir">{names.get(s.get("direction"), "")}</span><div><b>{e(s["name"])}</b><br>'
                       f'<span class="muted">{e(s["role"])}</span>{c.chips(s)}</div></li>')
        out.append("</ul>")
    out.append("</section>")
    return "".join(out)


# ------------------------------------------------------------------ 7. insider

def render_insider(c: Ctx) -> str:
    ins = c.ex["insider"]
    out = [f'<section class="sec" id="insider" aria-labelledby="insider-h">',
           sec_head(7, "insider", "Sound like one of them", "Talk like an insider",
                    "Phrases that land, phrases that give you away, and smart questions that show you know their world.",
                    read_time(ins)),
           '<div class="insider">',
           f'<div class="icol use"><h4><span>{icon("check")}</span>Say this</h4>']
    for u in ins["use"]:
        out.append(f'<div class="ph"><p class="s">{e(u["say"])}</p><p class="w">{e(u["why"])}</p></div>')
    out.append(f'</div><div class="icol avoid"><h4><span>{icon("cross")}</span>Not this</h4>')
    for a in ins["avoid"]:
        out.append(f'<div class="ph"><p class="s">{e(a["say"])}</p><p class="inst"><b>Instead:</b> {e(a["instead"])}</p>'
                   f'<p class="w">{e(a["why"])}</p></div>')
    out.append(f'</div><div class="icol ask"><h4><span>{icon("ask")}</span>Ask them</h4>')
    for q in ins["askThem"]:
        out.append(f'<div class="ph"><p class="s">{e(q["q"])}</p><p class="w">{e(q["why"])}</p></div>')
    out.append("</div></div></section>")
    return "".join(out)


# ------------------------------------------------------------------ 8. bridge

def render_bridge(c: Ctx) -> str:
    B = c.ex.get("bridge") or []
    out = [f'<section class="sec" id="bridge" aria-labelledby="bridge-h">',
           sec_head(8, "bridge", "Connect it to the demo", "Demo bridge",
                    "Each pain they feel, the step where it happens, the prototype scene that answers it, and the line "
                    "to say.", f"{len(B)} links" if B else "after the prototype")]
    if not B:
        out.append('<p class="nobridge">The demo bridge is added once the prototype exists, so every row opens a real '
                   'screen.</p></section>')
        return "".join(out)
    steps = {}
    for p in c.ex["processes"]:
        for j, s in enumerate(p["steps"]):
            steps[f'{p["id"]}.{s["id"]}'] = (p, j, s)
    arrow = f'<span class="barrow">{icon("arrow")}</span>'
    out.append('<div class="bridge-h"><span>Their pain</span><span></span><span>Where it happens</span><span></span>'
               '<span>Show them</span><span></span><span>Say</span></div>')
    for b in B:
        p, j, s = steps[b["processStep"]]
        out.append(f'<div class="brow"><div class="bcell pain"><span class="bl">Their pain</span>{e(b["pain"])}</div>{arrow}'
                   f'<div class="bcell step"><span class="bl">Where it happens</span><span class="pn">{e(p["name"])}</span>'
                   f'<b>Step {j + 1}: {e(s["name"])}</b></div>{arrow}'
                   f'<div class="bcell scene-btn"><span class="bl">Show them</span><span class="st">{e(c.scene_title(b["scene"]))}</span>'
                   f'{c.proto_btn(b["scene"], "Open it", titled=False)}</div>{arrow}'
                   f'<div class="bcell say"><span class="bl">Say</span>{e(b["say"])}</div></div>')
    out.append("</section>")
    return "".join(out)


# ------------------------------------------------------------------ 9. tough

def render_tough(c: Ctx) -> str:
    T = c.ex["tough"]
    out = [f'<section class="sec" id="tough" aria-labelledby="tough-h">',
           sec_head(9, "tough", "Be ready", "Tough questions and objections",
                    "Say your answer out loud first, then open it to compare.", f"{len(T)} questions"),
           '<div class="acc-tools"><p>Practise: answer before you look.</p>'
           '<button class="btn btn-line" id="accAll" aria-pressed="false">Open all answers</button></div>']
    for i, t in enumerate(T):
        tag = f'<span class="t">{e(t["tag"])}</span>' if t.get("tag") else ""
        out.append(f'<div class="acc"><h4><button class="q" aria-expanded="false" aria-controls="ans-{i}">'
                   f'<span class="qb">Q</span><span>{e(t["q"])}{tag}</span>{icon("chev", "chev")}</button></h4>'
                   f'<div class="a" id="ans-{i}"><span class="ab">Answer</span><br>{e(t["a"])}{c.chips(t)}</div></div>')
    out.append("</section>")
    return "".join(out)


# ------------------------------------------------------------------ 10. quiz

def render_quiz(c: Ctx) -> str:
    Q = c.ex["quiz"]
    return (f'<section class="sec" id="quiz" aria-labelledby="quiz-h">' +
            sec_head(10, "quiz", "Prove it", "Self-test quiz",
                     "Instant feedback on every answer. Your best score counts towards your readiness and stays on "
                     "this computer.", f"{len(Q)} questions") +
            '<div class="quiz" id="qbox" aria-live="polite"><noscript>The quiz needs JavaScript.</noscript></div></section>')


# ------------------------------------------------------------------ 11. cheat sheet

def render_cheat(c: Ctx, logo: bool, built: str) -> str:
    cs = c.ex["cheatSheet"]
    jmap = {j["term"].strip().lower(): j for j in c.ex["jargon"]}
    nums = "".join(f'<b>{e(n["value"])}</b><span>{e(n["label"])}{c.chips(n)}</span>' for n in cs.get("numbers") or [])
    words = "".join(
        f'<div><b>{e(jmap[w.strip().lower()]["term"])}</b>'
        f'{(" <i>(" + e(jmap[w.strip().lower()]["pronounce"]) + ")</i>") if 0 < len(jmap[w.strip().lower()].get("pronounce") or "") <= 16 else ""}: '
        f'{e(jmap[w.strip().lower()]["plain"])}</div>' for w in cs["words"])
    procs = "".join(f'<div><b>{e(p["name"])}{"" if p["name"].rstrip()[-1:] in "?!.:" else ":"}</b> '
                    f'{e(STEP_SEP.join(s["name"] for s in p["steps"]))}</div>' for p in c.ex["processes"])
    img = logo_html(logo, "logo-s")

    def ul(items):
        return "<ul>" + "".join(f"<li>{e(x)}</li>" for x in items) + "</ul>"
    num_block = f'<div class="cs-b"><h5>Numbers that matter</h5><div class="cs-num">{nums}</div></div>' if nums else ""
    return (f'<section class="sec" id="cheat" aria-labelledby="cheat-h">' +
            sec_head(11, "cheat", "Take it with you", "One-page cheat sheet",
                     "Everything above on one A4 page. Print it, or save it as a PDF, and read it in the lift.",
                     "1 page") +
            f'<div class="cheat-wrap"><div class="paper" id="sheet">'
            f'<div class="cs-top">{img}<span class="t">Cheat sheet: {e(c.ex["customer"])}</span>'
            f'<span class="i">Internal preparation, not for the customer</span></div>'
            f'<p class="cs-head">{e(cs["headline"])}</p>'
            f'<div class="cs-open"><b>Open with</b>{e(cs["openWith"])}</div>'
            f'<div class="cs-cols"><div style="display:grid;gap:11px">'
            f'<div class="cs-b"><h5>Remember</h5>{ul(cs["remember"])}</div>{num_block}'
            f'<div class="cs-b"><h5>Ask them</h5>{ul(cs["ask"])}</div>'
            f'<div class="cs-b"><h5>Avoid</h5>{ul(cs["avoid"])}</div></div>'
            f'<div class="cs-b"><h5>Words you will hear</h5><div class="cs-words">{words}</div></div></div>'
            f'<div class="cs-b cs-proc"><h5>The core processes</h5>{procs}</div>'
            f'<div class="cs-foot"><span>PhoenixDX internal. Prepared {e(built)} from {len(c.sources)} sources; '
            f'the full Instant Expert page has every source.</span><span>{e(c.ex["customer"])}</span></div>'
            f'</div><aside class="cheat-side"><button class="btn btn-primary" data-print>{icon("print")}'
            f'<span>Print the cheat sheet</span></button><p>Prints on one A4 page, nothing else from this page. '
            f'Choose "Save as PDF" in the print window to keep a copy.</p></aside></div></section>')


# ------------------------------------------------------------------ sources, hero, nav

def render_sources(c: Ctx) -> str:
    out = ['<section class="sec" id="sources" aria-labelledby="sources-h"><header class="sec-h">'
           f'<span class="sec-n src-ico" aria-hidden="true">{icon("book")}</span><div><p class="kicker">Where it comes from</p>'
           '<h2 id="sources-h">Sources</h2><p class="lede">Every fact above links here. Anything marked Illustrative is '
           'indicative and not taken from a source, so do not quote it as fact.</p></div></header><ol class="sources">']
    for s in c.ex["sources"]:
        if s.get("url"):
            title = f'<a href="{e(s["url"])}" target="_blank" rel="noopener noreferrer">{e(s["title"])}</a>'
            when = (", " + e(X.fmt_date(s.get("date")))) if s.get("date") else ""
            meta = f'{e(s["publisher"])}{when}. Accessed {e(X.fmt_date(s.get("accessed")))}.'
        else:
            title = f'<b>{e(s["title"])}</b>'
            when = (", " + e(X.fmt_date(s.get("date")))) if s.get("date") else ""
            meta = f'{e(s["publisher"])}. From the project files: {e(s.get("file"))}{when}.'
        out.append(f'<li id="src-{e(s["id"])}"><span class="sid">{e(s["id"])}</span><div>{title}'
                   f'<div class="meta">{meta}</div></div></li>')
    out.append("</ol></section>")
    return "".join(out)


def hero_net(seed: str) -> str:
    rnd = random.Random(seed)
    W, H = 1440, 440
    pts = [(rnd.uniform(0, W), rnd.uniform(0, H)) for _ in range(30)]
    pts = [(x, y) for x, y in pts if x > W * 0.42 or y < 60 or rnd.random() < 0.25]
    out = [f'<svg class="hero-net" viewBox="0 0 {W} {H}" preserveAspectRatio="xMidYMid slice" aria-hidden="true">']
    for i, (x1, y1) in enumerate(pts):
        for x2, y2 in pts[i + 1:]:
            d = math.hypot(x2 - x1, y2 - y1)
            if d < 210:
                mx, my = (x1 + x2) / 2 + (y2 - y1) * 0.18, (y1 + y2) / 2 - (x2 - x1) * 0.18
                out.append(f'<path d="M{x1:.0f} {y1:.0f}Q{mx:.0f} {my:.0f} {x2:.0f} {y2:.0f}" stroke="rgba(185,200,225,.16)" '
                           f'stroke-width="1.2" fill="none"/>')
    for k, (x, y) in enumerate(pts):
        red = k % 9 == 4
        out.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{3.2 if red else 2.4}" fill="{"#D81F26" if red else "rgba(210,222,240,.55)"}"/>')
    out.append("</svg>")
    return "".join(out)


def ring(size: int, stroke: float = 3.4) -> str:
    return (f'<svg class="ring" width="{size}" height="{size}" viewBox="0 0 36 36" aria-hidden="true">'
            f'<circle class="trk" cx="18" cy="18" r="15.9155" fill="none" stroke-width="{stroke}"/>'
            f'<circle class="val" cx="18" cy="18" r="15.9155" fill="none" stroke-width="{stroke}" stroke-linecap="round" '
            f'stroke-dasharray="100" stroke-dashoffset="100"/></svg>')


def render_hero(c: Ctx, stats: dict, built: str) -> str:
    ex, proj = c.ex, c.project
    ind = ex["industry"]["name"]
    ind_l = ind[0].lower() + ind[1:] if len(ind) > 1 and ind[1].islower() else ind
    facts, sourced = stats["facts"], stats["sourced"]
    share = round(100 * sourced / facts) if facts else 0
    chips = []
    if proj.get("demoDate"):
        chips.append(f'<span class="chip-d">{icon("cal")}Demo <b>{e(X.fmt_date(proj["demoDate"]))}</b> '
                     f'<span data-countdown="{e(proj["demoDate"])}"></span></span>')
    chips.append(f'<span class="chip-d">{icon("doc")}Researched {e(X.fmt_date(ex["preparedAt"]))}</span>')
    chips.append(f'<span class="chip-d">{icon("book")}{len(c.sources)} sources, {share}% of facts sourced</span>')
    if proj.get("audience"):
        chips.append(f'<span class="chip-d">In the room: {e(proj["audience"])}</span>')
    tiles = [("processes", len(ex["processes"]), "core processes"), ("jargon", len(ex["jargon"]), "words decoded"),
             ("measures", len(ex["kpis"]), "measures"), ("tough", len(ex["tough"]), "tough questions"),
             ("quiz", len(ex["quiz"]), "quiz questions")]
    stat_html = "".join(f'<a class="stat" href="#{sid}"><b>{n}</b><span>{e(lab)}</span></a>' for sid, n, lab in tiles)
    return (f'<section class="hero" aria-label="Introduction">{hero_net(ex["customer"])}<div class="hero-in"><div>'
            f'<span class="eyebrow"><i></i>Instant Expert for {e(ex["customer"])}</span>'
            f'<h1>Walk in sounding like you have spent years in {e(ind_l)}.</h1>'
            f'<p class="sub">{e(ex["customer60"]["oneLiner"]["text"])}</p>'
            f'<div class="chips">{"".join(chips)}</div><div class="stats">{stat_html}</div></div>'
            f'<aside class="ready-card" id="readyCard" aria-label="Your readiness"><h2>Your readiness</h2>'
            f'<p class="note">Read, practise the words, then prove it in the quiz.</p>'
            f'<div class="ready-top"><div class="ready-big">{ring(112, 3.2)}<div class="pct"><b class="js-ready">0%</b>'
            f'<small>ready</small></div></div><p class="ready-verdict" id="readyVerdict"></p></div>'
            f'<div class="ready-rows">'
            f'<div class="rrow"><span>Explored</span><span class="bar" id="rbExplored"><i></i></span><em></em></div>'
            f'<div class="rrow"><span>Words known</span><span class="bar" id="rbWords"><i></i></span><em></em></div>'
            f'<div class="rrow"><span>Quiz best</span><span class="bar" id="rbQuiz"><i></i></span><em></em></div></div>'
            f'<div class="ready-actions"><a class="btn btn-primary" href="#customer">Start reading</a>'
            f'<a class="btn btn-line" href="#jargon">Flashcards</a><a class="btn btn-line" href="#quiz">Take the quiz</a></div>'
            f'</aside></div></section>')


SMALL_BOOK = ('<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" '
              'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + I["book"] + '</svg>')


def render_nav() -> str:
    lis = "".join(f'<li><a href="#{sid}" data-sec="{sid}"><span class="n">{i + 1}</span>{e(short)}<span class="tick" '
                  f'aria-hidden="true"></span></a></li>' for i, (sid, short, _) in enumerate(SECTIONS))
    return (f'<nav class="secnav" aria-label="Sections"><h2>Your path</h2><ol>{lis}'
            f'<li><a href="#sources"><span class="n">{SMALL_BOOK}</span>Sources</a></li></ol>'
            f'<p class="nav-foot">A tick appears as you explore each section. Your progress stays on this computer.</p></nav>')


# ------------------------------------------------------------------ page assembly

def logo_css() -> str:
    """One CSS rule carrying the PhoenixDX logo (white on navy), so the page holds a single copy."""
    p = HERE.parent / "brd" / "assets" / "PhoenixDX_logo_negative.png"
    if not p.is_file():
        return ""
    try:
        from PIL import Image
        with Image.open(p) as im:
            im = im.convert("RGBA")
            ratio = f"{im.width}/{im.height}"
            h = 64
            im = im.resize((round(im.width * h / im.height), h), Image.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, "PNG", optimize=True)
            data = buf.getvalue()
    except Exception:  # Pillow missing or the image unreadable: use the file as it is
        data, ratio = p.read_bytes(), "1732/396"
    uri = "data:image/png;base64," + base64.b64encode(data).decode("ascii")
    return (f'.pdx-logo{{display:inline-block;flex:none;background:url("{uri}") left center/contain no-repeat;'
            f'aspect-ratio:{ratio};-webkit-print-color-adjust:exact;print-color-adjust:exact}}')


def logo_html(has_logo: bool, cls: str = "") -> str:
    if has_logo:
        return f'<span class="pdx-logo {cls}" role="img" aria-label="PhoenixDX"></span>'
    return '<span class="logo-text">PhoenixDX</span>'


def normalise_quiz(ex: dict) -> list[dict]:
    out = []
    for q in ex["quiz"]:
        a = q["answer"]
        idx = a if isinstance(a, int) else q["options"].index(a)
        out.append({"q": q["q"], "options": q["options"], "answer": idx, "why": q["why"]})
    return out


def page_data(c: Ctx) -> dict:
    procs = []
    for p in c.ex["processes"]:
        names = {ln["id"]: ln["name"] for ln in p["lanes"]}
        procs.append({"id": p["id"], "name": p["name"], "steps": [
            {"id": s["id"], "name": s["name"], "actorName": names[s["actor"]], "wrong": s.get("whatGoesWrong") or "",
             "who": s.get("whoFeelsIt") or "", "scene": s.get("prototypeScene") or "",
             "sceneTitle": c.scene_title(s["prototypeScene"]) if s.get("prototypeScene") else ""}
            for s in p["steps"]]})
    return {
        "storageKey": storage_key(c.project),
        "prototype": {"found": c.proto_found, "name": c.proto_name, "href": c.proto_href},
        "sections": [{"id": sid, "label": short} for sid, short, _ in SECTIONS],
        "processes": procs,
        "jargon": [{"term": j["term"], "plain": j["plain"], "sentence": j["sentence"],
                    "notToConfuse": j.get("notToConfuse") or "", "pronounce": j.get("pronounce") or "",
                    "category": j.get("category") or ""} for j in c.ex["jargon"]],
        "quiz": normalise_quiz(c.ex),
        "icons": {"play": icon("play")},
    }


def reqs_scene_titles(root: Path) -> dict:
    """Planned scene titles from the requirement register, used until the prototype can be read."""
    p = Path(root) / "02_Requirements" / "reqs.json"
    out: dict = {}
    try:
        reqs = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
    except ValueError:
        return out
    for r in reqs.get("requirements") or []:
        if isinstance(r, dict) and r.get("scene") and r.get("title"):
            k = X.scene_key(r["scene"])
            out.setdefault(k, r["title"])
            out.setdefault(k[:2], r["title"])
    return out


def storage_key(project: dict) -> str:
    return "dc-expert:v1:" + X.slug(f'{project.get("customer", "")} {project.get("appName") or project.get("project", "")}')


def build_html(c: Ctx, stats: dict) -> str:
    built = X.fmt_date(datetime.now().strftime("%Y-%m-%d"))
    lcss = logo_css()
    logo = bool(lcss)
    css = (HERE / "expert.css").read_text(encoding="utf-8") + "\n" + lcss
    js = (HERE / "expert.js").read_text(encoding="utf-8")
    data = json.dumps(page_data(c), ensure_ascii=False).replace("</", "<\\/")
    who = dcstate.deliverable_name(c.project, "instantExpert").rsplit(" - ", 1)[0]
    img = logo_html(logo, "logo")
    foot_img = logo_html(logo, "logo-s")
    body = [
        '<a class="skip" href="#main">Skip to the content</a>',
        f'<header class="appbar"><div class="appbar-in">{img}<span class="ab-div"></span>'
        f'<div class="ab-title"><b>Instant Expert</b><span>{e(who)}</span></div>'
        f'<span class="pill-internal"><i></i>Internal preparation, not for the customer</span>'
        f'<button class="ready-mini" id="readyMini">{ring(34, 4)}<span><b class="js-ready">0%</b> <small>ready</small></span></button>'
        f'<button class="btn-ghost" data-print title="Print the one-page cheat sheet">{icon("print")}<span class="lbl">Cheat sheet</span></button>'
        f'</div></header>',
        '<div class="band-internal" role="note">Internal preparation, not for the customer. Close this before you share your screen.</div>',
        render_hero(c, stats, built),
        f'<div class="layout">{render_nav()}<main id="main">',
        render_customer(c), render_industry(c), render_processes(c), render_jargon(c), render_measures(c),
        render_world(c), render_insider(c), render_bridge(c), render_tough(c), render_quiz(c),
        render_cheat(c, logo, built), render_sources(c),
        '</main></div>',
        f'<footer class="foot"><div class="foot-in">{foot_img}<span><b>Prepared by PhoenixDX.</b> '
        f'Internal preparation, not for the customer. Built {e(built)} from the research of '
        f'{e(X.fmt_date(c.ex["preparedAt"]))}.</span></div></footer>',
        f'<script type="application/json" id="dc-expert-data">{data}</script>',
        f'<script>\n{js}\n</script>',
    ]
    title = f'Instant Expert: {who}'
    return ("<!doctype html>\n<html lang=\"en-AU\">\n<head>\n<meta charset=\"utf-8\">\n"
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">\n"
            f"<title>{e(title)}</title>\n<meta name=\"dc-kind\" content=\"instantExpert\">\n"
            f"<meta name=\"dc-built\" content=\"{datetime.now().astimezone().isoformat(timespec='seconds')}\">\n"
            "<meta name=\"robots\" content=\"noindex\">\n<link rel=\"icon\" href=\"data:,\">\n"
            f"<style>\n{css}\n</style>\n</head>\n<body>\n" + "\n".join(body) + "\n</body>\n</html>\n")


# ------------------------------------------------------------------ expert.md

def md_cite(c: Ctx, item) -> str:
    if not isinstance(item, dict):
        return ""
    ids = list(item.get("sourceIds") or [])
    if item.get("rangeSource") and item["rangeSource"] not in ids:
        ids.append(item["rangeSource"])
    bits = [f"[{i}]" for i in ids]
    if item.get("illustrative") is True:
        bits.append("(illustrative)")
    return (" " + " ".join(bits)) if bits else ""


def build_md(c: Ctx) -> str:
    ex = c.ex
    who = dcstate.deliverable_name(c.project, "instantExpert").rsplit(" - ", 1)[0]
    L = [f"# Instant Expert: {who}", "",
         f"Internal preparation, not for the customer. Researched {X.fmt_date(ex['preparedAt'])}"
         f"{' from public sources and the customer' + chr(39) + 's files' if ex['research'] == 'web' else ' from the customer' + chr(39) + 's files and general knowledge (web research was off)'}. "
         "Citations like [S1] point to Sources at the end. Anything marked (illustrative) is indicative, not "
         "sourced: never quote it as fact.", ""]
    c60 = ex["customer60"]
    L += ["## 1. The customer in 60 seconds", "", c60["oneLiner"]["text"] + md_cite(c, c60["oneLiner"]), ""]
    for key, lab in (("whatTheyDo", "What they do"), ("scale", "Scale"), ("whyNow", "Why now"),
                     ("wantFromUs", "What they want from us")):
        if c60.get(key):
            L.append(f"{lab}:")
            L += [f"- {f['text']}{md_cite(c, f)}" for f in c60[key]]
            L.append("")
    ind = ex["industry"]
    L += [f"## 2. The industry in five minutes: {ind['name']}", "", ind["summary"]["text"] + md_cite(c, ind["summary"]), "",
          "How it makes money:"] + [f"- {m['text']}{md_cite(c, m)}" for m in ind["makesMoney"]] + ["", "The value chain, in order:"]
    L += [f"{i + 1}. {s['name']}: {s['what']}" + (f" Watch for: {s['watch']}" if s.get("watch") else "") + md_cite(c, s)
          for i, s in enumerate(ind["valueChain"])]
    L += ["", "Forces pushing on it:"] + [f"- {f['name']}: {f['effect']}{md_cite(c, f)}" for f in ind["forces"]]
    L += ["", "Rules that shape the work:"] + [f"- {r['name']}" + (f" ({r['short']})" if r.get("short") else "") +
                                               f": {r['what']} In the demo: {r['forUs']}{md_cite(c, r)}" for r in ind["regulation"]]
    L += ["", "Trends:"] + [f"- {t['name']} ({X.HORIZONS[t['horizon']].lower()}): {t['what']}{md_cite(c, t)}" for t in ind["trends"]]
    L += ["", "## 3. Core processes", ""]
    for p in ex["processes"]:
        lanes = {ln["id"]: ln["name"] for ln in p["lanes"]}
        L += [f"### {p['name']}", "", f"{p['summary']}{md_cite(c, p)} Starts when: {p['trigger']}. Ends when: {p['outcome']}.", ""]
        for j, s in enumerate(p["steps"]):
            line = f"{j + 1}. {s['name']} ({lanes[s['actor']]})."
            if s.get("whatGoesWrong"):
                line += f" What goes wrong: {s['whatGoesWrong']}"
            if s.get("whoFeelsIt"):
                line += f" Who feels it: {s['whoFeelsIt']}"
            if s.get("prototypeScene"):
                line += f" In the prototype: {c.scene_title(s['prototypeScene'])} ({s['prototypeScene']})"
            L.append(line + md_cite(c, s))
        L.append("")
    L += ["## 4. Words you will hear", ""]
    for j in ex["jargon"]:
        line = f"- **{j['term']}**" + (f" (say: {j['pronounce']})" if j.get("pronounce") else "") + f": {j['plain']}"
        line += f" Example: \"{j['sentence']}\""
        if j.get("notToConfuse"):
            line += f" Not to be confused with: {j['notToConfuse']}"
        L.append(line + md_cite(c, j))
    L += ["", "## 5. Measures that matter", ""]
    for k in ex["kpis"]:
        L.append(f"- **{k['name']}**: {k['definition']} Typical range: {k['typicalRange']}{md_cite(c, {'rangeSource': k.get('rangeSource'), 'illustrative': k.get('illustrative'), 'sourceIds': k.get('sourceIds')})}."
                 f" How the prototype moves it: {k['howPrototypeMoves']}")
    tw = ex["theirWorld"]
    L += ["", "## 6. Their world", "", "Facts:"] + [f"- {X.fmt_date(f['date'])}: {f['text']}{md_cite(c, f)}" for f in tw["facts"]]
    if tw.get("strategySignals"):
        L += ["", "Strategy signals:"] + [f"- {s['text']}{md_cite(c, s)}" for s in tw["strategySignals"]]
    if tw.get("systems"):
        L += ["", f"Systems around {c.app}:"] + [f"- {s['name']} ({s['direction']}): {s['role']}{md_cite(c, s)}" for s in tw["systems"]]
    if tw.get("news"):
        L += ["", "Recent news:"] + [f"- {X.fmt_date(n['date'])}: {n['headline']}. Why it matters: {n['whyItMatters']}{md_cite(c, n)}"
                                    for n in sorted(tw["news"], key=lambda n: X.date_key(n["date"]), reverse=True)]
    ins = ex["insider"]
    L += ["", "## 7. Talk like an insider", "", "Say:"] + [f"- \"{u['say']}\" ({u['why']})" for u in ins["use"]]
    L += ["", "Avoid:"] + [f"- \"{a['say']}\". Instead: \"{a['instead']}\" ({a['why']})" for a in ins["avoid"]]
    L += ["", "Ask them:"] + [f"- {q['q']} ({q['why']})" for q in ins["askThem"]]
    L += ["", "## 8. Demo bridge", ""]
    if ex.get("bridge"):
        steps = {f"{p['id']}.{s['id']}": (p, j, s) for p in ex["processes"] for j, s in enumerate(p["steps"])}
        for b in ex["bridge"]:
            p, j, s = steps[b["processStep"]]
            L.append(f"- Pain: {b['pain']} Where: {p['name']}, step {j + 1} ({s['name']}). Show: "
                     f"{c.scene_title(b['scene'])} ({b['scene']}). Say: \"{b['say']}\"")
    else:
        L.append("Added once the prototype exists.")
    L += ["", "## 9. Tough questions", ""]
    for t in ex["tough"]:
        L += [f"- Q: {t['q']}", f"  A: {t['a']}{md_cite(c, t)}"]
    L += ["", "## 10. Self-test quiz (with answers)", ""]
    for i, q in enumerate(normalise_quiz(ex)):
        L.append(f"{i + 1}. {q['q']} Answer: {q['options'][q['answer']]}. {q['why']}")
    cs = ex["cheatSheet"]
    L += ["", "## 11. Cheat sheet", "", cs["headline"], "", f"Open with: \"{cs['openWith']}\"", "", "Remember:"]
    L += [f"- {x}" for x in cs["remember"]]
    if cs.get("numbers"):
        L += ["", "Numbers:"] + [f"- {n['value']}: {n['label']}{md_cite(c, n)}" for n in cs["numbers"]]
    L += ["", "Ask:"] + [f"- {x}" for x in cs["ask"]] + ["", "Avoid:"] + [f"- {x}" for x in cs["avoid"]]
    L += ["", "## Pronunciation map (for the narrator)", "",
          "Terms the voice should say a particular way. `tts` is what to put in the briefing's pronounce map.", ""]
    pr = [j for j in ex["jargon"] if j.get("pronounce") or j.get("tts")]
    L += [f"- {j['term']}: say \"{j.get('pronounce') or j.get('tts')}\"" + (f"; tts \"{j['tts']}\"" if j.get("tts") else "")
          for j in pr] or ["- None needed."]
    L += ["", "## Sources", ""]
    for s in ex["sources"]:
        if s.get("url"):
            L.append(f"[{s['id']}] {s['title']}, {s['publisher']}" + (f", {X.fmt_date(s.get('date'))}" if s.get("date") else "") +
                     f". {s['url']} (accessed {X.fmt_date(s.get('accessed'))})")
        else:
            L.append(f"[{s['id']}] {s['title']}, {s['publisher']}. The customer's file: {s.get('file')}")
    return "\n".join(L) + "\n"


# ------------------------------------------------------------------ main

def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Build the Instant Expert page from 04_Demo/expert/expert.json.")
    ap.add_argument("--project", help="project folder (default: the one holding the current folder)")
    ap.add_argument("--json", help="expert.json to use (default: 04_Demo/expert/expert.json)")
    ap.add_argument("--check-only", action="store_true", help="validate only")
    ap.add_argument("--scenes", action="store_true", help="print the prototype's scenes and stop")
    ap.add_argument("--shots", action="store_true", help="also save cover pictures to 04_Demo/expert/qa/")
    ap.add_argument("--no-browser", action="store_true", help="do not open the prototype to read scene titles")
    ap.add_argument("--out", help="write the page here instead of the deliverable path (for tests)")
    a = ap.parse_args()
    root = Path(a.project).resolve() if a.project else dcstate.require_root()
    project = dcstate.normalise(dcstate.load(root))
    proto = X.prototype_file(root, project)

    if a.scenes:
        if not proto.is_file():
            print(f"There is no prototype yet ({proto.name}). Leave prototypeScene null and the bridge empty for now.")
            hs = X.reqs_scene_hashes(root)
            if hs:
                print("The requirement register plans these scenes:")
                for h in hs:
                    print(f"  {h}")
            return 0
        data, why = X.read_scenes(proto)
        if not data:
            print(f"Could not read the prototype's scenes: {why}.")
            return 1
        print(f"{len(data['scenes'])} scenes in {proto.name}:")
        for s in data["scenes"]:
            print(f"  {s.get('hash')}    {s.get('title')}    (as {s.get('role')})")
        return 0

    path = Path(a.json).resolve() if a.json else X.expert_path(root)
    ex = X.load_expert(path)
    probs, stats = X.validate(ex, project)
    for w in probs.warnings:
        print(f"note: {w}")
    if probs.errors:
        print(f"expert.json has {len(probs.errors)} problem(s) to fix before the page can be built:")
        for m in probs.errors:
            print(f"  - {m}")
        return 1
    print(f"expert.json is valid: {len(ex['processes'])} processes, {len(ex['jargon'])} words, {len(ex['kpis'])} measures, "
          f"{len(ex['quiz'])} quiz questions, {len(ex['sources'])} sources, {stats['sourced']} of {stats['facts']} facts sourced.")
    if a.check_only:
        return 0

    scenes: dict = {}
    if proto.is_file() and not a.no_browser:
        data, why = X.read_scenes(proto)
        if data:
            for s in data["scenes"]:
                k = X.scene_key(s.get("hash") or "")
                scenes[k] = s.get("title") or s.get("id")
                scenes.setdefault(k[:2], s.get("title") or s.get("id"))
        else:
            print(f"note: scene titles were not read from the prototype ({why}); links still work.")
    if not scenes:
        scenes = reqs_scene_titles(root)
    c = Ctx(ex, project, root, scenes, proto.is_file(), proto.name)
    page = build_html(c, stats)
    md = build_md(c)
    for label, text in (("the page", page), ("expert.md", md)):
        bad = X.DASHES.findall(text)
        if bad:
            print(f"Refusing to write: {label} would contain {len(bad)} em or en dash(es). Remove them from expert.json.")
            return 1
    out = Path(a.out).resolve() if a.out else dcstate.deliverable_path(root, project, "instantExpert")
    tmp = out.with_suffix(".tmp")
    tmp.write_text(page, encoding="utf-8", newline="\n")
    tmp.replace(out)
    edir = X.expert_dir(root)
    edir.mkdir(parents=True, exist_ok=True)
    (edir / "expert.md").write_text(md, encoding="utf-8", newline="\n")
    summary = {
        "builtAt": datetime.now().astimezone().isoformat(timespec="seconds"),
        "file": out.name, "storageKey": storage_key(project),
        "storageFields": {"readiness": "0 to 100", "quizBest": "0 to 100 or null", "visited": "section ids",
                          "known": "lower-case terms"},
        "counts": {"processes": len(ex["processes"]), "steps": sum(len(p["steps"]) for p in ex["processes"]),
                   "jargon": len(ex["jargon"]), "kpis": len(ex["kpis"]), "tough": len(ex["tough"]),
                   "quiz": len(ex["quiz"]), "bridge": len(ex.get("bridge") or []), "sources": len(ex["sources"]),
                   "facts": stats["facts"], "sourced": stats["sourced"]},
        "research": ex["research"], "preparedAt": ex["preparedAt"],
        "prototypeLinked": c.proto_found and bool(stats["hashes"]),
    }
    # The chat quiz (quiz-me) adds "readiness" and "quiz" to this file; a rebuild keeps them, so the
    # Studio and the handover still see the presenter's score (quiz.py status refreshes it).
    try:
        before = json.loads((edir / "summary.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        before = None
    if isinstance(before, dict):
        for key in ("readiness", "quiz"):
            if key in before:
                summary[key] = before[key]
    (edir / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    kb = out.stat().st_size / 1024
    print(f"Built {out.name} ({kb:.0f} KB), expert.md and summary.json.")
    print(f"Full path: {out}")
    if not c.proto_found and stats["hashes"]:
        print("note: the prototype is not built yet, so its links show as planned scenes.")
    if a.shots:
        qa = edir / "qa"
        for w, h, name in ((1440, 900, "cover-1440.png"), (375, 812, "cover-375.png")):
            browser.screenshot(browser.file_url(out), qa / name, width=w, height=h, scale=1.5 if w > 400 else 2)
            print(f"Picture: {qa / name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
