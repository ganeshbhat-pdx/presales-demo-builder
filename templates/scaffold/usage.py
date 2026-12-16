"""Where the build's time and tokens went, stage by stage (the time and cost readout).

  python _tools/scaffold/usage.py            table: each stage's build time, team time, tokens and cost
  python _tools/scaffold/usage.py --json     the same as JSON (the Demo Studio and the handover read it)
  python _tools/scaffold/usage.py --since 2026-12-16T01:00   only usage after this time

Time comes from the stage log (.demo-builder/project.json) and the refine log: "team time" is how
long a checkpoint waited on people (from its loop opening to its approval, for loops a person
answered), so it is never counted as build time.

Tokens come from Claude Code's own session transcripts for this project folder
(~/.claude/projects/<folder>/*.jsonl, and the subagents/ folder beside each session), read
locally and never sent anywhere. Each assistant message's usage is counted once and given to the
stage (or stages, split evenly) that were running at that moment; anything outside every stage
is "between stages".

Cost is an estimate at the Claude API's list prices in prices.json beside this file (US dollars
per million tokens). On a Claude subscription nothing is billed per token: read it as what the
same work would cost on the API, which is still the fairest way to compare stages and builds.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # the _tools folder
from common import dcstate  # noqa: E402

HERE = Path(__file__).resolve().parent
PRICES = HERE / "prices.json"
HUMAN_NOTE = re.compile(r"^(autopilot|self-review|checks passed)", re.I)


def claude_dirs() -> list[Path]:
    base = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"
    return [base] if base.is_dir() else []


def transcripts_for(root: Path) -> list[Path]:
    """Every transcript whose cwd is this project folder (or inside it)."""
    want = str(root.resolve()).replace("\\", "/").rstrip("/").lower()
    enc = re.sub(r"[^A-Za-z0-9]", "-", str(root.resolve()))
    out: list[Path] = []
    for base in claude_dirs():
        cands = [base / enc] if (base / enc).is_dir() else [d for d in base.iterdir() if d.is_dir()]
        for d in cands:
            for f in d.glob("*.jsonl"):
                if d.name == enc or _cwd_matches(f, want):
                    out.append(f)
                    sub = d / f.stem / "subagents"
                    if sub.is_dir():
                        out.extend(sorted(sub.glob("*.jsonl")))
    return sorted(set(out))


def _cwd_matches(f: Path, want: str) -> bool:
    try:
        with open(f, encoding="utf-8", errors="replace") as h:
            for _, line in zip(range(40), h):
                m = re.search(r'"cwd"\s*:\s*"([^"]+)"', line)
                if m:
                    cwd = m.group(1).replace("\\\\", "/").replace("\\", "/").rstrip("/").lower()
                    return cwd == want or cwd.startswith(want + "/")
    except OSError:
        pass
    return False


def read_usage(files: list[Path], since=None) -> list[dict]:
    seen, out = set(), []
    for f in files:
        try:
            lines = f.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for line in lines:
            if '"usage"' not in line:
                continue
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            msg = rec.get("message") or {}
            u = msg.get("usage")
            if rec.get("type") != "assistant" or not isinstance(u, dict):
                continue
            key = msg.get("id") or rec.get("requestId") or rec.get("uuid")
            if key in seen:
                continue
            seen.add(key)
            try:
                ts = dcstate.parse_iso(rec.get("timestamp", ""))
            except (ValueError, TypeError):
                continue
            if since and ts < since:
                continue
            cc = u.get("cache_creation") or {}
            w1h = int(cc.get("ephemeral_1h_input_tokens") or 0)
            w5m = int(cc.get("ephemeral_5m_input_tokens") or 0)
            if not cc:
                w5m = int(u.get("cache_creation_input_tokens") or 0)
            out.append({"ts": ts, "model": msg.get("model") or "unknown",
                        "input": int(u.get("input_tokens") or 0), "output": int(u.get("output_tokens") or 0),
                        "cacheRead": int(u.get("cache_read_input_tokens") or 0), "write5m": w5m, "write1h": w1h,
                        "agent": "subagents" in f.parts})
    return out


def price_for(model: str, prices: dict) -> dict | None:
    m = model.lower()
    best = None
    for key, p in prices.get("models", {}).items():
        if key in m and (best is None or len(key) > len(best[0])):
            best = (key, p)
    return best[1] if best else None


def cost(u: dict, prices: dict) -> float | None:
    p = price_for(u["model"], prices)
    if not p:
        return None
    return (u["input"] * p["input"] + u["output"] * p["output"] + u["cacheRead"] * p["cacheRead"]
            + u["write5m"] * p["write5m"] + u["write1h"] * p["write1h"]) / 1_000_000


def team_windows(root: Path) -> dict[str, list[tuple]]:
    """Checkpoint loops a person answered: stage -> [(opened, closed)]."""
    sys.path.insert(0, str(HERE.parent / "refine"))
    try:
        import refine_log  # noqa: E402
    except Exception:
        return {}
    out: dict[str, list[tuple]] = {}
    for loop in refine_log.loops(refine_log.read(root)):
        recs = loop["records"]
        if not recs or loop["ended"] is None:
            continue
        end = recs[-1]
        notes = " ".join(end.get("notes") or [])
        if HUMAN_NOTE.match(notes.strip()):
            continue
        try:
            a, b = dcstate.parse_iso(recs[0]["ts"]), dcstate.parse_iso(end["ts"])
        except (KeyError, ValueError):
            continue
        out.setdefault(loop["stage"] or "?", []).append((a, b))
    return out


def report(root: Path, since=None) -> dict:
    data = dcstate.normalise(dcstate.load(root))
    try:
        prices = json.loads(PRICES.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        prices = {"models": {}}
    windows = []
    for s in dcstate.STAGES:
        e = data["stages"][s["id"]]
        if e.get("startedAt"):
            a = dcstate.parse_iso(e["startedAt"])
            b = dcstate.parse_iso(e["updatedAt"]) if e.get("status") == "done" else None
            windows.append((s["id"], a, b))
    team = team_windows(root)
    rows = {s["id"]: {"id": s["id"], "label": s["label"], "status": data["stages"][s["id"]].get("status"),
                      "seconds": data["stages"][s["id"]].get("seconds"), "teamSeconds": 0, "tokens": 0,
                      "outputTokens": 0, "cost": 0.0} for s in dcstate.STAGES}
    rows["between"] = {"id": "between", "label": "Between stages", "status": None, "seconds": None,
                       "teamSeconds": 0, "tokens": 0, "outputTokens": 0, "cost": 0.0}
    for stage, spans in team.items():
        sid = "plan" if stage == "blueprint" else stage
        if sid in rows:
            rows[sid]["teamSeconds"] += sum(int((b - a).total_seconds()) for a, b in spans)
    files = transcripts_for(root)
    usage = read_usage(files, since)
    unpriced = set()
    by_model: dict[str, dict] = {}
    for u in usage:
        live = [sid for sid, a, b in windows if a <= u["ts"] and (b is None or u["ts"] <= b)]
        live = live or ["between"]
        c = cost(u, prices)
        if c is None:
            unpriced.add(u["model"])
        tok = u["input"] + u["output"] + u["cacheRead"] + u["write5m"] + u["write1h"]
        for sid in live:
            rows[sid]["tokens"] += tok // len(live)
            rows[sid]["outputTokens"] += u["output"] // len(live)
            rows[sid]["cost"] += (c or 0) / len(live)
        m = by_model.setdefault(u["model"], {"tokens": 0, "cost": 0.0, "messages": 0})
        m["tokens"] += tok
        m["cost"] += c or 0
        m["messages"] += 1
    build = sum((r["seconds"] or 0) for r in rows.values())
    team_total = sum(r["teamSeconds"] for r in rows.values())
    for r in rows.values():
        if r["seconds"] is not None:
            r["buildSeconds"] = max(0, r["seconds"] - r["teamSeconds"])
        r["cost"] = round(r["cost"], 2)
    return {"stages": [r for r in rows.values() if r["seconds"] or r["tokens"] or r["teamSeconds"]],
            "totals": {"stageSeconds": build, "teamSeconds": team_total, "buildSeconds": max(0, build - team_total),
                       "tokens": sum(m["tokens"] for m in by_model.values()),
                       "cost": round(sum(m["cost"] for m in by_model.values()), 2)},
            "models": {k: {**v, "cost": round(v["cost"], 2)} for k, v in by_model.items()},
            "transcripts": len(files), "unpriced": sorted(unpriced),
            "pricesAsOf": prices.get("asOf"), "currency": prices.get("currency", "USD")}


def mins(s: int | None) -> str:
    if not s:
        return ""
    return f"{s // 3600}h {s % 3600 // 60:02d}m" if s >= 3600 else f"{s // 60}m {s % 60:02d}s"


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Time, tokens and cost per stage.")
    ap.add_argument("--project")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--since", help="ISO time: only usage after it")
    a = ap.parse_args(argv)
    root = Path(a.project).resolve() if a.project else dcstate.require_root()
    since = dcstate.parse_iso(a.since) if a.since else None
    rep = report(root, since)
    if a.json:
        print(json.dumps(rep, indent=2, default=str))
        return 0
    print(f"{'Stage':<16}{'Build':>10}{'Team':>10}{'Tokens':>14}{'Cost':>10}")
    for r in rep["stages"]:
        print(f"{r['label']:<16}{mins(r.get('buildSeconds')):>10}{mins(r['teamSeconds']):>10}"
              f"{r['tokens']:>14,}{('$%.2f' % r['cost']) if r['tokens'] else '':>10}")
    t = rep["totals"]
    print(f"{'Total':<16}{mins(t['buildSeconds']):>10}{mins(t['teamSeconds']):>10}{t['tokens']:>14,}{'$%.2f' % t['cost']:>10}")
    print()
    if not rep["transcripts"]:
        print("No Claude Code transcripts found for this folder, so tokens and cost are blank "
              "(they are only on the computer that ran the build).")
    else:
        print(f"Tokens from {rep['transcripts']} transcript file(s). Cost is an estimate at API list prices "
              f"(as of {rep['pricesAsOf']}); on a subscription it is what the same work would cost on the API.")
    if rep["unpriced"]:
        print("No price for: " + ", ".join(rep["unpriced"]) + " (add it to _tools/scaffold/prices.json)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
