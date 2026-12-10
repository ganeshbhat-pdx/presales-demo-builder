#!/usr/bin/env python
"""Build the Demo Studio: one offline page showing everything made so far (docs/DESIGN.md 13 and 16).

  python _tools/studio/build_studio.py                 build .demo-builder/studio/index.html
  python _tools/studio/build_studio.py --open          ...and open it in the default browser
  python _tools/studio/build_studio.py --json          print what each section found, as JSON
  python _tools/studio/build_studio.py --project <root> [--out <file.html>]

Run it at the end of every stage, and while research runs after each batch of findings reaches the
research board. It reads only the project's own files, never writes outside .demo-builder/studio/
(the page plus small JPEG thumbnails of the screenshots), never touches the network, and needs no
browser. Each section appears only when its data exists; until then a "Coming up" tile says what
will appear there and at which step. While the research stage is under way the page reloads
itself every 20 seconds when nobody is using it, so the Research wall fills in live; once the
stage is done it is a still page again.

Open it in the Claude Code Desktop browser pane with the launch.json configuration "studio"
(preview_start), at http://127.0.0.1:<preview port>/.demo-builder/studio/index.html. Every link
on the page is relative, so it also works opened straight from the folder.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse
import base64
import json
import os
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import studiolib as L  # noqa: E402
import wall as W  # noqa: E402
from studiolib import esc, plural  # noqa: E402
from common import dcstate  # noqa: E402

STUDIO_DIR = Path(dcstate.STATE_DIR) / "studio"
DOT = " \u00b7 "

# ---------------------------------------------------------------- icons (one inline sprite)

ICONS = {
    "check": '<path d="M20 6 9 17l-5-5"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "open": '<path d="M7 17 17 7"/><path d="M8 7h9v9"/>',
    "alert": '<path d="M12 3 2 20h20L12 3z"/><path d="M12 10v4"/><path d="M12 17.5v.01"/>',
    "list": '<path d="M9 6h11M9 12h11M9 18h11"/><path d="M4 6h.01M4 12h.01M4 18h.01"/>',
    "users": '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c.8-3.6 3.4-5.5 6.5-5.5s5.7 1.9 6.5 5.5"/><path d="M16 4.6a3.5 3.5 0 0 1 0 6.8"/><path d="M18 14.8c1.8.7 3 2.4 3.5 5.2"/>',
    "screen": '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/>',
    "question": '<circle cx="12" cy="12" r="9"/><path d="M9.6 9.3a2.5 2.5 0 0 1 4.8 1c0 1.7-2.4 2.2-2.4 3.7"/><path d="M12 17.2v.01"/>',
    "palette": '<path d="M12 3a9 9 0 1 0 0 18c1.3 0 2-1 1.6-2.1-.5-1.3.4-2.4 1.8-2.4H18a3 3 0 0 0 3-3c0-5.6-4-10.5-9-10.5z"/><circle cx="7.5" cy="11" r="1.2"/><circle cx="10.5" cy="7" r="1.2"/><circle cx="15" cy="7.5" r="1.2"/>',
    "book": '<path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5v-15z"/><path d="M4 20.5A2.5 2.5 0 0 0 6.5 23H20v-5"/>',
    "spark": '<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/><path d="M19 16l.8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8z"/>',
    "doc": '<path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z"/><path d="M14 3v6h6"/><path d="M8 13h8M8 17h5"/>',
    "message": '<path d="M21 12a8 8 0 0 1-11.6 7.1L4 20.5l1.4-4.9A8 8 0 1 1 21 12z"/>',
    "activity": '<path d="M3 12h4l3-8 4 16 3-8h4"/>',
    "play": '<path d="M7 4.5v15l12-7.5z"/>',
    "zoom": '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5M11 8v6M8 11h6"/>',
    "calendar": '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M16 3v4M8 3v4M3 10h18"/>',
    "x": '<path d="M6 6l12 12M18 6 6 18"/>',
    "route": '<circle cx="6" cy="19" r="2.5"/><circle cx="18" cy="5" r="2.5"/><path d="M8.5 19H16a3.5 3.5 0 0 0 0-7H8a3.5 3.5 0 0 1 0-7h7.5"/>',
    "folder": '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    "grid": '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
    **W.WALL_ICONS,
}


def sprite() -> str:
    syms = "".join(f'<symbol id="i-{k}" viewBox="0 0 24 24">{v}</symbol>' for k, v in ICONS.items())
    return f'<svg style="display:none" aria-hidden="true">{syms}</svg>'


def ico(name: str, cls: str = "ico") -> str:
    return f'<svg class="{cls}" aria-hidden="true"><use href="#i-{name}"/></svg>'


def href(m: dict, target: Path) -> str:
    """Relative URL from the page's folder to a project file, so links work served or opened from disk."""
    return L.rel_href(m["_from"], target)


def data_uri(path: Path) -> str:
    try:
        return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode("ascii")
    except OSError:
        return ""


def ring(done: int, total: int, size: int = 58, label: str | None = None) -> str:
    r = 25
    c = 2 * 3.14159 * r
    frac = 0 if total <= 0 else max(0.0, min(1.0, done / total))
    text = label if label is not None else f"{done}/{total}"
    fg = f'<circle class="fg" cx="29" cy="29" r="{r}" stroke-dasharray="{c * frac:.1f} {c:.1f}"/>' if frac > 0 else ""
    return (f'<svg class="ring" viewBox="0 0 58 58" width="{size}" height="{size}" aria-hidden="true">'
            f'<circle class="bg" cx="29" cy="29" r="{r}"/>{fg}'
            f'<text x="29" y="34" text-anchor="middle">{esc(text)}</text></svg>')


# ---------------------------------------------------------------- thumbnails

class Thumbs:
    """Small JPEG copies of screenshots in .demo-builder/studio/thumbs/, rebuilt only when the source changes."""

    def __init__(self, out_dir: Path):
        self.dir = out_dir / "thumbs"
        self.from_dir = out_dir
        self.kept: set[Path] = set()
        try:
            from PIL import Image  # noqa: F401
            self.ok = True
        except ImportError:
            self.ok = False

    def href(self, src: Path, group: str, width: int) -> str:
        if not self.ok:
            return L.rel_href(self.from_dir, src)
        dest = self.dir / group / (src.stem + ".jpg")
        self.kept.add(str(dest.absolute()).lower())
        st, dt = L.mtime(src), L.mtime(dest)
        if dt is None or (st and st > dt):
            from PIL import Image
            L.xp(dest.parent).mkdir(parents=True, exist_ok=True)
            with Image.open(L.xp(src)) as im:
                im = im.convert("RGB")
                if im.width > width:
                    im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
                im.save(L.xp(dest), "JPEG", quality=84, optimize=True, progressive=True)
        return "thumbs/" + group + "/" + quote(dest.name)

    def prune(self) -> None:
        """Remove thumbnails of pictures that no longer exist."""
        base = L.xp(self.dir)
        if not base.is_dir():
            return
        pre = chr(92) * 2 + "?" + chr(92)
        for f in base.rglob("*.jpg"):
            if str(f).replace(pre, "", 1).lower() not in self.kept:
                f.unlink()


# ---------------------------------------------------------------- sections

