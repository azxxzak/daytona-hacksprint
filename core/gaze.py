"""Ask a vision model where each persona would look in each keyframe, and what they think."""
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor

from core import llm
from core.llm import CHAT_MODEL, FAST_MODEL, client  # noqa: F401  (re-exported for other modules)
from core.personas import describe

CHUNK = 15  # personas per request
GAZE_MODEL = os.getenv("GAZE_MODEL") or FAST_MODEL  # the panel's model; Sonnet scores closer to real panels

REALISM = """Realism rules (important):
- React through their own profile (job, money, family, interests, media habits), not as a marketer would.
- Be honest both ways. People can be indifferent, bored, confused or say no, and they can also enjoy an ad,
  like the actor, laugh, be moved, or want the product. Neither a cheerleader nor a cynic.
- Never turn a non-user into an eager buyer. If the product doesn't fit their life or budget, show that.
- No reflexive ad cynicism ("ads always exaggerate", "probably pricey", "show me the specs"). Voice a doubt only
  when it has a concrete reason in this person's life (their budget, they already own one, it doesn't fit their
  car, etc.), and not in every moment.
- Plain everyday words, no polished marketing phrases."""

INTEREST = """How to score "interest" (1-5): how much THIS moment holds this person's attention while they watch.
It is attention and appeal, not purchase intent: people watch a good-looking ad, a famous face, a nice story or a
joke even when they will never buy the product.
Score what they DO, not whether they would buy:
  1 = looks away: bored or irritated, reaches for the phone or the skip button.
  2 = drifting: half-watching, attention slipping to something else.
  3 = watching: eyes on the screen, following what happens. Someone who doesn't need the product still sits
      here when the ad is competently made (a good-looking actor or place, music, a clear message).
  4 = leaning in: the product, person, story or joke speaks to their own life or taste; they'd remember it.
  5 = wants it: wants to know more, buy, or tell someone. A strong personal fit or a standout moment.
How well it is made decides 2 vs 3; how well it fits their life decides 3 vs 4-5. "Not for me" alone is a 3
when the ad holds the eye, a 2 when it doesn't, and a 1 only with boredom or irritation. This is a viewing
panel, so they are watching: their usual ad habits (skipping, distrust) only lower the score when the moment
gives them nothing. Use the whole scale across the panel.
Calibration: on a professionally made TV ad a panel averages about 3 with real spread; people the product fits
give 4s and some 5s. A cheap, confusing or irrelevant ad sits clearly lower, a great one higher. Scores move
between moments (opening, dull stretch, product reveal, end card)."""

EVIDENCE = """Also say what each reaction rests on:
- "basis": "profile" if it follows a stated fact in their profile, "inferred" if it is a reasonable guess from it,
  "invented" if nothing in the profile supports it.
- "because": at most 60 characters ({language}) naming that fact or reason."""

HOTSPOTS = """
Where real viewers' eyes usually go in this frame, from an eye-tracking model trained on real people
(strongest first, relative strength): {spots}.
Use this as the base rate: most people look at one of these spots first. For each persona pick the spot that
fits them, or another place only if their interests or the speech clearly pull them there. Spread the panel
over the spots roughly by strength; do not send everyone to the same point. Name what is there in "looking_at".
"""

PROMPT = """You simulate a consumer research panel watching an advertisement.
This is the frame at t={t:.1f}s{context}: a still from the moving ad they are watching, so judge the moment around
it (motion, sound, actors and the story so far), not a single photo.
{speech}
For EACH persona below, predict realistically where their eyes land first in this frame,
how interested they are, and {thought_rule}
Different people notice different things (price, faces, product, text, logo, background).
If speech is given, react to the actual words too (a catchphrase, a claim, a price, an awkward line).
A thought is the first thing that crosses their mind about what is on screen or being said (the person,
the place, the product, a line), not a verdict on advertising in general.
{hotspots}
{interest}

{realism}

{evidence}

Personas:
{personas}

Return ONLY a JSON array, one object per persona, in this exact shape:
[{{"id": "P001", "x": 0.0-1.0, "y": 0.0-1.0, "looking_at": "short English label",
   {thought_shape}, "interest": 1-5,
   "basis": "profile|inferred|invented", "because": "{because_hint}"}}]
x,y are normalized image coordinates (0,0 = top-left)."""


def _text(msg):
    return llm.text_of(msg)


def _parse(text):
    m = re.search(r"\[.*\]", text, re.S)
    return json.loads(m.group(0)) if m else []


def speech_near(transcript, t0, t1):
    return " ".join(s["text"].strip() for s in transcript or [] if s["end"] >= t0 and s["start"] <= t1)


def transcript_text(transcript):
    return "\n".join(f"[{s['start']:.0f}-{s['end']:.0f}s] {s['text'].strip()}" for s in transcript or [])


