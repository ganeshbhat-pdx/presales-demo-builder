"""The Research wall: the Demo Studio section drawn from the research board (DESIGN 16.1).

build_studio.py calls h_wall(model, ico, href). The model's "board" comes from
studiolib.read_board (01_Research/board.json plus board.jsonl) or, while the research stage has
started but nothing has landed yet, studiolib.research_starting. Plain words throughout: the
salesperson reads "angles", "sources", "words", never a file name.
"""
from __future__ import annotations

import json
import re

import studiolib as L
from studiolib import esc, plural

# Extra icons for the wall (24 x 24, stroked), merged into the page's sprite by build_studio.py
# and used by card.py too.
WALL_ICONS = {
    "building": '<path d="M4 21V5a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v16"/><path d="M16 9h2a2 2 0 0 1 2 2v10"/><path d="M8 7h4M8 11h4M8 15h4M2 21h20"/>',
    "globe": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18"/><path d="M12 3a14 14 0 0 1 0 18a14 14 0 0 1 0-18z"/>',
    "scale": '<path d="M12 4v16M8 20h8M5 7h14"/><path d="M5 7l-3 6a3 3 0 0 0 6 0z"/><path d="M19 7l-3 6a3 3 0 0 0 6 0z"/>',
    "chip": '<rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4"/>',
    "layout": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18M9 9v11"/>',
    "link": '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1"/><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v6"/><path d="M12 7.5v.01"/>',
    "quote": '<path d="M6 7h5v5c0 3-1.6 5-4.5 6"/><path d="M14 7h5v5c0 3-1.6 5-4.5 6"/>',
    "gauge": '<path d="M4 18a8 8 0 1 1 16 0"/><path d="M12 18l4-6"/>',
    "user": '<circle cx="12" cy="8" r="4"/><path d="M4 21c1-4 4-6 8-6s7 2 8 6"/>',
    "layers": '<path d="M12 3 2 8l10 5 10-5z"/><path d="M2 13l10 5 10-5"/>',
    "pause": '<path d="M9 5v14M15 5v14"/>',
    "next": '<path d="M9 6l6 6-6 6"/>',
}

LENS_ICON = {"customer": "building", "users": "users", "industry": "globe", "processes": "route", "peers": "scale",
             "technology": "chip", "ux": "layout", "brand": "palette", "inputs": "folder"}
KIND_ICON = {"source": "link", "fact": "info", "quote": "quote", "term": "book", "process": "route", "kpi": "gauge",
             "colour": "palette", "persona": "user", "question": "question", "theme": "layers"}
COUNTS = [("sources", "Sources", "link"), ("facts", "Facts", "info"), ("terms", "Words", "book"),
          ("processes", "Processes", "route"), ("kpis", "Measures", "gauge"), ("personas", "Personas", "user"),
          ("questions", "Questions", "question")]
# What each angle looks for, in a salesperson's words (hover help, and the wall before any finding lands).
LENS_WHAT = {
    "customer": "What they do, how big they are, where they work, their plans and recent news.",
    "users": "Who uses it, what they are trying to get done and what gets in their way.",
    "industry": "How the industry works: its value chain, rules and pressures.",
    "processes": "How the work is done today, step by step, and where it breaks.",
    "peers": "How similar organisations do it (never named in anything the customer sees).",
    "technology": "The systems they most likely run and how those connect.",
    "ux": "What the best apps of this kind do now, and what to avoid.",
    "brand": "Their colours and accessibility needs, measured for readability.",
    "inputs": "Everything in the files the customer gave us.",
}
SHOW = {"themes": 6, "sources": 8, "personas": 6, "processes": 4, "terms": 8, "questions": 6, "latest": 5}
PHONE = {"themes": 3, "sources": 5, "personas": 3, "processes": 2, "terms": 4, "questions": 4}   # a phone shows fewer
LABEL_RE = re.compile(r"^([A-Za-z][A-Za-z ]{1,16}):\s+(.+)$")