def h_engagement(m: dict) -> str:
    """The engagement chip (DESIGN.md section 18): what we would build it on, 'to confirm' until the
    person confirms it in the plan, and the likely stack."""
    e = m.get("engagement")
    if not e:
        return (f'<div class="engage"><span class="eng-chip eng-none">{ico("grid")}What we build it on: worked out '
                f'from their files, confirmed with you in the plan</span></div>')
    if e["confirmed"]:
        when = f' on {L.fmt_date(e["confirmedAt"])}' if e.get("confirmedAt") else ""
        state = f'<span class="eng-state eng-ok" title="You confirmed it{esc(when)}">{ico("check")}Confirmed</span>'
    else:
        basis = ", ".join(e["evidence"]) if e["evidence"] else "the customer's files"
        conf = f'{e["confidence"]} confidence, ' if e.get("confidence") else ""
        state = (f'<span class="eng-state eng-tbc" title="{esc(conf)}from {esc(basis)}. You confirm it in the plan.">'
                 f'{ico("clock")}To confirm</span>')
    stack = f'<span class="eng-stack"><b>Likely stack:</b> {esc(DOT.join(e["stack"]))}</span>' if e["stack"] else ""
    return (f'<div class="engage" aria-label="What we would build it on"><span class="eng-chip">{ico("grid")}'
            f'{esc(e["label"])}</span>{state}{stack}</div>')


def h_header(m: dict, logo: str, mark: str) -> str:
    kind ={"modernisation": "Modernisation", "new-build": "New build"}.get(m["projectType"], "")
    rel = {"phased": "Phased release", "single": "One release"}.get(m["releaseModel"], "")
    kicker = " \u00b7 ".join(x for x in (kind, rel) if x)
    sub = esc(m["project"]) + (f'<span class="dot" aria-hidden="true"></span>{esc(m["app"])}' if m["app"] and m["app"] != m["project"] else "")
    aud = f'<p class="aud">Audience: {esc(m["audience"])}</p>' if m["audience"] else ""
    if m.get("existingSystem"):
        aud += f'<p class="aud">Adds to what they already have: {esc(m["existingSystem"])}</p>'
    aud += h_engagement(m)
    demo = m["demo"]
    if demo:
        big, small = L.countdown_words(demo["days"])
        count = (f'<div class="stat-tile" data-demo-date="{demo["iso"]}">{ico("calendar", "ico")}'
                 f'<span class="big">{esc(big)}</span><span class="small"><span class="small-t">{esc(small)}</span>'
                 f'<small>{esc(demo["long"])}</small></span></div>')
    else:
        count = (f'<div class="stat-tile">{ico("calendar", "ico")}<span class="small">Demo date not set'
                 f'<small>Tell me the date and I count down</small></span></div>')
    prog = (f'<div class="stat-tile">{ring(m["doneCount"], m["activeCount"], label=str(m["doneCount"]))}<span class="small">'
            f'of {m["activeCount"]} steps done<small>{len(m["stages"]) - m["activeCount"]} not chosen</small></span></div>'
            if m["activeCount"] < len(m["stages"]) else
            f'<div class="stat-tile">{ring(m["doneCount"], m["activeCount"], label=str(m["doneCount"]))}<span class="small">'
            f'of {m["activeCount"]} steps done<small>{plural(m["activeCount"] - m["doneCount"], "step")} to go</small></span></div>')
    cur = m["current"]
    if m["blocked"]:
        b = m["blocked"][0]
        now = (f'<span class="pulse" aria-hidden="true"></span><span class="lbl">Waiting on you</span>'
               f'<span class="what"><b>{esc(b["label"])}</b>{": " + esc(b["note"]) if b["note"] else ""}</span>')
    elif cur:
        now = (f'<span class="pulse" aria-hidden="true"></span><span class="lbl">Now</span>'
               f'<span class="what"><b>{esc(cur["label"])}</b> (step {cur["index"]} of {len(m["stages"])}). '
               f'{esc(m["next"])}</span>')
    else:
        now = ('<span class="pulse calm" aria-hidden="true"></span><span class="lbl">Finished</span>'
               f'<span class="what">{esc(m["next"])}</span>')
    btns = []
    if m["proto"]:
        btns.append(f'<a class="btn btn-light" href="{href(m, m["proto"])}" target="_blank" rel="noopener">'
                    f'{ico("play")}Open the prototype</a>')
    if m.get("board") and not m["proto"]:
        btns.append(f'<a class="btn btn-light" href="#research-wall">{ico("layers")}'
                    f'{"Watch the research" if m["board"]["live"] else "Research wall"}</a>')
    ex = m["expert"]
    if ex and ex.get("html"):
        btns.append(f'<a class="btn btn-ghost" href="{href(m, ex["html"])}" target="_blank" rel="noopener">'
                    f'{ico("spark")}Instant Expert</a>')
    built = L.fmt_when(m["now"])
    frozen = ""
    if m["frozen"]:
        frozen = f'<span class="pill pill-line" title="No more changes to the prototype">Prototype frozen at version {esc(m["protoVersion"])}</span>'
    return f"""<header class="hero">
  {f'<img class="hero-mark" src="{mark}" alt="">' if mark else ''}
  <div class="wrap hero-in">
    <div class="brandrow">{f'<img src="{logo}" alt="PhoenixDX">' if logo else '<b>PhoenixDX</b>'}<span class="sep"></span>
      <span class="eyebrow">Demo Studio</span><span class="spacer"></span>{frozen}<span class="upd">Updated {esc(built)}</span></div>
    <div class="hero-main">
      <div class="hero-text">
        {f'<p class="kicker">{esc(kicker)}</p>' if kicker else ''}
        <h1>{esc(m["customer"])}</h1>
        <p class="sub">{sub}</p>
        {aud}
      </div>
      <div class="hero-stats">{count}{prog}</div>
    </div>
    <div class="nowbar">{now}{''.join(btns)}</div>
  </div>
</header>"""


def h_timeline(m: dict) -> str:
    items = []
    for s in m["stages"]:
        st = s["status"]
        node = {"done": ico("check"), "blocked": "!", "skipped": ""}.get(st, f"<span>{s['index']}</span>")
        when = ""
        if s["updatedAt"] and st in ("done", "doing", "blocked"):
            when = " " + L.fmt_when(s["updatedAt"], short=True)
        is_cur = bool(m["current"] and m["current"]["id"] == s["id"])
        todo_meta = "Next" if is_cur else L.STAGE_MAKES.get(s["id"], f"Step {s['index']}")
        meta = {"done": "Done", "doing": "Started", "blocked": "Waiting on you",
                "skipped": "Not chosen", "todo": todo_meta}.get(st, st) + (when if st != "todo" else "")
        note = f'<p class="st-note">{esc(s["note"])}</p>' if s["note"] and st != "skipped" else ""
        if s["id"] == "research" and st == "doing":
            note += W.live_progress(m.get("board"))
        cur = ' aria-current="step"' if is_cur else ""
        extra = " st-next" if is_cur and st == "todo" else ""
        items.append(f'<li class="st st-{esc(st)}{extra}"{cur}><span class="node">{node}</span>'
                     f'<div class="st-body"><b>{esc(s["label"])}</b><span class="st-meta">{esc(meta)}</span>{note}</div></li>')
    return f'<aside class="timeline" aria-label="Steps"><h2>The journey</h2><ol class="tl">{"".join(items)}</ol></aside>'


def h_welcome(m: dict) -> str:
    return f"""<section class="welcome" aria-labelledby="welcome-h">
  <div><span class="eyebrow-s">Your demo starts here</span>
    <h2 id="welcome-h">This page fills in as {esc(m["customer"])}'s demo comes together</h2>
    <p>Research, the plan, the clickable prototype and every document land here as they are made, each
    with an Open button. Nothing to do on this page: just keep an eye on it.</p></div>
  <div class="steps3"><span><b>1</b>Put the customer's files in 00_Inputs</span><span><b>2</b>Press Continue in Claude</span>
    <span><b>3</b>Watch this page fill in</span></div>
</section>"""


