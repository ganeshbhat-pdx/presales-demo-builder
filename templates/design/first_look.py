"""The first look: one rough concept screen, about ten minutes into the build, so the team can
catch a wrong direction before anything big is made.

  python _tools/design/first_look.py --seed      write 02_Requirements/first-look.json to fill in
  python _tools/design/first_look.py --build     02_Requirements/first-look.html (one offline page)
  python _tools/design/first_look.py --shot      02_Requirements/first-look.png (needs Chrome or Edge)
  python _tools/design/first_look.py --answer "build reading 2, and show the audit trail"
                                                 record the team's answer (the plan reads it)
  python _tools/design/first_look.py --status    waiting, or the answer and when it came

The page has two halves. Left: one rough screen of the app in the customer's colours and logo
(from 01_Research/palette.json and 01_Research/brand/, when research has found them), marked
"First look: rough concept". Right: what we think they need and the two other readings, the roles
and the day the demo would tell, and every open question, including any system we have not seen
confirmed (shown as "to confirm", never as fact). People on the screen are role labels only
("Admin 1", "Consultant A").

first-look.json (the model fills it from the intake digests and the early research):
{
  "app": "Records Hub", "screen": "Requests",
  "nav": ["Requests", "Cartons", "Reports"],
  "tiles": [{"label": "Open requests", "value": "24", "note": "illustrative"}],
  "columns": ["Request", "Centre", "Status", "Owner"],
  "rows": [["RQ-1042", "Centre 3", "Waiting", "Admin 1"]],
  "action": "New request",
  "reading": {"title": "...", "why": "..."},
  "alternatives": ["...", "..."],
  "roles": ["Admin", "Centre Manager"],
  "day": "One request from asking to box retrieved, in a morning.",
  "questions": ["Which sign-in provider do staff use today? (to confirm)"]
}
"""
from __future__ import annotations

import argparse
import base64
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # the _tools folder
from common import dcstate  # noqa: E402

REQ = Path("02_Requirements")
SEED = {
    "app": "", "screen": "", "nav": [], "tiles": [], "columns": [], "rows": [], "action": "",
    "reading": {"title": "", "why": ""}, "alternatives": [], "roles": [], "day": "", "questions": [],
}
DEFAULT_PAL = {"accent": "#1f5fbf", "onAccent": "#ffffff", "accentText": "#1a4f9e", "ink": "#1d2430",
               "muted": "#5b6574", "surface": "#ffffff", "subtle": "#eef2f8",
               "fontStack": "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif"}
NAME_LIKE = re.compile(r"^[A-Z][a-z]+ [A-Z][a-z]+$")


def esc(s) -> str:
    return html.escape(str(s or ""))


def palette(root: Path) -> dict:
    p = root / "01_Research" / "palette.json"
    pal = dict(DEFAULT_PAL)
    try:
        got = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
        roles = got.get("roles", got) if isinstance(got, dict) else {}
        for k in DEFAULT_PAL:
            v = roles.get(k)
            if isinstance(v, dict):
                v = v.get("hex") or v.get("value")
            if isinstance(v, str) and v.strip():
                pal[k] = v.strip()
    except ValueError:
        pass
    return pal


def logo_tag(root: Path) -> str:
    folder = root / "01_Research" / "brand"
    for f in sorted(folder.glob("logo.*")) if folder.is_dir() else []:
        ext = f.suffix.lower().lstrip(".")
        if ext == "json":
            continue
        mime = {"svg": "image/svg+xml", "jpg": "image/jpeg", "jpeg": "image/jpeg"}.get(ext, f"image/{ext}")
        b64 = base64.b64encode(f.read_bytes()).decode("ascii")
        return f'<img class="logo" data-customer-logo alt="" src="data:{mime};base64,{b64}">'
    return ""


