# Persona interest calibration (2026-11-26)

Persona viewers scored real TV ads far lower than real audiences would. The public sample
(`baeed07d0f1b`, Toshiba FlashAir, 60 viewers) led with "0 of 60 stayed interested" at a mean of 1.63.

## Why the scores were low

1. **The 1–5 scale had no definition.** The gaze prompt only asked for `"interest": 1-5`. With nothing to
   anchor it, Haiku read "interest" as "would I buy this?", so "not for me" became a 1 or 2 in every moment.
2. **The realism rules leaned one way.** "Most ads get partial attention at best", together with
   "skeptical … say no" and profiles that stress ad distrust, produced reflexive cynicism
   ("Ads like this always make things sound too good", "Probably pricey") whatever was on screen.
3. **Haiku scores lower than Sonnet.** With the new prompt and the same 15 viewers, Sonnet averages 2.84
   while Haiku averages 2.43 (see "Remaining gap").

## What changed (`core/gaze.py`)

- New `INTEREST` block: the score measures attention and appeal, not purchase intent, with behavioural
  anchors (1 looks away, 2 drifting, 3 watching, 4 leaning in, 5 wants it). It says that "how well it is made"
  decides 2 vs 3 and "how well it fits their life" decides 3 vs 4–5. A plain "not for me" is a 2 or 3, and a 1
  needs real boredom or irritation. It gives a calibration hint: a professional TV ad averages about 3, and a
  cheap or irrelevant ad sits clearly lower.
- `REALISM` is now two-sided ("neither a cheerleader nor a cynic"). Doubts need a concrete reason in the
  person's life, and "never turn a non-user into an eager buyer" is kept. Interviews (`core/talk.py`) use the
  same rules.
- Thoughts react to what is on screen or being said, not to advertising in general. The prompt says each frame
  is a still from a moving ad, and `interest` now comes after the thought in the JSON, so the score follows the
  reaction.

## Before / after

Same stored keyframes, panels, transcripts and context; model `claude-haiku-5-5`. "old prompt" is a fresh
re-run of the previous prompt today, so model drift is controlled for. The control is a crude 7 s clip
(red circle, yellow box, "SALE 50%", robot voice; keyframes from `38eb0fe45b65`), scored by the FlashAir
panel. Per-person SD is the spread of the viewers' per-person means.

| Ad | Run | Mean | % of 1/2/3/4/5 | Engaged (mean ≥ 3.5) | Viewers with mean ≥ 3 | Per-person SD |
|---|---|---|---|---|---|---|
| FlashAir 30 s (`baeed07d0f1b`) | stored (prod) | 1.63 | 40 / 57 / 3 / 0 / 0 | 0/60 | 0/60 | 0.33 |
| | old prompt | 1.70 | 36 / 58 / 6 / 0 / 0 | 0/60 | 0/60 | 0.37 |
| | **new prompt** | **2.29** | 2 / 69 / 28 / 2 / 0 | 1/60 | 3/60 | 0.35 |
| Sienta owner film (`f6469e6d5f21`) | stored (prod) | 1.85 | 31 / 53 / 15 / 0 / 0 | 0/60 | 1/60 | 0.44 |
| | old prompt | 1.83 | 31 / 55 / 13 / 0 / 0 | 0/60 | 0/60 | 0.42 |
| | **new prompt** | **2.45** | 4 / 55 / 35 / 7 / 0 | 1/60 | 8/60 | 0.41 |
| Sienta, 20 viewers (`fd2e4f43a399`) | stored (prod) | 1.79 | 39 / 45 / 14 / 2 / 0 | 0/20 | 1/20 | 0.54 |
| | old prompt | 1.84 | 38 / 44 / 16 / 2 / 0 | 0/20 | 1/20 | 0.60 |
| | **new prompt** | **2.49** | 2 / 53 / 38 / 6 / 0 | 1/20 | 1/20 | 0.42 |
| Control: crude clip | old prompt | 1.64 | 45 / 45 / 9 / 0 / 0 | 0/60 | 2/60 | 0.55 |
| | **new prompt** | **2.09** | 8 / 76 / 16 / 0 / 0 | 0/60 | 1/60 | 0.40 |

### Still critical where it should be

- **Ad ranking.** New: control 2.09 < FlashAir 2.29 < Sienta 2.45 / 2.49. Old: control 1.64 ≈ FlashAir 1.70.
  The old prompt could hardly tell the crude clip from a real commercial. The new gap (0.20) is wider, but
  still small.