def h_needs(m: dict) -> str:
    decs, blocked = m["decisions"], m["blocked"]
    if not decs and not blocked:
        return ""
    parts = []
    for b in blocked:
        parts.append(f'<div class="blocked-note">{ico("alert")}<div>{esc(b["label"])} is waiting on you.'
                     f' <span>{esc(b["note"] or "Tell me how to go on and I carry on from there.")}</span></div></div>')
    cards = []
    for d in decs:
        opts = []
        for o in d["options"]:
            rec = d["recommendation"] and o.lower() == d["recommendation"].lower()
            opts.append(f'<span class="opt{" rec" if rec else ""}">{esc(o)}{" <small>Recommended</small>" if rec else ""}</span>')
        if d["recommendation"] and not any(o.lower() == d["recommendation"].lower() for o in d["options"]):
            opts.append(f'<span class="opt rec">{esc(d["recommendation"])} <small>Recommended</small></span>')
        example = d["recommendation"] or (d["options"][0] if d["options"] else "your answer")
        cards.append(f"""<article class="decision">
      <div class="top"><span class="reddot" aria-hidden="true"></span><span class="id">{esc(d["id"])}</span></div>
      <h3>{esc(d["question"])}</h3>
      {f'<div class="opts">{"".join(opts)}</div>' if opts else ''}
      <p class="how">Ask the customer, then tell me, for example <q>{esc(d["id"])}: {esc(example)}</q>.
      Until then the prototype assumes the recommendation.</p>
    </article>""")
    head = ""
    if decs:
        head = (f'<div class="sec-head"><div class="t"><h2><span class="reddot" aria-hidden="true"></span>Waiting on you</h2>'
                f'<p>{plural(len(decs), "question")} for the customer. Your answer changes the prototype and the BRD.</p></div></div>')
    elif blocked:
        head = '<div class="sec-head"><div class="t"><h2><span class="reddot" aria-hidden="true"></span>Waiting on you</h2></div></div>'
    return (f'<section id="needs" aria-label="Waiting on you">{head}{"".join(parts)}'
            + (f'<div class="decisions">{"".join(cards)}</div>' if cards else "") + "</section>")


def h_metrics(m: dict) -> str:
    c = m["counts"]
    if not c:
        return ""
    by = c.get("byClass") or {}
    classes = m.get("classes") or L.CLASSES
    total = max(1, sum(int(by.get(k) or 0) for k in classes))
    bar = "".join(f'<i class="c-{k}" style="width:{100 * int(by.get(k) or 0) / total:.1f}%" title="{esc(k)}: {int(by.get(k) or 0)}"></i>'
                  for k in classes if int(by.get(k) or 0))
    legend = "".join(f'<span><i class="c-{k}"></i>{int(by.get(k) or 0)} {k}</span>' for k in classes)
    phases = c.get("byPhase") or {}
    later = sum(int(v or 0) for k, v in phases.items() if str(k) != "1")
    demoed = c.get("demoed")
    foot_req = ", ".join(x for x in (f"{demoed} shown in the demo" if demoed is not None else "",
                                      f"{later} in a later phase" if later else "") if x)
    roles = m["roles"] or []
    avs = "".join(f'<span class="av s{(i % 4) + 1}" title="{esc(r["persona"] or r["name"])}, {esc(r["name"])}">{esc(r["initials"])}</span>'
                  for i, r in enumerate(roles[:6]))
    personas = sum(1 for r in roles if r["persona"])
    foot_roles = "One invented persona each" if roles and personas == len(roles) else (
        f"{personas} of {len(roles)} with a persona" if personas else "Personas come with the plan")
    g = m["gallery"]
    if g and g["items"]:
        foot_screens = f'{plural(len(g["items"]), "view")} captured'
    else:
        foot_screens = f'{plural(int(c.get("demoed") or 0), "requirement")} with a scene'
    d = c.get("decisions") or {}
    open_n, total_n = int(d.get("open") or 0), int(d.get("total") or 0)
    alert = " alert" if open_n else ""
    dec_ids = [str(x) for x in (d.get("openIds") or [])]
    dec_chips = ""
    if dec_ids:
        dec_chips = ('<div class="mchips">' + "".join(f'<span class="mchip red">{esc(x)}</span>' for x in dec_ids[:4])
                     + (f'<span class="mchip">+{len(dec_ids) - 4}</span>' if len(dec_ids) > 4 else "") + "</div>")
    titles = {}
    for it in (g or {}).get("items") or []:
        if it["kind"] == "screen" and it.get("screen") and it["screen"] != "welcome":
            titles.setdefault(it["screen"], it["title"])
    names = list(titles.values()) or [s for s in (c.get("byScreen") or {})]
    screen_chips = ""
    if names:
        screen_chips = ('<div class="mchips">' + "".join(f'<span class="mchip">{esc(x)}</span>' for x in names[:4])
                        + (f'<span class="mchip">+{len(names) - 4}</span>' if len(names) > 4 else "") + "</div>")
    foot_dec = "All answered" if total_n and not open_n else (f'{int(d.get("answered") or 0)} answered' if total_n else "None raised")
    stale = '' if m["countsFresh"] else ('<span class="pill pill-warn" title="counts.json was written for an earlier '
                                         'version of the requirements">Counts need a refresh</span>')
    return f"""<section id="numbers" aria-label="At a glance">
  {f'<div class="sec-head"><div class="t"></div>{stale}</div>' if stale else ''}
  <div class="metrics">
    <div class="metric"><span class="lbl">{ico("list")}Requirements</span><span class="num">{int(c.get("requirements") or 0)}</span>
      <div class="stack" role="img" aria-label="{esc(", ".join(f"{int(by.get(k) or 0)} {k}" for k in classes))}">{bar}</div>
      <div class="legend">{legend}</div>{f'<span class="foot">{esc(foot_req)}</span>' if foot_req else ''}</div>
    <div class="metric"><span class="lbl">{ico("users")}Roles</span><span class="num">{int(c.get("roles") or 0)}</span>
      {f'<div class="avs">{avs}</div>' if avs else ''}<span class="foot">{esc(foot_roles)}</span></div>
    <div class="metric"><span class="lbl">{ico("screen")}Screens</span><span class="num">{int(c.get("screens") or 0)}</span>
      {screen_chips}<span class="foot">{esc(foot_screens)}</span></div>
    <div class="metric{alert}"><span class="lbl">{ico("question")}Open decisions</span>
      <span class="num">{open_n}{f"<small>of {total_n}</small>" if total_n else ""}</span>{dec_chips}<span class="foot">{esc(foot_dec)}</span></div>
  </div>
</section>"""


def type_class(t: str) -> tuple[str, str]:
    return {"HTML": ("t-html", "HTML"), "PDF": ("t-pdf", "PDF"), "Markdown": ("t-md", "TEXT"),
            "Excel": ("t-xls", "XLSX")}.get(t, ("t-in", "LINK"))


