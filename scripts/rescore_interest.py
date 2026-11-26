"""Re-run the persona panel on a finished test's stored keyframes with the CURRENT core/gaze.py prompt,
and compare the interest scores with what the test stored. Read-only: nothing is written back.

  .venv/bin/python scripts/rescore_interest.py baeed07d0f1b f6469e6d5f21 --out runs/after.json [--cache-dir DIR]

Reads tests/<id>/result.json from storage (or <cache-dir>/<id>.json if it exists) and the test's ad
context and language from the database. Model calls are not logged to the Usage table (the database
variable is dropped before the first call), and the disk cache is off so every run is a fresh sample.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

# Rough "the product fits this person" groups, matched on the persona's segment + profile text.
FIT = {
    "photo": r"\bphoto|\bcamera|\bpictures?\b|instagram|写真|カメラ",
    "car": r"\bcars?\b|\bdriv(e|es|ing)\b|\bvehicle|kei car|車",
}
TAGS = ["Raising kids", "Rural", "Urban", "Budget-minded", "High income", "Young professional", "Lives alone",
        "Pre-senior", "DINKs", "Student"]


def load(tid: str, cache_dir: Path | None) -> dict:
    if cache_dir and (cache_dir / f"{tid}.json").exists():
        return json.loads((cache_dir / f"{tid}.json").read_text())
    from core.store import SPath
    return json.loads((SPath("tests") / tid / "result.json").read_text())


def meta(tids: list[str]) -> dict:
    if not os.getenv("DATABASE_URL"):
        return {}
    from sqlmodel import Session

    from backend.db import Test, engine
    with Session(engine) as s:
        return {t: {"name": r.name, "context": r.context, "lang": r.lang}
                for t in tids if (r := s.get(Test, t))}


def fits(p: dict, pat: str) -> bool:
    prof = p.get("profile") or {}
    text = " ".join(str(x) for x in (p.get("interests"), p.get("values"), prof.get("daily_life"),
                                     prof.get("purchase_drivers"), prof.get("headline")))
    return bool(re.search(pat, text, re.I))


def stats(gaze: list[dict], personas: list[dict], fit: str | None) -> dict:
    from core.summary import summarize
    s = summarize(gaze) or {}
    per: dict[str, list[int]] = {}
    for g in gaze:
        per.setdefault(g["id"], []).append(g["interest"])
    mean = {k: sum(v) / len(v) for k, v in per.items()}
    by_id = {p["id"]: p for p in personas}

    def group(ids):
        ids = [i for i in ids if i in mean]
        return (round(sum(mean[i] for i in ids) / len(ids), 2), len(ids)) if ids else (None, 0)

    tags = {t: group([i for i, p in by_id.items() if t in (p.get("segment") or "")]) for t in TAGS}
    out = {"n": len(gaze), "mean": s.get("avg_interest"), "engaged": s.get("engaged"), "viewers": s.get("total"),
           "dist": {k: Counter(g["interest"] for g in gaze).get(k, 0) for k in range(1, 6)},
           "per_person": {k: round(v, 3) for k, v in mean.items()},
           "curve": s.get("curve"), "tags": {t: v for t, v in tags.items() if v[1]}}
    if fit:
        yes = [i for i, p in by_id.items() if fits(p, FIT[fit])]
        out["fit"] = {"group": fit, "fit": group(yes), "rest": group([i for i in by_id if i not in yes])}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tests", nargs="+", help="test ids, optionally id:fitgroup (fit groups: %s)" % ", ".join(FIT))
    ap.add_argument("--out", required=True)
    ap.add_argument("--cache-dir", type=Path)
    ap.add_argument("--stored-only", action="store_true", help="only summarise what the tests stored")
    ap.add_argument("--gaze-module", help="path to a gaze.py to test instead of core/gaze.py")
    a = ap.parse_args()
    specs = [t.split(":") + [None] if ":" not in t else t.split(":") for t in a.tests]
    tids = [s[0] for s in specs]
    info = meta(tids)
    os.environ.pop("DATABASE_URL", None)   # offline experiment: keep it out of the production Usage table

    from core import llm
    if a.gaze_module:   # e.g. an older prompt: git show <rev>:core/gaze.py > old_gaze.py
        import importlib.util
        spec = importlib.util.spec_from_file_location("gaze_under_test", a.gaze_module)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        persona_gaze = mod.persona_gaze
    else:
        from core.gaze import persona_gaze
    report = {}
    for tid, fit in ((s[0], s[1]) for s in specs):
        r = load(tid, a.cache_dir)
        m = r.get("_meta") or info.get(tid, {})   # hand-built files (e.g. a control clip) carry their own
        entry = {"name": m.get("name", tid), "stored": stats(r["gaze"], r["personas"], fit)}
        if not a.stored_only:
            before = llm.TOTALS["usd"]
            g = persona_gaze(r["analysis"]["keyframes"], r["personas"], m.get("context", ""), log=print,
                             transcript=r["analysis"].get("transcript"), lang=m.get("lang", "ja"))
            entry["rerun"] = stats(g, r["personas"], fit)
            entry["rerun"]["usd"] = round(llm.TOTALS["usd"] - before, 4)
            entry["samples"] = [{k: x.get(k) for k in ("id", "t", "interest", "thought_en", "because")} for x in g]
            print(f"{tid}: mean {entry['stored']['mean']} -> {entry['rerun']['mean']}, "
                  f"engaged {entry['stored']['engaged']} -> {entry['rerun']['engaged']}, ${entry['rerun']['usd']}")
        report[tid] = entry
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(report, ensure_ascii=False, indent=1))
    print(f"spent ${llm.TOTALS['usd']:.3f} ({llm.TOTALS['calls']} calls)")


if __name__ == "__main__":
    main()