def lens_icon(lid: str) -> str:
    return LENS_ICON.get(lid, "spark")


def short(lid: str, b: dict) -> str:
    for x in b["lenses"]:
        if x["id"] == lid:
            return x["short"]
    return L.LENS_SHORT.get(lid, lid.title())


def split_insight(s: str) -> list[str]:
    """'Term: con note: the paperwork' -> ['Term', 'con note: the paperwork'] (label shown as a small tag)."""
    m = LABEL_RE.match(s)
    return [m.group(1), m.group(2)] if m else ["", s]


def ago(dt) -> str:
    """Server-side fallback for the live 'n minutes ago' text that studio.js keeps current."""
    if not dt:
        return ""
    return "at " + L.fmt_when(dt).replace("today, ", "")


def _ts(dt) -> str:
    return dt.isoformat(timespec="seconds") if dt else ""


def _more(n_items: int, limit: int, what: str, ico, phone: int | None = None) -> str:
    if n_items <= limit and (phone is None or n_items <= phone):
        return ""
    only = " phone-only" if n_items <= limit else ""
    return (f'<button type="button" class="btn btn-line showmore{only}" data-more>{ico("grid")}'
            f'Show all {n_items} {esc(what)}</button>')


def _hidden(i: int, limit: int, phone: int | None = None) -> str:
    if i >= limit:
        return ' class="more-hidden"'
    return ' class="m-hide"' if phone is not None and i >= phone else ""


def _panel(icon: str, title: str, count, body: str, ico, cls: str = "", note: str = "") -> str:
    cnt = f'<span class="cnt">{esc(count)}</span>' if count not in (None, "") else ""
    return (f'<div class="rw-panel{(" " + cls) if cls else ""}"><h3>{ico(icon)}<span>{esc(title)}</span>{cnt}</h3>'
            f'{body}{note}</div>')


def _pair(a: str, b: str, wa: str = "span-6", wb: str = "span-6") -> str:
    if a and b:
        return f'<div class="cols"><div class="{wa}">{a}</div><div class="{wb}">{b}</div></div>'
    return a or b


# ---------------------------------------------------------------- pieces

def live_banner(m: dict, b: dict, ico) -> str:
    lenses = b["lenses"]
    done = sum(1 for x in lenses if x["status"] == "done")
    seg = "".join(f'<i class="sg-{esc(x["status"])}" title="{esc(x["label"])}: {esc(STATUS_WORD[x["status"]])}"></i>'
                  for x in lenses)
    if b.get("starting"):
        what = ("Web research is off, so this comes from the customer's own files." if not b.get("web") else
                f"{plural(len(lenses), 'angle')}, each looking for at least {L.LENS_MINIMUM} dated public sources. "
                "The first findings land here within a few minutes.")
        line = f'<b>Starting the research</b><span>{esc(what)}</span>'
    else:
        n = int(b["counts"].get("sources") or 0)
        last = b["latest"][0]["ts"] if b["latest"] else b["updatedAt"]
        when = (f' · last finding <time data-ago="{_ts(last)}">{esc(ago(last))}</time>' if last else "")
        line = (f'<b>Researching now</b><span>{done} of {plural(len(lenses), "angle")} done · '
                f'{plural(n, "source")} so far{when}</span>')
    tick = ""
    ins = [split_insight(s) for s in b["insights"]]
    if ins:
        data = json.dumps(ins, ensure_ascii=False).replace("</", "<\\/")
        lab, txt = ins[0]
        tick = (f'<div class="tick" data-tick><span class="tk-k">{ico("spark")}Learn while you wait</span>'
                f'<p class="tk-t" data-tick-text aria-live="off"><span class="tk-l"{"" if lab else " hidden"}>{esc(lab)}</span>'
                f'<span class="tk-x">{esc(txt)}</span></p>'
                f'<span class="tk-c"{" hidden" if len(ins) < 2 else ""}>'
                f'<button type="button" class="tk-b" data-tick-pause aria-label="Pause the tips" aria-pressed="false">{ico("pause", "ico i-pause")}{ico("play", "ico i-play")}</button>'
                f'<button type="button" class="tk-b" data-tick-next aria-label="Next tip">{ico("next")}</button></span>'
                f'<script type="application/json" data-tick-list>{data}</script></div>')
    return (f'<div class="rw-live"><span class="breathe" aria-hidden="true"></span><div class="lv-t">{line}</div>'
            f'<div class="lv-strip" aria-hidden="true">{seg}</div>{tick}</div>')