def h_files(m: dict) -> str:
    rows = [d for d in m["deliverables"] if d["chosen"]]
    if not any(d["exists"] for d in rows):
        return ""
    labels = {s["id"]: s["label"] for s in m["stages"]}
    tiles = []
    for d in rows:
        tc, tl = type_class(d["type"])
        if d["exists"]:
            if d["stale"]:
                pill = f'<span class="pill pill-warn" title="{esc("; ".join(d["stale"]))}">{ico("clock")}Needs a refresh</span>'
            else:
                pill = f'<span class="pill pill-ok">{ico("check")}Ready</span>'
            when = f'<span>Updated {esc(L.fmt_when(d["mtime"]))}</span>' if d["mtime"] else ""
            sz = f'<span>{esc(L.fmt_size(d["size"]))}</span>' if d["size"] else ""
            url = href(m, d["path"])
            tiles.append(f"""<div class="file"><span class="type {tc}"><b></b>{tl}</span>
        <div style="min-width:0"><h3>{esc(d["label"])}</h3><p class="fn" title="{esc(d["name"])}">{esc(d["note"])}</p>
          <div class="fm">{pill}{when}{sz}</div></div>
        <a class="btn btn-dark" href="{url}" target="_blank" rel="noopener" aria-label="Open the {esc(d["label"])}">Open{ico("open")}</a></div>""")
        else:
            doing = d["stageStatus"] == "doing"
            pill = (f'<span class="pill pill-grey">{ico("clock")}Being made now</span>' if doing else
                    f'<span class="pill pill-line">Made at the {esc(labels.get(d["stage"], d["stage"]))} step</span>')
            tiles.append(f"""<div class="file off"><span class="type {tc}"><b></b>{tl}</span>
        <div style="min-width:0"><h3>{esc(d["label"])}</h3><p class="fn">{esc(d["note"])}</p><div class="fm">{pill}</div></div><span></span></div>""")
    ready = sum(1 for d in rows if d["exists"])
    off = [d["label"] for d in m["deliverables"] if not d["chosen"]]
    foot = (f'<p class="muted" style="font-size:13px;margin-top:12px">Not chosen: {esc(", ".join(off))}. '
            f'Tell me if you want {"it" if len(off) == 1 else "any of them"} after all.</p>') if off else ""
    return f"""<section id="files" aria-labelledby="files-h">
  <div class="sec-head"><div class="t"><h2 id="files-h">Ready to open</h2>
    <p>{ready} of {len(rows)} made. Each one opens straight from here.</p></div></div>
  <div class="files">{''.join(tiles)}</div>{foot}
</section>"""


def h_gallery(m: dict, th: Thumbs) -> str:
    g = m["gallery"]
    if not g:
        return ""
    names = {r["id"]: (r["persona"] + ", " + r["name"]) if r["persona"] else r["name"] for r in m["roles"] or []}
    proto_href = href(m, g["proto"]) if g["proto"] else None

    def card(it, group, width, hidden=False):
        src = th.href(it["file"], group, width)
        full = href(m, it["file"])
        link = None
        if proto_href:
            link = proto_href + (it["hash"] or "#/")
        sub = names.get(it["role"]) if it["role"] else ("Before anyone signs in" if it["kind"] == "opening" else "")
        tag = "a" if link else "div"
        attrs = f' href="{esc(link)}" target="_blank" rel="noopener"' if link else ""
        zoom = (f'<button type="button" class="zoom" data-full="{esc(full)}" data-title="{esc(it["title"])}"'
                f' data-href="{esc(link or "")}" aria-label="Enlarge {esc(it["title"])}">{ico("zoom")}</button>')
        go = f'<span class="go">{ico("play")}Open here</span>' if link else ""
        alt = it["title"] + (f" as {sub}" if sub else "")
        cap = f'<span>{esc(sub)}</span>' if sub else ""
        more = " more-hidden" if hidden else ""
        return (f'<div class="shot{more}"><{tag} class="sl"{attrs}><span class="frame"><img loading="lazy" src="{esc(src)}"'
                f' alt="{esc(alt)}">{go}</span><span class="cap"><b>{esc(it["title"])}</b>{cap}</span></{tag}>{zoom}</div>')

    scenes = [i for i in g["items"] if i["kind"] in ("scene", "opening")]
    screens = [i for i in g["items"] if i["kind"] == "screen"]
    others = [i for i in g["items"] if i["kind"] not in ("scene", "opening", "screen")]
    screens += others
    panels = []
    if scenes:
        panels.append(("g-scenes", "Demo moments", scenes, "", "desk", 640))
    if screens:
        panels.append(("g-screens", "Every screen by role", screens, "", "desk", 640))
    if g["phoneItems"]:
        panels.append(("g-phone", "On a phone", g["phoneItems"], " phone", "phone", 300))
    tabs, bodies = [], []
    for i, (pid, label, items, cls, group, width) in enumerate(panels):
        sel = "true" if i == 0 else "false"
        tabs.append(f'<button type="button" class="tab" role="tab" id="t-{pid}" aria-controls="{pid}" aria-selected="{sel}"'
                    f' tabindex="{0 if i == 0 else -1}">{esc(label)}<span>{len(items)}</span></button>')
        limit = 12 if group == "phone" else 8
        cards = "".join(card(it, group, width, n >= limit) for n, it in enumerate(items))
        more = (f'<button type="button" class="btn btn-line showmore" data-more>{ico("grid")}Show all {len(items)}</button>'
                if len(items) > limit else "")
        bodies.append(f'<div role="tabpanel" id="{pid}" aria-labelledby="t-{pid}"{"" if i == 0 else " hidden"}>'
                      f'<div class="shots{cls}">{cards}</div>{more}</div>')
    taken = f'Captured {esc(L.fmt_when(g["takenAt"]))}.' if g["takenAt"] else ""
    note = ""
    if g["stale"]:
        note = f'<p class="gal-note">{ico("clock")}These pictures are from an earlier version of the prototype; they refresh at the next test.</p>'
    return f"""<section id="prototype" aria-labelledby="proto-h">
  <div class="sec-head"><div class="t"><h2 id="proto-h">The prototype</h2>
    <p>Click any screen to open the prototype right there, signed in as that person. {taken}</p></div>
    {f'<div class="tabs" role="tablist" aria-label="Which screens">{"".join(tabs)}</div>' if len(tabs) > 1 else ''}</div>
  {note}{''.join(bodies)}
</section>"""


PAIR_WORDS = {"accentText": "Links", "accentUi": "Icons and borders", "onAccent": "Button text", "ink": "Body text",
              "muted": "Secondary text", "accent": "Accent"}


def pair_name(p: str) -> str:
    """'accentText on subtle' -> 'Links on tint'; text on the page itself needs no 'on page'."""
    parts = str(p).split(" on ")
    if len(parts) != 2:
        return str(p)
    fg, bg = parts
    word = PAIR_WORDS.get(fg, fg)
    if bg in ("surface", "accent"):
        return word
    return f"{word} on {'tint' if bg == 'subtle' else bg}"