- **Product fit still decides.** Fit groups come from keyword matches on profile text (photo/camera for
  FlashAir, car/driving for Sienta):

  | Ad | Fit vs rest, old | Fit vs rest, new |
  |---|---|---|
  | FlashAir (photo, n=7) | 1.98 vs 1.66 (+0.32) | 2.71 vs 2.24 (+0.47) |
  | Sienta 60 (car, n=37) | 1.98 vs 1.59 (+0.39) | 2.56 vs 2.26 (+0.30) |
  | Sienta 20 (car, n=13) | 2.08 vs 1.38 (+0.70) | 2.60 vs 2.28 (+0.32) |
  | Control (photo, n=7) | n/a | 2.02 vs 2.09 (none, as expected) |

  Segment order is still sensible. "Raising kids" is the top tag for FlashAir (2.54). "Rural" and "High
  income" are top for Sienta (2.63 / 2.64). "Budget-minded" is the top tag for the half-price control (2.47)
  and the lowest for FlashAir (2.10).
- **Viewer order is kept.** The correlation of per-person means between the old and new prompts is 0.73
  (FlashAir), 0.88 and 0.94 (Sienta). The scale moved up; the panel was not reshuffled.
- **Dips are kept.** The end card is still the low point of every curve (Sienta 2.52 → 1.67, FlashAir
  2.42 → 2.08).
- **Less cynicism, not none.** The share of thoughts with stock ad-cynicism ("always exaggerate", "pricey",
  "trick", "specs", "distrust") fell from 14% to 5% (FlashAir) and from 10% to 5% (Sienta). The control keeps
  11%.

## Remaining gap

Means are now 2.3–2.5, still below the 2.8–3.3 typical of real TV-ad panels, and 5s never appear.
Prompt wording no longer moves Haiku. On the same 15 FlashAir viewers (6 frames), these variants all land
at 2.36–2.49: renaming the field to "attention", hiding the profile's ad-attitude and barriers, removing the
realism rules, few-shot examples, the full transcript in context, and 5 viewers per request.
What does move it:

| Variant (15 FlashAir viewers, 90 scores) | Mean | % of 1/2/3/4/5 |
|---|---|---|
| new prompt, Haiku | 2.43 | 2 / 58 / 34 / 6 / 0 |
| new prompt, demographics only (no profile text) | 2.69 | 0 / 43 / 44 / 12 / 0 |
| new prompt, **Sonnet** | **2.84** | 0 / 26 / 64 / 10 / 0 |
| minimal rules, no anchors ("5 = very interested") | 1.99 | 23 / 54 / 22 / 0 / 0 |

So the rest of the gap comes from the model (about +0.4 with Sonnet) and the persona-bank profiles (about
+0.25 without them). Separately, the "engaged" headline uses a per-person mean of 3.5 or more, which very few
real viewers reach across every moment of an ad. Even a well-calibrated panel averaging 3.0 shows a small
"engaged" share. These are product decisions, not prompt fixes.

## Sonnet as the gaze model (full panels)

`GAZE_MODEL` (default `FAST_MODEL`) picks the gaze panel's model. The API passes it to the worker, and the
worker's usage row is labelled with it. These are full re-runs with the new prompt and `GAZE_MODEL=claude-sonnet-5-5`:

| Ad | Run | Mean | % of 1/2/3/4/5 | Engaged (≥ 3.5) | Mean ≥ 3 | Per-person SD | Fit vs rest | Cost |
|---|---|---|---|---|---|---|---|---|
| FlashAir (60) | old prompt, Haiku | 1.70 | 36 / 58 / 6 / 0 / 0 | 0/60 | 0/60 | 0.37 | 1.98 vs 1.66 | $0.10 |
| | new prompt, Haiku | 2.29 | 2 / 69 / 28 / 2 / 0 | 1/60 | 3/60 | 0.35 | 2.71 vs 2.24 | $0.09 |
| | new prompt, Sonnet | **2.66** | 1 / 38 / 55 / 6 / 0 | 4/60 | 21/60 | 0.48 | 3.05 vs 2.61 | $1.42 |
| Sienta (20) | old prompt, Haiku | 1.84 | 38 / 44 / 16 / 2 / 0 | 0/20 | 1/20 | 0.60 | 2.08 vs 1.38 | $0.07 |
| | new prompt, Haiku | 2.49 | 2 / 53 / 38 / 6 / 0 | 1/20 | 1/20 | 0.42 | 2.60 vs 2.28 | $0.07 |
| | new prompt, Sonnet | **2.68** | 2 / 39 / 48 / 11 / 0 | 1/20 | 4/20 | 0.48 | 2.81 vs 2.45 | $1.13 |
| Crude control (60) | old prompt, Haiku | 1.64 | 45 / 45 / 9 / 0 / 0 | 0/60 | 2/60 | 0.55 | – | $0.09 |
| | new prompt, Haiku | 2.09 | 8 / 76 / 16 / 0 / 0 | 0/60 | 1/60 | 0.40 | 2.02 vs 2.09 | $0.09 |
| | new prompt, Sonnet | **2.44** | 2 / 56 / 38 / 4 / 0 | 4/60 | 15/60 | 0.54 | 2.55 vs 2.43 | $1.40 |

