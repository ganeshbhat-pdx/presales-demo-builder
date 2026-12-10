"""Build the Solution Blueprint: one offline, internal page from 02_Requirements/blueprint.json.

    python _tools/blueprint/build_blueprint.py [--project ROOT] [--json FILE] [--out FILE]
    python _tools/blueprint/build_blueprint.py --check-only        validate, write nothing
    python _tools/blueprint/build_blueprint.py --seed [--target odc|o11|agentic|ai-first|other] [--force]
            write a starting blueprint.json from reqs.json, the palette (or the prototype's
            tokens), the motion tokens and a component inventory; never overwrites without --force.
            The target defaults to project.json's engagement (outsystems-odc odc, outsystems-o11 o11,
            outsystems-agentic agentic, ai-first ai-first, other other), else odc. The agentic and
            ai-first targets also get an agentDesign section to fill (agents, tools, data access,
            human checkpoints, model, evaluation), drawn as the agent design diagram.
    python _tools/blueprint/build_blueprint.py --shots [all]
            also save 02_Requirements/qa/blueprint-1440.png and blueprint-375.png ("all": every section)
    python _tools/blueprint/build_blueprint.py --open               also open the page in the default browser
    python _tools/blueprint/build_blueprint.py --classes            list the prototype's classes (for preview markup)
    python _tools/blueprint/build_blueprint.py --kinds              list the gallery kinds and their states
    python _tools/blueprint/build_blueprint.py --json-out           print a JSON summary as the last line

The page (deliverable kind solutionBlueprint, "<Customer> <App> - Solution Blueprint.html") is
PhoenixDX internal, marked "Internal: solution design": overview and platform fit, the design
system with live motion, the live component gallery (styled by the prototype's own CSS),
architecture, the agent design (agentic and AI-first engagements), screen to platform map,
integrations, data model, security and roles, build approach and sources. One self-contained HTML file: classic script, no CDN, no webfonts.
Exit 0 when built (or valid with --check-only), 1 when blueprint.json has errors.
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import re
import sys
import urllib.parse
from datetime import date, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))   # the _tools folder
sys.path.insert(0, str(HERE))
from common import dcstate  # noqa: E402
import blueprintlib as bl  # noqa: E402
import diagrams  # noqa: E402
import gallery  # noqa: E402
import protocss  # noqa: E402

E = gallery.esc
MOTION_TOKENS = [
    {"name": "Micro", "token": "--dur-micro", "ms": 160, "use": "Hover and press"},
    {"name": "Interface", "token": "--dur-ui", "ms": 240, "use": "Panels, toasts and tabs"},
    {"name": "Move", "token": "--dur-move", "ms": 420, "use": "Route changes and morphs"},
    {"name": "Story", "token": "--dur-story", "ms": 700, "use": "Story transitions"},
]
EASINGS = [
    {"name": "Enter", "token": "--ease-enter", "value": "cubic-bezier(.2,.7,.2,1)", "use": "Things arriving"},
    {"name": "Move", "token": "--ease-move", "value": "cubic-bezier(.4,0,.2,1)", "use": "Things moving or changing size"},
]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
SIZE_POINTS = {"S": 1, "M": 2, "L": 3}
CAT_LABEL = {"navigation": "Navigation", "data": "Records and lists", "status": "Status", "input": "Input",
             "feedback": "Feedback", "overlay": "Overlays", "chart": "Measures and charts", "ai": "AI and later",
             "layout": "Layout"}


def plural(n: int, word: str, many: str | None = None) -> str:
    return f"{n} {word if n == 1 else (many or word + 's')}"


def nice_date(s) -> str:
    try:
        d = datetime.strptime(str(s)[:10], "%Y-%m-%d").date()
    except Exception:
        return str(s or "")
    return f"{d.day:02d} {MONTHS[d.month - 1]} {d.year}"


def refs(ids) -> str:
    ids = [i for i in (ids or []) if i]
    return "".join(f'<a class="bp-ref" href="#src-{E(i)}" title="Source {E(i)}">{E(i)}</a>' for i in ids)


def ic(name: str, size: int = 16) -> str:
    p = gallery.FALLBACK_ICONS.get(name, gallery.FALLBACK_ICONS["info"])
    return (f'<svg class="bp-ic" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{p}</svg>')


# ------------------------------------------------------------------------------------------------ pieces
def logo_uri(tools: Path) -> str | None:
    for p in (tools / "brd" / "assets" / "PhoenixDX_logo_negative.png", tools / "studio" / "assets" / "pdx-logo-negative.png"):
        if p.is_file():
            try:
                from PIL import Image
                with Image.open(p) as im:
                    im = im.convert("RGBA")
                    if im.width > 560:
                        im = im.resize((560, round(im.height * 560 / im.width)), Image.LANCZOS)
                    buf = io.BytesIO()
                    im.save(buf, "PNG", optimize=True)
                    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
            except Exception:
                return "data:image/png;base64," + base64.b64encode(p.read_bytes()).decode()
    return None


def thumbs(root: Path, bp: dict, reqs: dict) -> dict:
    """screen id -> data URI of a small JPEG from 03_Prototype/qa (hashes.json and the matrix shots)."""
    qa = root / "03_Prototype" / "qa"
    out = {}
    hj = qa / "hashes.json"
    if not hj.is_file():
        return out
    try:
        rows = json.loads(hj.read_text(encoding="utf-8"))
    except Exception:
        return out
    screens = {s.get("screen") for s in bp.get("screenMap") or []}
    roles_of = {s.get("id"): s.get("roles") or [] for s in reqs.get("screens") or []}
    sizes = ["1440x900", "1366x768", "1920x1080", "2560x1440"]
    for scr in screens:
        cands = [r for r in rows if isinstance(r, dict) and r.get("screen") == scr]
        cands.sort(key=lambda r: (r.get("kind") not in ("screen", None), r.get("role") not in (roles_of.get(scr) or [None])[:1]))
        for r in cands:
            img = next((qa / "matrix" / s / f"{r.get('id')}.png" for s in sizes if (qa / "matrix" / s / f"{r.get('id')}.png").is_file()), None)
            if not img:
                continue
            try:
                from PIL import Image
                with Image.open(img) as im:
                    im = im.convert("RGB")
                    w = 560
                    im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
                    buf = io.BytesIO()
                    im.save(buf, "JPEG", quality=80, optimize=True)
                out[scr] = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
                break
            except Exception:
                continue
    return out


# ------------------------------------------------------------------------------------------------ sections
def sec_head(n: str, sid: str, title: str, lede: str, kicker: str) -> str:
    return (f'<header class="bp-sh"><div class="bp-sh-n" aria-hidden="true">{E(n)}</div><div>'
            f'<p class="bp-kicker">{E(kicker)}</p><h2 id="{sid}-h">{E(title)}</h2><p class="bp-lede">{lede}</p></div></header>')


def section_overview(bp, data, reqs, cnt) -> str:
    ov = bp.get("overview") or {}
    pl = bp.get("platform") or {}
    pname = bl.platform_name(bp)
    app = data.get("appName") or data.get("project")
    what = ov.get("what") or []
    whys = pl.get("why") or []
    fit = pl.get("fit") or []
    tally = {}
    for f in fit:
        tally[f.get("verdict")] = tally.get(f.get("verdict"), 0) + 1
    short = re.sub(r"\s*\([^)]*\)\s*$", "", pname) or pname
    mini = "".join(f'<li><i class="bp-dot bp-dot-{E(f.get("verdict"))}"></i><span>{E(bl.FIT_LABEL.get(f.get("area"), f.get("area")))}</span>'
                   f'<em>{E(bl.VERDICTS.get(f.get("verdict"), ""))}</em></li>' for f in sorted(fit, key=lambda f: bl.FIT_AREAS.index(f.get("area")) if f.get("area") in bl.FIT_AREAS else 9))
    fit_line = " ".join(f'<span class="bp-vd bp-vd-{E(k)}"><i></i>{tally[k]} {E(bl.VERDICTS[k].lower())}</span>'
                        for k in ("good", "workable", "risk", "open") if tally.get(k))
    why_li = "".join(
        f'<li>{E(w.get("text") if isinstance(w, dict) else w)}{refs(bl.source_ids_of(w)) if isinstance(w, dict) else ""}</li>' for w in whys[:4])
    what_li = "".join(f"<li>{E(w)}</li>" for w in what[:5])
    stats = [("component", "components", cnt["components"], plural(cnt["states"], "state")), ("screen", "screens", cnt["screens"], "mapped"),
             ("app", "apps", cnt["apps"], plural(cnt["libraries"], "library", "libraries")),
             ("entity", "entities", cnt["entities"], "in the data model"),
             ("integration", "integrations", cnt["integrations"], "with their systems"), ("role", "roles", cnt["roles"], "with their rights")]
    st_html = "".join(f'<div class="bp-stat"><b data-count="{v}">{v}</b><span>{E(one if v == 1 else many)}</span><small>{E(s)}</small></div>'
                      for one, many, v, s in stats)
    tgt = str(pl.get("target") or "").lower()
    chip = {"odc": "Recommended default", "o11": "Chosen in the plan", "agentic": "Chosen in the plan: AI agents",
            "ai-first": "Chosen in the plan: AI-first", "other": "Chosen in the plan"}.get(tgt, "")
    fit_rows = []
    for a in bl.FIT_AREAS:
        f = next((x for x in fit if x.get("area") == a), None)
        if not f:
            continue
        v = f.get("verdict")
        fit_rows.append(
            f'<div class="bp-fit bp-fit-{E(v)}"><div class="bp-fit-h"><b>{E(bl.FIT_LABEL[a])}</b>'
            f'<span class="bp-vd bp-vd-{E(v)}"><i></i>{E(bl.VERDICTS.get(v, v))}</span></div>'
            f'<p>{E(f.get("note"))}{refs(bl.source_ids_of(f))}</p></div>')
    alt_parts = []
    for a in pl.get("alternatives") or []:
        when = f'<p class="bp-alt-w"><span>When it would win</span>{E(a.get("when"))}</p>' if a.get("when") else ""
        alt_parts.append(f'<div class="bp-alt"><b>{E(a.get("name"))}</b><p>{E(a.get("why"))}</p>{when}</div>')
    alts = "".join(alt_parts)
    hero = f'''<section id="overview" class="bp-hero" aria-labelledby="overview-h">
  <div class="bp-hero-in">
    <p class="bp-eyebrow"><i></i>Solution blueprint, internal</p>
    <h1 id="overview-h">{E(app)} <span>on {E(short)}</span></h1>
    <p class="bp-hero-lede">{E(ov.get("summary"))}</p>
    <div class="bp-hero-grid">
      <div class="bp-hcard"><p class="bp-hk">{ic("box")}What we will build</p><ul>{what_li}</ul></div>
      <div class="bp-hcard"><p class="bp-hk">{ic("board")}On what</p><p class="bp-hplat">{E(pname)}</p>
        {f'<span class="bp-hchip">{E(chip)}</span>' if chip else ""}<ul class="bp-hmini">{mini}</ul>
        <a class="bp-hlink" href="#fit">See the fit, area by area {ic("arrow", 14)}</a></div>
      <div class="bp-hcard"><p class="bp-hk">{ic("check")}Why</p><ul>{why_li}</ul></div>
    </div>
    <div class="bp-stats">{st_html}</div>
  </div>
</section>'''
    fit_sec = f'''<section id="fit" class="bp-sec" aria-labelledby="fit-h">
  {sec_head("1", "fit", f"Fit for {data.get('customer')}", f"How {E(pname)} meets what this customer needs, area by area. Every verdict carries its source.", "On what, and why")}
  <div class="bp-fits">{"".join(fit_rows)}</div>
  {f'<h3 class="bp-h3">Alternatives we considered</h3><div class="bp-alts">{alts}</div>' if alts else ""}
</section>'''
    return hero, fit_sec


def section_design(bp, data, proto, cnt) -> str:
    ds = bp.get("designSystem") or {}
    tok = ds.get("tokens") or {}
    cols = tok.get("colour") or []
    font = tok.get("font") or {}
    stacks = {"ui": font.get("ui") or proto["tokens"].get("font") or "system-ui,sans-serif",
              "display": font.get("display") or proto["tokens"].get("font-display") or font.get("ui") or "system-ui,sans-serif",
              "head": font.get("head") or proto["tokens"].get("font-head") or font.get("display") or "Georgia,serif",
              "mono": font.get("mono") or proto["tokens"].get("mono") or "ui-monospace,monospace"}
    sw = []
    for i, c in enumerate(cols):
        v = c.get("value")
        on = "#FFFFFF" if protocss.contrast(v, "#FFFFFF") >= protocss.contrast(v, "#111111") else "#111111"
        r_w = protocss.contrast(v, "#FFFFFF")
        passes = "AA text" if r_w >= 4.5 else ("AA large and UI" if r_w >= 3 else "decor only")
        sw.append(f'<div class="bp-sw{" bp-sw-big" if i == 0 else ""}"><div class="bp-sw-c" style="background:{E(v)};color:{on}">'
                  f'<span>Aa</span><small>{E(v)}</small></div><div class="bp-sw-b"><b>{E(c.get("name"))}</b>'
                  f'<code>{E(c.get("token") or "")}</code><p>{E(c.get("use") or "")}</p>'
                  f'<span class="bp-cr">{r_w:.2f}:1 on white, {E(passes)}</span></div></div>')
    ts = []
    for t in ds.get("typeScale") or []:
        face = stacks.get(t.get("face") or "ui", stacks["ui"])
        size = float(t.get("size") or 15)
        lh = t.get("lineHeight") or 1.4
        wt = t.get("weight") or 400
        tr = "text-transform:uppercase;letter-spacing:.12em;" if t.get("upper") else ""
        sample = t.get("sample") or t.get("name")
        ts.append(f'<div class="bp-ty"><div class="bp-ty-m"><b>{E(t.get("name"))}</b><span>{size:g} px, {E(lh)} line, {E(wt)}</span>'
                  f'<small>{E(t.get("use") or "")}</small></div><div class="bp-ty-s" style="font-family:{E(face)};font-size:{size:g}px;'
                  f'line-height:{E(lh)};font-weight:{E(wt)};{tr}">{E(sample)}</div></div>')
    sp = "".join(f'<div class="bp-spc"><i style="width:{float(s.get("value") if isinstance(s, dict) else s):g}px"></i>'
                 f'<b>{E(s.get("name") if isinstance(s, dict) else "")}</b><span>{float(s.get("value") if isinstance(s, dict) else s):g} px</span>'
                 f'<small>{E(s.get("use") if isinstance(s, dict) else "")}</small></div>' for s in ds.get("spacing") or [])
    rd = "".join(f'<div class="bp-rad"><i style="border-radius:{min(float(r.get("value") or 0), 40):g}px"></i><b>{E(r.get("name"))}</b>'
                 f'<span>{float(r.get("value") or 0):g} px</span><small>{E(r.get("use") or "")}</small></div>' for r in ds.get("radii") or [])
    accent = (cols[0].get("value") if cols else None) or proto["tokens"].get("accent") or "#14305A"
    mot = tok.get("motion") or MOTION_TOKENS
    eas = tok.get("easing") or EASINGS
    mo = "".join(f'<div class="bp-mo"><div class="bp-mo-m"><b>{E(m.get("name"))}</b><code>{E(m.get("token") or "")}</code>'
                 f'<span>{E(m.get("ms"))} ms</span><small>{E(m.get("use") or "")}</small></div>'
                 f'<div class="bp-mo-t"><i class="bp-mo-dot" data-ms="{E(m.get("ms"))}" data-ease="{E(eas[0].get("value") if eas else "ease")}"></i></div></div>' for m in mot)
    ea = "".join(f'<div class="bp-ea"><svg viewBox="0 0 100 100" aria-hidden="true">{curve(e.get("value"))}</svg><div><b>{E(e.get("name"))}</b>'
                 f'<code>{E(e.get("value"))}</code><small>{E(e.get("use") or "")}</small></div></div>' for e in eas)
    pats = []
    for u in ds.get("uxPatterns") or []:
        where = ", ".join(u.get("where") or [])
        pats.append(f'<div class="bp-pat"><b>{E(u.get("name"))}</b><p>{E(u.get("why"))}</p>'
                    f'<div class="bp-pat-f">{f"<span>On: {E(where)}</span>" if where else ""}'
                    f'{"<span class=bp-illus>Illustrative</span>" if u.get("illustrative") else ""}{refs(bl.source_ids_of(u))}</div></div>')
    return f'''<section id="design" class="bp-sec" aria-labelledby="design-h">
  {sec_head("2", "design", "How we design it", "The customer's palette and type, our spacing, shapes and motion, and the patterns research found work best for this kind of app.", "Design system")}
  <h3 class="bp-h3">Colour</h3><div class="bp-sws">{"".join(sw)}</div>
  <div class="bp-two">
    <div><h3 class="bp-h3">Type</h3><div class="bp-tys">{"".join(ts)}</div></div>
    <div><h3 class="bp-h3">Spacing</h3><div class="bp-spcs">{sp}</div><h3 class="bp-h3">Corners</h3><div class="bp-rads">{rd}</div></div>
  </div>
  <div class="bp-motion" style="--cacc:{E(accent)}"><div class="bp-motion-h"><h3 class="bp-h3">Motion</h3>
    <button type="button" class="bp-btn" data-act="play-motion">{ic("arrow", 14)}Play the motion</button></div>
    <p class="bp-note">Nothing moves faster than 120 ms or slower than 900 ms, except number count-ups (900 to 1400 ms). Story beats hold for reading time: 2.5 s plus 230 ms a word, at most 14 s. Reduced motion is always respected.</p>
    <div class="bp-mos">{mo}</div>
    <div class="bp-mo-x"><div class="bp-eas">{ea}</div>
      <div class="bp-count"><span class="bp-count-n" data-to="{cnt['states']}">{cnt['states']}</span><small>States in the gallery, counted up in 1200 ms: numbers land, they never spin</small></div></div>
    <p class="bp-rm-note" hidden>Your system asks for reduced motion, so the demo shows where each thing ends rather than moving it.</p>
  </div>
  {f'<h3 class="bp-h3">UX patterns we will use</h3><div class="bp-pats">{"".join(pats)}</div>' if pats else ""}
</section>'''


def curve(value: str) -> str:
    m = re.findall(r"[-\d.]+", str(value or ""))
    try:
        x1, y1, x2, y2 = (float(v) for v in m[:4])
    except Exception:
        x1, y1, x2, y2 = .25, .1, .25, 1
    return (f'<path d="M6 94L94 6" class="bp-ea-g"/><path d="M6 94C{6 + 88 * x1:.1f} {94 - 88 * y1:.1f} {6 + 88 * x2:.1f} {94 - 88 * y2:.1f} 94 6" class="bp-ea-c"/>'
            f'<circle cx="6" cy="94" r="4"/><circle cx="94" cy="6" r="4"/>')


def section_gallery(bp, data, reqs, proto, ctx, drift_info) -> str:
    comps = bp.get("components") or []
    titles = {s.get("id"): s.get("title") for s in reqs.get("screens") or []}
    cats = {}
    for c in comps:
        cat = c.get("category") or gallery.KIND_CATEGORY.get(c.get("kind") or "custom", "layout")
        cats[cat] = cats.get(cat, 0) + 1
    chips = [f'<button type="button" class="bp-fchip" aria-pressed="true" data-f="all">All <b>{len(comps)}</b></button>']
    chips += [f'<button type="button" class="bp-fchip" aria-pressed="false" data-f="{E(k)}">{E(CAT_LABEL.get(k, k))} <b>{v}</b></button>'
              for k, v in sorted(cats.items(), key=lambda kv: gallery.CATEGORIES.index(kv[0]) if kv[0] in gallery.CATEGORIES else 99)]
    opts = "".join(f'<option value="{E(sid)}">{E(t)}</option>' for sid, t in titles.items())
    cards = []
    for c in comps:
        cat = c.get("category") or gallery.KIND_CATEGORY.get(c.get("kind") or "custom", "layout")
        size = gallery.tile_size(c)
        states = gallery.norm_states(c)
        tiles = []
        for k, st in enumerate(states):
            mk, how = gallery.render_state(c, st, ctx)
            rem = gallery.stage_rem(c, st["id"])
            if c.get("kind") == "schedule" and k > 0:
                rem = 44
            if rem:
                body = (f'<div class="bp-tile dcp bp-stage" data-rem="{rem:g}"><div class="bp-stage-in" style="width:{rem:g}rem">{mk}</div></div>')
            else:
                body = f'<div class="bp-tile dcp bp-tile-{E(size)}">{mk}</div>'
            wide = " bp-state-wide" if (rem and k == 0) else ""
            note = f'<span>{E(st.get("note"))}</span>' if st.get("note") else ""
            tiles.append(f'<figure class="bp-state{wide}"><figcaption><b>{E(st.get("label"))}</b>{note}'
                         f'<button type="button" class="bp-zoom" data-act="zoom" aria-label="See {E(c.get("name"))}, {E(st.get("label"))}, larger">{ic("search", 13)}</button></figcaption>{body}</figure>')
        used = " ".join(c.get("usedOn") or [])
        used_chips = "".join(f'<span class="bp-tag">{E(titles.get(s, s))}</span>' for s in c.get("usedOn") or [])
        pm = c.get("platformMapping") or {}
        miss = drift_info["missing"].get(c.get("id"))
        sup = any(x.startswith("bpx-") for st in states for x in gallery.classes_in(gallery.render_state(c, st, ctx)[0]))
        flags = ""
        if miss:
            flags += f'<p class="bp-drift-bad">{ic("warn", 14)}Not in the prototype CSS: {E(", ".join(miss))}</p>'
        if sup:
            flags += f'<p class="bp-drift-sup">{ic("info", 14)}The prototype has no style for this yet: drawn from its tokens. Add it to the prototype when a screen needs it.</p>'
        layout = {"appShell": "bp-states-shell", "schedule": "bp-states-sched"}.get(c.get("kind"), f"bp-states-{size}")
        cards.append(f'''<article class="bp-comp" id="cmp-{E(c.get("id"))}" data-cat="{E(cat)}" data-screens="{E(used)}">
  <header class="bp-comp-h"><div class="bp-comp-t"><h3>{E(c.get("name"))}</h3><p>{E(c.get("purpose"))}</p></div>
    <div class="bp-comp-x"><span class="bp-size bp-size-{E(c.get("size"))}" title="Relative size to build">{E(c.get("size"))}</span>
    <button type="button" class="bp-btn bp-btn-s" data-act="replay" aria-label="Replay {E(c.get("name"))}">{ic("undo", 13)}Replay</button></div></header>
  <div class="bp-comp-m"><div><span class="bp-k">Used on</span>{used_chips or '<span class="bp-tag">Every screen</span>'}</div>
    <div><span class="bp-k">Builds as</span><b class="bp-bb">{E(pm.get("buildingBlock"))}</b>{f'<small>{E(pm.get("notes"))}</small>' if pm.get("notes") else ""}</div></div>
  {flags}
  <div class="bp-states {layout}">{"".join(tiles)}</div>
</article>''')
    src = proto["path"].name if proto.get("path") else "none"
    if proto["kind"] == "prototype":
        prov = f'the prototype itself ({E(src)}{", version " + E(proto["version"]) if proto.get("version") else ""})'
    elif proto["kind"] == "starter":
        prov = "the prototype starter" + (" with the research palette" if proto.get("palette") else "")
    else:
        prov = "no prototype CSS found"
    nmiss = sum(len(v) for v in drift_info["missing"].values())
    badge = (f'<span class="bp-drift bp-drift-ok">{ic("ok", 14)}All {len(drift_info["used"]) - len(drift_info["supplements"])} classes found in its CSS</span>' if not nmiss
             else f'<span class="bp-drift bp-drift-no">{ic("warn", 14)}{nmiss} classes missing from its CSS</span>')
    return f'''<section id="components" class="bp-sec" aria-labelledby="components-h">
  {sec_head("3", "components", "What the components look like", f"Every component on {E(data.get('customer'))}'s screens, in every state, live. Each one is drawn by {prov}, so what you see here is exactly what the customer sees. Hover them, press Replay to see them arrive, and zoom any state.", "Live component gallery")}
  <div class="bp-gal-bar"><div class="bp-fchips" role="group" aria-label="Show components">{"".join(chips)}</div>
    <label class="bp-sel"><span>Screen</span><select data-act="screen"><option value="">Every screen</option>{opts}</select></label>{badge}</div>
  <p class="bp-empty-f" hidden>No component in that group is used on that screen.</p>
  <div class="bp-comps">{"".join(cards)}</div>
</section>'''


def section_architecture(bp, reqs) -> str:
    ar = bp.get("architecture") or {}
    wide = diagrams.architecture_svg(bp, reqs, tall=False, uid="arw")
    tall = diagrams.architecture_svg(bp, reqs, tall=True, uid="art")
    apps = "".join(f'<li><b>{E(a.get("name"))}</b> {E(diagrams._app_kind(a).lower())}: {E(a.get("purpose") or "")}</li>' for a in ar.get("apps") or [])
    libs = "".join(f'<li><b>{E(l.get("name"))}</b> library: {E(l.get("purpose") or "")}</li>' for l in ar.get("libraries") or [])
    return f'''<section id="architecture" class="bp-sec" aria-labelledby="architecture-h">
  {sec_head("4", "architecture", "How we build it", "Who uses what, the apps and shared libraries we build, the data each app owns, and every system it talks to.", "Architecture")}
  <figure class="bp-fig"><div class="bp-fig-wide">{wide}</div><div class="bp-fig-tall">{tall}</div>
    <figcaption>Arrows show which way data flows. Dashed boxes are shared libraries.</figcaption></figure>
  <ul class="bp-list bp-vh-list">{apps}{libs}</ul>
</section>'''


def section_agents(bp, data) -> str:
    """The agent design (DESIGN.md section 18), drawn for the agentic and AI-first targets: each agent's
    job, tools, data access, where a person checks its work, the model and how we know it works."""
    ad = bp.get("agentDesign") if isinstance(bp.get("agentDesign"), dict) else None
    agents = [a for a in (ad or {}).get("agents") or [] if isinstance(a, dict)]
    if not agents:
        return ""
    tgt = str((bp.get("platform") or {}).get("target") or "").lower()
    pname = bl.platform_name(bp)
    where = f"on {E(pname)}" if tgt != "ai-first" else "in this AI-first solution"
    wide = diagrams.agent_svg(bp, tall=False, uid="agw")
    tall = diagrams.agent_svg(bp, tall=True, uid="agt")
    names = {a.get("id"): a.get("name") for a in agents if a.get("id")}
    cards = []
    for a in agents:
        tools = [bl.norm_tool(t) for t in bl.norm_list(a.get("tools"))]
        tools_h = "".join(f'<span class="bp-tag bp-tag-i" title="{E(t["purpose"])}">{E(t["name"])}'
                          f'{(" (" + E(t["via"]) + ")") if t["via"] else ""}</span>' for t in tools if t["name"])
        data_ = [bl.norm_data(d) for d in bl.norm_list(a.get("dataAccess"))]
        data_h = "".join(f'<span class="bp-tag{" bp-tag-w" if "changes" in d["access"] else ""}">'
                         f'{E(d["access"].capitalize())}: {E(d["what"])}</span>' for d in data_ if d["what"])
        checks = [bl.norm_check(c) for c in bl.norm_list(a.get("humanCheckpoints"))]
        checks_h = "".join(f'<li>{(("<b>" + E(c["who"]) + "</b>: ") if c["who"] else "")}{E(c["when"])}</li>'
                           for c in checks if c["when"])
        hands = ", ".join(E(names.get(h, h)) for h in bl.norm_list(a.get("handsTo")))
        illus = '<span class="bp-illus">Illustrative</span>' if a.get("illustrative") else ""
        cards.append(f'''<article class="bp-agent"><header><span class="bp-agent-b">{ic("spark", 13)}AI agent</span><h3>{E(a.get("name"))}</h3>{illus}</header>
  <p>{E(a.get("job"))}{refs(bl.source_ids_of(a))}</p>
  <dl><dt>Tools it calls</dt><dd>{tools_h or '<span class="bp-none">None: it reads and answers</span>'}</dd>
  <dt>Data it sees</dt><dd>{data_h or '<span class="bp-none">No business data</span>'}</dd>
  <dt>Where a person checks</dt><dd>{f'<ul class="bp-checks">{checks_h}</ul>' if checks_h else '<span class="bp-none">No person check</span>'}</dd>
  <dt>Model</dt><dd>{E(a.get("model"))}</dd>
  <dt>How we know it works</dt><dd>{E(bl.eval_text(a.get("evaluation")))}</dd>
  {f"<dt>Hands over to</dt><dd>{hands}</dd>" if hands else ""}</dl></article>''')
    extra = []
    for key, title in (("orchestration", "How the agents work together"), ("retrieval", "What they know and where it comes from")):
        v = ad.get(key)
        if isinstance(v, str) and v.strip():
            extra.append(f'<div class="bp-agx"><h3 class="bp-h3">{E(title)}</h3><p>{E(v)}</p></div>')
    guards = [g for g in ad.get("guardrails") or [] if isinstance(g, str) and g.strip()]
    tick_ic = ic("check", 15)
    guard_items = "".join(f"<li>{tick_ic}<span>{E(g)}</span></li>" for g in guards)
    guard_h = f'<h3 class="bp-h3">Guardrails</h3><ul class="bp-guards">{guard_items}</ul>' if guards else ""
    summary = f'<p class="bp-agsum">{E(ad.get("summary"))}</p>' if ad.get("summary") else ""
    return f'''<section id="agents" class="bp-sec" aria-labelledby="agents-h">
  {sec_head("4", "agents", "Agent design", f"The AI agents we would build {where}: what each one does, the tools it calls, the data it can read or change, where a person checks its work, the model behind it and how we will know it works. Laid out against the PhoenixDX agentic maturity canvas.", "AI agents")}
  {summary}
  <figure class="bp-fig"><div class="bp-fig-wide">{wide}</div><div class="bp-fig-tall">{tall}</div>
    <figcaption>Amber marks the places a person checks the agent's work, and the data an agent can change. Arrows show what each agent calls.</figcaption></figure>
  <div class="bp-agents">{"".join(cards)}</div>
  {f'<div class="bp-two bp-two-m">{"".join(extra)}</div>' if extra else ""}
  {guard_h}
</section>'''


def section_screens(bp, reqs, shots) -> str:
    titles = {s.get("id"): s for s in reqs.get("screens") or []}
    rnames = {r.get("id"): r.get("name") for r in reqs.get("roles") or []}
    comp_names = {c.get("id"): c.get("name") for c in bp.get("components") or []}
    rows, cards = [], []
    for s in bp.get("screenMap") or []:
        sc = titles.get(s.get("screen")) or {}
        name = sc.get("title") or s.get("screen")
        roles = ", ".join(rnames.get(r, r) for r in sc.get("roles") or [])
        comps = "".join(f'<a class="bp-tag bp-tag-l" href="#cmp-{E(c)}">{E(comp_names.get(c, c))}</a>' for c in s.get("components") or [])
        bbs = "".join(f'<span class="bp-tag bp-tag-b">{E(b)}</span>' for b in s.get("buildingBlocks") or [])
        ents = "".join(f'<span class="bp-tag">{E(e)}</span>' for e in s.get("dataEntities") or [])
        ints = "".join(f'<span class="bp-tag bp-tag-i">{E(i)}</span>' for i in s.get("integrations") or [])
        img = shots.get(s.get("screen"))
        th = (f'<button type="button" class="bp-thumb" data-act="shot" aria-label="See the {E(name)} screen larger"><img src="{img}" alt="The {E(name)} screen in the prototype"></button>'
              if img else f'<div class="bp-thumb bp-thumb-none" aria-hidden="true">{ic("board", 20)}<span>Screenshot after the prototype is tested</span></div>')
        cx = f'<span class="bp-size bp-size-{E(s.get("complexity"))}">{E(s.get("complexity"))}</span>'
        note = f'<em>{E(s.get("notes"))}</em>' if s.get("notes") else ""
        none = '<span class="bp-none">None</span>'
        rows.append(f'<tr><td class="bp-c-scr">{th}<b>{E(name)}</b><small>{E(roles)}</small>{note}</td>'
                    f'<td>{comps}</td><td>{bbs}</td><td>{ents}</td><td>{ints or none}</td><td class="bp-c-x">{cx}</td></tr>')
        int_dd = f"<dt>Integrations</dt><dd>{ints}</dd>" if ints else ""
        cards.append(f'<article class="bp-scard"><div class="bp-scard-h">{th}<div><b>{E(name)}</b><small>{E(roles)}</small></div>{cx}</div>'
                     f'<dl><dt>Components</dt><dd>{comps}</dd><dt>Building blocks</dt><dd>{bbs}</dd><dt>Data</dt><dd>{ents}</dd>'
                     f'{int_dd}</dl></article>')
    return f'''<section id="screens" class="bp-sec" aria-labelledby="screens-h">
  {sec_head("5", "screens", "Screen by screen", f"Every prototype screen mapped to the components it is made of and the {E(bl.platform_name(bp))} building blocks, data and integrations behind it. Complexity is relative: S, M or L.", "Screen to platform map")}
  <div class="bp-table-w"><table class="bp-table"><thead><tr><th>Screen</th><th>Components</th><th>Building blocks</th><th>Data</th><th>Integrations</th><th>Size</th></tr></thead>
  <tbody>{"".join(rows)}</tbody></table></div>
  <div class="bp-scards">{"".join(cards)}</div>
</section>'''


def section_integrations(bp, reqs) -> str:
    ar = bp.get("architecture") or {}
    rint = {i.get("id"): i for i in reqs.get("integrations") or []}
    apps = {a.get("id"): a.get("name") for a in ar.get("apps") or []}
    first = (ar.get("apps") or [{}])[0].get("name") or "The app"
    used = {}
    titles = {s.get("id"): s.get("title") for s in reqs.get("screens") or []}
    for s in bp.get("screenMap") or []:
        for i in s.get("integrations") or []:
            used.setdefault(i, []).append(titles.get(s.get("screen"), s.get("screen")))
    cards = []
    for it in ar.get("integrations") or []:
        d = str(it.get("direction") or "").lower()
        app = apps.get(it.get("app")) or first
        pat = bl.PATTERNS.get(str(it.get("pattern") or "").lower(), it.get("pattern"))
        arrow = {"in": ("bp-fl-in", "into"), "out": ("bp-fl-out", "out of"), "both": ("bp-fl-both", "both ways")}.get(d, ("", ""))
        purpose = (rint.get(it.get("id")) or {}).get("purpose")
        flow = (f'<div class="bp-flow {arrow[0]}"><span class="bp-flow-a">{E(app)}</span><span class="bp-flow-l" aria-hidden="true"><i></i></span>'
                f'<span class="bp-flow-b">{E(it.get("system"))}</span></div>')
        cards.append(f'''<article class="bp-int"><header><span class="bp-int-id">{E(it.get("id"))}</span><h3>{E(it.get("system"))}</h3>
  <span class="bp-pat-b">{E(pat)}</span></header>{flow}
  <dl><dt>Why</dt><dd>{E(purpose or "")}</dd><dt>How often</dt><dd>{E(it.get("frequency") or "To confirm")}</dd>
  <dt>How we build it</dt><dd>{E(it.get("notes") or "")}{refs(bl.source_ids_of(it))}</dd>
  {f"<dt>Seen on</dt><dd>{E(', '.join(used[it.get('id')]))}</dd>" if used.get(it.get("id")) else ""}</dl></article>''')
    return f'''<section id="integrations" class="bp-sec" aria-labelledby="integrations-h">
  {sec_head("6", "integrations", "Their systems", "Each integration from the requirements: which way the data goes, the pattern we build it with, and how often it runs.", "Integrations")}
  <div class="bp-ints">{"".join(cards)}</div>
</section>'''


def section_data(bp) -> str:
    ar = bp.get("architecture") or {}
    wide = diagrams.entity_svg(bp, tall=False, uid="erw")
    tall = diagrams.entity_svg(bp, tall=True, uid="ert")
    apps = ar.get("apps") or []
    key = "".join(f'<span><i style="background:{diagrams.APP_COLOURS[i % len(diagrams.APP_COLOURS)]}"></i>{E(a.get("name"))}</span>' for i, a in enumerate(apps))
    notes = "".join(f'<li><b>{E(e.get("name"))}</b>: {E(e.get("notes"))}</li>' for e in ar.get("entities") or [] if e.get("notes"))
    return f'''<section id="data" class="bp-sec" aria-labelledby="data-h">
  {sec_head("7", "data", "The data model", "The entities behind the screens, their key fields, which app owns each one, and how they link. Lines run from the field that points to the entity it points at.", "Data")}
  <div class="bp-key">{key}</div>
  <figure class="bp-fig"><div class="bp-fig-wide">{wide}</div><div class="bp-fig-tall">{tall}</div></figure>
  {f'<ul class="bp-list bp-enotes">{notes}</ul>' if notes else ""}
</section>'''


def tick(on: bool) -> str:
    return ('<span class="bp-yes" aria-label="Yes">' + ic("ok", 15) + "</span>") if on else '<span class="bp-no" aria-label="No"></span>'


def section_security(bp, reqs) -> str:
    ar = bp.get("architecture") or {}
    rnames = {r.get("id"): r.get("name") for r in reqs.get("roles") or []}
    roles = ar.get("roles") or []
    caps = []
    for r in roles:
        for c in r.get("can") or []:
            if c not in caps:
                caps.append(c)
    head = "".join(f'<th scope="col">{E(rnames.get(r.get("id"), r.get("id")))}</th>' for r in roles)
    body = "".join(f'<tr><th scope="row">{E(c)}</th>' + "".join(f"<td>{tick(c in (r.get('can') or []))}</td>" for r in roles) + "</tr>" for c in caps)
    scr_rows = "".join(f'<tr><th scope="row">{E(s.get("title"))}</th>' + "".join(f"<td>{tick(r.get('id') in (s.get('roles') or []))}</td>" for r in roles) + "</tr>"
                       for s in reqs.get("screens") or [])
    cards = "".join(f'<article class="bp-rcard"><b>{E(rnames.get(r.get("id"), r.get("id")))}</b><ul>{"".join(f"<li>{E(c)}</li>" for c in r.get("can") or [])}</ul></article>' for r in roles)
    fit = {f.get("area"): f for f in (bp.get("platform") or {}).get("fit") or []}
    sec_fit = "".join(
        f'<div class="bp-fit bp-fit-{E(fit[a].get("verdict"))}"><div class="bp-fit-h"><b>{E(bl.FIT_LABEL[a])}</b><span class="bp-vd bp-vd-{E(fit[a].get("verdict"))}"><i></i>'
        f'{E(bl.VERDICTS.get(fit[a].get("verdict"), ""))}</span></div><p>{E(fit[a].get("note"))}{refs(bl.source_ids_of(fit[a]))}</p></div>'
        for a in ("identity", "dataResidency") if a in fit)
    nfr_rows = []
    for n in ar.get("nonFunctional") or []:
        nid = f'<span class="bp-id">{E(n.get("id"))}</span>' if n.get("id") else ""
        nfr_rows.append(f'<tr><td>{nid}{E(n.get("need"))}</td><td>{E(n.get("approach"))}{refs(bl.source_ids_of(n))}</td></tr>')
    nfr = "".join(nfr_rows)
    return f'''<section id="security" class="bp-sec" aria-labelledby="security-h">
  {sec_head("8", "security", "Security and roles", "Who can do what, which screens each role sees, how people sign in and where the data lives.", "Security")}
  <div class="bp-fits bp-fits-2">{sec_fit}</div>
  <div class="bp-two bp-two-m">
    <div><h3 class="bp-h3">What each role can do</h3><div class="bp-mx-w"><table class="bp-mx"><thead><tr><th></th>{head}</tr></thead><tbody>{body}</tbody></table></div>
      <div class="bp-rcards">{cards}</div></div>
    <div><h3 class="bp-h3">Screens each role sees</h3><div class="bp-mx-w bp-mx-keep"><table class="bp-mx"><thead><tr><th></th>{head}</tr></thead><tbody>{scr_rows}</tbody></table></div></div>
  </div>
  {f'<h3 class="bp-h3">Non-functional needs and how we meet them</h3><div class="bp-table-w bp-keep"><table class="bp-table bp-nfr"><thead><tr><th>Need</th><th>How</th></tr></thead><tbody>{nfr}</tbody></table></div>' if nfr else ""}
</section>'''


def section_build(bp, reqs) -> str:
    ba = bp.get("buildApproach") or {}
    rwp = {w.get("id"): w for w in reqs.get("workPackages") or []}
    reqs_by_wp = {}
    for r in reqs.get("requirements") or []:
        reqs_by_wp.setdefault(r.get("workPackage"), []).append(r)
    comp_names = {c.get("id"): c.get("name") for c in bp.get("components") or []}
    wps = [bl.norm_wp(w) for w in ba.get("workPackages") or []]
    total = sum(SIZE_POINTS.get((rwp.get(w.get("id")) or {}).get("size") or w.get("size") or "M", 2) for w in wps) or 1
    stack = []
    cards = []
    for i, w in enumerate(wps):
        rw = rwp.get(w.get("id")) or {}
        size = rw.get("size") or w.get("size") or "M"
        rs = reqs_by_wp.get(w.get("id"), [])
        phases = sorted({r.get("phase") for r in rs if r.get("phase") is not None})
        later = phases and min(phases) > 1
        pct = SIZE_POINTS.get(size, 2) / total * 100
        stack.append(f'<i class="bp-stk-{i % 6}{" bp-stk-later" if later else ""}" style="width:{pct:.2f}%" title="{E(w.get("id"))} {E(rw.get("name"))}: {E(size)}"><span>{E(w.get("id"))}</span><small>{E(rw.get("name") or "")}</small></i>')
        comps = "".join(f'<a class="bp-tag bp-tag-l" href="#cmp-{E(c)}">{E(comp_names.get(c, c))}</a>' for c in w.get("components") or [])
        cards.append(f'''<article class="bp-wp{" bp-wp-later" if later else ""}"><header><span class="bp-id">{E(w.get("id"))}</span><h3>{E(rw.get("name") or w.get("name"))}</h3>
  <span class="bp-size bp-size-{E(size)}">{E(size)}</span></header>
  <div class="bp-wp-bar"><i class="bp-stk-{i % 6}" style="width:{SIZE_POINTS.get(size, 2) / 3 * 100:.0f}%"></i></div>
  <p>{E(w.get("approach") or rw.get("notes") or "")}</p>
  <div class="bp-wp-f"><span>{len(rs)} requirement{"s" if len(rs) != 1 else ""}</span><span>{"Phase " + ", ".join(str(p) for p in phases) if phases else ""}</span>
  {'<span class="bp-later">Later phase</span>' if later else ""}</div>{f'<div class="bp-wp-c">{comps}</div>' if comps else ""}</article>''')
    acc_parts = []
    for a in ba.get("accelerators") or []:
        for_ = f'<small>For {E(a.get("for"))}</small>' if a.get("for") else ""
        acc_parts.append(f'<article class="bp-acc"><span class="bp-eval">To evaluate</span><b>{E(a.get("name"))}</b>'
                         f'<p>{E(a.get("what") or "")}</p>{for_}{refs(bl.source_ids_of(a))}</article>')
    accs = "".join(acc_parts)
    order = {"high": 0, "medium": 1, "low": 2}
    risks = "".join(f'<tr><td><span class="bp-lvl bp-lvl-{E(str(r.get("level")).lower())}">{E(str(r.get("level")).capitalize())}</span></td><td>{E(r.get("risk"))}</td><td>{E(r.get("mitigation"))}</td></tr>'
                    for r in sorted(ba.get("risks") or [], key=lambda r: order.get(str(r.get("level")).lower(), 3)))
    seq = ba.get("sequence") or []
    seq_parts = []
    for s in seq:
        nm = s.get("name") if isinstance(s, dict) else s
        wt = f'<span>{E(s.get("what"))}</span>' if isinstance(s, dict) and s.get("what") else ""
        seq_parts.append(f"<li><b>{E(nm)}</b>{wt}</li>")
    seq_html = "".join(seq_parts)
    return f'''<section id="build" class="bp-sec" aria-labelledby="build-h">
  {sec_head("9", "build", "Build approach", "The work packages from the requirements, sized only relative to each other (S, M or L), the PhoenixDX accelerators to evaluate, and the risks with how we handle them.", "How we build it")}
  <div class="bp-stk-w"><p class="bp-k">The work, relatively</p><div class="bp-stk" role="img" aria-label="Relative size of each work package">{"".join(stack)}</div>
    <p class="bp-note">Each block is one work package, its width relative to the others (S counts 1, M 2, L 3). Hatched blocks are later phases.</p></div>
  {f'<ol class="bp-seq">{seq_html}</ol>' if seq_html else ""}
  <div class="bp-wps">{"".join(cards)}</div>
  {f'<h3 class="bp-h3">PhoenixDX accelerators to evaluate</h3><div class="bp-accs">{accs}</div>' if accs else ""}
  {f'<h3 class="bp-h3">Risks and how we handle them</h3><div class="bp-table-w bp-keep"><table class="bp-table bp-risks"><thead><tr><th>Level</th><th>Risk</th><th>How we handle it</th></tr></thead><tbody>{risks}</tbody></table></div>' if risks else ""}
</section>'''


def section_sources(bp) -> str:
    uses = {}
    for p, v in bl.walk(bp):
        if isinstance(v, dict) and p != "$":
            for i in bl.source_ids_of(v):
                uses[i] = uses.get(i, 0) + 1
    lis = []
    for s in bp.get("sources") or []:
        link = (f'<a href="{E(s.get("url"))}" target="_blank" rel="noopener noreferrer">{E(s.get("title"))}</a>' if s.get("url")
                else f'<b>{E(s.get("title"))}</b>')
        meta = [x for x in [s.get("publisher"), (f'updated {nice_date(s.get("date"))}' if s.get("date") else ""),
                            (f'opened {nice_date(s.get("accessed"))}' if s.get("accessed") else ""), s.get("doc")] if x]
        lis.append(f'<li id="src-{E(s.get("id"))}"><span class="bp-src-id">{E(s.get("id"))}</span><div>{link}<small>{E(", ".join(meta))}</small></div>'
                   f'<span class="bp-src-n">cited {uses.get(s.get("id"), 0)}</span></li>')
    return f'''<section id="sources" class="bp-sec" aria-labelledby="sources-h">
  {sec_head("10", "sources", "Sources", "Every claim about the platform and the patterns points at one of these public sources, with the date it was read.", "Where it comes from")}
  <ol class="bp-srcs">{"".join(lis)}</ol>
</section>'''


NAV = [("overview", "Overview", "board"), ("fit", "Platform fit", "check"), ("design", "Design system", "spark"),
       ("components", "Components", "box"), ("architecture", "Architecture", "link"), ("screens", "Screens", "doc"),
       ("integrations", "Integrations", "arrow"), ("data", "Data model", "calendar"), ("security", "Security and roles", "user"),
       ("build", "Build approach", "chart"), ("sources", "Sources", "info")]
NAV_AGENTS = ("agents", "Agent design", "spark")


def nav_items(with_agents: bool) -> list:
    """The section list; the agent design follows the architecture when the blueprint has one."""
    if not with_agents:
        return list(NAV)
    i = [k for k, _t, _i in NAV].index("architecture") + 1
    return NAV[:i] + [NAV_AGENTS] + NAV[i:]


def render(root: Path, data: dict, bp: dict, reqs: dict, proto: dict, shots: dict, out_name: str) -> tuple[str, dict]:
    ctx = gallery.Ctx(proto["icons"], data.get("appName") or data.get("project"), data.get("customer"), proto["classes"])
    d = gallery.drift(bp.get("components") or [], ctx, proto["classes"])
    used = set(d["used"]) | {"app"}
    pcss, stats = protocss.scoped_css(proto["css"], used) if proto["css"] else ("", {})
    cnt = bl.counts(bp)
    hero, fit = section_overview(bp, data, reqs, cnt)
    agents = section_agents(bp, data)
    body = "".join([
        fit, section_design(bp, data, proto, cnt), section_gallery(bp, data, reqs, proto, ctx, d), section_architecture(bp, reqs),
        agents, section_screens(bp, reqs, shots), section_integrations(bp, reqs), section_data(bp), section_security(bp, reqs),
        section_build(bp, reqs), section_sources(bp)])
    # Section numbers run in page order, so the agent design (only for agentic and AI-first) slots in cleanly.
    num = iter(range(1, 100))
    body = re.sub(r'(<div class="bp-sh-n" aria-hidden="true">)\d+(</div>)', lambda mm: f"{mm.group(1)}{next(num)}{mm.group(2)}", body)
    nav = "".join(f'<li><a href="#{k}" data-nav="{k}">{ic(i, 15)}<span>{E(t)}</span></a></li>'
                  for k, t, i in nav_items(bool(agents)))
    logo = logo_uri(HERE.parent)
    app = data.get("appName") or data.get("project")
    built = nice_date(date.today().isoformat())
    tpl = (HERE / "blueprint.html").read_text(encoding="utf-8")
    css = (HERE / "blueprint.css").read_text(encoding="utf-8")
    js = (HERE / "blueprint.js").read_text(encoding="utf-8")
    logo_html = (f'<img class="bp-logo" src="{logo}" alt="PhoenixDX">' if logo else '<b class="bp-logo-t">PhoenixDX</b>')
    page = (tpl.replace("{{TITLE}}", E(f"{data.get('customer')} {app} Solution Blueprint (internal)"))
            .replace("{{DESC}}", E(f"Internal solution design for {app}, prepared by PhoenixDX. Not for the customer."))
            .replace("{{PROTO_CSS}}", pcss)
            .replace("{{CSS}}", css)
            .replace("{{LOGO}}", logo_html)
            .replace("{{APP}}", E(f"{data.get('customer')} {app}"))
            .replace("{{NAV}}", nav)
            .replace("{{HERO}}", hero)
            .replace("{{BODY}}", body)
            .replace("{{PREPARED}}", E(nice_date(bp.get("preparedAt")) or built))
            .replace("{{BUILT}}", E(built))
            .replace("{{RESEARCH}}", E("public web research" if bp.get("research") == "web" else "offline, from known sources"))
            .replace("{{JS}}", js))
    info = {"drift": d, "cssStats": stats, "counts": cnt, "bytes": len(page.encode("utf-8"))}
    return page, info


# ------------------------------------------------------------------------------------------------ seed
SEED_MAP = {
    "odc": {
        "appShell": ("Side menu layout from the theme, Submenu pattern for groups", "OutSystems UI layout; the menu block lists screens by role"),
        "roleSwitcher": ("Not built: a demo affordance", "Production signs in through the identity provider; end-user roles decide what shows"),
        "roleLens": ("Alert pattern driven by role checks", "Shown only where it helps a role understand its view"),
        "button": ("Button widget, Button Loading pattern", "OutSystems UI button styles from the theme"),
        "statusChip": ("Tag pattern", "Badge pattern for counts"),
        "card": ("Card and Card Sectioned patterns", ""),
        "list": ("List widget with List Item Content pattern", ""),
        "table": ("Table widget or OutSystems Data Grid for ODC", "Data Grid when people edit in place"),
        "notice": ("Alert pattern", ""),
        "toast": ("Notification pattern or a feedback message", "Undo is a client action that reverses the last change"),
        "dialog": ("Popup widget", ""),
        "emptyState": ("Blank Slate pattern", ""),
        "kpiTile": ("Card pattern with Counter pattern", "Values from aggregates over the entities"),
        "chart": ("Column Chart and Line Chart widgets", "Charts extensibility for styling"),
        "meter": ("Progress Bar pattern", ""),
        "progressRing": ("Progress Circle pattern", ""),
        "timeline": ("Timeline Item pattern", ""),
        "commandPalette": ("Search pattern in a Popup", "Keyboard shortcut needs a small JavaScript node"),
        "aiPreview": ("Tag pattern now; an agentic app later", "Later phase: consumed through its Call<AgentName> service action"),
        "form": ("Form widget with built-in validation, Input with Icon pattern", ""),
    },
    "o11": {
        "appShell": ("LayoutSideMenu from OutSystems UI, Submenu pattern", "Reactive web app module in the End-user layer"),
        "roleSwitcher": ("Not built: a demo affordance", "Production signs in through Users or an external IdP; roles decide what shows"),
        "roleLens": ("Alert pattern driven by Check<Role> functions", ""),
        "button": ("Button widget, Button Loading pattern", ""),
        "statusChip": ("Tag pattern", "Badge pattern for counts"),
        "card": ("Card and Card Sectioned patterns", ""),
        "list": ("List widget with List Item Content pattern", ""),
        "table": ("Table widget or OutSystems Data Grid", ""),
        "notice": ("Alert pattern", ""),
        "toast": ("Feedback message or Notification pattern", ""),
        "dialog": ("Popup widget", ""),
        "emptyState": ("Blank Slate pattern", ""),
        "kpiTile": ("Card pattern with Counter pattern", ""),
        "chart": ("OutSystems Charts", ""),
        "meter": ("Progress Bar pattern", ""),
        "progressRing": ("Progress Circle pattern", ""),
        "timeline": ("Timeline Item pattern", ""),
        "commandPalette": ("Search pattern in a Popup", ""),
        "aiPreview": ("Tag pattern now", "Later phase"),
        "form": ("Form widget with built-in validation", ""),
    },
}
_AGENTIC = dict(SEED_MAP["odc"])
_AGENTIC["aiPreview"] = ("AI agent app built in ODC, called through its service action",
                         "Model, tools and grounding set in the agent; a person approves before anything is sent (to confirm)")
SEED_MAP["agentic"] = _AGENTIC
SEED_MAP["ai-first"] = {
    "appShell": ("Web front end shell and navigation (framework to confirm)", "Signs in through the customer's identity provider"),
    "roleSwitcher": ("Not built: a demo affordance", "Production roles come from the identity provider"),
    "roleLens": ("Role-aware notice component", ""),
    "button": ("Button component from the design system", ""),
    "statusChip": ("Tag component", ""),
    "card": ("Card component", ""),
    "list": ("List component over the agent's results", ""),
    "table": ("Data table component", ""),
    "notice": ("Inline notice component", ""),
    "toast": ("Toast with undo", "Undo reverses the last change, including one an agent proposed"),
    "dialog": ("Dialog component", "Used for the person's approval of an agent's proposal"),
    "emptyState": ("Empty state component", ""),
    "kpiTile": ("Measure tile over the reporting store", ""),
    "chart": ("Chart component (library to confirm)", ""),
    "meter": ("Progress bar", ""),
    "progressRing": ("Progress ring", ""),
    "timeline": ("Timeline component", ""),
    "commandPalette": ("Command palette that can also ask an agent", ""),
    "aiPreview": ("Agent call through the orchestration layer, tools over MCP", "Every agent answer shows its sources and waits for approval where it changes data"),
    "form": ("Form with validation", ""),
}
AGENT_SEED = {"id": "agent1", "name": "", "job": "", "tools": [], "dataAccess": [], "humanCheckpoints": [],
              "model": "", "evaluation": ""}

SEED_KINDS = [
    ("appShell", "App frame and navigation", "navigation", "M"), ("roleSwitcher", "Person switcher (demo only)", "navigation", "S"),
    ("roleLens", "Role lens", "navigation", "S"), ("button", "Buttons", "input", "S"), ("statusChip", "Status chips", "status", "S"),
    ("card", "Card", "data", "S"), ("list", "Selectable list", "data", "M"), ("notice", "Notice", "feedback", "S"),
    ("toast", "Toast with undo", "feedback", "S"), ("dialog", "Confirm dialog", "overlay", "S"), ("emptyState", "Empty state", "feedback", "S"),
    ("kpiTile", "Measure tile", "chart", "S"), ("commandPalette", "Find anything", "navigation", "M"), ("form", "Form field", "input", "S"),
]


def seed(root: Path, data: dict, reqs: dict, proto: dict, target: str) -> dict:
    pal_file = root / "01_Research" / "palette.json"
    pal = {}
    if pal_file.is_file():
        try:
            pal = json.loads(pal_file.read_text(encoding="utf-8"))
        except Exception:
            pal = {}
    t = proto.get("tokens") or {}
    use = {"accent": "Fills: primary buttons, active nav, selected chips (about 5% of the screen)",
           "accent-ink": "The accent as text and links", "accent-soft": "Tinted backgrounds behind accent content",
           "ink": "Body text and headings", "ink-2": "Secondary text", "muted": "Captions and meta",
           "canvas": "Page background", "surface": "Cards and panels", "bar": "Top bar", "good": "Success",
           "warn": "Needs attention", "bad": "Refused or failed", "info": "In progress", "ai": "AI and later options"}
    cols = []
    for k in ["accent", "accent-ink", "accent-soft", "ink", "ink-2", "muted", "canvas", "surface", "bar", "good", "warn", "bad", "info", "ai"]:
        v = t.get(k)
        if v and re.match(r"^#[0-9A-Fa-f]{6}$", v):
            changed = proto.get("palette") or {}
            if pal and k in ("accent", "accent-ink", "ink", "muted", "surface") and k in changed:
                src = "01_Research/palette.json"
            elif k in changed:
                src = "derived from 01_Research/palette.json"
            else:
                src = "prototype tokens" if proto.get("kind") == "prototype" else "starter tokens"
            cols.append({"name": k.replace("-", " ").capitalize(), "token": f"--{k}", "value": v.upper(), "use": use.get(k, ""), "source": src})
    m = SEED_MAP.get(target, SEED_MAP["odc"])
    screens = [s.get("id") for s in reqs.get("screens") or []]
    comps = []
    kinds = SEED_KINDS + ([("aiPreview", "AI suggestion with a person's approval", "ai", "M")]
                          if target in bl.AGENT_TARGETS else [])
    for kind, name, cat, size in kinds:
        bb, notes = m.get(kind, ("To decide", ""))
        comps.append({"id": kind[0].lower() + kind[1:], "name": name, "kind": kind, "category": cat,
                      "purpose": "", "states": gallery.KINDS[kind][1], "usedOn": screens if kind in ("appShell", "button", "toast") else [],
                      "platformMapping": {"platform": target, "buildingBlock": bb, "notes": notes}, "size": size, "sample": {}})
    rr = reqs.get("roles") or []
    return {
        "schema": 1, "preparedAt": date.today().isoformat(), "research": "web" if (data.get("consents") or {}).get("webResearch") else "offline",
        "overview": {"summary": "", "what": []},
        "designSystem": {
            "tokens": {"colour": cols, "font": {"ui": t.get("font"), "display": t.get("font-display"), "head": t.get("font-head")},
                       "motion": MOTION_TOKENS, "easing": EASINGS},
            "typeScale": [
                {"name": "Opening headline", "size": 48, "lineHeight": 1.05, "weight": 700, "face": "head", "use": "The opening page only", "sample": data.get("appName") or "Headline"},
                {"name": "Page title", "size": 25, "lineHeight": 1.15, "weight": 700, "face": "head", "use": "One per screen"},
                {"name": "Card title", "size": 15, "lineHeight": 1.3, "weight": 700, "face": "ui", "use": "Cards, dialogs, lists"},
                {"name": "Body", "size": 15, "lineHeight": 1.5, "weight": 400, "face": "ui", "use": "Everything people read"},
                {"name": "Small", "size": 12, "lineHeight": 1.4, "weight": 400, "face": "ui", "use": "Meta, captions, timestamps"},
                {"name": "Eyebrow", "size": 11, "lineHeight": 1.2, "weight": 800, "face": "ui", "upper": True, "use": "Labels above groups"}],
            "spacing": [{"name": "xs", "value": 4, "use": "Inside chips"}, {"name": "s", "value": 8, "use": "Between related items"},
                        {"name": "m", "value": 12, "use": "Inside cards"}, {"name": "l", "value": 16, "use": "Between cards"},
                        {"name": "xl", "value": 24, "use": "Between sections of a screen"}, {"name": "2xl", "value": 40, "use": "Page margins on desktop"}],
            "radii": [{"name": "Small", "value": 6, "use": "Buttons, inputs, chips inside cards"}, {"name": "Card", "value": 10, "use": "Cards and panels"},
                      {"name": "Pill", "value": 999, "use": "Status chips and avatars"}],
            "uxPatterns": []},
        "components": comps,
        "platform": {"target": target, "name": bl.PLATFORMS.get(target) or "", "why": [],
                     "fit": [{"area": a, "verdict": "open", "note": "To research", "sourceIds": []} for a in bl.FIT_AREAS], "alternatives": []},
        "architecture": {"apps": [], "libraries": [], "entities": [],
                         "roles": [{"id": r.get("id"), "can": []} for r in rr],
                         "integrations": [{"id": i.get("id"), "system": i.get("system"), "direction": i.get("direction"), "pattern": "",
                                           "frequency": "", "notes": ""} for i in reqs.get("integrations") or []],
                         "nonFunctional": [{"id": n.get("id"), "need": n.get("statement"), "approach": ""} for n in reqs.get("nonFunctional") or []]},
        "screenMap": [{"screen": s, "components": [], "buildingBlocks": [], "dataEntities": [], "integrations": [], "complexity": "M"} for s in screens],
        "buildApproach": {"workPackages": [{"id": w.get("id"), "approach": "", "components": []} for w in reqs.get("workPackages") or []],
                          "accelerators": [], "risks": []},
        **({"agentDesign": {"summary": "", "agents": [dict(AGENT_SEED)], "orchestration": "", "guardrails": []}}
           if target in bl.AGENT_TARGETS else {}),
        "sources": []}


# ------------------------------------------------------------------------------------------------ main
def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Build the Solution Blueprint page from blueprint.json.")
    ap.add_argument("--project")
    ap.add_argument("--json", help="blueprint JSON (default 02_Requirements/blueprint.json)")
    ap.add_argument("--out", help="output HTML (default: the deliverable at the project root)")
    ap.add_argument("--check-only", action="store_true")
    ap.add_argument("--seed", action="store_true")
    ap.add_argument("--target", default=None, choices=["odc", "o11", "agentic", "ai-first", "other"],
                    help="default: from project.json engagement.type (else odc)")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--shots", nargs="?", const="cover", choices=["cover", "all"])
    ap.add_argument("--no-thumbs", action="store_true")
    ap.add_argument("--json-out", action="store_true")
    ap.add_argument("--open", action="store_true")
    ap.add_argument("--classes", action="store_true")
    ap.add_argument("--kinds", action="store_true")
    a = ap.parse_args()
    root = Path(a.project).resolve() if a.project else dcstate.require_root()
    data = dcstate.normalise(dcstate.load(root))
    reqs, rerr = bl.load_json(root / "02_Requirements" / "reqs.json")
    if rerr:
        print(f"Note: {rerr}; ids are not cross-checked")
        reqs = {}
    proto = protocss.load(root, data)
    if a.kinds:
        for k, (_fn, states, size) in gallery.KINDS.items():
            print(f"{k:<18} {gallery.KIND_CATEGORY.get(k, ''):<11} states: {', '.join(states) or 'preview markup only'}")
        return 0
    if a.classes:
        src = proto["path"].name if proto.get("path") else "none"
        print(f"Classes in the {proto['kind']} CSS ({src}), {len(proto['classes'])} in all:")
        groups: dict = {}
        for c in sorted(proto["classes"]):
            groups.setdefault(c.split("-")[0], []).append(c)
        for g in sorted(groups):
            print(f"  {g}: {' '.join(groups[g])}")
        return 0
    bpath = Path(a.json).resolve() if a.json else root / "02_Requirements" / "blueprint.json"
    if a.seed:
        if bpath.exists() and not a.force:
            print(f"Not written: {bpath.name} already exists (use --force to replace it)")
            return 1
        target = a.target or bl.target_for_engagement(data) or "odc"
        sd = seed(root, data, reqs, proto, target)
        bpath.parent.mkdir(parents=True, exist_ok=True)
        bl.write_text(bpath, json.dumps(sd, indent=2, ensure_ascii=False) + "\n")
        print(f"Seeded: {bpath} ({len(sd['components'])} components, {len(sd['designSystem']['tokens']['colour'])} colours, "
              f"{len(sd['screenMap'])} screens, {len(sd['architecture']['integrations'])} integrations"
              + (f", {len(sd['agentDesign']['agents'])} agent to describe" if sd.get("agentDesign") else "")
              + f"; target {target}" + ("" if a.target else " from the engagement" if bl.target_for_engagement(data) else " (the default)")
              + "). Fill the empty fields, then build.")
        dcstate.log(root, f"blueprint seeded ({target})")
        return 0
    bp, err = bl.load_json(bpath)
    if err:
        print(f"Not built: {err}. Run with --seed to start one.")
        return 1
    ctx = gallery.Ctx(proto["icons"], data.get("appName") or data.get("project"), data.get("customer"), proto["classes"])
    errors, warnings = bl.validate(bp, reqs, bl.private_names(root), ctx)
    warnings += bl.engagement_notes(bp, data)
    tok = {c.get("token", "").lstrip("-"): c.get("value", "").upper() for c in ((bp.get("designSystem") or {}).get("tokens") or {}).get("colour") or [] if isinstance(c, dict)}
    for k, v in tok.items():
        pv = (proto["tokens"].get(k) or "").upper()
        if k and pv and re.match(r"^#[0-9A-F]{6}$", pv) and v and v != pv:
            warnings.append(f"colour --{k} is {v} in the blueprint but {pv} in the prototype the gallery uses")
    if errors:
        print(f"Not built: {len(errors)} problem{'s' if len(errors) != 1 else ''} in {bpath.name}")
        for e in errors:
            print(f"  ERROR {e}")
        for w in warnings:
            print(f"  WARN  {w}")
        if a.json_out:
            print(json.dumps({"ok": False, "errors": errors, "warnings": warnings}))
        return 1
    if a.check_only:
        print(f"Valid: {bpath.name} ({bl.counts(bp)['components']} components). {len(warnings)} warning(s).")
        for w in warnings:
            print(f"  WARN  {w}")
        return 0
    shots = {} if a.no_thumbs else thumbs(root, bp, reqs)
    out = Path(a.out).resolve() if a.out else dcstate.deliverable_path(root, data, "solutionBlueprint")
    page, info = render(root, data, bp, reqs, proto, shots, out.name)
    bl.write_text(out, page)
    port = (data.get("preview") or {}).get("port") or 8790
    rel = out.relative_to(root).as_posix() if out.is_relative_to(root) else out.name
    url = f"http://127.0.0.1:{port}/" + urllib.parse.quote(rel)
    d = info["drift"]
    nmiss = sum(len(v) for v in d["missing"].values())
    c = info["counts"]
    print(f"Blueprint built: {out}")
    print(f"In the browser pane: {url}")
    print("Contents: " + ", ".join([
        f"{plural(c['components'], 'component')} in {plural(c['states'], 'state')}", plural(c["screens"], "screen"), plural(c["apps"], "app"),
        plural(c["libraries"], "library", "libraries"), plural(c["entities"], "entity", "entities"), plural(c["integrations"], "integration"),
        plural(c["roles"], "role"), plural(c["workPackages"], "work package"), plural(c["risks"], "risk"), plural(c["sources"], "source")]
        + ([plural(c["agents"], "AI agent")] if c.get("agents") else [])))
    src = proto["path"].name if proto.get("path") else "none"
    print(f"Gallery CSS: {proto['kind']} ({src}); {len(d['used'])} classes used, {nmiss} missing, "
          f"{len(d['supplements'])} token-styled supplements; {info['cssStats'].get('kept', 0)} rules kept, "
          f"{info['cssStats'].get('clamped', 0)} durations brought inside 120 to 900 ms")
    print(f"Thumbnails: {len(shots)} of {c['screens']} screens; page {info['bytes'] // 1024} KB")
    for cid, miss in d["missing"].items():
        print(f"  DRIFT {cid}: {', '.join(miss)} not in the prototype CSS")
    for w in warnings:
        print(f"  WARN  {w}")
    dcstate.log(root, f"solution blueprint built: {c['components']} components, {nmiss} drift")
    if a.shots:
        qa = root / "02_Requirements" / "qa"
        from common import browser
        made = []
        try:
            for w, h in ((1440, 900), (375, 812)):
                p = browser.screenshot(browser.file_url(out), qa / f"blueprint-{w}.png", w, h, scale=1.25 if w > 400 else 2)
                made.append(str(p))
            if a.shots == "all":
                for k, _t, _i in nav_items(bool(bl.agents_of(bp)))[1:]:
                    for w, h in ((1440, 900), (375, 812)):
                        p = browser.screenshot(browser.file_url(out, k), qa / "sections" / f"{k}-{w}.png", w, h, scale=1 if w > 400 else 2)
                        made.append(str(p))
        except Exception as e:
            print(f"Note: screenshots skipped ({e})")
        for m in made[:2]:
            print(f"Shot: {m}")
        if len(made) > 2:
            print(f"Section shots: {len(made) - 2} in {qa / 'sections'}")
    if a.open:
        import webbrowser
        try:
            import shutil
            import tempfile
            view = out
            if len(str(out)) >= 240:   # a browser cannot open a path past the Windows limit: open a copy
                view = Path(tempfile.gettempdir()) / "demo-creator-blueprint.html"
                shutil.copyfile(bl.long_path(out), view)
            webbrowser.open(view.resolve().as_uri())
            print(f"Opened: {view}")
        except Exception as e:
            print(f"Note: could not open it ({e})")
    if a.json_out:
        print(json.dumps({"ok": True, "file": str(out), "url": url, "counts": c, "drift": d["missing"],
                          "supplements": d["supplements"], "warnings": warnings}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
