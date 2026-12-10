"""Record the For PDX narration with an Australian neural voice.

Usage (from the project folder):
    python _tools/briefing/tts_gen.py              record every sentence that changed
    python _tools/briefing/tts_gen.py --list       show what would be said; sends nothing
    python _tools/briefing/tts_gen.py --only c01-0,c02-3
    python _tools/briefing/tts_gen.py --force      record everything again

Runs only when .demo-creator/project.json has consents.neuralVoice = true, because
the narration text is sent once to Microsoft's online speech service (edge-tts).
Writes 04_Demo/briefing/tts/<chapterId>-<n>.mp3 and .json (word timings), one per
sentence, n being the 0-based index into that chapter's "say" list. A sentence
whose spoken text, voice and rate are unchanged is not sent again.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import random
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # the _tools folder
from common import dcstate  # noqa: E402
from briefing import brieflib as bl  # noqa: E402

NO_CONSENT = (
    "Not recorded: the spoken voice needs the salesperson's OK first, because it sends the "
    "narration text once to Microsoft's online speech service. Nothing was sent. "
    "Once they agree: python _tools/scaffold/dc.py set consents.neuralVoice true"
)


def _atomic_write(path: Path, data: bytes) -> None:
    fd, tmp = tempfile.mkstemp(prefix=".tmp-", suffix=path.suffix, dir=path.parent)
    with os.fdopen(fd, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


def current(out: Path, key: str, h: str) -> bool:
    mp3, meta = out / f"{key}.mp3", out / f"{key}.json"
    if not (mp3.is_file() and meta.is_file()):
        return False
    try:
        with open(meta, encoding="utf-8") as f:
            return json.load(f).get("hash") == h
    except (OSError, json.JSONDecodeError):
        return False


async def record(edge_tts, job: dict, out: Path, sem: asyncio.Semaphore, retries: int) -> str | None:
    """Returns None on success, or the last error text."""
    last = None
    async with sem:
        for attempt in range(retries):
            try:
                comm = edge_tts.Communicate(job["spoken"], job["voice"], rate=job["rate"], boundary="WordBoundary")
                audio = bytearray()
                words = []
                async for chunk in comm.stream():
                    if chunk["type"] == "audio":
                        audio.extend(chunk["data"])
                    elif chunk["type"] == "WordBoundary":
                        s = chunk["offset"] / 1e7
                        words.append([round(s, 3), round(s + chunk["duration"] / 1e7, 3), chunk["text"]])
                if not audio:
                    raise RuntimeError("no audio came back")
                dur = bl.mp3_duration(bytes(audio)) or (words[-1][1] + 0.3 if words else 0.0)
                tokens = bl.align(job["text"], job["spoken"], job["owner"], words, dur)
                meta = {
                    "key": job["key"], "text": job["text"], "spoken": job["spoken"],
                    "voice": job["voice"], "rate": job["rate"], "hash": job["hash"],
                    "dur": dur, "words": words, "tokens": tokens,
                }
                _atomic_write(out / f"{job['key']}.mp3", bytes(audio))
                _atomic_write(out / f"{job['key']}.json",
                              json.dumps(meta, ensure_ascii=False, indent=1).encode("utf-8"))
                return None
            except Exception as e:  # network, service or decode problem: retried, then reported
                last = f"{type(e).__name__}: {e}"
                if attempt < retries - 1:
                    await asyncio.sleep(2 ** (attempt + 1) + random.random())
    return last


def reuse(out: Path, todo: list[dict]) -> set:
    """A sentence that moved (to another place, or another chapter) takes the recording of the same
    words, voice and rate already on disk, so nothing is sent again. Every clip is read before any
    is written, so two sentences that swap places keep their own recordings."""
    want = {j["hash"] for j in todo}
    have: dict = {}
    for meta_p in sorted(out.glob("*.json")):
        try:
            m = json.loads(meta_p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        mp3 = meta_p.with_suffix(".mp3")
        if isinstance(m, dict) and m.get("hash") in want and m["hash"] not in have and mp3.is_file():
            have[m["hash"]] = (mp3.read_bytes(), m)
    done = set()
    for j in todo:
        got = have.get(j["hash"])
        if not got or got[1].get("text") != j["text"]:
            continue
        _atomic_write(out / f"{j['key']}.mp3", got[0])
        _atomic_write(out / f"{j['key']}.json", json.dumps(dict(got[1], key=j["key"]), ensure_ascii=False, indent=1).encode("utf-8"))
        done.add(j["key"])
    return done


async def run_all(edge_tts, jobs: list[dict], out: Path, concurrency: int, retries: int) -> dict:
    sem = asyncio.Semaphore(max(1, concurrency))
    results = await asyncio.gather(*[record(edge_tts, j, out, sem, retries) for j in jobs])
    return {j["key"]: r for j, r in zip(jobs, results) if r}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Record the For PDX narration (needs the neural voice consent).")
    ap.add_argument("--project", help="project folder (default: found from the current folder)")
    ap.add_argument("--only", help="comma-separated clip keys, for example c01-0,c02-3")
    ap.add_argument("--force", action="store_true", help="record again even when unchanged")
    ap.add_argument("--list", action="store_true", help="print the spoken text of each clip and stop; sends nothing")
    ap.add_argument("--concurrency", type=int, default=6)
    ap.add_argument("--retries", type=int, default=4)
    args = ap.parse_args()

    root = Path(args.project).resolve() if args.project else dcstate.require_root()
    data = dcstate.normalise(dcstate.load(root))
    b = bl.load_briefing(root)
    errors, warnings = bl.validate(b, root)
    if errors:
        print("The briefing script needs fixing before anything is recorded:")
        for e in errors:
            print("  - " + e)
        return 1
    voice, rate, pron = bl.voice_of(b), bl.rate_of(b), b.get("pronounce") or {}
    jobs = []
    for key, cid, n, text in bl.sentences(b):
        spoken, owner = bl.speak(text, pron)
        jobs.append({"key": key, "text": text, "spoken": spoken, "owner": owner,
                     "voice": voice, "rate": rate, "hash": bl.clip_hash(spoken, voice, rate)})
    if args.only:
        want = {k.strip() for k in args.only.split(",") if k.strip()}
        unknown = sorted(want - {j["key"] for j in jobs})
        if unknown:
            print("No such sentence: " + ", ".join(unknown) + ". Keys look like c01-0 (chapter id, then sentence number from 0).")
            return 1
        jobs = [j for j in jobs if j["key"] in want]

    if args.list:
        for j in jobs:
            print(f"{j['key']}: {j['spoken']}")
        print(f"{len(jobs)} sentences, voice {voice}, rate {rate}. Nothing was sent.")
        return 0

    if not data["artefacts"].get("forPdxBriefing", True):
        print("The For PDX briefing is switched off for this project, so there is nothing to record.")
        return 2
    if data["consents"].get("neuralVoice") is not True:
        print(NO_CONSENT)
        return 2
    try:
        import edge_tts
    except ImportError:
        print("The voice helper is not installed. Install it once with: python -m pip install --user edge-tts")
        return 3

    out = bl.tts_dir(root)
    out.mkdir(parents=True, exist_ok=True)
    todo = [j for j in jobs if args.force or not current(out, j["key"], j["hash"])]
    moved = reuse(out, todo) if not args.force else set()
    todo = [j for j in todo if j["key"] not in moved]
    reused = len(jobs) - len(todo)
    failed = asyncio.run(run_all(edge_tts, todo, out, args.concurrency, args.retries)) if todo else {}

    keys = {k for k, *_ in bl.sentences(b)}
    unused = sorted(p.stem for p in out.glob("*.json") if p.stem not in keys)
    secs = size = 0.0
    have = 0
    for j in jobs:
        meta = out / f"{j['key']}.json"
        if j["key"] not in failed and meta.is_file():
            with open(meta, encoding="utf-8") as f:
                secs += json.load(f).get("dur", 0)
            size += (out / f"{j['key']}.mp3").stat().st_size
            have += 1
    for w in warnings:
        print("Note: " + w)
    print(f"Recorded {len(todo) - len(failed)}, unchanged {reused}" + (f" ({len(moved)} moved, reused)" if moved else "") + f", failed {len(failed)}. "
          f"Voice {voice} at {rate}: {have} clip{'' if have == 1 else 's'}, {secs / 60:.1f} minutes, {size / 1e6:.2f} MB.")
    if unused:
        print(f"{len(unused)} older clips no longer match any sentence and are ignored: {', '.join(unused[:8])}"
              + (" ..." if len(unused) > 8 else ""))
    dcstate.log(root, f"tts_gen: recorded {len(todo) - len(failed)}, unchanged {reused}, failed {len(failed)}")
    if failed:
        print("These sentences could not be recorded (the briefing still works; they show captions without voice):")
        for k, e in failed.items():
            print(f"  - {k}: {e}")
        print("Check the internet connection (and the voice name in the briefing script), then run this again; "
              "finished clips are kept.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
