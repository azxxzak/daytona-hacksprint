<div align="center">

# AdLens

**See your ad the way sixty people would.**

A panel of AI personas, built from Japanese census-style profiles, watches your video ad or banner.
A trained attention model maps where eyes go, and the report shows when interest dropped, what each viewer thought, and what to change.

[**Open the live sample report →**](https://adlens-tau.vercel.app/share/sample)

![Python](https://img.shields.io/badge/Python_3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js_16-000000?logo=nextdotjs&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)
![Supabase](https://img.shields.io/badge/Supabase-3FCF8E?logo=supabase&logoColor=white)
![Claude](https://img.shields.io/badge/Claude_API-D97757?logo=anthropic&logoColor=white)
![Daytona](https://img.shields.io/badge/Daytona_sandboxes-1F1F1F)
![Vercel](https://img.shields.io/badge/Vercel-000000?logo=vercel&logoColor=white)

<img src="docs/images/player.gif" alt="AdLens player: attention heatmap and persona faces tracking a video ad, with viewer thoughts on the right" width="900">

<sub>The player: the heatmap is the attention model, each face is one persona's gaze, and their inner thoughts scroll on the right.</sub>

</div>

---

## What it does

1. **Upload an ad.** A video (MP4) or a still banner, plus a line of context about the product and audience.
2. **Pick a panel.** 5 to 60 viewers drawn from a bank of about 5,000 synthetic Japanese residents (age, gender, prefecture, job, income, household, media habits, values), or reuse a saved panel.
3. **Watch it run.** A fresh [Daytona](https://www.daytona.io) sandbox maps attention frame by frame, transcribes speech, and asks Claude where each persona looks at each moment and what they think.
4. **Read the report.** A one-line headline ("28 of 60 viewers kept watching": a viewer counts if they score 3 or more in at least half the moments), the interest curve by segment, themes in what viewers said, a decision report you can export to PowerPoint, and live market research with cited sources.

The viewers are simulated, not real survey respondents. AdLens is a fast, cheap first read before a real test, and the report says so.

## Screenshots

<table>
<tr>
<td width="50%"><img src="docs/images/report-hero.png" alt="Report headline, KPI cards and player"><br><sub><b>Report.</b> Headline, KPIs with a 95% range, and the player.</sub></td>
<td width="50%"><img src="docs/images/report-themes.png" alt="Themes in what viewers said, by segment"><br><sub><b>Themes.</b> Open answers grouped by Claude, split by age and gender, with quotes you can jump to.</sub></td>
</tr>
<tr>
<td><img src="docs/images/report-attention.png" alt="Interest over time and what viewers looked at"><br><sub><b>Attention.</b> Where interest rose and fell, per segment, and what drew the eye.</sub></td>
<td><img src="docs/images/panel-viewers.jpg" alt="Grid of persona portraits with interest scores"><br><sub><b>Panel.</b> Every viewer has a full profile and a portrait; you can talk to them after the test.</sub></td>
</tr>
<tr>
<td><img src="docs/images/decision-report.png" alt="Decision report with thesis and ranked insights"><br><sub><b>Decision report.</b> Thesis, key tension and ranked insights (evidence, so what, now what). Exports to an editable PPTX.</sub></td>
<td><img src="docs/images/market-research.png" alt="Market research tab with recommendations and citations"><br><sub><b>Market.</b> Claude identifies the product, researches the market on the web, and checks the panel against it, with citations.</sub></td>
</tr>
</table>

## How it works

```mermaid
flowchart LR
    U([Browser]) -->|"/api/* (same origin)"| FE["Next.js 16 app<br/>frontend/"]
    FE -->|rewrite| API["FastAPI<br/>backend/ (Vercel Python function)"]
    U -->|"signed upload URL"| ST[("Supabase Storage")]
    API <--> PG[("Supabase Postgres<br/>users, tests, persona bank, usage")]
    API -->|"create sandbox from snapshot<br/>upload job.json"| SB["Daytona sandbox<br/>python -m core.worker"]
    SB -->|"signed GET / PUT only"| ST
    SB -->|"attention: UNISAL (ONNX)<br/>speech: faster-whisper"| SB
    SB -->|"persona gaze + thoughts"| CL["Claude API"]
    API -->|"themes, decision report,<br/>market research, chat"| CL
    API -.->|"poll progress.json,<br/>delete sandbox when done"| SB
```

- **`frontend/`**: Next.js (App Router) + TypeScript + Tailwind. `/api/*` is rewritten to the backend, so the httpOnly session cookie stays same-origin. Large files go straight to Supabase Storage through signed URLs, never through the API.
- **`backend/`**: FastAPI, deployed as one Vercel Python function (`api/index.py`) in Tokyo (`hnd1`). It owns auth, the persona bank, test lifecycle, sharing, A/B comparison and reports.
- **`core/worker.py`**: runs inside a per-test Daytona sandbox started from a prebuilt snapshot (`scripts/build_worker_snapshot.py`). The sandbox has no database or storage keys: it reads the ad through a signed GET URL and writes results through signed PUT URLs. The API polls its `progress.json` and deletes the sandbox when the run ends, so there are no background threads on serverless.
- **`core/attention.py`**: the attention map comes from UNISAL (ECCV 2020), exported to ONNX and run on CPU in the worker.
- **`core/gaze.py`**: the persona panel. For each keyframe, Claude gets the frame, the model's strongest hotspots, the transcript and each persona's profile, and returns where that persona looks, an inner thought, and an interest score from 1 to 5. The panel runs on Haiku by default; set `GAZE_MODEL` to use Sonnet, which costs about 15 times more.

## Engineering highlights

- **Benchmarked against real eye tracking.** Attention maps were scored on MIT1003 and the UEyes poster set with standard saliency metrics. The trained model reached CC 0.70 on MIT1003, against 0.38 for the old spectral map and 0.42 for a centre blob. Grounding persona gaze in the model's hotspots lifted persona CC from 0.49 to 0.63. Full write-up: [`docs/attention_benchmark.md`](docs/attention_benchmark.md).
- **Calibrated interest scores.** The 1–5 scale has behavioural anchors (1 looks away, 3 watching, 5 wants it) and measures attention, not purchase intent. The realism rules work both ways, so personas are neither cheerleaders nor reflexive cynics. `scripts/rescore_interest.py` re-scores stored tests offline. Write-up: [`docs/interest_calibration.md`](docs/interest_calibration.md).
- **The LLM never types a number.** Every figure in the decision report is computed in code. The model writes `{{key}}` tokens; any prose with stray digits is retried once, then dropped (`core/decision_report.py`).
- **Fair A/B tests.** When version B reuses version A's exact panel, viewers are paired and compared with a sign test; different panels get Welch's test and a warning. Small gaps are called a tie (`core/compare.py`).
- **One door for every Claude call.** Adaptive concurrency (AIMD on 429/529), jittered retries, per-user cost accounting and a monthly spend limit (`core/llm.py`).
- **Census-shaped persona bank.** About 5,000 synthetic residents drawn from approximations of the 2020 Japanese Census and Labour Force Survey, each with a generated portrait (`core/persona_bank.py`).
- **Bilingual.** The whole UI and every generated output follow the language the test was started in (Japanese or English).
- **Security pass.** bcrypt passwords, sign-in rate limits stored in Postgres so they hold across serverless instances, sessions that end on password change, API docs hidden in production.

## Tech stack

| Layer | Tools |
|---|---|
| Frontend | Next.js 16, React 19, TypeScript, Tailwind CSS 4, lucide-react |
| API | FastAPI, SQLModel, Pydantic, bcrypt, itsdangerous |
| Data | Supabase Postgres, Supabase Storage (SQLite and a local folder in development) |
| Compute | Daytona sandboxes from a prebuilt snapshot |
| AI | Claude (Haiku for the panel by default, Sonnet for themes, reports and chat, web search for market research), UNISAL saliency model on ONNX Runtime, faster-whisper, OpenAI Images for portraits |
| Video | OpenCV, ffmpeg |
| Export | python-pptx (editable decks with native charts) |
| Hosting | Vercel (frontend and API, Tokyo region) |

## Project layout

```
backend/     FastAPI app: routes, auth, database models, Daytona worker control, admin CLI
core/        Analysis and AI: worker, attention model, persona gaze, themes, reports, market research, A/B
frontend/    Next.js app: dashboard, new test, report, compare, persona library, share pages
api/         Vercel entry point for the FastAPI function
scripts/     Persona bank build, worker snapshot build, saliency export and benchmarks, prod smoke test
docs/        API contract, attention benchmark, README images
```

## Run it locally

You need Python 3.12, Node 20+, and API keys for Claude and Daytona (an OpenAI key is optional, for persona portraits).

```bash
git clone https://github.com/azxxzak/daytona-hacksprint.git adlens && cd adlens
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env    # then fill in the keys
```

Create your account, then start the API and the web app in two terminals:

```bash
python -m backend.manage create-user you@example.com "Your Name"
```

```bash
uvicorn backend.main:app --reload --port 8000
```

```bash
npm --prefix frontend install && npm --prefix frontend run dev
```

Open http://localhost:3000. Without `DATABASE_URL` and `SUPABASE_*`, the app uses SQLite and a local `data/` folder. Running a test always needs Daytona, because the analysis runs in a sandbox. Build the worker snapshot once: export the attention model with `scripts/export_saliency_model.py`, then run `python scripts/build_worker_snapshot.py`.

## Background

AdLens started at the Daytona HackSprint in Tokyo on 15 November 2026 as a two-hour prototype. Since then it has grown into a full app: the persona bank, the trained attention model and its benchmark, the decision report, market research, A/B comparison and share links. The slide deck from the hackathon is in [`AdLens_slides.pdf`](AdLens_slides.pdf).