def h_palette(m: dict) -> str:
    p = m["palette"]
    if not p:
        return ""
    sw = []

    def swatch(title, bg, fg, sample, hexv):
        return (f'<div class="sw"><div class="chip" style="background:{bg};color:{fg}">{esc(sample)}</div>'
                f'<div class="meta"><b>{esc(title)}</b><code>{esc(hexv)}</code></div></div>')
    sw.append(swatch("Accent", p["accent"], p.get("onAccent") or "#FFFFFF", "Aa", p["accent"]))
    if p.get("accentText"):
        sw.append(swatch("Links", p.get("surface") or "#FFFFFF", p["accentText"], "Aa", p["accentText"]))
    if p.get("ink"):
        sw.append(swatch("Body text", p.get("surface") or "#FFFFFF", p["ink"], "Aa", p["ink"]))
    if p.get("subtle"):
        sw.append(swatch("Tint", p["subtle"], p.get("accentText") or p.get("ink") or "#000", "Aa", p["subtle"]))
    pairs = []
    for q in p["_pairs"][:8]:
        ok = bool(q.get("pass"))
        verdict = (f'<span class="pill pill-ok">{ico("check")}AA</span>' if ok else
                   f'<span class="pill pill-red">{ico("x")}Fails</span>')
        pairs.append(f'<div class="pair"><span class="aa" style="background:{esc(q.get("bg"))};color:{esc(q.get("fg"))}">Aa</span>'
                     f'<span class="pt"><b>{esc(pair_name(q.get("pair")))}</b><span>{q.get("ratio")}:1, needs {q.get("need")}:1</span></span>'
                     f'{verdict}</div>')
    brand = []
    for b in p.get("brand") or []:
        if isinstance(b, dict) and b.get("hex"):
            brand.append(f'<span class="bc" title="{esc(L.clean(b.get("note") or ""))}"><i style="background:{esc(b["hex"])}"></i>'
                         f'{esc(b["hex"])}: {esc(L.clean(b.get("note") or ""))}</span>')
    n, ok = len(p["_pairs"]), p["_passing"]
    verdict = (f'<span class="pill pill-ok">{ico("check")}{ok} of {n} pairs pass AA</span>' if n and ok == n else
               f'<span class="pill pill-red">{ok} of {n} pairs pass AA</span>' if n else "")
    src = L.clean(p.get("source") or "")
    if p.get("neutral"):
        intro = "A calm neutral palette, because no brand colours were used. Every text colour is measured against its background."
    else:
        intro = f"Inspired by {m['customer']}'s brand, never their logo. Every text colour is measured against its background."
    return f"""<section id="palette" aria-labelledby="pal-h">
  <div class="sec-head"><div class="t"><h2 id="pal-h">Colours</h2>
    <p>{esc(intro)}</p></div>{verdict}</div>
  <div class="pal">
    <div class="sw-row">{''.join(sw)}</div>
    {f'<div class="pairs">{"".join(pairs)}</div>' if pairs else ''}
    {f'<div class="brandline full">{"".join(brand)}</div>' if brand else ''}
    <p class="pal-foot full">{esc(src)}{(". " if src else "") + esc(L.clean(p.get("fontNote") or ""))}</p>
  </div>
</section>"""


def h_map(m: dict) -> str:
    rows = m["map"]
    if not rows:
        return ""
    total = sum(r["total"] for r in rows)
    compact = total > 80
    classes = m.get("classes") or L.CLASSES
    head = ('<div class="h">Area</div>' + "".join(
        f'<div class="h"><i class="c-{k}"></i>{k.title()}</div>' for k in classes))
    body = []
    later_any = False
    for r in rows:
        phs = " ".join(f'<span class="pill pill-{"grey" if k == 1 else "line"}" title="Phase {k}: {v}">P{k}: {v}</span>'
                       for k, v in sorted(r["phases"].items()))
        body.append(f'<div class="area"><b>{esc(r["name"])}</b><small>{esc(r["prefix"])} \u00b7 {r["total"]} {phs}</small></div>')
        for k in classes:
            items = r["cells"][k]
            if compact:
                body.append(f'<div><span class="count-bubble">{len(items) or ""}</span></div>')
                continue
            tiles = []
            for q in items:
                later = bool(q["phase"] and q["phase"] > 1)
                later_any = later_any or later
                cls = k + (" later" if later else "")
                tip = f'{q["id"]}: {q["title"]}' + (f' (phase {q["phase"]})' if later else "")
                sup = f'<sup>P{q["phase"]}</sup>' if later else ""
                tiles.append(f'<span class="rq {cls}" title="{esc(tip)}">{esc(q["id"])}{sup}</span>')
            body.append(f'<div><div class="tiles">{"".join(tiles)}</div></div>')
    by = {k: sum(len(r["cells"][k]) for r in rows) for k in classes}
    foot = " \u00b7 ".join(f"{by[k]} {k}" for k in classes)
    later = ('<span class="ph"><span class="rq new later">ID<sup>P2</sup></span>outlined: a later phase, shown in the demo only'
             ' as a marked chip</span>') if later_any else ""
    if len(classes) == 3:
        intro = "What we keep from today, what we fix and what is new, area by area. Hover an ID for its title."
    elif classes == ("new",):
        intro = "Everything here is new: a new build, area by area. Hover an ID for its title."
    else:
        intro = "What is new, area by area. Hover an ID for its title."
    return f"""<section id="requirements" aria-labelledby="map-h">
  <div class="sec-head"><div class="t"><h2 id="map-h">Requirements map</h2>
    <p>{esc(intro)}</p></div></div>
  <div class="rmap rmap-{len(classes)}" role="table" aria-label="Requirements by area{'' if len(classes) == 1 else ' and class'}">{head}{''.join(body)}</div>
  <div class="map-foot"><span>{esc(foot)}</span>{later}</div>
</section>"""


def h_journeys(m: dict) -> str:
    j = m["journeys"]
    if not j:
        return ""
    roles = {r["id"]: r for r in m["roles"] or []}
    cols = j["roles"]
    head = "".join(
        f'<th class="c"><span class="av s{(i % 4) + 1}" style="margin:0 auto 6px">{esc((roles.get(c) or {}).get("initials") or L.initials(c))}</span>'
        f'{esc((roles.get(c) or {}).get("name") or c)}</th>' for i, c in enumerate(cols))
    proto = href(m, m["proto"]) if m["proto"] else None
    rows = []
    for x in j["journeys"]:
        cells = []
        for c in cols:
            if c not in x["roles"]:
                cells.append('<td class="c"><span class="none" title="Not in this journey"></span></td>')
            elif c == x["lead"]:
                cells.append('<td class="c"><span class="dot lead" title="Leads this journey"></span></td>')
            else:
                cells.append('<td class="c"><span class="dot" title="Appears in this journey"></span></td>')
        cells = "".join(cells)
        go = ""
        if proto and x["scenes"]:
            go = f'<a class="link" href="{esc(proto + x["scenes"][0])}" target="_blank" rel="noopener">{ico("play")}Play</a>'
        what = f'<span>{esc(x["what"])}</span>' if x["what"] else ""
        rows.append(f'<tr><td class="j"><b>{esc(x["title"])}</b>{what}'
                    f'</td>{cells}<td class="go">{go}</td></tr>')
    sub = ("From the requirements so far; the plan names the hero journeys." if j["derived"] else
           "The stories the demo tells, and who appears in each. Play opens the first scene.")
    return f"""<section id="journeys" aria-labelledby="j-h">
  <div class="sec-head"><div class="t"><h2 id="j-h">{"Journeys" if j["derived"] else "Hero journeys"}</h2><p>{esc(sub)}</p></div></div>
  <div class="card jmap" style="padding:8px 18px"><table><thead><tr><th>Journey</th>{head}<th></th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>
</section>"""


