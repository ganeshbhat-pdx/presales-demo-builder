"""For PDX Guide: the HTML page printed to the PDF (see build_guide.py).

Sections: the cover, contents, 1 the project on one page, 2 the walkthrough chapter by chapter
(every app sentence a numbered step with its screen, the element lit and a close up; actions as
before, during and after), 3 the run of the demo, 4 words and processes, 5 rules and roles,
6 traps, recovery and questions, 7 a one-page cheat sheet.
"""
from __future__ import annotations

import hashlib
import html
import re
import shutil
from pathlib import Path

from guide import guidelib as gl

ASSETS = Path(__file__).resolve().parents[1] / "brd" / "assets"

# printed widths of the screen pictures, in mm, and their height over width
W_SINGLE, W_BIG, W_PHONE, W_SEQ, W_SEQ_PHONE, W_THUMB = 104.0, 150.0, 41.0, 51.0, 30.0, 52.0
RATIO = {"desktop": 900 / 1440, "phone": 844 / 390}
BADGE_MM = 5.6


def esc(s) -> str:
    return html.escape(str(s if s is not None else ""), quote=True)


def md(s) -> str:
    """The presenter script's two marks: **label** and `key`."""
    t = esc(s)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    return re.sub(r"`(.+?)`", r"<code>\1</code>", t)


def plural(n: int, one: str, many: str | None = None) -> str:
    return f"{n} {one if n == 1 else (many or one + 's')}"


def mins(t: float) -> str:
    m = int(t)
    s = int(round((t - m) * 60))
    return f"{m}:{s:02d}"


def num(v) -> str:
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return f"{v:,}" if isinstance(v, int) else str(v if v is not None else "")


def cap1(s: str) -> str:
    return s[:1].upper() + s[1:] if s else s


class Pictures:
    """Print copies of the screen pictures, and the close ups cut from them, in 04_Demo/guide/img/."""

    def __init__(self, g: gl.Guide):
        self.g = g
        self.dir = gl.guide_dir(g.root) / "img"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.made: set = set()

    def _out(self, name: str, src: Path) -> tuple[Path, bool]:
        out = self.dir / name
        self.made.add(name)
        return out, (out.is_file() and out.stat().st_mtime >= src.stat().st_mtime)

    def copy(self, b: str | None, size: str = "L") -> str | None:
        src = self.g.bank.img(b)
        if not src or not Path(src).is_file():
            return None
        from PIL import Image
        out, ok = self._out(f"{b}-{size}.jpg", Path(src))
        if not ok:
            with Image.open(src) as im:
                im = im.convert("RGB")
                phone = im.width < im.height
                w = {"L": 640 if phone else 1400, "M": 380 if phone else 760}[size]
                if im.width > w:
                    im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
                im.save(out, "JPEG", quality=80 if size == "L" else 78, optimize=True, progressive=True)
        return "img/" + out.name

    def inset(self, b: str | None, box) -> dict:
        """A close up of the element. mode "normal" (a magnified crop), "wide" (a long thin element, cut
        tight so it can run the width of the page) or "whole" (a large area: the screen already shows it).
        Returns {"mode", "src", "rel" (the element inside the crop, per cent), "ratio" (height over width)}."""
        src = self.g.bank.img(b)
        if not src or not box or not Path(src).is_file():
            return {"mode": "none"}
        phone = self.g.bank.wants[b]["vp"] == "phone"
        if (box[3] > 30 and box[2] > 60) if phone else (box[2] > 42 and box[3] > 26):
            return {"mode": "whole"}
        from PIL import Image
        w = self.g.bank.wants[b]
        vw = gl.eb.VIEWPORTS[w["vp"]][0]
        wide = box[2] > 42 and not phone
        key = hashlib.sha1(f"{b}{box}{wide}".encode()).hexdigest()[:8]
        out, ok = self._out(f"{b}-z{key}.jpg", Path(src))
        with Image.open(src) as im:
            W, H = im.size
            s = W / vw
            bx, by, bw, bh = (box[0] * W / 100, box[1] * H / 100, box[2] * W / 100, box[3] * H / 100)
            if wide:
                pad = 14 * s
                cw = bw + 2 * pad
                ch = max(bh + 2 * pad, cw / 7.0)
            else:
                pad = max(26 * s, 0.22 * bw, 0.22 * bh)
                cw, ch = max(bw + 2 * pad, 250 * s), max(bh + 2 * pad, 120 * s)
                if ch / cw > 1.15:
                    cw = ch / 1.15
                if cw / ch > 3.0:
                    ch = cw / 3.0
            cw, ch = min(cw, W), min(ch, H)
            cx, cy = bx + bw / 2, by + bh / 2
            x0 = min(max(0, cx - cw / 2), W - cw)
            y0 = min(max(0, cy - ch / 2), H - ch)
            if not ok:
                crop = im.convert("RGB").crop((round(x0), round(y0), round(x0 + cw), round(y0 + ch)))
                lim = 1600 if wide else 1000
                if crop.width > lim:
                    crop = crop.resize((lim, round(crop.height * lim / crop.width)), Image.LANCZOS)
                crop.save(out, "JPEG", quality=84, optimize=True)
        rel = [(bx - x0) / cw * 100, (by - y0) / ch * 100, bw / cw * 100, bh / ch * 100]
        return {"mode": "wide" if wide else "normal", "src": "img/" + out.name, "rel": rel, "ratio": ch / cw}

    def tidy(self) -> None:
        for p in self.dir.glob("*.jpg"):
            if p.name not in self.made:
                p.unlink()


