"""Draft the three For PDX briefing chapters that come from the Instant Expert pack.

Usage (from the project folder):
    python _tools/briefing/expert_chapters.py                 print the drafts (JSON); writes nothing
    python _tools/briefing/expert_chapters.py --process p2    "The processes that matter" walks process p2
    python _tools/briefing/expert_chapters.py --into          put them into 04_Demo/briefing/briefing.json
                                                              (replacing chapters with the same ids, else
                                                              before the first demo chapter), and add every
                                                              jargon term's spoken form to "pronounce"
    --ids c04,c06,c08                                         the chapter ids to use (industry, words, process)

Reads 04_Demo/expert/expert.json and maps it the way skills/pdx-briefing/references/outline.md
("From the Instant Expert pack") says:
    The industry in five minutes  a process picture of industry.valueChain (name, what, watch),
                                  narrated from the summary, how it makes money, the strongest
                                  force, the rule that matters in the room and where it is heading
    Words you will hear           a jargon picture of the cheat sheet's words (up to six): plain
                                  meaning, how to say it, a sentence, not to confuse with
    The processes that matter     a process picture of one process (up to six steps): who does
                                  each step (its lane), what goes wrong, the prototype scene
Illustrative facts stay marked: a step or a sentence drawn from an illustrative fact says so
("Illustrative" on the picture, "as a rule" in the narration). Read the drafts, then edit the
words to fit the room: they are a start, not the finished chapter.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # the _tools folder
from common import dcstate  # noqa: E402
from briefing import brieflib as bl  # noqa: E402

EXPERT = Path("04_Demo") / "expert" / "expert.json"
HEDGES = ("most", "many", "typically", "usually", "often", "as a rule", "in general", "generally", "some")


def first_sentence(text: str) -> str:
    t = re.sub(r"\s+", " ", str(text or "")).strip()
    m = re.match(r"(.+?[.!?])(\s|$)", t)
    return (m.group(1) if m else t).strip()


def low(s: str) -> str:
    """Lower-case the first letter to run on inside a sentence, keeping an acronym ("DNA", "GP")."""
    s = str(s or "").strip().rstrip(".")
    w = s.split(" ")[0] if s else ""
    return s if len(w) > 1 and w.isupper() else s[:1].lower() + s[1:]


def hedge(text: str, illustrative: bool) -> str:
    """An illustrative fact is said as a rule of thumb, never as a fact about the customer."""
    s = first_sentence(text)
    if not illustrative or s.lower().startswith(HEDGES):
        return s
    return "As a rule, " + low(s) + "."


def clip(s: str, words: int) -> str:
    """A label-sized phrase: the whole thing when it is short, else its first clause (never cut mid-thought)."""
    t = re.sub(r"\s+", " ", str(s or "")).strip()
    w = t.split(" ")
    if len(w) <= words + 1:
        return t.rstrip(".")
    m = re.match(r"^(.{12,}?)(,|;| and | but | so | until | because | which )", t)
    return (m.group(1) if m and len(m.group(1).split(" ")) <= words + 2 else t).rstrip(".")


def industry_chapter(ex: dict, cid: str) -> dict:
    ind = ex.get("industry") or {}
    vc = [v for v in ind.get("valueChain") or [] if isinstance(v, dict) and v.get("name")][:6]
    say = []
    if ind.get("summary"):
        say.append(first_sentence(ind["summary"].get("text")))
    money = next(iter(ind.get("makesMoney") or []), None)
    if money:
        say.append(hedge(money.get("text"), bool(money.get("illustrative"))))
    force = next(iter(ind.get("forces") or []), None)
    if force:
        say.append(f"The force pushing hardest: {low(force.get('name'))}, and {low(force.get('effect'))}.")
    reg = next((r for r in ind.get("regulation") or [] if r.get("forUs")), None)
    if reg:
        say.append(f"The rule that matters in the room is {low(reg.get('name'))}: {low(reg.get('forUs'))}.")
    trend = next(iter(ind.get("trends") or []), None)
    if trend:
        say.append(f"Where it is heading: {low(trend.get('name'))}, as {low(trend.get('what'))}.")
    steps = []
    for i, v in enumerate(vc):
        st = {"title": v["name"], "detail": clip(v.get("what"), 9)}
        if v.get("watch"):
            st["pain"] = clip(v["watch"], 8)
        if v.get("illustrative"):
            st["illustrative"] = True
        steps.append(st)
    return {"id": cid, "title": "The industry in five minutes", "say": say or ["The industry, in five minutes."],
            "visual": {"kind": "process", "data": {"heading": f"{ind.get('name')}, start to finish" if ind.get("name") else "The industry, start to finish",
                                                   "steps": steps, "note": "Red marks are where it goes wrong. Illustrative steps are general practice, not theirs."}}}


def words_chapter(ex: dict, cid: str) -> tuple[dict, dict]:
    jar = {j.get("term"): j for j in ex.get("jargon") or [] if isinstance(j, dict) and j.get("term")}
    pick = [w for w in ((ex.get("cheatSheet") or {}).get("words") or []) if w in jar] or list(jar)
    terms, say = [], []
    for w in pick[:6]:
        j = jar[w]
        t = {"term": w, "means": first_sentence(j.get("plain"))}
        if j.get("pronounce"):
            t["say"] = j["pronounce"]
        if j.get("sentence"):
            t["example"] = first_sentence(j["sentence"])
        if j.get("notToConfuse"):
            t["not"] = clip(first_sentence(j["notToConfuse"]), 10)
        t["at"] = len(say) + 1
        terms.append(t)
        say.append(f"{w} means {low(first_sentence(j.get('plain')))}.")
    n = ["no", "one", "two", "three", "four", "five", "six"][len(terms)]
    say = [f"{n.capitalize()} words you will hear in the room, and what each one means."] + say
    pron = {j["term"]: j["tts"] for j in jar.values() if j.get("tts")}
    return {"id": cid, "title": "Words you will hear", "say": say,
            "visual": {"kind": "jargon", "data": {"heading": "Their words, said their way", "terms": terms}}}, pron


def process_chapter(ex: dict, cid: str, want: str | None) -> dict:
    procs = [p for p in ex.get("processes") or [] if isinstance(p, dict) and p.get("steps")]
    p = next((x for x in procs if x.get("id") == want), procs[0] if procs else None)
    if not p:
        return {}
    lanes = {l.get("id"): l.get("name") for l in p.get("lanes") or [] if isinstance(l, dict)}
    nw = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"]
    k = len(p["steps"])
    steps, say = [], [f"{p.get('name')}, the way it runs today, in {nw[k] if k < len(nw) else k} steps."]
    for i, s in enumerate(p["steps"][:6]):
        st = {"title": s.get("name"), "who": lanes.get(s.get("actor")) or str(s.get("actor") or "").title()}
        if s.get("whatGoesWrong"):
            st["pain"] = clip(s["whatGoesWrong"], 7)
        if s.get("prototypeScene"):
            st["hash"] = s["prototypeScene"]
        if s.get("illustrative"):
            st["illustrative"] = True
        steps.append(st)
    hurts = [s for s in p["steps"][:6] if s.get("whatGoesWrong")][:4]
    for s in hurts:
        say.append(f"{s.get('name')}: " + ("typically, " if s.get("illustrative") else "") + f"{low(first_sentence(s['whatGoesWrong']))}.")
        idx = p["steps"].index(s)
        if idx < len(steps):
            steps[idx]["at"] = len(say) - 1
    say.append("Each red mark is where it goes wrong today; the scenes in the prototype show the other way.")
    return {"id": cid, "title": "The processes that matter", "say": say,
            "visual": {"kind": "process", "data": {"heading": p.get("name"), "steps": steps}}}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Draft the For PDX chapters that come from the Instant Expert pack.")
    ap.add_argument("--project")
    ap.add_argument("--process", help="the expert.json process id for 'The processes that matter' (default: the first)")
    ap.add_argument("--ids", default="c04,c06,c08", help="chapter ids: industry, words, processes")
    ap.add_argument("--into", action="store_true", help="write them into 04_Demo/briefing/briefing.json")
    args = ap.parse_args()
    root = Path(args.project).resolve() if args.project else dcstate.require_root()
    src = root / EXPERT
    if not src.is_file():
        print("There is no Instant Expert pack yet (04_Demo/expert/expert.json), so these chapters stay out.")
        return 1
    ex = json.loads(src.read_text(encoding="utf-8"))
    ids = [x.strip() for x in args.ids.split(",")]
    if len(ids) != 3:
        print("--ids takes three chapter ids, for example c04,c06,c08.")
        return 1
    words, pron = words_chapter(ex, ids[1])
    chapters = [c for c in (industry_chapter(ex, ids[0]), words, process_chapter(ex, ids[2], args.process)) if c]
    if not args.into:
        print(json.dumps({"chapters": chapters, "pronounce": pron}, ensure_ascii=False, indent=2))
        return 0
    b = bl.load_briefing(root)
    have = b.setdefault("chapters", [])
    for c in chapters:
        at = next((i for i, x in enumerate(have) if x.get("id") == c["id"]), None)
        if at is None:
            at = next((i for i, x in enumerate(have) if x.get("part")), len(have))
            have.insert(at, c)
        else:
            have[at] = c
    b.setdefault("pronounce", {}).update(pron)
    errors, _w = bl.validate(b, root)
    if errors:
        print("The drafts do not fit the briefing script yet:")
        for e in errors:
            print("  - " + e)
        return 1
    bl.briefing_path(root).write_text(json.dumps(b, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"Put {len(chapters)} chapters from the Instant Expert pack into the briefing ({', '.join(c['id'] for c in chapters)}), "
          f"and {len(pron)} spoken forms into its pronunciation map. Read them and make the words your own.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