def h_roles(m: dict, compact: bool = False) -> str:
    roles = m["roles"]
    if not roles:
        return ""
    proto = href(m, m["proto"]) if m["proto"] else None
    if compact:
        rows = []
        for i, r in enumerate(roles):
            title = r["persona"] or r["name"]
            job = ""
            if r["persona"]:
                job = r["name"] + (f', {r["job"]}' if r["job"] and r["job"].lower() != r["name"].lower() else "")
            badge = ""
            if r["inDemo"] and r["inDemo"].lower() not in ("yes", "y"):
                badge = f'<span class="pill pill-line">{esc(r["inDemo"][:1].upper() + r["inDemo"][1:])}</span>'
            reqs = plural(int(r["reqs"]), "requirement") if isinstance(r["reqs"], int) else ""
            link = (f'<a class="link" href="{esc(proto + r["link"])}" target="_blank" rel="noopener">Sign in{ico("open")}</a>'
                    if proto and r["link"] else "")
            meta = DOT.join(x for x in (job, reqs) if x)
            rows.append(f'<div class="rrow"><span class="av s{(i % 4) + 1}">{esc(r["initials"])}</span>'
                        f'<b>{esc(title)}{badge}</b>{link}<span class="rs">{esc(meta)}</span></div>')
        return f"""<section id="roles" aria-labelledby="roles-h">
  <div class="sec-head"><div class="t"><h2 id="roles-h">Roles and personas</h2>
    <p>One invented person per role, each seeing only what that role can do.</p></div></div>
  <div class="rlist">{''.join(rows)}</div>
</section>"""
    cards = []
    for i, r in enumerate(roles):
        title = r["persona"] or r["name"]
        sub = r["name"] + (f', {r["job"]}' if r["job"] and r["job"].lower() != r["name"].lower() else "") if r["persona"] else "Persona comes with the plan"
        reqs = f'{plural(int(r["reqs"]), "requirement")}' if isinstance(r["reqs"], int) else ""
        link = (f'<a class="link" href="{esc(proto + r["link"])}" target="_blank" rel="noopener">Sign in as {esc(title.split()[0])}'
                f'{ico("open")}</a>') if proto and r["link"] else ""
        badge = ""
        if r["inDemo"] and r["inDemo"].lower() not in ("yes", "y"):
            badge = f'<span class="pill pill-line">{esc(r["inDemo"][:1].upper() + r["inDemo"][1:])}</span>'
        cards.append(f"""<article class="role"><div class="who"><span class="av s{(i % 4) + 1}">{esc(r["initials"])}</span>
      <div><b>{esc(title)}</b><span class="job">{esc(sub)}</span></div></div>{badge}
      <div class="rf"><span>{esc(reqs)}</span>{link}</div></article>""")
    return f"""<section id="roles" aria-labelledby="roles-h">
  <div class="sec-head"><div class="t"><h2 id="roles-h">Roles and personas</h2>
    <p>One invented person for each role. Each sees only what their role can do.</p></div></div>
  <div class="roles">{''.join(cards)}</div>
</section>"""


def h_research(m: dict) -> str:
    r = m["research"]
    if not r:
        return ""
    items = []
    for i, h in enumerate(r["highlights"], 1):
        src = ""
        if h["refs"] and h["refs"][0] in r["sources"]:
            src = f'<span class="src">Source: {esc(r["sources"][h["refs"][0]])}' + (
                f' and {len(h["refs"]) - 1} more' if len(h["refs"]) > 1 else "") + "</span>"
        items.append(f'<li data-n="{i}">{esc(h["text"])}{src}</li>')
    url = href(m, r["path"])
    n = len(r["sources"])
    return f"""<section id="research" aria-labelledby="r-h">
  <div class="sec-head"><div class="t"><h2 id="r-h">What we learned</h2>
    <p>The few things worth saying out loud, from {plural(n, "source")}.</p></div>
    <a class="link" href="{url}" target="_blank" rel="noopener">Read the research{ico("open")}</a></div>
  <ul class="hl">{''.join(items) or '<li data-n="i">The research notes are written; highlights appear when they have an In short list.</li>'}</ul>
</section>"""


def h_expert(m: dict, wide: bool = False) -> str:
    ex = m["expert"]
    if not ex:
        return ""
    title = ex["title"].replace("Instant Expert:", "").replace("Instant Expert", "").strip(" :") or m["customer"]
    rd = ex["readiness"]
    # The pack keeps the reader's readiness in the browser (localStorage, key from summary.json);
    # studio.js reads it live when both pages are opened the same way (same server, or both from disk).
    key = f' data-ready-key="{esc(ex["storageKey"])}"' if ex.get("storageKey") else ""
    if rd:
        when = f', {L.fmt_when(rd["at"])}' if rd.get("at") else ""
        pct = f'{rd["percent"]}%'
        ready = (f'<div class="er"{key}>{ring(rd["percent"], 100, 96, pct)}<div class="rt"><b>Readiness</b>'
                 f'<span>{esc(rd["label"])} on the self-test{esc(when)}</span></div></div>')
    else:
        ready = (f'<div class="er"{key}><span class="ring-slot" hidden>{ring(1, 100, 96, "0%")}</span>'
                 '<div class="rt"><b>How ready are you?</b><span>Read the pack, practise the words, then take the '
                 'self-test at the end; your readiness shows here.</span></div></div>')
    chips = "".join(f'<span><b>{c["n"]}</b> {esc(c["label"])}</span>' for c in ex["counts"])
    flow = ""
    if ex.get("processes"):
        steps = "".join(f'<li>{esc(p)}</li>' for p in ex["processes"][:5])
        flow = f'<div class="ex-sub"><span class="ek">Core processes</span><ol class="flow">{steps}</ol></div>'
    terms = ""
    if ex.get("terms"):
        more = len(ex["terms"]) - 10
        terms = ('<div class="ex-sub"><span class="ek">Words you will hear</span><div class="terms">'
                 + "".join(f'<span>{esc(t)}</span>' for t in ex["terms"][:10])
                 + (f'<span class="more">+{more} more</span>' if more > 0 else "") + "</div></div>")
    btn = (f'<a class="btn btn-light" href="{href(m, ex["html"])}" target="_blank" rel="noopener">'
           f'{ico("spark")}Open the pack</a>') if ex["html"] else '<span class="pill pill-line">The page is being made</span>'
    stale = '<span class="pill pill-warn">Needs a refresh</span>' if ex["stale"] else ""
    return f"""<section id="expert" aria-labelledby="ex-h">
  <div class="sec-head"><div class="t"><h2 id="ex-h">Instant Expert</h2><p>Walk in sounding like you know their world. Internal only.</p></div>{stale}</div>
  <div class="expert{' wide' if wide else ''}"><div class="ex-a"><div><span class="ek">Internal preparation</span><h3>{esc(title)}</h3></div>
    {ready}{btn if wide else ''}</div><div class="ex-b">{flow}{terms}{f'<div class="ec">{chips}</div>' if chips and not (flow or terms) else ''}</div>{'' if wide else btn}</div>
</section>"""


def h_blueprint(m: dict, th: Thumbs) -> str:
    """How we would build it: the Solution Blueprint's cover picture, platform, numbers and an Open button."""
    bp = m.get("blueprint")
    if not bp:
        return ""
    stale = (f'<span class="pill pill-warn" title="{esc("; ".join(bp["stale"]))}">{ico("clock")}Needs a refresh</span>'
             if bp["stale"] else "")
    if bp["html"]:
        url = href(m, bp["html"])
        btn = (f'<a class="btn btn-dark" href="{url}" target="_blank" rel="noopener" '
               f'aria-label="Open the Solution Blueprint">{ico("grid")}Open the blueprint</a>')
    else:
        url = None
        btn = '<span class="pill pill-line">The page is being made</span>'
    cover = ""
    if bp["cover"]:
        img = th.href(bp["cover"], "blueprint", 960)
        target = url or href(m, bp["cover"])
        cover = (f'<a class="bp-cover" href="{target}" target="_blank" rel="noopener" tabindex="-1" aria-hidden="true">'
                 f'<img loading="lazy" src="{esc(img)}" alt=""></a>')
    eng = m.get("engagement")
    platform = bp["platform"] or (eng["label"] + ("" if eng["confirmed"] else " (to confirm)") if eng else "Platform still to choose")
    chips = "".join(f'<span><b>{c["n"]}</b> {esc(c["label"])}</span>' for c in bp["counts"])
    fit = "".join(f'<span class="fit-{esc(f["verdict"])}"><b>{f["n"]}</b> {esc(f["label"])}</span>' for f in bp["fit"])
    comps = ""
    if bp["components"]:
        more = len(bp["components"]) - 8
        comps = ('<div class="bp-sub"><span class="ek">Components, each with its states</span><div class="bp-tags">'
                 + "".join(f'<span>{esc(x)}</span>' for x in bp["components"][:8])
                 + (f'<span class="more">+{more} more</span>' if more > 0 else "") + "</div></div>")
    when = f" Prepared {esc(bp['preparedAt'])}." if bp["preparedAt"] else ""
    summary = f'<p>{esc(bp["summary"])}</p>' if bp["summary"] else ""
    fit_html = (f'<div class="bp-sub"><span class="ek">Platform fit</span><div class="bp-chips bp-fit">{fit}</div></div>'
                if fit else "")
    return f"""<section id="blueprint" aria-labelledby="bp-h">
  <div class="sec-head"><div class="t"><h2 id="bp-h">How we would build it</h2>
    <p>The Solution Blueprint: the design system, every component in their colours, the architecture and the build
    approach.{when} Internal only.</p></div>{stale}</div>
  <div class="bpx{'' if cover else ' no-cover'}">{cover}<div class="bp-info">
    <div><span class="ek">Built on</span><h3>{esc(platform)}</h3></div>{summary}
    {f'<div class="bp-chips">{chips}</div>' if chips else ''}{fit_html}{comps}{btn}</div></div>
</section>"""


