"""Build the blank sizing workbook (stage "sizing") from the requirement register.

The workbook carries the same requirements, work packages, decisions, rules and
integrations as the BRD, so the two cannot disagree. It opens blank: the
solution architects type effort (low, likely, high days) and a day rate into the
yellow cells, and Excel does the arithmetic. No estimate is ever pre-filled.

Reads:  .demo-builder/project.json, 02_Requirements/reqs.json (+ counts.json),
        05_BRD/brd.json (optional: version, package notes, decision notes, screens and overlays, components),
        02_Requirements/blueprint.json (optional: the components and what each work package builds)

Every count is the BRD's own: the Screens sheet counts each screen's overlays from brd.json overlays[].from with
the same helper the BRD uses (app shell overlays listed apart), and the components come from the blueprint when
there is one, exactly as the BRD prints them. The workbook carries the BRD's one date (its version history),
never the day it was built. A new build has no Class column (everything in it is new).
Writes: <root>/<Customer> <Project> - Sizing Workbook.xlsx

Usage:
  python _tools/sizing/build_workbook.py [--project ROOT] [--force] [--open | --open-only]
    --force   replace a workbook that already has figures typed into it
              (the filled copy moves to _superseded/ first; nothing is deleted)
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from collections import Counter
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))           # the _tools folder
sys.path.insert(0, str(HERE.parent / "brd"))   # shared register helpers
from common import dcstate  # noqa: E402
import brd_doc  # noqa: E402
from build_brd import compare_counts, lp, run_reqs_check, open_file  # noqa: E402

from openpyxl import Workbook, load_workbook  # noqa: E402
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side  # noqa: E402
from openpyxl.utils import get_column_letter  # noqa: E402
from openpyxl.workbook.defined_name import DefinedName  # noqa: E402
from openpyxl.worksheet.datavalidation import DataValidation  # noqa: E402

NAVY = "051327"
SLATE = "3F4F67"
INPUT = "FFF4CC"     # yellow: cells a person types into
LINE = "D9DFE6"
F_BODY = Font(name="Arial", size=10, color=SLATE)
F_BOLD = Font(name="Arial", size=10, bold=True, color=NAVY)
F_HEAD = Font(name="Arial", size=10, bold=True, color="FFFFFF")
F_TITLE = Font(name="Arial", size=14, bold=True, color=NAVY)
F_NOTE = Font(name="Arial", size=9, italic=True, color=SLATE)
FILL_HEAD = PatternFill("solid", fgColor=NAVY)
FILL_IN = PatternFill("solid", fgColor=INPUT)
BORDER = Border(bottom=Side(style="thin", color=LINE))
WRAP = Alignment(wrap_text=True, vertical="top")
MOSCOW = {"must": "Must", "should": "Should", "could": "Could", "wont": "Won't"}
CLASS = {"kept": "Kept", "fixed": "Fixed", "new": "New"}
DIRECTION = {"in": "Inbound", "out": "Outbound", "both": "Both ways"}


def say(m=""):
    print(m, flush=True)


def sheet(wb, title, head, rows, widths, first=False):
    ws = wb.active if first else wb.create_sheet()
    ws.title = title
    ws.append(head)
    for c in ws[1]:
        c.fill, c.font = FILL_HEAD, F_HEAD
        c.alignment = Alignment(wrap_text=True, vertical="center")
    for r in rows:
        ws.append(r)
    for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
        for c in row:
            c.font, c.alignment, c.border = F_BODY, WRAP, BORDER
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.row_dimensions[1].height = 30
    ws.freeze_panes = "A2"
    ws.sheet_view.showGridLines = False
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_title_rows = "1:1"
    return ws


def has_inputs(path: Path, fresh: Workbook) -> bool:
    """True when someone has typed into a yellow cell of the existing workbook, that is,
    a yellow cell now holds a value a fresh build would not put there."""
    try:
        old = load_workbook(lp(path), data_only=False)
    except Exception:
        return False
    for ws in old.worksheets:
        new = fresh[ws.title] if ws.title in fresh.sheetnames else None
        for row in ws.iter_rows():
            for c in row:
                rgb = str(getattr(c.fill.fgColor, "rgb", "") or "").upper() if c.fill is not None else ""
                if not rgb.endswith(INPUT) or c.value in (None, ""):
                    continue
                if isinstance(c.value, str) and c.value.startswith("="):
                    continue
                if new is None or new[c.coordinate].value != c.value:
                    return True
    return False


def build(root: Path, proj: dict, reqs: dict, brd: dict) -> Workbook:
    counts = brd_doc.compute_counts(reqs)
    new_build = proj.get("projectType") == "new-build"
    bp, _ = brd_doc.load_blueprint(root)
    brd_screens = [x for x in brd.get("screens") or [] if isinstance(x, dict) and x.get("id")]
    comps = brd_doc.blueprint_components(bp, [x["id"] for x in brd_screens]) or (brd.get("components") or [])
    own_ov, shell_ov = brd_doc.overlay_map(brd)
    R = reqs.get("requirements") or []
    areas = {a["prefix"]: a["name"] for a in reqs.get("areas") or []}
    roles = {r["id"]: r.get("name", r["id"]) for r in reqs.get("roles") or []}
    wps = reqs.get("workPackages") or []
    decs = reqs.get("decisions") or []
    wpn = brd.get("workPackageNotes") or {}
    dn = brd.get("decisionNotes") or {}
    screens = {s.get("id"): s.get("title") for s in (reqs.get("screens") or []) + (brd.get("screens") or []) if s.get("id")}
    single = proj.get("releaseModel") == "single"
    customer = proj.get("customer") or "Customer"
    project = proj.get("project") or "Project"
    first_phase = min((int(r.get("phase") or 1) for r in R), default=1)

    def phase_label(p):
        p = int(p or 1)
        return ("This release" if p == first_phase else "Later") if single else f"Phase {p}"

    def wp_phase(wid):
        if (wpn.get(wid) or {}).get("phase"):
            return int(wpn[wid]["phase"])
        ph = [int(r.get("phase") or 1) for r in R if r.get("workPackage") == wid]
        return min(ph) if ph else first_phase

    def dec_reqs(did):
        d = next((x for x in decs if x["id"] == did), {})
        return (dn.get(did) or {}).get("reqs") or d.get("reqs") or ([d["requirement"]] if d.get("requirement") else [])

    # a source document by the same short name the BRD prints ("Discovery notes, Want 1"), never its file name
    short = {}
    for x in brd.get("sources") or []:
        if isinstance(x, dict) and x.get("doc"):
            short[Path(str(x["doc"])).name.lower()] = x.get("short") or x.get("source") or Path(str(x["doc"])).stem

    def src_text(srcs):
        out = []
        for s in srcs or []:
            if isinstance(s, dict):
                name = Path(s.get("doc", "")).name
                out.append(short.get(name.lower(), Path(name).stem) + (f", {s['ref']}" if s.get("ref") else ""))
            elif s:
                out.append(str(s))
        return "; ".join(out)

    wb = Workbook()
    # ------------------------------------------------------------ README (layout fixed first, so references are true)
    ws = wb.active
    ws.title = "README"
    ws.sheet_view.showGridLines = False
    ws.column_dimensions["A"].width = 26
    ws.column_dimensions["B"].width = 18
    ws.column_dimensions["C"].width = 92
    version = brd.get("version")
    ws["A1"] = f"{customer} {project}: Sizing Workbook"
    ws["A1"].font = F_TITLE
    issued = brd_doc.issue_date(brd)      # the BRD's own date (its version history), never the day this runs
    comp = (f"Companion to the Business Requirements Document version {version}"
            + (f", {brd_doc.fmt_date(issued)}" if issued else "") + ". "
            if version else "Companion to the Business Requirements Document. ")
    ws["A2"] = comp + f"Prepared by PhoenixDX for {customer}."
    ws["A3"] = (f"Built from the requirement register: {counts['requirements']} requirements, "
                f"{counts['workPackages']} work packages, {counts['openDecisions']} open decisions"
                + (f", {len(brd_screens)} screens and {len([o for o in brd.get('overlays') or [] if isinstance(o, dict)])} "
                   "overlays from the BRD" if brd_screens else "") + ".")
    for a in ("A2", "A3"):
        ws[a].font = F_BODY
    ws["A5"] = "Inputs"
    ws["A5"].font = F_BOLD
    RATE, CONT = "B6", "B7"
    ws["A6"], ws["A7"] = "Day rate", "Contingency"
    for a in ("A6", "A7"):
        ws[a].font = F_BOLD
    for a in (RATE, CONT):
        ws[a].fill = FILL_IN
        ws[a].font = F_BODY
        ws[a].border = Border(top=Side(style="thin", color=LINE), bottom=Side(style="thin", color=LINE),
                              left=Side(style="thin", color=LINE), right=Side(style="thin", color=LINE))
    ws[RATE].number_format = '"$"#,##0'
    ws[CONT].number_format = "0%"
    ws["C6"] = "Blended day rate. Every cost on the WorkPackages sheet reads this cell (named DayRate)."
    ws["C7"] = "Added to every cost, for example 15%. 0% is allowed. Named Contingency."
    for a in ("C6", "C7"):
        ws[a].font = F_NOTE
    wb.defined_names["DayRate"] = DefinedName("DayRate", attr_text=f"README!${RATE[0]}${RATE[1:]}")
    wb.defined_names["Contingency"] = DefinedName("Contingency", attr_text=f"README!${CONT[0]}${CONT[1:]}")

    # ------------------------------------------------------------ Requirements
    dec_for = {}
    for d in decs:
        for rid in dec_reqs(d["id"]):
            dec_for.setdefault(rid, []).append(d["id"])
    rq_head = ["ID", "Area", "Requirement", "Statement", "Class", "Release" if single else "Phase", "Priority", "Size",
               "Work package", "Screens", "Source", "Decision", "Open question", "Workshop decision", "In estimate"]
    widths = [10, 18, 30, 50, 8, 12 if single else 7, 9, 6, 11, 18, 26, 10, 34, 16, 11]
    rows = []
    for r in R:
        rows.append([r["id"], areas.get(r.get("area"), r.get("area")), r.get("title"), r.get("statement"),
                     CLASS.get(r.get("class"), r.get("class")),
                     phase_label(r.get("phase")) if single else int(r.get("phase") or 1),
                     MOSCOW.get(r.get("moscow"), r.get("moscow")), r.get("size"), r.get("workPackage"),
                     ", ".join(screens.get(s) or s for s in r.get("screens") or []), src_text(r.get("source")),
                     ", ".join(dec_for.get(r["id"], [])), r.get("openQuestion") or "", None,
                     "Yes" if int(r.get("phase") or 1) == first_phase else "Option"])
    if new_build:      # everything in a new build is new: no class column
        k = rq_head.index("Class")
        rq_head, widths = rq_head[:k] + rq_head[k + 1:], widths[:k] + widths[k + 1:]
        rows = [x[:k] + x[k + 1:] for x in rows]
    wr = sheet(wb, "Requirements", rq_head, rows, widths)
    nreq = len(R) + 1
    WP_COL = get_column_letter(rq_head.index("Work package") + 1)
    c_wd, c_in = rq_head.index("Workshop decision") + 1, rq_head.index("In estimate") + 1
    L_wd, L_in, L_last = get_column_letter(c_wd), get_column_letter(c_in), get_column_letter(len(rq_head))
    for i in range(2, nreq + 1):
        wr.cell(i, c_wd).fill = FILL_IN
        wr.cell(i, c_in).fill = FILL_IN
    dv = DataValidation(type="list", formula1='"Confirmed,Change,Not needed,Discuss"', allow_blank=True)
    dv2 = DataValidation(type="list", formula1='"Yes,No,Option"', allow_blank=True)
    wr.add_data_validation(dv)
    wr.add_data_validation(dv2)
    if nreq >= 2:
        dv.add(f"{L_wd}2:{L_wd}{nreq}")
        dv2.add(f"{L_in}2:{L_in}{nreq}")
    wr.auto_filter.ref = f"A1:{L_last}{nreq}"

    # ------------------------------------------------------------ WorkPackages
    head = ["WP", "Package", "Phase", "Depends on", "Relative size", "What it delivers", "Requirements",
            "Effort low (days)", "Effort likely (days)", "Effort high (days)", "Expected (days)", "Cost", "Notes"]
    ww = sheet(wb, "WorkPackages", head, [], [9, 28, 7, 14, 9, 52, 13, 11, 11, 11, 12, 14, 30])
    n = len(wps) + 1
    for i, w in enumerate(wps, 2):
        note = wpn.get(w["id"]) or {}
        ww.append([w["id"], w.get("name"), wp_phase(w["id"]), ", ".join(note.get("dependsOn") or []) or "-",
                   w.get("size"), note.get("delivers") or w.get("notes") or "",
                   f'=COUNTIF(Requirements!${WP_COL}$2:${WP_COL}${nreq},A{i})', None, None, None,
                   f'=IF(OR(H{i}="",I{i}="",J{i}=""),"",ROUND((H{i}+4*I{i}+J{i})/6,1))',
                   f'=IF(OR(K{i}="",DayRate="",Contingency=""),"",K{i}*DayRate*(1+Contingency))', None])
        for c in ww[i]:
            c.font, c.alignment, c.border = F_BODY, WRAP, BORDER
        for col in (8, 9, 10, 13):
            ww.cell(i, col).fill = FILL_IN
        for col in (8, 9, 10, 11):
            ww.cell(i, col).number_format = "0.0"
        ww.cell(i, 12).number_format = '"$"#,##0'
        ww.cell(i, 7).alignment = Alignment(horizontal="center", vertical="top")
    eff = DataValidation(type="decimal", operator="greaterThanOrEqual", formula1="0", allow_blank=True,
                         error="Enter effort in days, 0 or more.", errorTitle="Effort", showErrorMessage=True)
    ww.add_data_validation(eff)
    if n >= 2:
        eff.add(f"H2:J{n}")
    t = n + 2
    phases = sorted({wp_phase(w["id"]) for w in wps})
    ww.cell(t - 1, 2, "Totals per phase").font = F_BOLD
    for k, p in enumerate(phases):
        r = t + k
        ww.cell(r, 2, f"{phase_label(p)} total").font = F_BOLD
        ww.cell(r, 3, p).font = F_BODY
        ww.cell(r, 6, f'=COUNTIFS($C$2:$C${n},C{r},$K$2:$K${n},">=0")&" of "&COUNTIF($C$2:$C${n},C{r})'
                      f'&" packages estimated"').font = F_BODY
        ww.cell(r, 7, f"=SUMIFS($G$2:$G${n},$C$2:$C${n},C{r})").font = F_BODY
        ww.cell(r, 11, f'=IF(COUNTIFS($C$2:$C${n},C{r},$K$2:$K${n},">=0")=0,"",SUMIFS($K$2:$K${n},$C$2:$C${n},C{r}))')
        ww.cell(r, 12, f'=IF(COUNTIFS($C$2:$C${n},C{r},$L$2:$L${n},">=0")=0,"",SUMIFS($L$2:$L${n},$C$2:$C${n},C{r}))')
        for col in (11, 12):
            ww.cell(r, col).font = F_BOLD
        ww.cell(r, 11).number_format = "0.0"
        ww.cell(r, 12).number_format = '"$"#,##0'
        for col in range(1, 14):
            ww.cell(r, col).border = Border(top=Side(style="thin", color=LINE))
    chk = t + len(phases) + 1
    ww.cell(chk, 2, "Register check").font = F_BOLD
    ww.cell(chk, 6, f'=IF(SUM(G2:G{n})={counts["requirements"]},"OK: every requirement is in a package",'
                    f'"MISMATCH: rebuild this workbook from the register")').font = F_BODY
    ww.cell(chk + 2, 2, "Day rate and contingency are read from README. Platform licensing and "
                        f"{customer} effort are separate lines and are not included.").font = F_NOTE
    ww.auto_filter.ref = f"A1:M{n}"

    # ------------------------------------------------------------ Decisions
    rows = []
    for d in decs:
        note = dn.get(d["id"]) or {}
        rows.append([d["id"], d.get("question"), "; ".join(d.get("options") or []), d.get("recommendation") or "",
                     ", ".join(dec_reqs(d["id"])), ", ".join(note.get("moves") or []), note.get("why") or "",
                     d.get("answer") or None, d.get("date") or None, d.get("owner") or None])
    wd = sheet(wb, "Decisions", ["ID", "Decision", "Options", "Recommended", "Requirements", "Moves package",
                                 "Why it matters", f"{customer} answer", "Date answered", "Owner (role)"],
               rows, [8, 44, 26, 18, 14, 12, 40, 30, 14, 18])
    for i in range(2, len(decs) + 2):
        for col in (8, 9, 10):
            wd.cell(i, col).fill = FILL_IN

    # ------------------------------------------------------------ Rules, Integrations
    sheet(wb, "Rules", ["ID", "Rule", "Source"],
          [[r["id"], r.get("statement"), src_text(r.get("source"))] for r in reqs.get("rules") or []], [10, 90, 36])
    sheet(wb, "Integrations", ["ID", "System", "Direction", "Purpose"],
          [[x["id"], x.get("system"), DIRECTION.get(x.get("direction"), x.get("direction")), x.get("purpose")]
           for x in reqs.get("integrations") or []], [10, 26, 12, 80])

    # ------------------------------------------------------------ Screens (overlays counted from overlays[].from)
    if brd_screens:
        role_names = roles
        rows = []
        for x in brd_screens:
            sid = x["id"]
            used = [c.get("component") for c in comps if sid in (c.get("usedBy") or [])]
            rows.append([screens.get(sid) or sid, ", ".join(role_names.get(r, r) for r in (x.get("roles") or
                         next((y.get("roles") for y in reqs.get("screens") or [] if y.get("id") == sid), []) or [])),
                         x.get("size"), len(own_ov.get(sid) or []), ", ".join(o.get("name") for o in own_ov.get(sid) or []),
                         ", ".join(o.get("name") for o in shell_ov.get(sid) or []), ", ".join(x.get("rules") or []),
                         ", ".join(used), sum(1 for r in R if sid in (r.get("screens") or [])), None, None])
        wsc = sheet(wb, "Screens", ["Screen", "Used by", "Relative size", "Overlays", "Overlays it opens",
                                    "App shell overlays (not counted)", "Rules", "Components", "Requirements",
                                    "Effort (days)", "Notes"], rows, [22, 24, 9, 9, 34, 24, 12, 30, 12, 12, 26])
        for i in range(2, len(brd_screens) + 2):
            for col in (4, 9):
                wsc.cell(i, col).alignment = Alignment(horizontal="center", vertical="top")
            for col in (10, 11):
                wsc.cell(i, col).fill = FILL_IN
            wsc.cell(i, 10).number_format = "0.0"
        se = DataValidation(type="decimal", operator="greaterThanOrEqual", formula1="0", allow_blank=True,
                            error="Enter effort in days, 0 or more.", errorTitle="Effort", showErrorMessage=True)
        wsc.add_data_validation(se)
        se.add(f"J2:J{len(brd_screens) + 1}")
        t = len(brd_screens) + 3
        wsc.cell(t, 1, "Total").font = F_BOLD
        wsc.cell(t, 4, f"=SUM(D2:D{len(brd_screens) + 1})").font = F_BOLD
        wsc.cell(t, 10, f'=IF(COUNT(J2:J{len(brd_screens) + 1})=0,"",SUM(J2:J{len(brd_screens) + 1}))').font = F_BOLD
        wsc.cell(t, 10).number_format = "0.0"
        wsc.cell(t + 1, 1, "Overlays are counted from the BRD's overlay inventory (each overlay's from). The app shell's "
                           "overlays are listed apart, on the screens that have them, and not counted per screen.").font = F_NOTE

    # ------------------------------------------------------------ Components (built once, reused by screens)
    if comps:
        rows = [[c.get("component"), c.get("what"), ", ".join(screens.get(x) or x for x in c.get("usedBy") or []),
                 len(c.get("usedBy") or []), c.get("size"), c.get("buildNote") or "", None, None]
                for c in comps]
        wc = sheet(wb, "Components", ["Component", "What it is", "Used on", "Screens", "Relative size",
                                      "What makes it more than a widget", "Effort to build once (days)", "Notes"],
                   rows, [22, 40, 30, 9, 9, 44, 14, 30])
        for i in range(2, len(comps) + 2):
            wc.cell(i, 4).alignment = Alignment(horizontal="center", vertical="top")
            for col in (7, 8):
                wc.cell(i, col).fill = FILL_IN
            wc.cell(i, 7).number_format = "0.0"
        ce = DataValidation(type="decimal", operator="greaterThanOrEqual", formula1="0", allow_blank=True,
                            error="Enter effort in days, 0 or more.", errorTitle="Effort", showErrorMessage=True)
        wc.add_data_validation(ce)
        ce.add(f"G2:G{len(comps) + 1}")
        t = len(comps) + 3
        wc.cell(t, 1, "Total, built once").font = F_BOLD
        wc.cell(t, 7, f'=IF(COUNT(G2:G{len(comps) + 1})=0,"",SUM(G2:G{len(comps) + 1}))').font = F_BOLD
        wc.cell(t, 7).number_format = "0.0"
        wc.cell(t + 1, 1, "Each component is built once; the screens that use it are sized as arrangements of it. "
                          "Add this total to the work packages that build the screens, or fold it into them, "
                          "but not both.").font = F_NOTE

    # ------------------------------------------------------------ Risks
    risks = brd.get("risks") or []
    if risks:
        wk = sheet(wb, "Risks", ["#", "Risk", "Likelihood", "Impact", "What reduces it", "Owner (role)", "Status"],
                   [[f"R{i}", r.get("risk"), str(r.get("likelihood") or "").capitalize(),
                     str(r.get("impact") or "").capitalize(), r.get("mitigation"), None, None]
                    for i, r in enumerate(risks, 1)], [6, 46, 11, 10, 52, 20, 14])
        for i in range(2, len(risks) + 2):
            for col in (6, 7):
                wk.cell(i, col).fill = FILL_IN
        rv = DataValidation(type="list", formula1='"Open,Reduced,Closed,Accepted"', allow_blank=True)
        wk.add_data_validation(rv)
        rv.add(f"G2:G{len(risks) + 1}")

    # ------------------------------------------------------------ README how-to (cell references from the real layout)
    ws["A9"] = "How to use"
    ws["A9"].font = F_BOLD
    phase_txt = ", ".join(phase_label(p) for p in phases)
    col = {h: get_column_letter(i) for i, h in enumerate(head, 1)}   # WorkPackages columns, from the real header
    lo, li, hi = col["Effort low (days)"], col["Effort likely (days)"], col["Effort high (days)"]
    ex, co = col["Expected (days)"], col["Cost"]
    lines = [
        ("1. Requirements", f"The {counts['requirements']} requirements from the BRD, with "
                            + ("" if new_build else "class, ") + "phase, priority, size, "
                            "work package, screens, source and any linked decision. Fill Workshop decision and In "
                            "estimate (yellow) once the customer has confirmed scope."),
        ("2. WorkPackages", f"{counts['workPackages']} packages. Enter effort in days in the yellow cells (columns {lo}, "
                            f"{li} and {hi}: low, likely, high). Expected (column {ex}) is a three-point average, "
                            f"(low + 4 x likely + high) / 6. Cost (column {co}) is expected days x DayRate x "
                            "(1 + Contingency) and stays blank until all of those are filled."),
        ("3. Totals", f"Below the packages, one total per phase ({phase_txt}). A total stays blank until at least "
                      "one package in that phase is estimated, and says how many are done."),
        ("4. Decisions", f"The {counts['decisions']} decisions from the BRD. Record {customer}'s answer, the date and "
                         "the owner's role. Each names the package it moves."),
        ("5. Rules and Integrations", "The business rules and integrations from the BRD, for reference."
                                      + (" Screens lists every screen with the overlays it opens (counted as the BRD "
                                         "counts them) and a yellow cell for its effort." if brd_screens else "")
                                      + (" Components lists the building blocks the screens share, each built once, "
                                         "with a yellow cell for its effort"
                                         + (", from the solution blueprint." if bp and bp.get("components") else ".")
                                         if comps else "")
                                      + (" Risks lists each risk with yellow cells for its owner and status."
                                         if brd.get("risks") else "")),
        ("Not in this workbook", "No effort or cost has been entered: every number here is typed by the solution "
                                 f"architecture team. Relative size (S, M, L) comes from the BRD. Platform licensing and "
                                 f"{customer} effort are separate lines and are not estimated here."),
        ("Calculating", "Open the workbook in Microsoft Excel to calculate. The formulas recalculate when the file "
                        "opens; a preview that does not calculate shows them blank."),
    ]
    for i, (a, b) in enumerate(lines, 10):
        ws.cell(i, 1, a).font = F_BOLD
        ws.cell(i, 1).alignment = WRAP
        ws.cell(i, 2, b).font = F_BODY
        ws.cell(i, 2).alignment = WRAP
        ws.merge_cells(start_row=i, start_column=2, end_row=i, end_column=3)
        ws.row_dimensions[i].height = max(44, 14 * (len(b) // 105 + 1))   # merged cells do not grow by themselves
    wb.calculation.fullCalcOnLoad = True
    wb.properties.title = f"{customer} {project} - Sizing Workbook"
    wb.properties.creator = "PhoenixDX"
    wb.properties.keywords = f"brd-version: {version or 'none'}"
    return wb


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Build the blank sizing workbook from the requirement register.")
    ap.add_argument("--project")
    ap.add_argument("--force", action="store_true", help="replace a workbook that already has figures in it")
    ap.add_argument("--open", action="store_true", help="open the workbook after building")
    ap.add_argument("--open-only", action="store_true", help="open the workbook at the root as it is")
    ap.add_argument("--skip-reqs-check", action="store_true")
    a = ap.parse_args()
    root = Path(a.project).resolve() if a.project else dcstate.require_root()
    proj = dcstate.normalise(dcstate.load(root))
    if a.open_only:
        dest = dcstate.deliverable_path(root, proj, "sizingWorkbook")
        if not os.path.exists(lp(dest)):
            say("The sizing workbook has not been built yet.")
            return 1
        open_file(dest)
        say(f"Opened: {dest}")
        return 0
    if not proj["artefacts"].get("sizingWorkbook"):
        say("The sizing workbook is switched off for this project (artefacts.sizingWorkbook is false).")
        return 0
    rp = root / "02_Requirements" / "reqs.json"
    if not rp.is_file():
        raise SystemExit("02_Requirements/reqs.json is missing. The plan stage writes it.")
    reqs = json.loads(rp.read_text(encoding="utf-8"))
    bp = root / "05_BRD" / "brd.json"
    brd = json.loads(bp.read_text(encoding="utf-8")) if bp.is_file() else {}
    if not a.skip_reqs_check:
        ok, out = run_reqs_check(root)
        if not ok:
            say("The requirement register failed its check. Fix reqs.json first:\n" + out)
            return 1
    errs, warns = compare_counts(root, brd_doc.compute_counts(reqs))
    for w in warns:
        say(f"  warning: {w}")
    if errs:
        for e in errs:
            say(f"  ERROR: {e}")
        return 1
    bad = []
    for where, obj in (("reqs.json", reqs), ("brd.json", brd)):
        stack = [obj]
        while stack:
            o = stack.pop()
            if isinstance(o, str) and brd_doc.DASHES.search(o):
                bad.append(f"{where}: \"{o[:50]}\"")
            elif isinstance(o, dict):
                stack.extend(o.values())
            elif isinstance(o, list):
                stack.extend(o)
    if bad:
        for b in bad:
            say(f"  ERROR: long dash in {b}")
        return 1

    dest = dcstate.deliverable_path(root, proj, "sizingWorkbook")
    wb = build(root, proj, reqs, brd)
    if os.path.exists(lp(dest)):
        if has_inputs(dest, wb):
            if not a.force:
                say("STOP: the sizing workbook at the root already has figures typed into it. Rebuilding starts "
                    "blank. Run again with --force to keep that copy in _superseded and write a fresh one.")
                return 2
            sup = root / "_superseded"
            sup.mkdir(exist_ok=True)
            target = sup / f"{dest.stem} (filled, superseded {brd_doc.fmt_date(date.today())}){dest.suffix}"
            k = 2
            while os.path.exists(lp(target)):
                target = sup / f"{dest.stem} (filled, superseded {brd_doc.fmt_date(date.today())} {k}){dest.suffix}"
                k += 1
            shutil.move(lp(dest), lp(target))
            say(f"filled copy kept at {target}")
    try:
        wb.save(lp(dest))
    except PermissionError:
        say("  ERROR: the workbook is open in Excel. Close it, then build again.")
        return 1
    c = brd_doc.compute_counts(reqs)
    dcstate.log(root, f"sizing workbook built: {c['requirements']} requirements, {c['workPackages']} work packages")
    say(f"workbook: {c['requirements']} requirements, {c['workPackages']} work packages, {c['decisions']} decisions, "
        f"{c['rules']} rules, {c['integrations']} integrations; inputs blank")
    dcstate.stamp_built(root, "sizingWorkbook", dest, "build_workbook.py")
    say(f"DELIVERED: {dest}")
    if a.open:
        open_file(dest)
    return 0


if __name__ == "__main__":
    sys.exit(main())