What Sonnet buys:
- A higher level (+0.2 to +0.4) and more spread between viewers (per-person SD 0.48 vs about 0.4). 21 of
  the 60 FlashAir viewers now average 3 or more, against 3 with Haiku.
- Fit still decides. Camera users score FlashAir 3.05 vs 2.61, car users score Sienta 2.81 vs 2.45, and the
  segment order matches Haiku's. Haiku and Sonnet agree on viewer order (per-person r 0.73 for FlashAir,
  0.94 for Sienta).

What it does not buy:
- Better separation of ads. Sonnet also scores the crude clip higher (2.44), so the gap between the clip
  and FlashAir stays at 0.22, against 0.20 with Haiku.
- 5s never appear, and the means are still under 2.8.
- The headline stays small: 4 of 60 count as "engaged" at the 3.5 threshold.

Cost: about 15× Haiku for the gaze step ($1.42 vs $0.09 for a 60-viewer, 30 s ad). Haiku stays the default.
Set `GAZE_MODEL` to switch.

## "Engaged" rule (changed 2026-11-30)

A viewer now counts as engaged ("Kept watching") when their interest is 3 or higher in at least half the
moments. The old rule was a per-person mean of 3.5 or more. The rule lives in `core/summary.is_engaged`, and the
headline, dashboard, decision report (including segment shares) and A/B compare all use it.

Share of viewers counted as engaged (new prompt, Haiku):

| Rule | FlashAir | Sienta 60 | Sienta 20 | Crude control | Camera users, FlashAir |
|---|---|---|---|---|---|
| mean ≥ 3.5 (old) | 2% | 2% | 5% | 0% | 1 of 7 |
| mean ≥ 3.0 | 5% | 13% | 5% | 2% | 2 of 7 |
| **≥ 3 in at least half the moments** | **32%** | **40%** | **45%** | **18%** | **5 of 7** |
| ≥ 3 in at least two-thirds of the moments | 22% | 23% | 30% | 17% | 4 of 7 |

The new rule separates real ads from the crude clip by 14–27 points (the means differ by only 0.2), and a single
dull end card can't push a viewer out of the count. Sonnet keeps the same order: 63% and 70% on the real ads,
43% on the clip.

Stored tests: reports and compare recount from the stored scores whenever they are loaded. The dashboard
reads `tests.engaged`, so run `python -m backend.manage recount-engaged --write` once to update it (without
`--write` it only prints the changes). Stored scores still come from the old prompt, so the FlashAir sample
only moves from 0 to 1 of 60. The full gain needs a re-score with the new prompt.

## Production update (2026-11-30)

- The public sample (`/share/sample`, `SAMPLE_SHARE_TOKEN`) is `f6469e6d5f21`, the Toyota Sienta owner film
  with 60 viewers. It was re-scored with the new prompt on Haiku, and its themes were regenerated. Kept watching
  went from 0 to 28 of 60, and average interest from 1.85 to 2.46. The live endpoint returns the new numbers.
  The run cost $0.26.
- `baeed07d0f1b` (FlashAir, 60 viewers) was re-scored the same way first, by mistake: it is named "(sample)"
  but is not shared. Kept watching went from 0 to 18 of 60, and average interest from 1.63 to 2.27. That run
  cost $0.12.
- Neither run was logged to the Usage table. Each test keeps its old file as
  `tests/<id>/result.pre-calibration-2026-11-30.json`; copy it back over `result.json` to undo.
- `recount-engaged --write` updated 8 other tests, which still hold old-prompt scores (for example
  `f7f779f90a74` went from 2 to 8 of 20). Running it again changes nothing.
- The API caches finished results in memory (`store.cached_json`, keyed on status and percent), so a backend
  that is already running can show an old report until it restarts.

## Reproduce

```bash
git show <old-rev>:core/gaze.py > /tmp/gaze_old.py
.venv/bin/python scripts/rescore_interest.py baeed07d0f1b:photo f6469e6d5f21:car fd2e4f43a399:car --out runs/new.json
.venv/bin/python scripts/rescore_interest.py baeed07d0f1b:photo --gaze-module /tmp/gaze_old.py --out runs/old.json
```

Prompt tuning and diagnostics cost $2.53 (about $0.38 per Haiku pass over the three tests). The Sonnet
run cost $3.95. Add `GAZE_MODEL=claude-sonnet-5-5` to a rescore command to repeat it.