def h_brd(m: dict, th: Thumbs) -> str:
    b = m["brd"]
    if not b:
        return ""
    pdf = href(m, b["pdf"]) if b["pdf"] else None
    shown = b["pages"][:14]
    tiles = []
    for i, p in enumerate(shown, 1):
        url = f"{pdf}#page={i}" if pdf else href(m, p)
        tiles.append(f'<a class="page" href="{esc(url)}" target="_blank" rel="noopener"><span class="pf">'
                     f'<img loading="lazy" src="{esc(th.href(p, "brd", 320))}" alt="BRD page {i}"></span><span>Page {i}</span></a>')
    if b["count"] > len(shown):
        more = b["count"] - len(shown)
        tiles.append(f'<a class="page more" href="{esc(pdf or "#")}" target="_blank" rel="noopener"><span class="pf">+{more} more</span>'
                     f'<span>Open the PDF</span></a>')
    link = f'<a class="link" href="{esc(pdf)}" target="_blank" rel="noopener">Open the PDF{ico("open")}</a>' if pdf else ""
    stale = '<span class="pill pill-warn">Pages are from an earlier build</span>' if b["stale"] else ""
    return f"""<section id="brd" aria-labelledby="brd-h">
  <div class="sec-head"><div class="t"><h2 id="brd-h">Business Requirements Document</h2>
    <p>{plural(b["count"], "page")}, PhoenixDX branded. Click a page to open the PDF right there.</p></div>{stale}{link}</div>
  <div class="pages">{''.join(tiles)}</div>
</section>"""


def h_feedback(m: dict) -> str:
    fb = m["feedback"]
    if not fb:
        return ""
    items = "".join(f'<li><p>{esc(f["text"])}</p>' + (f'<small>{esc(f["when"])}</small>' if f["when"] else "") + "</li>"
                    for f in fb)
    return f"""<section id="feedback" aria-labelledby="fb-h">
  <div class="sec-head"><div class="t"><h2 id="fb-h">Your corrections</h2><p>Remembered and followed from then on. Newest first.</p></div></div>
  <ul class="quotes">{items}</ul>
</section>"""


def h_activity(m: dict) -> str:
    lg = m["log"]
    if not lg:
        return ""
    items = "".join(f'<li><time>{esc(L.fmt_when(x["at"]) if x["at"] else "")}</time><span>{esc(x["text"])}</span></li>' for x in lg)
    sub = "The latest thing that happened." if len(lg) == 1 else f"The last {len(lg)} things that happened, newest first."
    return f"""<section id="activity" aria-labelledby="act-h">
  <div class="sec-head"><div class="t"><h2 id="act-h">Recent activity</h2><p>{sub}</p></div></div>
  <div class="card" style="padding:8px 20px"><ul class="acts">{items}</ul></div>
</section>"""


def h_invites(m: dict) -> str:
    arts = m["data"].get("artefacts") or {}
    labels = {s["id"]: s["label"] for s in m["stages"]}
    tiles = []

    def add(icon, title, text, when):
        tiles.append(f'<div class="invite"><span class="ii">{ico(icon)}</span><b>{esc(title)}</b><p>{esc(text)}</p>'
                     f'<span class="when">{ico("clock")}{esc(when)}</span></div>')
    if not m["research"] and not m.get("board"):
        add("layers", "The research wall", "Themes, sources, the people who use it and the words they use, filling in live "
            "while the research runs.", f'During {labels["research"]}')
    if not m["palette"]:
        add("palette", "The customer's colours", "Inspired by their brand, never their logo, and measured so every word stays readable.",
            f'After {labels["research"]}')
    if not m["expert"] and arts.get("instantExpert", True):
        add("spark", "Your Instant Expert pack", "Their industry, words and processes, with a quick self-test so you walk in sounding like an insider.",
            f'After {labels["expert"]}')
    if not m["counts"]:
        add("list", "Requirements at a glance",
            "How many requirements, roles and screens, and what is kept, fixed or new."
            if len(m.get("classes") or L.CLASSES) == 3 else
            "How many requirements, roles and screens, and the areas they cover.", f'After {labels["plan"]}')
    plan_status = next((s["status"] for s in m["stages"] if s["id"] == "plan"), "todo")
    if not m.get("blueprint") and plan_status not in ("done", "skipped"):
        add("grid", "How we would build it", "The Solution Blueprint: what we would build it on, every component in "
            "their colours and how the build would run. Internal.", f'During {labels["plan"]}')
    if not m["roles"]:
        add("users", "Roles and personas", "Who the demo shows: one invented person for each role.", f'After {labels["plan"]}')
    if not m["journeys"]:
        add("route", "Hero journeys", "The stories the demo tells, and who appears in each one.", f'After {labels["plan"]}')
    if not m["gallery"]:
        add("screen", "Prototype screens", "Every screen as each role sees it. Click one to jump straight there in the prototype.",
            f'After {labels["verify"]}')
    if not m["brd"] and arts.get("brd", True):
        add("doc", "Requirements document pages", "A preview of every page of the BRD, each opening the PDF at that page.",
            f'After {labels["brd"]}')
    if not any(d["exists"] for d in m["deliverables"] if d["chosen"]):
        add("folder", "Your finished files", "Each one with an Open button, and a note if it ever needs a refresh.",
            "As each one is made")
    if not m["feedback"]:
        add("message", "Your corrections", "Anything you ask me to change is remembered here and followed from then on.",
            "Whenever you say so")
    if not tiles:
        return ""
    return f"""<section id="coming" aria-labelledby="c-h">
  <div class="sec-head"><div class="t"><h2 id="c-h">Coming up</h2><p>These fill in on their own as the demo comes together.</p></div></div>
  <div class="invites">{''.join(tiles)}</div>
</section>"""


def pair_row(a: str, b: str, wide_a: str = "span-7", wide_b: str = "span-5") -> str:
    if a and b:
        return f'<div class="cols"><div class="{wide_a}">{a}</div><div class="{wide_b}">{b}</div></div>'
    return a or b


# ---------------------------------------------------------------- page