STATUS_WORD = {"done": "done", "running": "searching", "waiting": "waiting"}


def counts_strip(b: dict, ico) -> str:
    c = b["counts"]
    if not c or not any(int(c.get(k) or 0) for k, _, _ in COUNTS):
        return ""
    tiles = []
    for key, label, icon in COUNTS:
        n = int(c.get(key) or 0)
        tiles.append(f'<div class="rw-count{" zero" if not n else ""}"><b data-count="rw-{key}">{n}</b>'
                     f'<span>{ico(icon)}{esc(label)}</span></div>')
    return f'<div class="rw-counts">{"".join(tiles)}</div>'


def coverage(b: dict, ico) -> str:
    lenses = b["lenses"]
    if not lenses:
        return ""
    scale = max([x["sources"] for x in lenses] + [x["minimum"] for x in lenses] + [1])
    rows = []
    for x in lenses:
        st = x["status"]
        few = st == "done" and x["minimum"] and x["sources"] < x["minimum"]
        cls = "few" if few else st
        pct = 100 * x["sources"] / scale
        tick = (f'<em class="min" style="left:{100 * x["minimum"] / scale:.1f}%"></em>' if x["minimum"] else "")
        if few:
            status = f'{ico("alert")}{x["sources"]} of {x["minimum"]}'
        else:
            status = {"done": f'{ico("check")}Done', "running": "Searching", "waiting": "Waiting"}[st]
        aria = f'{x["label"]}: {plural(x["sources"], "source")}, minimum {x["minimum"]}, {STATUS_WORD[st]}'
        what = LENS_WHAT.get(x["id"])
        tip = f' title="{esc(what)}"' if what else ""
        rows.append(f'<li class="cov-{cls}"{tip}><span class="cl">{ico(lens_icon(x["id"]))}<b>{esc(x["label"])}</b></span>'
                    f'<span class="cbar" role="img" aria-label="{esc(aria)}"><i class="fill" data-grow="rw-g-{esc(x["id"])}" '
                    f'style="width:{pct:.1f}%"></i>{tick}</span>'
                    f'<span class="cn"><b data-count="rw-l-{esc(x["id"])}">{x["sources"]}</b> {"source" if x["sources"] == 1 else "sources"}'
                    f'<small>{plural(x["facts"], "finding")}</small></span><span class="cs">{status}</span></li>')
    done = sum(1 for x in lenses if x["status"] == "done")
    web = [x["minimum"] for x in lenses if x["id"] != "inputs"]
    if web:
        foot = (f'<p class="cov-foot"><i class="key" aria-hidden="true"></i>The mark is the minimum: at least {max(web)} dated '
                'sources for each angle, or a plain note when fewer exist.</p>')
    else:
        foot = ('<p class="cov-foot"><i class="key" aria-hidden="true"></i>Web research is off, so everything here comes from '
                'the files the customer gave us.</p>')
    pal = ""
    if b["palette"]:
        chips = "".join(f'<span class="pc"><i style="background:{esc(h)}"></i>{esc(h)}</span>' for h in b["palette"][:6])
        pal = f'<div class="pal-spot"><span>Colours spotted</span>{chips}</div>'
    head = "Where we are looking" if b["live"] else "Where we looked"
    return _panel("grid", head, f"{done} of {len(lenses)} done", f'<ol class="cov">{"".join(rows)}</ol>{pal}', ico,
                  "cov-panel", foot)