def build(root: Path) -> Path:
    data = dcstate.normalise(dcstate.load(root))
    src = root / REQ / "first-look.json"
    if not src.is_file():
        raise SystemExit("No first-look.json yet: run --seed and fill it in.")
    fl = json.loads(src.read_text(encoding="utf-8"))
    problems = []
    for row in fl.get("rows") or []:
        for cell in row:
            if isinstance(cell, str) and NAME_LIKE.match(cell.strip()):
                problems.append(f"'{cell}' looks like a person's name: use a role label such as Admin 1")
    if problems:
        raise SystemExit("Not built: " + "; ".join(problems))
    pal = palette(root)
    cust = data.get("customer") or "the customer"
    nav = "".join(f'<li class="{"on" if i == 0 else ""}">{esc(n)}</li>' for i, n in enumerate(fl.get("nav") or []))
    tiles = "".join(f'<div class="tile"><b>{esc(t.get("value"))}</b><span>{esc(t.get("label"))}</span>'
                    f'{"<i>" + esc(t.get("note")) + "</i>" if t.get("note") else ""}</div>' for t in fl.get("tiles") or [])
    head = "".join(f"<th>{esc(c)}</th>" for c in fl.get("columns") or [])
    rows = "".join("<tr>" + "".join(f"<td>{esc(c)}</td>" for c in r) + "</tr>" for r in fl.get("rows") or [])
    alts = "".join(f"<li>{esc(a)}</li>" for a in fl.get("alternatives") or [])
    roles = ", ".join(esc(r) for r in fl.get("roles") or [])
    qs = "".join(f"<li>{esc(q)}</li>" for q in fl.get("questions") or [])
    rd = fl.get("reading") or {}
    page = f"""<!doctype html><html lang="en-AU"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>First look: {esc(cust)}</title>
<style>
:root{{--a:{pal['accent']};--on:{pal['onAccent']};--at:{pal['accentText']};--ink:{pal['ink']};--mu:{pal['muted']};
--bg:{pal['surface']};--sub:{pal['subtle']};font-family:{pal['fontStack']};color:var(--ink)}}
*{{box-sizing:border-box}}body{{margin:0;background:#f4f5f7;display:grid;grid-template-columns:minmax(0,1.6fr) minmax(320px,1fr);gap:24px;padding:24px;min-height:100vh}}
.stamp{{position:absolute;bottom:12px;right:14px;font:600 .78rem/1 inherit;letter-spacing:.06em;text-transform:uppercase;background:#fff3c4;color:#5c4400;padding:6px 10px;border-radius:999px}}
.app{{position:relative;background:var(--bg);border-radius:14px;box-shadow:0 8px 30px rgba(0,0,0,.08);overflow:hidden;display:grid;grid-template-columns:190px 1fr;min-height:560px}}
.side{{background:var(--sub);padding:18px 14px}}.side ul{{list-style:none;margin:18px 0 0;padding:0}}
.side li{{padding:9px 12px;border-radius:8px;color:var(--mu);font-size:.92rem}}.side li.on{{background:var(--a);color:var(--on);font-weight:600}}
.logo{{max-width:150px;max-height:40px;display:block}}.appname{{font-weight:700;margin-top:8px}}
.main{{padding:22px 26px}}h1{{margin:0 0 16px;font-size:1.4rem}}.bar{{display:flex;justify-content:space-between;align-items:center}}
.btn{{background:var(--a);color:var(--on);border:0;border-radius:8px;padding:9px 14px;font:600 .9rem inherit}}
.tiles{{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px;margin:6px 0 18px}}
.tile{{background:var(--sub);border-radius:10px;padding:12px 14px}}.tile b{{display:block;font-size:1.5rem;color:var(--at)}}.tile span{{font-size:.85rem;color:var(--mu)}}.tile i{{display:block;font-size:.78rem;color:var(--mu)}}
table{{width:100%;border-collapse:collapse;font-size:.9rem}}th{{text-align:left;color:var(--mu);font-weight:600;border-bottom:2px solid var(--sub);padding:8px}}td{{padding:9px 8px;border-bottom:1px solid var(--sub)}}
.notes{{background:#fff;border-radius:14px;padding:20px 22px;box-shadow:0 8px 30px rgba(0,0,0,.06);font-size:.93rem;line-height:1.45}}
.notes h2{{font-size:.8rem;letter-spacing:.06em;text-transform:uppercase;color:var(--mu);margin:18px 0 6px}}.notes h2:first-child{{margin-top:0}}
.notes .read{{font-size:1.1rem;font-weight:650}}.notes ul{{margin:0;padding-left:18px}}
@media (max-width:900px){{body{{grid-template-columns:1fr}}.app{{grid-template-columns:1fr}}}}
</style></head><body>
<section class="app" aria-label="Rough concept of the main screen"><span class="stamp">First look: rough concept</span>
<nav class="side">{logo_tag(root)}<div class="appname">{esc(fl.get('app'))}</div><ul>{nav}</ul></nav>
<main class="main"><div class="bar"><h1>{esc(fl.get('screen'))}</h1>{f'<button class="btn">{esc(fl.get("action"))}</button>' if fl.get('action') else ''}</div>
<div class="tiles">{tiles}</div><table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></main></section>
<aside class="notes"><h2>What we think {esc(cust)} needs</h2><div class="read">{esc(rd.get('title'))}</div><p>{esc(rd.get('why'))}</p>
{f'<h2>Other readings</h2><ul>{alts}</ul>' if alts else ''}
{f'<h2>Roles</h2><p>{roles}</p>' if roles else ''}{f'<h2>The day the demo tells</h2><p>{esc(fl.get("day"))}</p>' if fl.get('day') else ''}
{f'<h2>To confirm</h2><ul>{qs}</ul>' if qs else ''}
<h2>Your call</h2><p>Right direction, another reading, or notes. The full build carries on from your answer.</p></aside>
</body></html>"""
    out = root / REQ / "first-look.html"
    out.write_text(page, encoding="utf-8")
    return out


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="The first look: one rough concept screen.")
    ap.add_argument("--project")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--seed", action="store_true")
    g.add_argument("--build", action="store_true")
    g.add_argument("--shot", action="store_true")
    g.add_argument("--answer")
    g.add_argument("--status", action="store_true")
    a = ap.parse_args(argv)
    root = Path(a.project).resolve() if a.project else dcstate.require_root()
    (root / REQ).mkdir(parents=True, exist_ok=True)
    if a.seed:
        p = root / REQ / "first-look.json"
        if p.is_file():
            print(f"Already there: {p}")
        else:
            p.write_text(json.dumps(SEED, indent=2) + "\n", encoding="utf-8")
            print(f"Fill in: {p}")
        return 0
    if a.build:
        print(build(root))
        return 0
    if a.answer is not None or a.status:
        p = root / REQ / "first-look.json"
        fl = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None
        if fl is None:
            print("none: no first look was made")
            return 0
        if a.answer is not None:
            fl["answer"] = {"text": " ".join(a.answer.split()), "at": dcstate.now_iso()}
            p.write_text(json.dumps(fl, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            dcstate.log(root, "first look answered")
            print("Recorded the team's answer to the first look.")
            return 0
        ans = fl.get("answer")
        print(f"answered {ans['at']}: {ans['text']}" if ans else "waiting")
        return 0
    from common import browser  # noqa: E402
    page = root / REQ / "first-look.html"
    if not page.is_file():
        page = build(root)
    out = browser.screenshot(browser.file_url(page), root / REQ / "first-look.png", 1440, 900)
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