def render(m: dict, out_dir: Path) -> str:
    th = Thumbs(out_dir)
    m = dict(m)
    m["_from"] = out_dir
    css = (HERE / "studio.css").read_text(encoding="utf-8")
    js = (HERE / "studio.js").read_text(encoding="utf-8")
    logo = data_uri(HERE / "assets" / "pdx-logo-negative.png")
    mark = data_uri(HERE / "assets" / "pdx-mark-white.png")
    early = m["stages"][1]["status"] not in ("done", "skipped") if len(m["stages"]) > 1 else True
    board = m.get("board")
    wall = W.h_wall(m, ico, href)
    # While research is running, or until the plan has produced numbers, the wall is the newest
    # thing on the page, so it sits at the top; later it settles below the plan.
    wall_first = bool(wall) and (board["live"] or not m["counts"])
    # The wall's themes say what research.md's "In short" says, so the short list steps aside.
    research = "" if (board and board["themes"]) else h_research(m)
    if wall and not research:   # links to #research (the handover tour, the refine loop) land on the wall
        head_end = wall.find(">") + 1
        wall = wall[:head_end] + '<span id="research" class="anchor" aria-hidden="true"></span>' + wall[head_end:]
    blocks = [
        h_welcome(m) if early else "",
        h_metrics(m),
        h_needs(m),
        wall if wall_first else "",
        h_files(m),
        h_gallery(m, th),
        pair_row(h_map(m), h_roles(m, compact=bool(m["map"]))),
        h_journeys(m),
        h_blueprint(m, th),
        "" if wall_first else wall,
        pair_row(research, h_expert(m, wide=not research)),
        h_palette(m),
        h_brd(m, th),
        pair_row(h_feedback(m), h_activity(m), "span-5", "span-7"),
        h_invites(m),
    ]
    th.prune()
    warn = ""
    if m["warnings"]:
        # Details go to Claude on stdout; the page says it plainly.
        warn = ('<span class="warn">Some project files could not be read just now; their sections show as coming up '
                'until they are fixed.</span>')
    title = f'{m["customer"]} demo studio'
    body = "\n".join(b for b in blocks if b)
    return f"""<!doctype html>
<html lang="en-AU">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="generator" content="demo-builder build_studio.py">
<title>{esc(title)}</title>
<link rel="icon" href="{data_uri(HERE / "assets" / "pdx-favicon.png")}">
<style>{css}</style>
</head>
<body>
{sprite()}
{h_header(m, logo, mark)}
<main class="wrap layout">
{h_timeline(m)}
<div class="content">
{body}
</div>
</main>
<footer class="pagefoot"><div class="wrap"><span>Demo Studio for {esc(m["customer"])}. Built {esc(L.fmt_when(m["now"]))} from this
project's own files, and refreshed at the end of every step. It stays on this computer.</span>{warn}</div></footer>
<dialog class="lb" id="lb" aria-label="Screenshot"><img alt=""><div class="lbbar"><span class="lbcap"></span>
<span><a class="btn btn-light lbopen" target="_blank" rel="noopener">{ico("play")}Open here</a>
<button type="button" class="btn btn-ghost lbclose">{ico("x")}Close</button></span></div></dialog>
<script>{js}</script>
</body>
</html>
"""


def sections_found(m: dict) -> dict:
    return {
        "header": True, "timeline": True,
        "decisions": len(m["decisions"]), "metrics": bool(m["counts"]), "countsFresh": m["countsFresh"],
        "palette": bool(m["palette"]), "research": bool(m["research"]),
        "researchWall": bool(m.get("board")), "researchLive": bool((m.get("board") or {}).get("live")),
        "boardThemes": len((m.get("board") or {}).get("themes") or []),
        "boardSources": len((m.get("board") or {}).get("sources") or []),
        "expert": bool(m["expert"]), "readiness": ((m["expert"] or {}).get("readiness") or {}).get("percent"),
        "blueprint": bool(m.get("blueprint")),
        "engagement": (m.get("engagement") or {}).get("type"),
        "engagementConfirmed": bool((m.get("engagement") or {}).get("confirmed")),
        "roles": len(m["roles"] or []), "journeys": len((m["journeys"] or {}).get("journeys") or []),
        "requirementsMap": len(m["map"] or []),
        "prototypeShots": len((m["gallery"] or {}).get("items") or []) + len((m["gallery"] or {}).get("phoneItems") or []),
        "brdPages": (m["brd"] or {}).get("count", 0),
        "deliverablesReady": sum(1 for d in m["deliverables"] if d["exists"] and d["chosen"]),
        "deliverablesStale": [d["kind"] for d in m["deliverables"] if d["stale"]],
        "feedback": len(m["feedback"]), "activity": len(m["log"]),
    }


def open_in_browser(path: Path) -> None:
    if sys.platform.startswith("win"):
        os.startfile(str(path))  # noqa: S606 (the person's own default browser)
    else:
        import webbrowser
        webbrowser.open(path.resolve().as_uri())


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    ap = argparse.ArgumentParser(prog="build_studio.py", description="Build the Demo Studio page.")
    ap.add_argument("--project", help="project root (default: found from the current folder)")
    ap.add_argument("--out", help="write the page here instead of .demo-builder/studio/index.html")
    ap.add_argument("--open", action="store_true", help="open the page in the default browser afterwards")
    ap.add_argument("--json", action="store_true", help="print what each section found as JSON")
    a = ap.parse_args(argv)
    root = Path(a.project).resolve() if a.project else dcstate.require_root()
    if not dcstate.state_path(root).is_file():
        raise SystemExit(f"Not a Demo Builder project: no .demo-builder/project.json in {root}.")
    model = L.gather(root)
    out = Path(a.out).resolve() if a.out else root / STUDIO_DIR / "index.html"
    L.xp(out.parent).mkdir(parents=True, exist_ok=True)
    page = render(model, out.parent)
    if L.DASHES.search(page):
        bad = sorted({c for c in L.DASHES.findall(page)})
        raise SystemExit(f"Refusing to write the Studio: it contains a dash character ({', '.join(map(repr, bad))}).")
    tmp = out.with_suffix(".html.tmp")
    L.xp(tmp).write_text(page, encoding="utf-8", newline="\n")
    os.replace(L.xp(tmp), L.xp(out))
    found = sections_found(model)
    if a.json:
        print(json.dumps({"page": str(out), "port": model["port"], "sections": found,
                          "warnings": model["warnings"]}, indent=2, ensure_ascii=False))
    else:
        print(f"Studio built: {out}")
        if model["port"]:
            rel = out.relative_to(root).as_posix() if out.is_relative_to(root) else None
            if rel:
                print(f"  In the browser pane: http://127.0.0.1:{model['port']}/{rel}")
        shown = [k for k, v in found.items() if v and k not in ("header", "timeline", "countsFresh", "researchLive",
                                                                 "boardThemes", "boardSources", "engagementConfirmed")]
        eng = model.get("engagement")
        print(f"  Engagement: {eng['label'] + (', confirmed' if eng['confirmed'] else ', to confirm') if eng else 'not worked out yet'}")
        if model.get("board"):
            b = model["board"]
            state = "live, research under way" if b["live"] else "research finished"
            print(f"  Research wall: {state}; {plural(len(b['themes']), 'theme')}, {plural(len(b['sources']), 'source')}, "
                  f"{sum(1 for x in b['lenses'] if x['status'] == 'done')} of {plural(len(b['lenses']), 'angle')} done")
        if model.get("blueprint"):
            bp = model["blueprint"]
            print(f"  Solution Blueprint: {'page built' if bp['html'] else 'blueprint.json only, page not built yet'}"
                  f"{'; ' + bp['platform'] if bp['platform'] else ''}"
                  f"{'; cover picture' if bp['cover'] else '; no cover picture yet (build_blueprint.py --shots)'}"
                  f"{'; needs a refresh' if bp['stale'] else ''}")
        print(f"  Sections with data: {', '.join(shown) or 'none yet (the page shows what is coming)'}")
        print(f"  Size: {L.fmt_size(out.stat().st_size)}")
        for w in model["warnings"]:
            print(f"  Note: {w}")
    if a.open:
        open_in_browser(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