def angles(b: dict, ico) -> str:
    """Before the first finding: what each angle is looking for, so the wait teaches something."""
    rows = "".join(f'<li><span class="si">{ico(lens_icon(x["id"]))}</span><div class="sx"><b>{esc(x["label"])}</b>'
                   f'<span>{esc(LENS_WHAT.get(x["id"], ""))}</span></div></li>' for x in b["lenses"])
    return _panel("spark", "What each angle looks for", "", f'<ol class="srcs angles">{rows}</ol>', ico, "feed-panel")


def feed(b: dict, ico) -> str:
    items = b["latest"][:SHOW["latest"]]
    if not items and b.get("starting"):
        return angles(b, ico)
    if not items:
        body = ('<p class="rw-empty">Nothing yet. Each angle reports back here as it finds something: sources first, '
                'then facts, words and people.</p>')
        return _panel("activity", "Just in", "", body, ico, "feed-panel")
    rows = []
    for x in items:
        kind = x["kind"] if x["kind"] in L.KIND_WORD else "fact"
        unsure = ' <span class="unsure">To confirm</span>' if x["confidence"] == "low" else ""
        det = f'<p>{esc(x["detail"])}</p>' if x["detail"] else ""
        when = f'<time data-ago="{_ts(x["ts"])}">{esc(ago(x["ts"]))}</time>' if x["ts"] else ""
        swatch = (f' style="background:{esc(x["title"])};color:{esc(L.readable_on(x["title"]))}"'
                  if kind == "colour" and L.HEX_RE.match(x["title"]) else "")
        rows.append(f'<li data-ts="{_ts(x["ts"])}"><span class="fi k-{esc(kind)}"{swatch}>{ico(KIND_ICON.get(kind, "info"))}</span>'
                    f'<div class="fb"><span class="fk">{esc(L.dot_join(L.KIND_WORD[kind], short(x["lens"], b) if x["lens"] else ""))}{unsure}</span>'
                    f'<b>{esc(x["title"])}</b>{det}</div>{when}</li>')
    return _panel("activity", "Just in", "", f'<ol class="feed">{"".join(rows)}</ol>', ico, "feed-panel")


def themes(b: dict, ico, live: bool) -> str:
    ts = b["themes"]
    if not ts:
        return ""
    lim = SHOW["themes"]
    cards = []
    for i, t in enumerate(ts):
        chips = "".join(f'<span class="lchip">{ico(lens_icon(l))}{esc(short(l, b))}</span>' for l in t["lenses"][:4])
        tip = " · ".join(t["sourceTitles"][:8])
        tip_attr = f' title="{esc(tip)}"' if tip else ""
        src = (f'<span class="ts"{tip_attr}>{ico("link")}{plural(t["sources"], "source")}</span>'
               if t["sources"] else "")
        det = f'<p>{esc(t["detail"])}</p>' if t["detail"] else ""
        cards.append(f'<li{_hidden(i, lim, PHONE["themes"])}><div class="th"><span class="tn">{i + 1}</span>{src}</div>'
                     f'<h4>{esc(t["title"])}</h4>{det}<div class="tf">{chips}</div></li>')
    head = "What we are hearing so far" if live else "What we learnt"
    sub = ("Themes that keep coming up across the angles. They firm up as more sources arrive." if live else
           "The themes that came up again and again, each backed by more than one source.")
    return (f'<div class="rw-block"><div class="rw-sub"><h3>{ico("layers")}<span>{esc(head)}</span>'
            f'<span class="cnt">{len(ts)}</span></h3><p>{esc(sub)}</p></div>'
            f'<ol class="rw-themes">{"".join(cards)}</ol>{_more(len(ts), lim, "themes", ico, PHONE["themes"])}</div>')


