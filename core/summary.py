"""Panel summary numbers computed by code (never by the model)."""

WATCHING = 3  # on the interest scale (core/gaze.py INTEREST), 3 = "watching: eyes on the screen, following"


def is_engaged(scores: list[int]) -> bool:
    """A viewer kept watching: interest >= 3 in at least half of the moments.
    Robust to one dull moment (an end card), unlike a mean cut-off. See docs/interest_calibration.md."""
    return bool(scores) and 2 * sum(1 for s in scores if s >= WATCHING) >= len(scores)


def summarize(gaze: list[dict]) -> dict | None:
    if not gaze:
        return None
    per, curve, focus = {}, {}, {}
    for g in gaze:
        per.setdefault(g["id"], []).append(g["interest"])
        curve.setdefault(g["t"], []).append(g["interest"])
        k = (g.get("looking_at") or "").lower().strip()
        if k:
            focus[k] = focus.get(k, 0) + 1
    pts = sorted((t, sum(v) / len(v)) for t, v in curve.items())
    low = min(pts, key=lambda p: p[1])[0] if len(pts) > 1 else None
    return {"engaged": sum(1 for v in per.values() if is_engaged(v)), "total": len(per),
            "avg_interest": round(sum(g["interest"] for g in gaze) / len(gaze), 2),
            "low_t": low, "top_focus": max(focus, key=focus.get) if focus else None,
            "curve": [{"t": t, "avg": round(a, 2)} for t, a in pts]}


def fresh(result: dict) -> dict | None:
    """The summary of a stored result under the current rules (old results stored older counts)."""
    return summarize(result.get("gaze") or []) or result.get("summary")