LANG_PARTS = {
    "ja": dict(language="Japanese",
               thought_rule="a short inner thought IN JAPANESE (as that person would think it),\nplus a natural English translation of that thought.",
               thought_shape='"thought": "日本語の短い心の声", "thought_en": "the same thought in English"',
               because_hint="根拠"),
    "en": dict(language="English",
               thought_rule="a short inner thought IN ENGLISH, in that person's own casual voice (they live in Japan;\n"
                            "quote Japanese on-screen text or speech in English, with the original in quotes if useful).",
               thought_shape='"thought": "short inner thought in English"',
               because_hint="reason, in English"),
}


def _ask(keyframe, personas, context, speech="", lang="ja"):
    parts = LANG_PARTS["en" if lang == "en" else "ja"]
    lines = "\n".join(f"- {describe(p)}" for p in personas)
    text, _ = llm.call(
        model=GAZE_MODEL, max_tokens=8000, cache=True, tag="test-gaze",
        messages=[{"role": "user", "content": [
            {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                         "data": keyframe["jpg_b64"]}},
            {"type": "text", "text": PROMPT.format(
                t=keyframe["t"], context=context, personas=lines, realism=REALISM, interest=INTEREST,
                evidence=EVIDENCE.format(language=parts["language"]), thought_rule=parts["thought_rule"],
                thought_shape=parts["thought_shape"], because_hint=parts["because_hint"],
                speech=f'Audio heard around this moment: "{speech}"\n' if speech else "",
                hotspots=HOTSPOTS.format(spots=", ".join(f"(x={x:.2f}, y={y:.2f}, {round(s * 100)}%)"
                                                         for x, y, s in keyframe["hotspots"]))
                if keyframe.get("hotspots") else "")},
        ]}],
    )
    out = []
    for g in _parse(text):
        try:
            out.append({"id": str(g["id"]), "t": keyframe["t"],
                        "x": min(max(float(g["x"]), 0), 1), "y": min(max(float(g["y"]), 0), 1),
                        "looking_at": g.get("looking_at", ""), "interest": int(g.get("interest", 3)),
                        "thought": g.get("thought", ""),
                        "thought_en": g.get("thought", "") if lang == "en" else g.get("thought_en", ""),
                        "basis": g.get("basis") if g.get("basis") in ("profile", "inferred", "invented") else None,
                        "because": str(g.get("because") or "")[:120]})
        except (KeyError, ValueError, TypeError):
            continue
    return out


def persona_gaze(keyframes, personas, ad_context="", log=print, transcript=None, lang="ja"):
    """Returns a flat list of gaze points for every (keyframe, persona)."""
    context = f" (ad context: {ad_context})" if ad_context else ""
    ts = [kf["t"] for kf in keyframes]
    windows = {kf["t"]: speech_near(transcript, (ts[i - 1] if i else 0) - 1, kf["t"] + 4)
               for i, kf in enumerate(keyframes)}
    jobs = [(kf, personas[i:i + CHUNK], windows[kf["t"]])
            for kf in keyframes for i in range(0, len(personas), CHUNK)]
    log(f"Asking {GAZE_MODEL}: {len(jobs)} requests ({len(keyframes)} keyframes × {len(personas)} personas)")
    results = []
    with ThreadPoolExecutor(max_workers=12) as pool:  # the shared limiter decides real concurrency
        for chunk in pool.map(llm.bind(lambda j: _safe(j, context, log, lang)), jobs):
            results.extend(chunk)
    return results


def _safe(job, context, log, lang="ja"):
    try:
        return _ask(job[0], job[1], context, job[2], lang)
    except Exception as e:  # noqa: BLE001
        log(f"gaze request failed at t={job[0]['t']}: {e}")
        return []


def chat_with_persona(persona, gaze_points, history, user_msg, keyframe=None, transcript=None):
    """Legacy one-to-one interview (v1 endpoints)."""
    seen = "\n".join(f"- t={g['t']:.1f}s looked at {g['looking_at']} (interest {g['interest']}/5): {g['thought']}"
                     for g in gaze_points)
    system = (f"You are this person, being interviewed after watching an ad in a consumer focus group.\n"
              f"Profile: {describe(persona)}\n"
              f"What you noticed while watching:\n{seen or '(nothing recorded)'}\n"
              f"Everything said in the ad (transcript with timestamps):\n{transcript_text(transcript) or '(no speech)'}\n"
              "If asked about specific words or lines, quote them and give your honest reaction.\n"
              f"{REALISM}\n"
              "Stay in character. Keep answers short (2-4 sentences). "
              "Reply in the same language the interviewer uses (Japanese or English).")
    content = [{"type": "text", "text": user_msg}]
    if keyframe and not history:
        content.insert(0, {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                                       "data": keyframe["jpg_b64"]}})
    text, _ = llm.call(model=CHAT_MODEL, max_tokens=4000, system=system, tag="talk-legacy",
                       messages=history + [{"role": "user", "content": content}])
    return text
