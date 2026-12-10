"""Check the Solution Blueprint: the JSON, the page, and that the gallery still matches the prototype.

    python _tools/blueprint/check_blueprint.py [--project ROOT] [--json FILE] [--html FILE] [--no-browser] [--quiet]

Checks, each printed as PASS, WARN or FAIL:
  schema        blueprint.json has every part, in the documented shape
  agents        the agent design (DESIGN.md section 18): required for the agentic and ai-first
                targets; each agent has a job, a model, how we will know it works, and a human
                checkpoint before it changes data; handsTo and sources resolve
  engagement    platform.target agrees with project.json's engagement type, and that type is
                confirmed (warnings only)
  ids           screens, roles, integrations, work packages and non-functional ids match reqs.json;
                components, entities and integrations referenced in the screen map exist
  estimates     no hours, days or dollars anywhere sizes live (relative S, M, L only)
  sources       sources exist, every claim points at one, nothing is left unverified
  gallery       every class the live gallery uses exists in the prototype's CSS (the drift check);
                classes starting bpx- are token-styled supplements and are listed, not failed
  names         no name from .demo-creator/private-names.txt in the JSON or the page
  dashes        no em or en dash in the JSON or the page
  page          the deliverable exists, is newer than blueprint.json and the prototype, is offline
                (no CDN, webfonts or module scripts), says "Internal: solution design", and
                (with a browser) runs with no script errors and draws every component and state,
                and every agent of the agent design
Ends "Result: PASS" or "Result: FAIL" (exit 1).
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
from common import dcstate  # noqa: E402
import blueprintlib as bl  # noqa: E402
import gallery  # noqa: E402
import protocss  # noqa: E402

GROUPS = [("schema", ()), ("agents", ("agentDesign",)), ("engagement", ("engagement",)), ("ids", ("reqs.json", "is not a screen", "is not in reqs", "is not a role", "has no entry", "is not in components",
                                    "is not in architecture", "is not an app", "has no row", "is not in reqs.json")),
          ("estimates", ("reads as an estimate", "money figure", "S, M or L")),
          ("sources", ("source", "unverified", "sourceIds")),
          ("gallery", ("has no picture", "could not be drawn", "preview.", "kind '")),
          ("names", ("private-names", "contact detail")), ("dashes", ("dash",))]


def group_of(msg: str) -> str:
    for g, keys in GROUPS[1:]:
        if any(k in msg for k in keys):
            return g
    return "schema"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Check the Solution Blueprint.")
    ap.add_argument("--project")
    ap.add_argument("--json")
    ap.add_argument("--html")
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    root = Path(a.project).resolve() if a.project else dcstate.require_root()
    data = dcstate.normalise(dcstate.load(root))
    results: dict[str, list] = {g: [] for g, _ in GROUPS}
    results["page"] = []

    def add(group, level, msg):
        results.setdefault(group, []).append((level, msg))

    bpath = Path(a.json).resolve() if a.json else root / "02_Requirements" / "blueprint.json"
    bp, err = bl.load_json(bpath)
    reqs, rerr = bl.load_json(root / "02_Requirements" / "reqs.json")
    if rerr:
        add("ids", "WARN", f"{rerr}: ids not cross-checked")
        reqs = {}
    proto = protocss.load(root, data)
    if err:
        add("schema", "FAIL", err)
        bp = None
    names = bl.private_names(root)
    if bp is not None:
        ctx = gallery.Ctx(proto["icons"], data.get("appName") or data.get("project"), data.get("customer"), proto["classes"])
        errors, warnings = bl.validate(bp, reqs, names, ctx)
        for e in errors:
            add(group_of(e), "FAIL", e)
        for w in warnings:
            add(group_of(w), "WARN", w)
        for w in bl.engagement_notes(bp, data):
            add("engagement", "WARN", w)
        n_agents = bl.counts(bp)["agents"]
        if n_agents and not any(lv == "FAIL" for lv, _ in results["agents"]):
            add("agents", "PASS", f"{n_agents} AI agent{'s' if n_agents != 1 else ''}, each with a job, model, evaluation and checks")
        if not any(lv == "WARN" for lv, _ in results["engagement"]):
            add("engagement", "PASS", f"target '{(bp.get('platform') or {}).get('target')}' matches the confirmed engagement")
        # the drift check
        if not proto.get("path"):
            add("gallery", "FAIL", "no prototype and no starter found, so the gallery has no CSS")
        else:
            d = gallery.drift(bp.get("components") or [], ctx, proto["classes"])
            for cid, miss in d["missing"].items():
                add("gallery", "FAIL", f"component '{cid}' uses {', '.join('.' + m for m in miss)}, not in the CSS of {proto['path'].name}")
            if d["supplements"]:
                add("gallery", "NOTE", f"token-styled supplements, not yet in the prototype: {', '.join('.' + s for s in d['supplements'])}")
            if not d["missing"]:
                n = len(d["used"]) - len(d["supplements"])
                add("gallery", "PASS", f"all {n} classes the gallery uses exist in {proto['kind']} CSS ({proto['path'].name})")
        if not any(lv == "FAIL" for lv, _ in results["sources"]):
            add("sources", "PASS", f"{len(bp.get('sources') or [])} sources, every reference resolves")
        if not any(lv == "FAIL" for lv, _ in results["estimates"]):
            add("estimates", "PASS", "relative sizes only")

    # the page
    html_path = Path(a.html).resolve() if a.html else dcstate.deliverable_path(root, data, "solutionBlueprint")
    if not bl.is_file(html_path):
        add("page", "FAIL", f"{html_path.name} is not built yet: run build_blueprint.py")
    else:
        text = bl.read_text(html_path)
        mt = os.path.getmtime(bl.long_path(html_path))
        if bl.is_file(bpath) and os.path.getmtime(bl.long_path(bpath)) > mt + 1:
            add("page", "FAIL", "blueprint.json changed after the page was built: rebuild it")
        if proto.get("path") and proto["kind"] == "prototype" and os.path.getmtime(bl.long_path(proto["path"])) > mt + 1:
            add("page", "FAIL", "the prototype changed after the page was built: rebuild so the gallery matches it")
        body = re.sub(r"<script\b[^>]*>.*?</script>", "", text, flags=re.S | re.I)
        offline = []
        if re.search(r"<script\b[^>]*\bsrc\s*=", text, re.I):
            offline.append("a script loads from a file or the network")
        if re.search(r"<script\b[^>]*type\s*=\s*[\"']?module", text, re.I):
            offline.append("a module script (classic scripts only)")
        if re.search(r"<link\b[^>]*rel\s*=\s*[\"']?stylesheet", text, re.I):
            offline.append("an external stylesheet")
        if re.search(r"@import\b|url\(\s*[\"']?https?:", text, re.I):
            offline.append("CSS fetches from the network")
        if re.search(r"@font-face", text, re.I):
            offline.append("a web font")
        if re.search(r"""<(img|iframe|video|audio|source)\b[^>]*\bsrc\s*=\s*["']?https?:""", text, re.I):
            offline.append("media from the network")
        for o in offline:
            add("page", "FAIL", f"not offline: {o}")
        if "Internal: solution design" not in text:
            add("page", "FAIL", "the page is not marked 'Internal: solution design'")
        if len(text.encode("utf-8")) > 16 * 1024 * 1024:
            add("page", "FAIL", "the page is over 16 MB")
        if bl.DASH_RE.search(text):
            n = len(bl.DASH_RE.findall(text))
            add("dashes", "FAIL", f"the page has {n} em or en dash{'es' if n != 1 else ''}")
        plain = re.sub(r"<[^>]+>", " ", body)
        for n_ in names:
            if re.search(r"(?<!\w)" + re.escape(n_) + r"(?!\w)", plain, re.I):
                add("names", "FAIL", "the page names a real person from private-names.txt")
        m = bl.MONEY_RE.search(plain)
        if m:
            add("estimates", "FAIL", f"the page shows a money figure: '{m.group(0)}'")
        if not a.no_browser:
            try:
                import shutil
                import tempfile
                from common import browser
                with tempfile.TemporaryDirectory(prefix="bp-chk-") as td:
                    copy = Path(td) / "bp.html"
                    shutil.copyfile(bl.long_path(html_path), copy)
                    dom = browser.dump_dom(browser.file_url(copy), 1440, 900, budget_ms=8000)
                ready = re.search(r'data-bp-ready="(\d)"', dom)
                errs = re.search(r'data-bp-errors="(\d+)"', dom)
                comps = len(re.findall(r'<article class="bp-comp"', dom))
                agents_drawn = len(re.findall(r'<article class="bp-agent"', dom))
                states = len(re.findall(r'<figure class="bp-state', dom))
                if not ready or ready.group(1) != "1":
                    add("page", "FAIL", "the page script did not finish (data-bp-ready is not 1)")
                if errs and errs.group(1) != "0":
                    add("page", "FAIL", f"{errs.group(1)} script error(s) while the page ran")
                if bp is not None:
                    c = bl.counts(bp)
                    if comps != c["components"] or states != c["states"]:
                        add("page", "FAIL", f"the page draws {comps} components and {states} states; the JSON has {c['components']} and {c['states']}: rebuild")
                    elif agents_drawn != c["agents"]:
                        add("page", "FAIL", f"the page draws {agents_drawn} AI agents; the JSON has {c['agents']}: rebuild")
                    else:
                        add("page", "PASS", f"runs cleanly in a browser and draws {comps} components in {states} states"
                            + (f" and {agents_drawn} AI agent{'s' if agents_drawn != 1 else ''}" if agents_drawn else ""))
            except Exception as e:
                add("page", "WARN", f"browser check skipped ({e})")
        if not any(lv == "FAIL" for lv, _ in results["page"]):
            add("page", "PASS", f"{html_path.name}: offline, internal, current ({len(text.encode('utf-8')) // 1024} KB)")
    for g in ("schema", "ids", "names", "dashes"):
        if not any(lv == "FAIL" for lv, _ in results[g]):
            add(g, "PASS", "ok")

    fails = 0
    print(f"Solution Blueprint check: {data.get('customer')} {data.get('appName') or data.get('project')}")
    for g in [x for x, _ in GROUPS] + ["page"]:
        rows = results.get(g) or []
        for lv, msg in rows:
            if lv == "FAIL":
                fails += 1
            if a.quiet and lv in ("PASS", "NOTE"):
                continue
            print(f"  {lv:<4}  {g:<9} {msg}")
    print(f"Result: {'FAIL' if fails else 'PASS'}" + (f" ({fails} problem{'s' if fails != 1 else ''})" if fails else ""))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