class Doc:
    def __init__(self, g: gl.Guide):
        self.g = g
        self.pics = Pictures(g)
        self.pages: dict = {}
        self.toc: list = []      # (anchor, number, title, level)
        self.img_count = 0
        self.tight: set = set()  # sections printed tighter so they keep to one page ("project", "cheat")

    # ------------------------------------------------------------ small parts
    def pg(self, anchor: str) -> str:
        return str(self.pages.get(anchor, ""))

    def vp(self, b) -> str:
        return (self.g.bank.wants.get(b or "") or {}).get("vp") or "desktop"

    def ring_html(self, box, n=None, fw: float = W_SINGLE, ratio: float = RATIO["desktop"], near=None, pad_mm: float = 0.7,
                  taken: list | None = None) -> str:
        """A red ring round the element (box in per cent of the picture) and, with n, its numbered badge
        just outside the ring where it covers none of the words near it."""
        if not box:
            return ""
        fh = fw * ratio
        x, y, w, h = box
        px, py = pad_mm / fw * 100, pad_mm / fh * 100
        x0, y0 = max(0.0, x - px), max(0.0, y - py)
        x1, y1 = min(100.0, x + w + px), min(100.0, y + h + py)
        out = f'<i class="ring" style="left:{x0:.2f}%;top:{y0:.2f}%;width:{x1 - x0:.2f}%;height:{y1 - y0:.2f}%"></i>'
        if n is None:
            return out
        bw, bh = BADGE_MM / fw * 100, BADGE_MM / fh * 100
        # where the badge may sit, in order of preference: beside, above, below, after, then the corners
        spots = [(x0 - 0.62 * bw, y0 + 0.5 * bh), (x0 + 0.5 * bw, y0 - 0.62 * bh), (x0 + 0.5 * bw, y1 + 0.62 * bh),
                 (x1 + 0.62 * bw, y0 + 0.5 * bh), (x0 - 0.45 * bw, y0 - 0.45 * bh), (x1 + 0.45 * bw, y0 - 0.45 * bh),
                 (x1 - 0.5 * bw, y0 - 0.62 * bh), (x0 - 0.45 * bw, y1 + 0.45 * bh), (x1 + 0.45 * bw, y1 + 0.45 * bh)]
        cands = [c for c in spots if bw / 2 <= c[0] <= 100 - bw / 2 and bh / 2 <= c[1] <= 100 - bh / 2]
        cands.append((x0 + 0.62 * bw, y0 + 0.62 * bh))     # inside the ring's corner, when nothing else fits
        rects = [r for r in near or [] if isinstance(r, (list, tuple)) and len(r) == 4]

        def area(a, rs):
            return sum(max(0.0, min(a[0] + a[2], r[0] + r[2]) - max(a[0], r[0])) * max(0.0, min(a[1] + a[3], r[1] + r[3]) - max(a[1], r[1]))
                       for r in rs)

        def covered(c):     # words covered, and (ten times worse) another badge
            a = [c[0] - bw / 2, c[1] - bh / 2, bw, bh]
            b = [a[0] - 0.6, a[1] - 0.6, a[2] + 1.2, a[3] + 1.2]
            return area(a, rects) + 10 * area(b, taken or [])
        pick = min(cands, key=lambda c: (round(covered(c), 3), cands.index(c)))
        if taken is not None:
            taken.append([pick[0] - bw / 2, pick[1] - bh / 2, bw, bh])
        return out + f'<b class="badge" style="left:{pick[0]:.2f}%;top:{pick[1]:.2f}%">{esc(n)}</b>'

    def shot(self, b, pins=(), cls: str = "", lit: bool = True, size: str = "L", alt: str = "", fw: float | None = None) -> str:
        """A screen picture with its elements ringed. pins: (number, box, near)."""
        src = self.pics.copy(b, size)
        if not src:
            return '<div class="problem">The screen picture is missing.</div>'
        self.img_count += 1
        phone = self.vp(b) == "phone"
        fw = fw or (W_PHONE if phone else (W_BIG if "big" in cls else W_SINGLE))
        boxes = [p[1] for p in pins if p[1]]
        # each badge keeps clear of the words near its element and of the other rings on the same screen
        taken: list = []
        rings = "".join(self.ring_html(p[1], p[0], fw, RATIO[self.vp(b)],
                                        list(p[2] if len(p) > 2 and p[2] else []) + [x for x in boxes if x is not p[1]], taken=taken)
                         for p in pins if p[1])
        style = f"width:{fw + 3:.1f}mm" if phone else f"width:{fw:.1f}mm"
        return (f'<figure class="shot{" phone" if phone else ""}{" " + cls if cls else ""}{" lit" if lit and rings else ""}" style="{style}">'
                f'<div class="scr"><img src="{src}" alt="{esc(alt)}">{rings}</div></figure>')

    def closeup(self, b, box, n=None, label: str = "", width_mm: float = 60) -> tuple[str, str]:
        """(html, mode) for the close up of an element; see Pictures.inset for the modes."""
        z = self.pics.inset(b, box)
        cap = f'<div class="icap">Close up{" <b>" + esc(n) + "</b>" if n is not None else ""}{": " + esc(label) if label else ""}</div>'
        if z["mode"] == "none":
            return "", "none"
        if z["mode"] == "whole":
            return (cap + '<div class="bignote">The lit area is a large part of the screen, so the screen above shows it whole.</div>'), "whole"
        self.img_count += 1
        return (cap + f'<figure class="inset" style="width:{width_mm:.0f}mm"><div class="scr"><img src="{z["src"]}" alt="Close up of {esc(label or "the element")}">'
                + self.ring_html(z["rel"], None, width_mm, z["ratio"], pad_mm=0.9) + "</div></figure>"), z["mode"]

    def thumb(self, b, box=None, size: str = "M", alt: str = "", fw: float = W_THUMB) -> str:
        src = self.pics.copy(b, size)
        if not src:
            return ""
        self.img_count += 1
        phone = self.vp(b) == "phone"
        return (f'<figure class="thumb{" lit" if box else ""}{" phone" if phone else ""}"><div class="scr"><img src="{src}" alt="{esc(alt)}">'
                f'{self.ring_html(box, None, fw, RATIO[self.vp(b)])}</div></figure>')

    def who(self, h: str) -> str:
        r = gl.role_of(h)
        if not r:
            return ""
        persona, name = self.g.persona(r)
        return f"{persona}, {name}" if persona else name

    def meta(self, fr: dict | None, stacked: bool = False) -> str:
        if not fr or not fr.get("hash"):
            return ""
        title = self.g.scene_title(fr["hash"])
        who = self.who(fr["hash"])
        bits = [f"<b>Screen:</b> {esc(title)}"]
        if who:
            bits.append(f"<b>As</b> {esc(who)}")
        bits.append(f"<b>Deep link:</b> <code>{esc(fr['hash'])}</code>")
        if stacked:
            return '<div class="stmeta stacked">' + "".join(f"<div>{b}</div>" for b in bits) + "</div>"
        return '<div class="stmeta">' + " &#183; ".join(bits) + "</div>"

    def dosay(self, st: dict) -> str:
        out = ""
        if st.get("do"):
            out += f'<div class="dosay"><span class="lab">DO</span><span>{md(st["do"])}</span></div>'
        if st.get("say"):
            out += f'<div class="dosay"><span class="lab">SAY</span><q>{md(st["say"])}</q></div>'
        if st.get("note"):
            out += f'<div class="dosay note"><span class="lab">NOTE</span><span>{md(st["note"])}</span></div>'
        return out

    def problems(self, st: dict) -> str:
        return "".join(f'<div class="problem">{esc(p)}.</div>' for p in st.get("problems") or [])

    # ------------------------------------------------------------ cover and contents
    def cover(self) -> str:
        g = self.g
        d = g.data
        title = f"{esc(g.customer())}<br>{esc(g.app())} demo"
        c = g.counts()
        demo_min = (g.script or {}).get("minutes")
        parts = len((g.script or {}).get("parts") or [])
        open_dec = sum(1 for x in g.reqs.get("decisions") or [] if isinstance(x, dict) and not x.get("answer"))
        stats = [(c["appSentences"], "sentences, each beside its screen"), (c["pictures"], "screens from the prototype"),
                 (f"{demo_min}" if demo_min else "-", f"minute demo in {plural(parts, 'part')}" if parts else "minute demo"),
                 (open_dec, "decisions to ask the room")]
        meta = []
        if d.get("demoDate"):
            meta.append(f"<span>Demo {esc(gl.fmt_date(d['demoDate']))}</span>")
        meta.append(f"<span>Prepared {esc(gl.fmt_date(gl.dcstate.now_iso()))}</span>")
        eng = (d.get("engagement") or {}).get("label")
        if eng:
            meta.append(f"<span>{esc(eng)}</span>")
        # the product on the cover: the first signed-in desktop screen of the demo, and the first phone screen
        desk = phone = None
        for c_ in g.walk:
            for st in c_["steps"]:
                fr = st.get("frame") or {}
                b = fr.get("bid")
                if not b or not g.bank.img(b):
                    continue
                if self.vp(b) == "phone":
                    phone = phone or b
                elif gl.role_of(fr.get("hash")):
                    desk = desk or b
        if not desk:
            desk = next((b for b, w in g.bank.wants.items() if w["img"] and w["vp"] == "desktop"), None)
        dev = ""
        if desk or phone:
            dev = '<div class="devices' + ("" if desk and phone else " one") + '">'
            if desk:
                dev += (f'<div class="browser"><div class="bar"><i></i><i></i><i></i><span>{esc(g.app())}</span></div>'
                        f'<img src="{self.pics.copy(desk, "L")}" alt="{esc(g.scene_title(g.bank.wants[desk]["hash"]))}"></div>')
                self.img_count += 1
            if phone:
                dev += f'<div class="phone"><img src="{self.pics.copy(phone, "L")}" alt="{esc(g.scene_title(g.bank.wants[phone]["hash"]))}"></div>'
                self.img_count += 1
            dev += "</div>"
        stats_html = "".join(f"<div><b>{esc(v)}</b><span>{esc(k)}</span></div>" for v, k in stats)
        return (f'<section class="navypage cover"><img class="logo" src="img/PhoenixDX_logo_negative.png" alt="PhoenixDX">'
                f'<div class="k">For PDX Guide</div><div class="t">{title}<div class="rule"></div>'
                f'<div class="s">Everything the For PDX walkthrough says, in order, with the exact screen for every '
                f'sentence and the element it talks about lit and magnified. Read it once and you can run the demo.</div>'
                f'<div class="m">{"".join(meta)}</div><div class="int">PhoenixDX internal. Never share with the customer.</div></div>'
                f'<div class="band{"" if dev else " photo"}"><img src="img/cover.jpg" alt=""></div>{dev}'
                f'<div class="stats">{stats_html}</div>'
                f'<div class="cfoot"><span>1&#160;&#160;&#160;&#160;Internal</span><span>PhoenixDX&#174;</span></div></section>')

    def contents(self) -> str:
        rows = []
        for anchor, n, title, level in self.toc:
            cls = ' class="sub"' if level == 2 else ""
            rows.append(f'<tr{cls}><td class="tn">{esc(n)}</td><td class="tt"><a href="#{anchor}">{esc(title)}</a></td>'
                        f'<td class="tp">{self.pg(anchor)}</td></tr>')
        return f'<section class="front"><h1 class="contents">Contents</h1><table class="toc">{"".join(rows)}</table></section>'

    def sec(self, n: int, key: str, title: str, lede: str = "") -> str:
        anchor = f"s-{key}"
        self.toc.append((anchor, str(n), title, 1))
        return (f'<h1 class="sec" id="{anchor}"><span class="n">{n}</span>{esc(title)}</h1>'
                + (f'<p class="lede">{lede}</p>' if lede else ""))

    # ------------------------------------------------------------ 1 the project
    def project(self) -> str:
        g, d = self.g, self.g.data
        tight = "project" in self.tight
        ex = g.expert or {}
        c60 = ex.get("customer60") or {}
        h = [f'<section class="project{" tight" if tight else ""}">',
             self.sec(1, "project", "The project on one page",
                      f"Who {esc(g.customer())} are, what they want, and how this demo is set up. People are named by role only.")]
        for n in g.notices:
            h.append(f'<div class="notice"><b>Please note.</b> {esc(n)}</div>')
        one = (c60.get("oneLiner") or {}).get("text") if isinstance(c60.get("oneLiner"), dict) else None
        if not one:
            ch = self.find_chapter("The client")
            one = ch["sentences"][0] if ch and ch["sentences"] else ""
        want_label = "What they want"
        wants = [x.get("text") for x in c60.get("wantFromUs") or [] if isinstance(x, dict) and x.get("text")]
        if not wants:
            ch = self.find_chapter("Why this project exists")
            items = ((ch or {}).get("visual") or {}).get("data", {}).get("items") or []
            wants = [f"{it.get('label')}: {it.get('text')}" if isinstance(it, dict) and it.get("label") else
                     str(it.get("text") if isinstance(it, dict) else it)
                     for it in items if not (isinstance(it, dict) and it.get("tone") == "warn")]
            if wants:
                want_label = "Their pain, and what winning looks like"
        if not wants:
            wants = [r.get("title") for r in g.reqs.get("requirements") or [] if r.get("moscow") == "must"][:5]
        eng = d.get("engagement") or {}
        eng_txt = esc(eng.get("label") or "Not decided yet")
        if eng.get("type"):
            eng_txt += (' <span class="chip">confirmed</span>' if eng.get("confirmed") else ' <span class="chip red">to confirm</span>')
            if not eng.get("confirmed") and eng.get("confidence"):
                eng_txt += f' <span class="muted">(worked out from the documents, {esc(eng["confidence"])} confidence)</span>'
        stack = ", ".join(esc(x) for x in eng.get("stack") or []) or "To be decided"
        ptype = {"new-build": "A new build: there is no old system, so the demo compares their day today with the day in the app.",
                 "modernisation": "A modernisation: the jobs, rules and words stay theirs; the way of working changes."}.get(
                     d.get("projectType"), esc(d.get("projectType") or ""))
        release = {"single": "one release", "phased": "phased releases"}.get(d.get("releaseModel"), "")
        room = [cap1(x.strip()) for x in re.split(r"[,;]| and ", str(d.get("audience") or "")) if x.strip()]
        sc = g.script or {}
        run = ""
        if sc.get("parts"):
            run = (f"{esc(sc.get('minutes'))} minutes in {plural(len(sc['parts']), 'part')}"
                   + (f", or {esc(sc['cut'].get('minutes'))} minutes in the short version" if isinstance(sc.get("cut"), dict) else ""))
        personas = []
        for r in g.demo.get("roles") or g.reqs.get("roles") or []:
            p, nm = g.persona(r.get("id"))
            personas.append(f"<li>{esc(nm)}{': ' + esc(p) if p else ''}</li>")
        lim = 4 if tight else 5
        does = self.find_chapter("What the app does")
        does_t = does["sentences"][0] if does and does["sentences"] else ""
        facts = [
            ("The customer", esc(one) or esc(g.customer())),
            (want_label, "<ul>" + "".join(f"<li>{esc(w)}</li>" for w in wants[:lim]) + "</ul>" if wants else "Not recorded yet"),
            ("Engagement", eng_txt),
            ("Likely stack", stack),
            ("Project type", ptype + (f" Planned as {release}." if release else "")),
            ("Demo date", esc(gl.fmt_date(d.get("demoDate"))) or "Not set yet"),
            ("Who is in the room", "<ul>" + "".join(f"<li>{esc(x)}</li>" for x in room[:6]) + "</ul>" if room else "Not recorded yet"),
            ("The people in the prototype (all invented)", "<ul>" + "".join(personas) + "</ul>" if personas else "Not built yet"),
            ("The demo", run or "No presenter script yet"),
        ]
        if does_t:
            facts.insert(2, (f"What {esc(g.app())} does", esc(does_t)))
        h.append('<div class="facts">' + "".join(f'<div class="fact"><div class="fk">{k}</div><div class="fv">{v}</div></div>'
                                                for k, v in facts) + "</div>")
        r = g.reqs
        stats = [(len(r.get("requirements") or []), "requirements"), (len(r.get("roles") or []), "roles"),
                 (len(r.get("rules") or []), "business rules"),
                 (sum(1 for x in r.get("decisions") or [] if not x.get("answer")), "open decisions")]
        h.append('<div class="ministats">' + "".join(f"<div><b>{v}</b><span>{k}, counted from the register</span></div>"
                                                     for v, k in stats) + "</div>")
        if g.run:
            rows = "".join(f'<tr><td class="k">{r["n"]}</td><td><b>{esc(r["part"].get("title") or "")}</b></td>'
                           f'<td>{esc(r["persona"] + ", " if r["persona"] else "")}{esc(r["roleName"]) or "Nobody signed in"}</td>'
                           f'<td>{mins(r["start"])}</td><td>{esc(r["part"].get("minutes"))} min</td></tr>' for r in g.run)
            h.append('<table class="glance"><thead><tr><th style="width:6%">Part</th><th>The demo at a glance</th><th style="width:34%">Signed in as</th>'
                     f'<th style="width:11%">Starts</th><th style="width:11%">Runs</th></tr></thead><tbody>{rows}</tbody></table>')
        h.append('<div class="legend">'
                 '<div class="card"><b>Red ring and number.</b> The element the sentence talks about, on the exact screen '
                 'the walkthrough shows while it is spoken; the rest is dimmed.</div>'
                 '<div class="card"><b>Close up.</b> The same element magnified beside the screen, so you can read it.</div>'
                 '<div class="card"><b>Before, during, after.</b> Each action (a drag, an approval, a search): the screen '
                 'before, what you act on, and the result.</div></div>')
        made = " &#183; ".join(f"{esc(lbl)} <span class=nw>{esc(gl.fmt_time(gl.mtime(p)))}</span>" for lbl, p in g.sources)
        h.append(f'<div class="made"><b>Made from the same files the walkthrough plays from:</b> {made}</div></section>')
        return "".join(h)

    def find_chapter(self, title: str) -> dict | None:
        t = title.lower()
        return next((c for c in self.g.walk if c["title"].lower().startswith(t)), None)

    # ------------------------------------------------------------ 2 the walkthrough
    def walkthrough(self) -> str:
        g = self.g
        lede = ("The For PDX walkthrough, chapter by chapter and sentence by sentence. In the chapters about the app, every "
                "sentence is a numbered step with the screen it is spoken over.") if g.briefing else (
                "The demo, part by part, from the presenter script: each step with its screen and the element it points at.")
        h = [self.sec(2, "walk", "The walkthrough, step by step", lede)]
        for c in g.walk:
            anchor = f"ch-{c['id']}"
            num_ = f"2.{c['n']}"
            self.toc.append((anchor, num_, c["title"], 2))
            head = f'<h2 class="ch" id="{anchor}"><span class="n">{num_}</span>{esc(c["title"])}</h2>'
            kick = self.kicker(c)
            if kick:
                head += f'<div class="kick">{kick}</div>'
            pieces = self.app_chapter(c) if c["app"] else self.text_chapter(c)
            # the heading never sits alone at the foot of a page: it keeps with what follows it
            k = 0
            while k < len(pieces) - 1 and pieces[k][0] == "lead":
                k += 1
            first = "".join(p[1] for p in pieces[:k + 1])
            h.append(f'<div class="chhead">{head}{first}</div>' + "".join(p[1] for p in pieces[k + 1:]))
        return "".join(h)

    def kicker(self, c: dict) -> str:
        g = self.g
        if not c.get("part"):
            return ""
        parts = [p for p in (g.script or {}).get("parts") or [] if isinstance(p, dict)]
        p = next((x for x in parts if x.get("id") == c["part"]), None)
        if not p:
            return ""
        n = parts.index(p) + 1
        bits = [f"<b>Demo part {n} of {len(parts)}</b>" + (f", {esc(p.get('minutes'))} minutes" if p.get("minutes") else "")]
        roles = []
        for st in c["steps"]:
            r = gl.role_of((st.get("frame") or {}).get("hash"))
            if r and r not in roles:
                roles.append(r)
        if not roles and p.get("role"):
            roles = [p["role"]]
        if roles:
            names = []
            for r in roles:
                persona, name = g.persona(r)
                names.append(f"{esc(persona)}, {esc(name)}" if persona else esc(name))
            bits.append("Signed in as " + " then ".join(names))
        return " &#183; ".join(bits)

    def app_chapter(self, c: dict) -> list:
        out = []
        flow = c["flow"]
        i = 0
        while i < len(flow):
            it = flow[i]
            if it["type"] == "lead":
                out.append(("lead", f'<p class="lead">{esc(it["text"])}</p>'))
                i += 1
                continue
            b = (it.get("frame") or {}).get("bid")
            j = i
            while (j + 1 < len(flow) and flow[j + 1]["type"] == "step" and not it.get("seq") and not flow[j + 1].get("seq")
                   and b and (flow[j + 1].get("frame") or {}).get("bid") == b):
                j += 1
            out.append(("block", self.scene_block(flow[i:j + 1]) if j > i else self.step(it)))
            i = j + 1
        return out

    def step_text(self, st: dict) -> str:
        t = f'<div class="ttl">{esc(st["title"])}</div>' if st.get("title") else ""
        return t + f'<p class="said">{esc(" ".join(st["sentences"]))}</p>' + self.dosay(st)

    def step(self, st: dict) -> str:
        fr = st.get("frame") or {}
        b = fr.get("bid")
        anchor = f'st-{st.get("chapter")}-{st["n"]}'
        h = [f'<div class="step" id="{esc(anchor)}"><div class="sthead"><span class="sn">{st["n"]}</span>'
             f'<div class="stx">{self.step_text(st)}</div></div>']
        label = st.get("label") or st.get("title") or ""
        if st.get("seq"):
            h.append(self.sequence(st))
            h.append(self.meta(fr))
        elif b and self.g.bank.img(b):
            phone = self.vp(b) == "phone"
            pins = [(st["n"], st.get("box"), st.get("near"))]
            shot = self.shot(b, pins, alt=self.g.scene_title(fr.get("hash", "")))
            z, mode = self.closeup(b, st.get("box"), st["n"], label, 80 if phone else 64)
            if mode == "wide":
                h.append(f'<div class="stfig">{shot}<div class="icol">{self.meta(fr, stacked=True)}</div></div>')
                z, _m = self.closeup(b, st.get("box"), st["n"], label, 174)
                h.append(f'<div class="widez">{z}</div>')
            else:
                h.append(f'<div class="stfig">{shot}<div class="icol">{z}</div></div>')
                h.append(self.meta(fr))
        else:
            h.append(self.meta(fr))
        h.append(self.problems(st))
        h.append("</div>")
        return "".join(h)

    def sequence(self, st: dict) -> str:
        seq = st["seq"]
        phone = any(self.vp(f["bid"]) == "phone" for f in seq)
        fw = W_SEQ_PHONE if phone else W_SEQ
        caps = {"Before": "the screen before", "During": "what you act on", "After": "the result"}
        if seq[-1].get("ends"):
            caps["After"] = "the screen the step ends on"
        h = [f'<div class="seq{" phone" if phone else ""}">']
        for k, f in enumerate(seq):
            if k:
                h.append('<div class="arrow"></div>')
            src = self.pics.copy(f["bid"], "M")
            self.img_count += 1
            if f["label"] == "During" and f.get("pin"):
                cap = md(st.get("do") or "Act on the lit element")
            else:
                cap = esc(self.g.scene_title(f["hash"])) + (f", as {esc(self.who(f['hash']))}" if k == 0 and self.who(f["hash"]) else "")
            h.append(f'<div class="fr" style="width:{fw:.0f}mm"><div class="fl"><i>{k + 1}</i>{esc(f["label"])} <span>{esc(caps.get(f["label"], ""))}</span></div>'
                     f'<figure class="fr-img{" lit" if f.get("box") else ""}"><div class="scr">'
                     f'<img src="{src}" alt="{esc(f["label"])}: {esc(self.g.scene_title(f["hash"]))}">'
                     f'{self.ring_html(f.get("box"), None, fw, RATIO[self.vp(f["bid"])])}</div></figure>'
                     f'<div class="fcap">{cap}</div></div>')
        h.append("</div>")
        # the close ups: what you act on, and the result
        zs = [f for f in seq if f.get("box")]
        if zs:
            width = 84 if len(zs) > 1 else 110
            cells = []
            pair = zs[-2:]
            for k, f in enumerate(pair):
                lab = {"During": "what you act on", "After": caps["After"]}.get(f["label"], f["label"].lower())
                z, _m = self.closeup(f["bid"], f["box"], f'{st["n"]}{"ab"[k] if len(pair) > 1 else ""}', lab, width)
                cells.append(f'<div class="zc">{z}</div>')
            h.append('<div class="zrow">' + "".join(cells) + "</div>")
        return "".join(h)

    def scene_block(self, steps: list) -> str:
        b = steps[0]["frame"]["bid"]
        if not self.g.bank.img(b):
            return "".join(self.step(s) for s in steps)
        phone = self.vp(b) == "phone"
        fig = self.shot(b, [(s["n"], s.get("box"), s.get("near")) for s in steps], cls="" if phone else "big", lit=False,
                        alt=self.g.scene_title(steps[0]["frame"]["hash"]))
        rows = []
        for s in steps:
            anchor = f'st-{s.get("chapter")}-{s["n"]}'
            label = s.get("label") or s.get("title") or ""
            z, mode = self.closeup(b, s.get("box"), s["n"], label, 46 if phone else 60)
            if mode == "wide":
                z2, _m = self.closeup(b, s.get("box"), s["n"], label, 120 if phone else 160)
                rows.append(f'<div class="srow" id="{esc(anchor)}"><span class="sn">{s["n"]}</span><div class="stx">{self.step_text(s)}'
                            f'{self.problems(s)}<div class="widez in">{z2}</div></div></div>')
            else:
                rows.append(f'<div class="srow" id="{esc(anchor)}"><span class="sn">{s["n"]}</span><div class="stx">{self.step_text(s)}'
                            f'{self.problems(s)}</div><div class="ibox">{z}</div></div>')
        meta = self.meta(steps[0]["frame"])
        if phone:
            return f'<div class="scene phone">{fig}<div class="srows">{"".join(rows)}{meta}</div></div>'
        return f'<div class="scene"><div class="keep">{fig}{rows[0]}</div>{"".join(rows[1:])}{meta}</div>'

    def text_chapter(self, c: dict) -> list:
        v = c["visual"]
        d = v.get("data") or {}
        kind = v.get("kind")
        out = []
        if c["sentences"]:
            out.append(("block", '<div class="narr"><div class="h">Said in the walkthrough</div><p>'
                        + " ".join(esc(s) for s in c["sentences"]) + "</p></div>"))
        fn = getattr(self, f"v_{kind}", None)
        if fn:
            out.append(("block", fn(d, c)))
        return out

    # -- the picture kinds that are not screens
    def heading(self, d: dict, c: dict) -> str:
        t = d.get("heading")
        return f'<h4 class="head-keep">{esc(t)}</h4>' if t and t != c["title"] else ""

    def v_title(self, d, c) -> str:
        chips = "".join(f'<span class="chip">{esc(x)}</span>' for x in d.get("chips") or [])
        return (f'<div class="intro">{"<div class=k>" + esc(d.get("kicker")) + "</div>" if d.get("kicker") else ""}'
                f'<div class="t">{esc(d.get("heading") or c["title"])}</div>'
                f'{"<div class=s>" + esc(d.get("sub")) + "</div>" if d.get("sub") else ""}'
                f'{"<div class=chips>" + chips + "</div>" if chips else ""}</div>')

    def v_bullets(self, d, c) -> str:
        items = d.get("items") or []
        layout = d.get("layout") or ("rows" if any(isinstance(x, dict) and x.get("label") for x in items) else "checks")
        h = [self.heading(d, c)]
        if layout == "checks":
            lis = []
            for x in items:
                if isinstance(x, str):
                    t = esc(x)
                else:
                    t = (f"<b>{esc(x.get('label'))}.</b> " if x.get("label") else "") + esc(x.get("text") or "")
                lis.append(f'<li><span class="tick"></span><span>{t}</span></li>')
            h.append('<ul class="checks">' + "".join(lis) + "</ul>")
        elif layout == "cards":
            cols = max(1, min(3, int(d.get("cols") or (3 if len(items) % 3 == 0 else 2))))
            cards = []
            for x in items:
                x = x if isinstance(x, dict) else {"text": x}
                th = ""
                if x.get("hash"):
                    b = c["thumbs"].get(gl.clean_hash(x["hash"]))
                    th = (f'<div class="thumbw">{self.thumb(b, alt=self.g.scene_title(x["hash"]), fw=174 / cols - 8)}</div>'
                          f'<div class="where">{esc(x.get("where") or "Where it shows")}: {esc(self.g.scene_title(x["hash"]))}</div>') if b else ""
                flag = f' <span class="chip red">{esc(x["flag"])}</span>' if x.get("flag") else ""
                cards.append(f'<div class="card {esc(x.get("tone") or "")}"><div class="cl">{esc(x.get("label") or "")}{flag}</div>'
                             f'<div class="ct">{esc(x.get("text") or "")}</div>{th}</div>')
            h.append(f'<div class="cards c{cols}">' + "".join(cards) + "</div>")
        else:
            rows = []
            for x in items:
                x = x if isinstance(x, dict) else {"text": x}
                flag = f' <span class="chip red">{esc(x["flag"])}</span>' if x.get("flag") else ""
                rows.append(f'<tr class="{esc(x.get("tone") or "")}"><td>{esc(x.get("label") or "")}</td><td>{esc(x.get("text") or "")}{flag}</td></tr>')
            h.append('<table class="rows"><tbody>' + "".join(rows) + "</tbody></table>")
        return "".join(h)

    def v_roles(self, d, c) -> str:
        roles = [r for r in d.get("roles") or [] if isinstance(r, dict)]
        h = [self.heading(d, c)]
        cols = d.get("columns")
        if cols:
            head = "".join(f'<th class="c">{esc(x)}</th>' for x in cols)
            rows = []
            for r in roles:
                persona, name = self.g.persona(r.get("id") or "")
                marks = (r.get("marks") or []) + [0] * len(cols)
                rows.append(f'<tr><td class="k">{esc(name if r.get("id") in self.g.people else r.get("name"))}'
                            f'{"<br><span class=muted>Played by " + esc(persona) + "</span>" if persona else ""}</td>'
                            + "".join(f'<td class="c">{"<span class=tick></span>" if m else "<span class=dash></span>"}</td>' for m in marks[:len(cols)]) + "</tr>")
            h.append(f'<table><thead><tr><th style="width:34%">Role, and who plays it</th>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table>')
        else:
            cards = []
            for r in roles:
                persona, name = self.g.persona(r.get("id") or "")
                can = "".join(f'<span class="chip">{esc(x)}</span>' for x in r.get("can") or [])
                cards.append(f'<div class="card"><div class="cl">{esc(r.get("name") or name)}</div>'
                             f'{"<div class=where>Played by " + esc(persona) + " (invented)</div>" if persona else ""}'
                             f'<div class="ct">{esc(r.get("does") or "")}</div>{"<div class=chips>" + can + "</div>" if can else ""}</div>')
            h.append(f'<div class="cards c{max(1, min(3, int(d.get("cols") or 2)))}">' + "".join(cards) + "</div>")
        if d.get("note"):
            h.append(f'<p class="small muted">{esc(d["note"])}</p>')
        return "".join(h)

    def v_timeline(self, d, c) -> str:
        rows = []
        for x in d.get("items") or []:
            if not isinstance(x, dict):
                continue
            t = x.get("time")
            t = f"{t} min" if isinstance(t, (int, float)) else t
            rows.append(f'<tr><td class="k">{esc(t)}</td><td><b>{esc(x.get("title") or "")}</b><br>{esc(x.get("detail") or "")}</td>'
                        f'<td>{esc(self.g.scene_title(x["hash"])) if x.get("hash") else ""}</td></tr>')
        return (self.heading(d, c) + '<table><thead><tr><th style="width:14%">When</th><th>What happens</th><th style="width:30%">Opens on</th></tr></thead><tbody>'
                + "".join(rows) + "</tbody></table>" + (f'<p class="small muted">{esc(d["note"])}</p>' if d.get("note") else ""))

    def v_traps(self, d, c) -> str:
        rows = "".join(f'<tr><td class="k">{esc(x.get("if"))}</td><td>{md(x.get("then"))}</td></tr>'
                       for x in d.get("items") or [] if isinstance(x, dict))
        return self.heading(d, c) + f'<table><thead><tr><th style="width:40%">If this happens</th><th>Do this</th></tr></thead><tbody>{rows}</tbody></table>'

    def proc_steps(self, steps: list, thumbs: dict, branch: dict | None = None) -> str:
        h = ['<div class="proc">']
        for k, s in enumerate(steps):
            if not isinstance(s, dict):
                continue
            th = ""
            if s.get("hash") and thumbs.get(gl.clean_hash(s["hash"])):
                th = self.thumb(thumbs[gl.clean_hash(s["hash"])], alt=self.g.scene_title(s["hash"]), fw=40)
            who = f' <span class="chip">{esc(s.get("who"))}</span>' if s.get("who") else ""
            ill = ' <span class="chip ill">Illustrative</span>' if s.get("illustrative") else ""
            h.append(f'<div class="pstep{" hi" if s.get("tone") == "hi" else ""}"><span class="pn">{k + 1}</span><div class="pb">'
                     f'<div class="pt">{esc(s.get("title") or s.get("name") or "")}{who}{ill}</div>'
                     f'{"<div class=pd>" + esc(s.get("detail")) + "</div>" if s.get("detail") else ""}'
                     f'{"<div class=pp>Goes wrong: " + esc(s.get("pain")) + "</div>" if s.get("pain") else ""}'
                     f'{"<div class=pw>" + esc(s.get("extra")) + "</div>" if s.get("extra") else ""}'
                     f'{"<div class=pw>Shown in the prototype: " + esc(self.g.scene_title(s["hash"])) + "</div>" if s.get("hash") else ""}'
                     f'</div>{th}</div>')
            if branch and branch.get("from") == k:
                bt = ""
                if branch.get("hash") and thumbs.get(gl.clean_hash(branch["hash"])):
                    bt = self.thumb(thumbs[gl.clean_hash(branch["hash"])], alt=self.g.scene_title(branch["hash"]), fw=40)
                h.append(f'<div class="pstep branch"><span class="pn">+</span><div class="pb"><div class="pt">If: {esc(branch.get("title") or "")}'
                         f'{" <span class=chip>" + esc(branch.get("who")) + "</span>" if branch.get("who") else ""}</div>'
                         f'<div class="pd">{esc(branch.get("detail") or "")}</div></div>{bt}</div>')
        h.append("</div>")
        return "".join(h)

    def v_process(self, d, c) -> str:
        h = [self.heading(d, c)]
        if d.get("today") or d.get("withApp"):
            lanes = []
            for key, cls in (("today", ""), ("withApp", " app")):
                lane = d.get(key) or {}
                st = [s for s in lane.get("steps") or [] if isinstance(s, dict)]
                hand = sum(1 for s in st if s.get("handoff"))
                waits = sum(1 for s in st if s.get("wait"))
                rows = []
                for k, s in enumerate(st):
                    th = ""
                    if s.get("hash") and c["thumbs"].get(gl.clean_hash(s["hash"])):
                        th = self.thumb(c["thumbs"][gl.clean_hash(s["hash"])], alt=self.g.scene_title(s["hash"]), fw=60)
                    extra = []
                    if s.get("wait"):
                        extra.append("Waits: " + s["wait"] + (" (illustrative)" if s.get("waitIllustrative") else ""))
                    rows.append(f'<div class="pstep"><span class="pn">{k + 1}</span><div class="pb"><div class="pt">{esc(s.get("title"))}'
                                f'{" <span class=hand>hand-off</span>" if s.get("handoff") else ""}'
                                f'{" <span class=chip ill>Illustrative</span>" if s.get("illustrative") else ""}</div>'
                                f'<div class="pd">{esc(s.get("who") or "")}</div>'
                                f'{"<div class=pw>" + esc("; ".join(extra)) + "</div>" if extra else ""}'
                                f'{"<div class=pp>Goes wrong: " + esc(s.get("pain")) + "</div>" if s.get("pain") else ""}'
                                f'{"<div class=lthumb>" + th + "</div>" if th else ""}</div></div>')
                lanes.append(f'<div class="lane{cls}"><h4>{esc(lane.get("label") or key)}</h4><div class="tally">'
                             f'<div><b>{len(st)}</b><span>steps</span></div><div><b>{hand}</b><span>hand-offs</span></div>'
                             f'<div><b>{waits}</b><span>waits</span></div></div><div class="proc">{"".join(rows)}</div></div>')
            h.append('<div class="lanes">' + "".join(lanes) + "</div>")
        else:
            h.append(self.proc_steps(d.get("steps") or [], c["thumbs"], d.get("branch") if isinstance(d.get("branch"), dict) else None))
        if d.get("note"):
            h.append(f'<p class="small muted">{esc(d["note"])}</p>')
        return "".join(h)

    def v_jargon(self, d, c) -> str:
        return self.heading(d, c) + self.terms([{"term": t.get("term"), "say": t.get("say"), "plain": t.get("means"),
                                                 "sentence": t.get("example"), "not": t.get("not")}
                                                for t in d.get("terms") or [] if isinstance(t, dict)])

    def terms(self, items: list) -> str:
        h = ['<div class="terms">']
        for t in items:
            sayit = t.get("say")
            if sayit and re.sub(r"\W", "", str(sayit)).lower() == re.sub(r"\W", "", str(t.get("term"))).lower():
                sayit = None
            h.append(f'<div class="term"><div class="tt">{esc(t.get("term"))}'
                     f'{" <span class=chip>" + esc(t.get("category")) + "</span>" if t.get("category") else ""}</div>'
                     f'{"<div class=ts>Say it: <b>" + esc(sayit) + "</b></div>" if sayit else ""}'
                     f'<div class="tm">{esc(t.get("plain") or "")}</div>'
                     f'{"<div class=te>" + esc(t.get("sentence")) + "</div>" if t.get("sentence") else ""}'
                     f'{"<div class=tn>Not to confuse with: " + esc(t.get("not")) + "</div>" if t.get("not") else ""}</div>')
        h.append("</div>")
        return "".join(h)

    def v_kpi(self, d, c) -> str:
        items = [x for x in d.get("items") or [] if isinstance(x, dict)]
        cols = {1: 2, 2: 2, 3: 3, 4: 4, 5: 5}.get(len(items), 3)
        h = [self.heading(d, c), f'<div class="kpis c{cols}">']
        for x in items:
            v = x.get("value")
            val = f"{esc(x.get('prefix') or '')}{esc(num(v)) if v is not None else '-'}{esc(x.get('suffix') or '')}"
            basis = ("Illustrative" if x.get("illustrative") else (x.get("source") or ""))
            note = " ".join(t for t in (x.get("note"), f"({basis})" if basis else "") if t)
            h.append(f'<div class="kpi{" hi" if x.get("tone") == "hi" else ""}"><div class="v">{val}</div>'
                     f'<div class="l">{esc(x.get("label") or "")}</div><div class="nt">{esc(note)}</div></div>')
        h.append("</div>")
        return "".join(h)

    # ------------------------------------------------------------ 3 the run
    def run(self) -> str:
        g = self.g
        sc = g.script
        h = [self.sec(3, "run", "The run of the demo",
                     "Every part and step of the presenter script, in order: what to do, what to say, and the screen it "
                     "lands on with the element the step points at. The run-sheet has the same steps and links.")]
        if not sc:
            h.append('<div class="notice"><b>No presenter script yet.</b> The demo-script stage writes '
                     '04_Demo/presenter-script.json; build the guide again after it.</div>')
            return "".join(h)
        if sc.get("before"):
            h.append('<h3 class="head-keep">Before you start</h3><ul class="checks">' + "".join(
                f'<li><span class="tick"></span><span>{md(x)}</span></li>' for x in sc["before"]) + "</ul>")
        cut = sc.get("cut") if isinstance(sc.get("cut"), dict) else None
        for r in g.run:
            p = r["part"]
            anchor = f"part-{p.get('id')}"
            self.toc.append((anchor, f"3.{r['n']}", f"Part {r['n']}: {p.get('title') or ''}", 2))
            bits = [f"{esc(p.get('minutes'))} minutes", f"starts at {mins(r['start'])}"]
            if cut and p.get("id") in (cut.get("parts") or []):
                bits.append(f"{esc(p.get('cutMinutes') or p.get('minutes'))} in the short version")
            elif cut:
                bits.append("left out of the short version")
            if r["persona"] or r["roleName"]:
                bits.insert(0, f"as {esc(r['persona'] + ', ' if r['persona'] else '')}{esc(r['roleName'])}")
            steps_html = []
            for k, s in enumerate(r["steps"], 1):
                st = s["step"]
                th = ""
                if s["bid"] and g.bank.img(s["bid"]):
                    _sel, box = g.run_pin(s)
                    phone = s["vp"] == "phone"
                    th = (f'<div class="rthumb{" phone" if phone else ""}">'
                          f'{self.thumb(s["bid"], box, "M", g.scene_title(st.get("at")), 26 if phone else W_THUMB)}</div>')
                change = ""
                rr = gl.role_of(st.get("at"))
                if rr and p.get("role") and rr != p.get("role"):
                    change = f'<span class="chg">Change of person: {esc(self.who(st.get("at")))}</span>'
                says = "".join(f'<div class="dosay"><span class="lab">SAY</span><q>{md(x)}</q></div>' for x in st.get("say") or [])
                do = f'<div class="dosay"><span class="lab">DO</span><span>{md(st.get("do"))}</span></div>' if st.get("do") else ""
                look = f'<div class="dosay"><span class="lab">LOOK</span><span>{md(st.get("look"))}</span></div>' if st.get("look") else ""
                note = f'<div class="dosay note"><span class="lab">NOTE</span><span>{md(st.get("note"))}</span></div>' if st.get("note") else ""
                where = (f'<div class="stmeta"><b>Screen:</b> {esc(g.scene_title(st["at"]))} &#183; <code>{esc(gl.clean_hash(st["at"]))}</code>'
                         f'{" &#183; live" if st.get("live") else ""}{" &#183; not in the short version" if st.get("short") is False else ""}</div>') if st.get("at") else ""
                steps_html.append(f'<div class="rstep">{th}<div class="rbody"><div class="rt"><span class="sn">{k}</span>{esc(st.get("title") or "")}{change}</div>'
                                  f'{do}{says}{look}{note}{where}</div></div>')
            head = (f'<h3 id="{anchor}">3.{r["n"]} Part {r["n"]}: {esc(p.get("title") or "")}</h3>'
                    f'<div class="kick">{" &#183; ".join(bits)}</div>')
            first = steps_html[0] if steps_html else ""
            h.append(f'<div class="part"><div class="chhead">{head}{first}</div>{"".join(steps_html[1:])}</div>')
        return "".join(h)

    # ------------------------------------------------------------ 4 words and processes
    def words_and_processes(self) -> str:
        g = self.g
        ex = g.expert
        h = [self.sec(4, "words", "Words you will hear, and the processes that matter",
                     "Their words, said the way they say them, with what each one means; then the processes the demo is "
                     "built around, step by step, with where each one goes wrong.")]
        if ex and ex.get("jargon"):
            h.append('<h3 class="head-keep">Words you will hear</h3>')
            h.append(self.terms([{"term": j.get("term"), "say": j.get("pronounce") or j.get("tts"), "plain": j.get("plain"),
                                  "sentence": j.get("sentence"), "not": j.get("notToConfuse"), "category": j.get("category")}
                                 for j in ex["jargon"] if isinstance(j, dict)]))
        else:
            ch = next((c for c in g.walk if c["kind"] == "jargon"), None)
            if ch:
                h.append(f'<h3 class="head-keep">Words you will hear</h3><p class="small muted">From chapter 2.{ch["n"]} of the walkthrough '
                         '(there is no Instant Expert pack for this project).</p>')
                h.append(self.v_jargon(ch["visual"].get("data") or {}, ch))
        pron = (g.briefing or {}).get("pronounce") or {}
        if pron:
            rows = "".join(f'<tr><td class="k">{esc(k)}</td><td>{esc(v)}</td></tr>' for k, v in pron.items())
            h.append('<h3 class="head-keep">How to say it</h3><p class="small muted">The narrator\'s pronunciation map: the written word, then how it is said.</p>'
                     f'<table class="pron"><thead><tr><th style="width:40%">Written</th><th>Said</th></tr></thead><tbody>{rows}</tbody></table>')
        if ex and ex.get("processes"):
            h.append('<h3 class="head-keep">The processes that matter</h3>')
            for pr in ex["processes"]:
                if not isinstance(pr, dict):
                    continue
                lanes = {l.get("id"): l.get("name") for l in pr.get("lanes") or [] if isinstance(l, dict)}
                steps = []
                for s in pr.get("steps") or []:
                    if not isinstance(s, dict):
                        continue
                    extra = f"Who feels it: {s['whoFeelsIt']}" if s.get("whoFeelsIt") else ""
                    steps.append({"title": s.get("name"), "who": lanes.get(s.get("actor"), s.get("actor")),
                                  "pain": s.get("whatGoesWrong"), "hash": s.get("prototypeScene"), "extra": extra,
                                  "illustrative": s.get("illustrative")})
                trig = f"<b>Starts:</b> {esc(pr.get('trigger'))}. " if pr.get("trigger") else ""
                outc = f"<b>Ends:</b> {esc(pr.get('outcome'))}." if pr.get("outcome") else ""
                h.append(f'<h4 class="head-keep">{esc(pr.get("name"))}</h4><p class="small head-keep">{esc(pr.get("summary") or "")} {trig}{outc}</p>')
                h.append(self.proc_steps(steps, g.extras))
        else:
            procs = [c for c in g.walk if c["kind"] == "process" and not (c["visual"].get("data") or {}).get("today")]
            if procs:
                h.append('<h3 class="head-keep">The processes that matter</h3>')
                for c in procs:
                    d = c["visual"].get("data") or {}
                    h.append(f'<h4 class="head-keep">{esc(d.get("heading") or c["title"])}</h4><p class="small muted head-keep">From chapter 2.{c["n"]}, {esc(c["title"])}.</p>')
                    h.append(self.proc_steps(d.get("steps") or [], c["thumbs"], d.get("branch") if isinstance(d.get("branch"), dict) else None))
        if len(h) == 1:
            h.append('<div class="notice"><b>Nothing to show here yet.</b> There is no Instant Expert pack '
                     '(04_Demo/expert/expert.json) and no For PDX briefing, so there is no word list or process yet. '
                     'Make the Instant Expert pack, then build the guide again.</div>')
        if ex and ex.get("kpis"):
            rows = "".join(f'<tr><td class="k">{esc(k.get("name"))}</td><td>{esc(k.get("definition") or "")}</td>'
                           f'<td>{esc(k.get("typicalRange") or "")}{" (illustrative)" if k.get("illustrative") else ""}</td>'
                           f'<td>{esc(k.get("howPrototypeMoves") or "")}</td></tr>' for k in ex["kpis"] if isinstance(k, dict))
            h.append('<h3 class="head-keep">Measures they care about</h3><table><thead><tr><th style="width:20%">Measure</th><th>What it is</th>'
                     f'<th style="width:18%">Typical</th><th style="width:30%">How the prototype moves it</th></tr></thead><tbody>{rows}</tbody></table>')
        return "".join(h)

    # ------------------------------------------------------------ 5 rules and roles
    def rules_and_roles(self) -> str:
        g = self.g
        r = g.reqs
        h = [self.sec(5, "rules", "Rules and roles: who can do what",
                     "Each role in the prototype, who plays it, which screens it can open, and the business rules the demo "
                     "proves. From the requirements register and the prototype itself.")]
        roles = g.demo.get("roles") or r.get("roles") or []
        src = {x.get("id"): x.get("source") for x in r.get("roles") or [] if isinstance(x, dict)}
        rc = next((c for c in g.walk if c["kind"] == "roles"), None)
        does = {}
        if rc:
            d = rc["visual"].get("data") or {}
            cols = d.get("columns") or []
            for x in d.get("roles") or []:
                if isinstance(x, dict):
                    can = x.get("can") or [cols[i] for i, m in enumerate(x.get("marks") or []) if m and i < len(cols)]
                    does[x.get("id")] = (x.get("does") or "", can)
        reqn = {}
        for q in r.get("requirements") or []:
            for rid in q.get("roles") or []:
                reqn[rid] = reqn.get(rid, 0) + 1
        screens = [s for s in (g.demo.get("screens") or r.get("screens") or []) if s.get("id") not in ("welcome",)]
        rows = []
        for x in roles:
            rid = x.get("id")
            persona, name = g.persona(rid)
            home = next((s.get("title") for s in screens if s.get("id") == x.get("home")), x.get("home") or "")
            dd, can = does.get(rid, ("", []))
            canh = esc(dd) + ("<div class=chips>" + "".join(f'<span class="chip">{esc(c)}</span>' for c in can) + "</div>" if can else "")
            rows.append(f'<tr><td class="k">{esc(name)}</td><td>{esc(persona) or "-"}</td><td>{esc(home)}</td><td>{canh or "-"}</td>'
                        f'<td class="c">{reqn.get(rid, 0)}</td><td class="small">{esc(src.get(rid) or "")}</td></tr>')
        h.append('<h3 class="head-keep">The roles</h3><table><thead><tr><th style="width:16%">Role</th><th style="width:14%">Played by</th>'
                 '<th style="width:15%">Lands on</th><th>What they do</th><th class="c" style="width:12%">Requirements</th><th style="width:18%">Source</th></tr></thead>'
                 f'<tbody>{"".join(rows)}</tbody></table>')
        if screens and roles:
            head = "".join(f'<th class="c">{esc(g.persona(x.get("id"))[1])}</th>' for x in roles)
            body = "".join(f'<tr><td class="k">{esc(s.get("title"))}</td>' + "".join(
                f'<td class="c">{"<span class=tick></span>" if x.get("id") in (s.get("roles") or []) else "<span class=dash></span>"}</td>'
                for x in roles) + "</tr>" for s in screens)
            h.append(f'<h3 class="head-keep">Who can open which screen</h3><table><thead><tr><th style="width:30%">Screen</th>{head}</tr></thead><tbody>{body}</tbody></table>')
        if r.get("rules"):
            def src_of(x):
                out = []
                for s in x.get("source") or []:
                    if isinstance(s, dict):
                        out.append(str(s.get("doc", "")).split("/")[-1] + (f" {s['ref']}" if s.get("ref") else ""))
                return ", ".join(out)
            rows = "".join(f'<tr><td class="k">{esc(x.get("id"))}</td><td>{esc(x.get("statement"))}</td>'
                           f'<td class="small">{esc(src_of(x))}</td></tr>' for x in r["rules"] if isinstance(x, dict))
            h.append('<h3 class="head-keep">The business rules</h3><table><thead><tr><th style="width:11%">Rule</th><th>What it says</th>'
                     f'<th style="width:26%">Where it comes from</th></tr></thead><tbody>{rows}</tbody></table>')
        if r.get("integrations"):
            dirw = {"in": "Into the app", "out": "Out of the app", "both": "Both ways", "replace": "Replaced"}
            rows = "".join(f'<tr><td class="k">{esc(x.get("system"))}</td><td>{esc(dirw.get(x.get("direction"), x.get("direction") or ""))}</td>'
                           f'<td>{esc(x.get("purpose") or "")}</td></tr>' for x in r["integrations"] if isinstance(x, dict))
            h.append('<h3 class="head-keep">What it connects to</h3><p class="small muted head-keep">The IT people in the room will ask. Nothing in the prototype is connected.</p>'
                     f'<table><thead><tr><th style="width:28%">System</th><th style="width:16%">Direction</th><th>What for</th></tr></thead><tbody>{rows}</tbody></table>')
        return "".join(h)

    # ------------------------------------------------------------ 6 traps and questions
    def traps_and_questions(self) -> str:
        g = self.g
        sc = g.script or {}
        h = [self.sec(6, "traps", "Traps, recovery and the questions you will get",
                     "What can go wrong in the room and the quick way out, the questions they will ask with the answers, "
                     "and the decisions to ask them about.")]
        rec, seen = [], set()
        for x in sc.get("recovery") or []:
            if isinstance(x, dict) and x.get("if") and x["if"].lower() not in seen:
                seen.add(x["if"].lower())
                rec.append(x)
        for c in g.walk:
            if c["kind"] == "traps":
                for x in (c["visual"].get("data") or {}).get("items") or []:
                    if isinstance(x, dict) and x.get("if") and x["if"].lower() not in seen:
                        seen.add(x["if"].lower())
                        rec.append(x)
        if rec:
            h.append('<h3 class="head-keep">If something goes wrong</h3>' + self.v_traps({"items": rec}, {"title": ""}))
        qs, seen = [], set()
        for x in sc.get("questions") or []:
            if isinstance(x, dict) and x.get("q"):
                seen.add(x["q"].lower().rstrip("?"))
                qs.append((x["q"], x.get("a") or "", "Presenter script"))
        for x in (g.expert or {}).get("tough") or []:
            if isinstance(x, dict) and x.get("q") and x["q"].lower().rstrip("?") not in seen:
                seen.add(x["q"].lower().rstrip("?"))
                qs.append((x["q"], x.get("a") or "", "Instant Expert" + (f", {x['tag'].lower()}" if x.get("tag") else "")))
        for c in g.walk:
            if c["kind"] == "bullets" and c["title"].lower().startswith("questions"):
                for x in (c["visual"].get("data") or {}).get("items") or []:
                    if isinstance(x, dict) and x.get("label") and x["label"].lower().rstrip("?") not in seen:
                        seen.add(x["label"].lower().rstrip("?"))
                        qs.append((x["label"], x.get("text") or "", "Walkthrough"))
        if qs:
            rows = "".join(f'<tr><td class="k">{esc(q)}</td><td>{md(a)}</td><td class="small muted">{esc(s)}</td></tr>' for q, a, s in qs)
            h.append('<h3 class="head-keep">Questions you will get</h3><table><thead><tr><th style="width:32%">They ask</th><th>You answer</th>'
                     f'<th style="width:15%">From</th></tr></thead><tbody>{rows}</tbody></table>')
        dec = [x for x in g.reqs.get("decisions") or [] if isinstance(x, dict) and not x.get("answer")]
        if dec:
            rows = "".join(f'<tr><td class="k">{esc(x.get("id"))}</td><td>{esc(x.get("question"))}'
                           f'{"<div class=small>Options: " + esc(", ".join(map(str, x.get("options") or []))) + "</div>" if x.get("options") else ""}</td>'
                           f'<td>{esc(x.get("recommendation") or "")}</td></tr>' for x in dec)
            h.append('<h3 class="head-keep">Decisions to ask the room</h3><p class="small muted head-keep">Open in the register. Ask, then write the answer down exactly.</p>'
                     f'<table><thead><tr><th style="width:10%">ID</th><th>The question</th><th style="width:34%">Our recommendation</th></tr></thead><tbody>{rows}</tbody></table>')
        avoid = []
        for c in g.walk:
            if c["kind"] == "bullets" and c["title"].lower().startswith("stay credible"):
                for x in (c["visual"].get("data") or {}).get("items") or []:
                    if isinstance(x, dict):
                        avoid.append((x.get("label") or "", x.get("text") or ""))
        ins = (g.expert or {}).get("insider") or {}
        for x in ins.get("avoid") or []:
            if isinstance(x, dict):
                avoid.append((f"Never say: {x.get('say')}", f"Say {x.get('instead')} instead. {x.get('why') or ''}".strip()))
        if avoid:
            rows = "".join(f'<tr><td>{esc(a)}</td><td>{esc(b)}</td></tr>' for a, b in avoid)
            h.append(f'<h3 class="head-keep">Stay credible</h3><table class="rows"><tbody>{rows}</tbody></table>')
        return "".join(h)

    # ------------------------------------------------------------ 7 cheat sheet
    def cheat(self) -> str:
        g = self.g
        sc = g.script or {}
        ex = g.expert or {}
        cs = ex.get("cheatSheet") or {}
        tight = "cheat" in self.tight
        self.toc.append(("s-cheat", "7", "Cheat sheet", 1))
        opener = cs.get("openWith") or next((x for p in sc.get("parts") or [] for s in p.get("steps") or [] for x in s.get("say") or []), "")
        h = [f'<section class="cheat{" tight" if tight else ""}"><h1 class="sec" id="s-cheat"><span class="n">7</span>Cheat sheet: {esc(g.app())} demo</h1>']
        if opener:
            h.append(f'<div class="open"><b>Open with</b>{esc(opener)}</div>')
        h.append('<div class="grid">')
        rows = "".join(f'<tr><td class="k">{mins(r["start"])}</td><td><b>{esc(r["part"].get("title") or "")}</b>'
                       f'{" (" + esc(r["persona"]) + ")" if r["persona"] else ""}</td><td class="nw">{esc(r["part"].get("minutes"))} min</td></tr>'
                       for r in g.run)
        cut = sc.get("cut") if isinstance(sc.get("cut"), dict) else None
        cut_t = (f"<div class=small>Short version: {esc(cut.get('minutes'))} minutes, parts "
                 + ", ".join(str(i) for i, r in enumerate(g.run, 1) if r["part"].get("id") in (cut.get("parts") or [])) + ".</div>") if cut else ""
        if rows:
            h.append(f'<div class="box"><h4>The run, {esc(sc.get("minutes") or "")} minutes</h4><table><colgroup><col style="width:15%"><col><col style="width:17%"></colgroup>'
                     f'<tbody>{rows}</tbody></table>{cut_t}</div>')
        before = [x for x in sc.get("before") or [] if isinstance(x, str)][:4]
        if before:
            h.append('<div class="box"><h4>Before you start</h4><ul>' + "".join(f"<li>{md(x)}</li>" for x in before) + "</ul></div>")
        terms = []
        if ex.get("jargon"):
            jm = {j.get("term"): j for j in ex["jargon"] if isinstance(j, dict)}
            pick = [t for t in (cs.get("words") or []) if t in jm] or [j.get("term") for j in ex["jargon"][:6]]
            terms = [(t, (jm.get(t) or {}).get("plain") or "") for t in pick[:6]]
        else:
            ch = next((c for c in g.walk if c["kind"] == "jargon"), None)
            if ch:
                terms = [(t.get("term"), t.get("means") or "") for t in (ch["visual"].get("data") or {}).get("terms") or [] if isinstance(t, dict)][:6]
        if terms:
            h.append('<div class="box"><h4>Their words</h4><ul>' + "".join(f"<li><b>{esc(t)}</b>: {esc(p)}</li>" for t, p in terms) + "</ul></div>")
        nums = []
        for x in cs.get("numbers") or []:
            if isinstance(x, dict):
                nums.append((x.get("value"), x.get("label"), x.get("illustrative")))
        if not nums:
            ch = next((c for c in g.walk if c["kind"] == "kpi"), None)
            for x in ((ch or {}).get("visual") or {}).get("data", {}).get("items") or []:
                if isinstance(x, dict):
                    nums.append((f"{x.get('prefix') or ''}{num(x.get('value'))}{x.get('suffix') or ''}", x.get("label"), x.get("illustrative")))
        if nums:
            h.append('<div class="box"><h4>Numbers to know</h4><ul>' + "".join(
                f"<li><b>{esc(v)}</b> {esc(lab)}{' (illustrative)' if il else ''}</li>" for v, lab, il in nums[:5]) + "</ul></div>")
        rec = [x for x in sc.get("recovery") or [] if isinstance(x, dict)][:4]
        if rec:
            h.append('<div class="box"><h4>If something goes wrong</h4><ul>' + "".join(
                f"<li><b>{esc(x.get('if'))}:</b> {md(x.get('then'))}</li>" for x in rec) + "</ul></div>")
        dec = [x for x in g.reqs.get("decisions") or [] if isinstance(x, dict) and not x.get("answer")][:3]
        ask = [x.get("question") for x in dec] or cs.get("ask") or []
        if ask:
            h.append('<div class="box"><h4>Ask the room</h4><ul>' + "".join(f"<li>{esc(a)}</li>" for a in ask[:3]) + "</ul></div>")
        never = list(cs.get("avoid") or [])
        for c in g.walk:
            if c["kind"] == "bullets" and c["title"].lower().startswith("stay credible"):
                never += [f"{x.get('label')}: {x.get('text')}" for x in (c["visual"].get("data") or {}).get("items") or [] if isinstance(x, dict) and x.get("tone") == "warn"]
        if never:
            h.append('<div class="box"><h4>Never</h4><ul>' + "".join(f"<li>{esc(a)}</li>" for a in never[:4]) + "</ul></div>")
        remember = list(cs.get("remember") or [])
        last = g.walk[-1] if g.walk else None
        if last and last["kind"] == "title":
            remember = list((last["visual"].get("data") or {}).get("chips") or [])[:3] + remember
        if remember:
            h.append('<div class="box wide"><h4>Remember</h4><ul>' + "".join(f"<li>{esc(a)}</li>" for a in remember[:5]) + "</ul></div>")
        h.append("</div></section>")
        return "".join(h)

    # ------------------------------------------------------------ the page
    def render(self, pages: dict, css: str) -> str:
        self.pages = pages
        self.toc = []
        self.img_count = 0
        body = [self.project(), self.walkthrough(), self.run(), self.words_and_processes(),
                self.rules_and_roles(), self.traps_and_questions(), self.cheat()]
        cover = self.cover()
        contents = self.contents()
        title = f"{self.g.customer()} {self.g.app()} - For PDX Guide"
        return ("<!doctype html><html lang=\"en-AU\"><head><meta charset=\"utf-8\">"
                f"<title>{esc(title)}</title><style>{css}</style></head><body>"
                + cover + contents + "".join(body) + "</body></html>")

    def assets(self) -> None:
        for name in ("PhoenixDX_logo_negative.png", "pdx-icon.png", "cover.jpg"):
            src = ASSETS / name
            dst = self.pics.dir / name
            if src.is_file() and (not dst.is_file() or dst.stat().st_mtime < src.stat().st_mtime):
                shutil.copyfile(src, dst)
            self.pics.made.add(name)