def interleave(sources: list[dict], order: list[str]) -> list[dict]:
    """One source from each angle in turn, so the first rows show the breadth of the research."""
    groups: dict[str, list[dict]] = {}
    for s in sources:
        groups.setdefault(s["lens"], []).append(s)
    keys = [k for k in order if k in groups] + [k for k in groups if k not in order]
    out = []
    while any(groups[k] for k in keys):
        for k in keys:
            if groups[k]:
                out.append(groups[k].pop(0))
    return out


def sources_panel(b: dict, ico) -> str:
    src = interleave(b["sources"], [x["id"] for x in b["lenses"]])
    if not src:
        return ""
    lim = SHOW["sources"]
    rows = []
    for i, s in enumerate(src):
        meta = L.dot_join(s["publisher"], s["date"])
        lab = short(s["lens"], b) if s["lens"] else ""
        rows.append(f'<li{_hidden(i, lim, PHONE["sources"])}><span class="si" title="{esc(lab)}">{ico(lens_icon(s["lens"]))}</span>'
                    f'<div class="sx"><b>{esc(s["title"])}</b>{f"<span>{esc(meta)}</span>" if meta else ""}</div></li>')
    dated = sum(1 for s in src if s["date"])
    note = (f'<p class="pnote">{dated} of {len(src)} carry a publication date. The research notes have every link.</p>'
            if src else "")
    return _panel("link", "Sources", len(src), f'<ol class="srcs">{"".join(rows)}</ol>{_more(len(src), lim, "sources", ico, PHONE["sources"])}',
                  ico, "src-panel", note)


def personas_panel(b: dict, ico) -> str:
    ps = b["personas"]
    if not ps:
        return ""
    lim = SHOW["personas"]
    rows = []
    for i, p in enumerate(ps):
        det = f'<span class="pd">{esc(p["detail"])}</span>' if p["detail"] else ""
        rows.append(f'<li{_hidden(i, lim, PHONE["personas"])}><span class="av s{(i % 4) + 1}">{esc(L.initials(p["title"]))}</span>'
                    f'<div><b>{esc(p["title"])}</b>{det}</div></li>')
    rows = "".join(rows)
    return _panel("users", "Who it is for", len(ps), f'<ul class="people">{rows}</ul>{_more(len(ps), lim, "personas", ico, PHONE["personas"])}', ico)


def processes_panel(b: dict, ico) -> str:
    ps = b["processes"]
    if not ps:
        return ""
    lim = SHOW["processes"]
    rows = []
    for i, p in enumerate(ps):
        if p["steps"]:
            body = '<ol class="chev">' + "".join(f"<li>{esc(s)}</li>" for s in p["steps"][:7]) + "</ol>"
        else:
            body = f'<p>{esc(p["detail"])}</p>' if p["detail"] else ""
        rows.append(f'<li{_hidden(i, lim, PHONE["processes"])}><b>{esc(p["title"])}</b>{body}</li>')
    return _panel("route", "How the work is done", len(ps),
                  f'<ol class="procs">{"".join(rows)}</ol>{_more(len(ps), lim, "processes", ico, PHONE["processes"])}', ico)


def glossary_panel(b: dict, ico) -> str:
    ts = b["terms"]
    if not ts:
        return ""
    lim = SHOW["terms"]
    rows = "".join(f'<div{_hidden(i, lim, PHONE["terms"])}><dt>{esc(t["title"])}</dt><dd>{esc(t["detail"]) or "&nbsp;"}</dd></div>'
                   for i, t in enumerate(ts))
    return _panel("book", "Words you will hear", len(ts), f'<dl class="gloss">{rows}</dl>{_more(len(ts), lim, "words", ico, PHONE["terms"])}', ico)


def questions_panel(b: dict, ico) -> str:
    qs = b["questions"]
    if not qs:
        return ""
    lim = SHOW["questions"]
    rows = []
    for i, q in enumerate(qs):
        meta = L.dot_join(q["detail"], short(q["lens"], b) if q["lens"] else "")
        rows.append(f'<li{_hidden(i, lim, PHONE["questions"])}><b>{esc(q["title"])}</b>{f"<span>{esc(meta)}</span>" if meta else ""}</li>')
    return _panel("question", "Questions to ask", len(qs), f'<ol class="qs">{"".join(rows)}</ol>{_more(len(qs), lim, "questions", ico, PHONE["questions"])}', ico)


# ---------------------------------------------------------------- the section

def h_wall(m: dict, ico, href) -> str:
    b = m.get("board")
    if not b:
        return ""
    live = bool(b["live"])
    cust = m["customer"]
    n_src = len(b["sources"]) or int(b["counts"].get("sources") or 0)
    links = []
    if b.get("researchMd"):
        links.append(f'<a class="link" href="{href(m, b["researchMd"])}" target="_blank" rel="noopener">{ico("doc")}'
                     'Read the research notes</a>')
    ex = m.get("expert")
    if ex and ex.get("html"):
        links.append(f'<a class="btn btn-dark" href="{href(m, ex["html"])}" target="_blank" rel="noopener">{ico("spark")}'
                     'Open the Instant Expert</a>')
    if b.get("starting"):
        sub = f"Research on {cust} has just started. Watch this space fill in as each angle reports back."
    elif live:
        sub = f"Filling in live as the research on {cust} runs. Nothing to do here: just watch it grow."
    else:
        when = f" Finished {L.fmt_when(b['updatedAt'])}." if b["updatedAt"] else ""
        sub = (f"Everything we found about {cust}, from {plural(n_src, 'source')} and "
               f"{plural(len(b['lenses']), 'angle')}.{when}")
    link_html = f'<div class="rw-links">{" ".join(links)}</div>' if links else ""
    head = (f'<div class="sec-head"><div class="t"><h2 id="rw-h">Research wall</h2><p>{esc(sub)}</p></div>'
            f'{link_html}</div>')
    parts = [head]
    if live:
        parts.append(live_banner(m, b, ico))
    parts.append(counts_strip(b, ico))
    if live:
        parts.append(_pair(coverage(b, ico), feed(b, ico), "span-7", "span-5"))
        parts.append(themes(b, ico, True))
        parts.append(_pair(sources_panel(b, ico), personas_panel(b, ico)))
        parts.append(_pair(processes_panel(b, ico), glossary_panel(b, ico)))
        parts.append(questions_panel(b, ico))
    else:
        parts.append(themes(b, ico, False))
        parts.append(_pair(coverage(b, ico), sources_panel(b, ico)))
        rest = [p for p in (personas_panel(b, ico), processes_panel(b, ico), glossary_panel(b, ico), questions_panel(b, ico)) if p]
        for i in range(0, len(rest), 2):
            parts.append(_pair(rest[i], rest[i + 1] if i + 1 < len(rest) else ""))
    attrs = ' data-live-reload="20"' if live else ""
    return (f'<section id="research-wall" class="wall{" is-live" if live else ""}" aria-labelledby="rw-h"{attrs}>'
            + "".join(p for p in parts if p) + "</section>")


def live_progress(b: dict | None) -> str:
    """A small strip under the Research step in the journey sidebar while research runs."""
    if not b or not b.get("live") or not b["lenses"]:
        return ""
    done = sum(1 for x in b["lenses"] if x["status"] == "done")
    seg = "".join(f'<i class="sg-{esc(x["status"])}"></i>' for x in b["lenses"])
    return (f'<a class="st-live" href="#research-wall"><span class="lv-strip" aria-hidden="true">{seg}</span>'
            f'<span>{done} of {plural(len(b["lenses"]), "angle")} done</span></a>')
