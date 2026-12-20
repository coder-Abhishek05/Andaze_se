# Andaaz Se

**Turning *andaaz* into instructions.** An agentic AI cooking companion that converts informal
Hindi/Hinglish home-cooking videos into step-by-step interactive recipes with **visual
checkpoints** for every vague spoken cue.

Built for **AWS Winter Hacks 2026**.

---

## Table of contents

1. [The problem](#1-the-problem)
2. [What exists already, and why this is different](#2-what-exists-already-and-why-this-is-different)
3. [What the product actually does](#3-what-the-product-actually-does)
4. [Architecture](#4-architecture)
5. [Low-level design](#5-low-level-design)
6. [Tech stack, and why each piece](#6-tech-stack-and-why-each-piece)
7. [AWS services used](#7-aws-services-used)
8. [Run it locally](#8-run-it-locally)
9. [Run it on real AWS](#9-run-it-on-real-aws)
10. [Deploying](#10-deploying)
11. [API reference](#11-api-reference)
12. [Project structure](#12-project-structure)
13. [AI tools used](#13-ai-tools-used)
14. [Known limitations](#14-known-limitations)

---

## 1. The problem

Indian home cooking isn't taught with measuring spoons. It's passed down through **andaaz** —
intuition. When a *dadi* records a cooking video, the instructions sound like:

- *"Thoda sa ghee daal do"* — add a little ghee
- *"Itna doodh daalna ki gaajar doob jaaye"* — add enough milk that the carrots submerge
- *"Jab tak rang badal jaaye aur khushboo aaye, bhoono"* — roast until the colour changes and it smells fragrant

A first-time cook watching that video gets stuck, for three reasons:

1. **The audio alone is not the instruction.** The real instruction is in the *picture* — how
   much the spoon held, how the colour shifted. A transcript throws exactly that away.
2. **Video is a terrible interface for cooking.** Pausing, scrubbing and replaying a
   15-minute video with ghee on your hands is miserable.
3. **The vagueness is load-bearing.** "Thoda sa" isn't sloppiness — it genuinely depends on
   batch size and the pan. You can't fix it by guessing a number; you have to show the
   end-state the cook is aiming for.

So the problem isn't transcription. **It's that the quantity lives in the video frame, not in
the words.**

## 2. What exists already, and why this is different

Video-to-recipe tools do exist — **Pluck**, **Hemogry**, **Video to Recipe** convert
YouTube/Reels links into text ingredient lists, and **AI Rasoi** suggests Indian recipes from
whatever is in your fridge.

They share one gap. They are **text-to-text**: speech in, written recipe out. When they hit
approximate language they either copy it verbatim ("a handful of coriander") or flag the
recipe as incomplete. None of them align the vague phrase with what the pan looked like at
that second.

**Andaaz Se is multimodal where it matters.** At the exact timestamp the cook says *"thoda
sa"*, we pull three frames (t−1s, t, t+2s), hand the transcript **and** those frames to a
reasoning agent, and emit a **Visual Checkpoint Card**:

> **"~2 tbsp desi ghee (for 500 g grated carrots)"**
> *Look for:* carrots glisten evenly with a light orange sheen — no ghee pooling at the bottom.
> \[frame thumbnail · click to compare all three · click to seek the video to 00:38]

Two design decisions follow from this, and they're the ones worth defending:

- **We never give a number alone.** A number without the visual end-state is a worse lie than
  "thoda sa" — it's precise and wrong. Every quantity ships with what to look for.
- **The three-frame comparison is the feature.** One frame shows a state. Three frames show a
  *transition* — and the transition is what "bhoono jab tak rang badal jaaye" actually means.

## 3. What the product actually does

| | |
|---|---|
| **Upload** | Drag in an MP4. It goes straight to S3 via a presigned URL — it never passes through our API server. |
| **Listen** | Amazon Transcribe produces word-level timestamps for Hindi, Indian English, or an auto-detected Hinglish mix. |
| **Detect** | A weighted cue detector finds every phrase that hides a quantity, a duration or a doneness test — then picks the best ones *spread across the whole runtime*. |
| **Look** | ffmpeg extracts 3 keyframes around each selected cue and uploads them to S3. |
| **Reason** | An AWS Strands agent on Bedrock reads the transcript, calls its tools, and *looks at the frames* to produce the interpreted quantity, the visual checkpoint, and a confidence rating. |
| **Cook** | A split-view player: sticky video with chapter markers on one side, interactive step cards on the other. Plus a consolidated shopping list, a hands-free Cook Mode that reads steps aloud, and a printable recipe card. |
| **Prove** | An **AWS Pipeline Trace** drawer showing exactly which AWS services ran on this job — Transcribe job ID, frame timestamps, agent tool calls, Bedrock inference profile — with a **LIVE AWS** / **DEMO FALLBACK** badge. |

### Three things that make it work in the real world, not just in a demo

**Cue selection is spread across the runtime.** Vague speech is densest at the start of a
video, when the cook is assembling ingredients. A naive "first 10 matches" detector turns a
12-minute video into ten steps that all live in the first two minutes — the recipe just stops
halfway. We slice the video into N time buckets and take the highest-scoring cue in each, so
the recipe covers the whole dish. (`backend/app/cues.py` → `select_cues`)

**Timestamps and frames never come from the model.** The agent writes the prose; the pipeline
owns every number that controls navigation. A hallucinated timestamp would send a cook to the
wrong second of the video — so the model simply isn't allowed to supply one.
(`backend/app/pipeline.py` → step 4)

**The pipeline degrades instead of dying.** No AWS credentials → demo mode with the bundled
sample. Bedrock unreachable → a deterministic recipe built from the cue conventions table.
DynamoDB unreachable → local JSON. A judge clicking "Try Sample" with the backend switched
off still gets the full experience, because the sample recipe is static JSON in the frontend.

## 4. Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                      Next.js frontend (AWS Amplify)                      │
│   Landing + upload  ·  Split-view player  ·  Cook mode  ·  Trace drawer   │
└───────────┬──────────────────────────────────────────┬──────────────────┘
            │ 1. POST /api/upload-url                  │ 2. PUT video
            │                                          ▼  (presigned, direct)
            │                            ┌──────────────────────────────┐
            │                            │   Amazon S3  /raw-videos     │
            │                            └──────────────┬───────────────┘
            ▼                                           │
┌──────────────────────────────┐                        │
│   FastAPI backend            │  3. POST /api/process  │
│   (App Runner / ECS / EC2)   │─────── background task ┘
└──────────────┬───────────────┘
               │
   ┌───────────┼────────────────────────┬─────────────────────────┐
   ▼           ▼                        ▼                         ▼
┌────────────────┐  ┌──────────────────────┐  ┌──────────────────────────┐
│Amazon          │  │ Cue detector         │  │ ffmpeg worker            │
│Transcribe      │→ │ (weighted, spread    │→ │ frames at t−1s, t, t+2s  │
│hi-IN / en-IN   │  │  across runtime)     │  │ per selected cue         │
│word timestamps │  └──────────────────────┘  └────────────┬─────────────┘
└────────────────┘                                         │
                                                           ▼
                                        ┌──────────────────────────────────┐
                                        │  Amazon S3  /keyframes/{job}/    │
                                        └────────────────┬─────────────────┘
                                                         │ transcript + frames
                                                         ▼
                                   ┌───────────────────────────────────────┐
                                   │  AWS Strands Agent                    │
                                   │  → Amazon Bedrock (Claude Sonnet 5,   │
                                   │    in. India inference profile)       │
                                   │  tools: get_cue_context,              │
                                   │         measurement_hint              │
                                   │  → Pydantic structured output         │
                                   └────────────────┬──────────────────────┘
                                                    │
                      ┌─────────────────────────────┴───────────┐
                      ▼                                         ▼
          ┌───────────────────────┐              ┌──────────────────────────┐
          │ Amazon DynamoDB       │              │ Amazon CloudFront        │
          │ job status + recipe   │              │ frames + video delivery   │
          └───────────────────────┘              └──────────────────────────┘
```

**Why the video bypasses the API server:** a 500 MB upload through FastAPI would tie up a
worker for minutes and cap our concurrency at roughly one user. The presigned PUT means the
browser talks to S3 directly and our API stays stateless and tiny.

**Why processing is a background task with polling:** transcription of a 10-minute video takes
2–5 minutes. Holding an HTTP connection open that long fails behind every load balancer
there is. The client polls `/api/jobs/{id}`, which also makes the progress stepper trivial.

## 5. Low-level design

### Pipeline stages

| Stage | Code | Output |
|---|---|---|
| 1. Transcribe | `aws.run_transcribe()` | `[{word, start, end}]` + job name |
| 2. Detect | `cues.detect_cues()` | every cue, scored by weight + ingredient proximity |
| 3. Select | `cues.select_cues()` | ≤8 cues, one per time bucket, min 6s apart |
| 4. Extract | `frames.extract_frames()` | 3 JPEGs per cue → S3 |
| 5. Reason | `agent.run_agent()` | `AgentRecipe` (Pydantic-validated) |
| 6. Merge | `pipeline.run_real()` step 4 | timestamps + frame URLs injected deterministically |

### The cue detector

Patterns are weighted by how central they are to the problem:

| Weight | Kind | Examples |
|---|---|---|
| **3** | unstated **quantity** | `thoda`, `thodi`, `zara sa`, `chutki bhar`, `mutthi bhar`, `itna`, `andaaz`, `swad anusar`, `a pinch`, `to taste` |
| **3** | unstated **doneness test** | `jab tak`, `doob jaaye`, `rang badle`, `gal jaaye`, `gaadha`, `sookh jaaye`, `mehek`, `khushboo`, `ubal`, `kinare chhodne lage` |
| **2** | **technique / heat**, no duration | `bhoono`, `bhun`, `dheemi aanch`, `halki aanch`, `sunhera`, `pakne do` |
| **1** | vague but often incidental | `halka`, `some`, `a little`, `kam`, `zyada` |

Roman Hinglish and Devanagari are both matched. Two bonuses apply: **+2** if a named
ingredient sits in the same sentence (`thoda sa GHEE` beats `thoda ruko`), and **+1** if the
sentence is 6–40 words — long enough to be an instruction, short enough not to be a ramble.

### Confidence rating

Every step is tagged **High confidence** (the quantity or state is visibly on camera) or
**Visual estimate** (partly occluded, or only spoken). This is deliberately conservative — the
system prompt tells the agent to claim `high` only for what it can actually see. It's better
to admit an estimate than to assert a wrong gram count.

### Agent tools

| Tool | Purpose |
|---|---|
| `get_cue_context(cue_index)` | transcript sentence, timestamp, cue kinds, frame URLs |
| `measurement_hint(phrase)` | home-cooking conventions, e.g. `doob` → "liquid just 1 cm above the solids, not swimming" |

Both tools append to a sink list that becomes the trace drawer's **Agent tool calls** section,
so the agent's reasoning path is visible in the UI rather than buried in server logs.

## 6. Tech stack, and why each piece

| Choice | Why this one |
|---|---|
| **Next.js 15 (App Router) + TypeScript** | Server components for the shell, client components for the player. One framework for both routing and UI, and it's the first-class deploy target on AWS Amplify. TypeScript matters here because the recipe schema crosses the Python/JS boundary — a renamed field becomes a compile error instead of a blank card. |
| **Tailwind CSS** | The entire visual identity (cream `#FAF7F2`, terracotta `#C85A32`, charcoal `#2C2420`) lives in `tailwind.config.ts`. No separate stylesheet to drift out of sync, and no CSS-in-JS runtime cost on a page that's mostly images. |
| **Lucide React** | Tree-shaken SVG icons; only the ~20 we import ship. |
| **Python + FastAPI** | The AWS media ecosystem is Python-native: `boto3`, `ffmpeg-python`, and the Strands SDK. FastAPI gives async background tasks and, crucially, **Pydantic** — the same models that validate our API responses are handed to the agent as its structured-output schema, so the model physically cannot return a shape the frontend doesn't expect. |
| **Pydantic v2** | One schema definition doing three jobs: API validation, agent output contract, storage serialisation. |
| **AWS Strands Agents** | AWS's own open-source agent SDK. Python `@tool` decorators, native Bedrock models, and `structured_output()` that enforces a Pydantic schema. For an AWS hackathon, using AWS's agent framework rather than bolting on a third-party one is the architecturally honest choice. |
| **ffmpeg** | `-ss` before `-i` gives fast keyframe seeks; one subprocess per frame, no decode of the whole file. |
| **No database ORM** | Job state is one JSON blob per job keyed by `job_id`. DynamoDB with a local-file fallback is the right size for that; Postgres + SQLAlchemy would be ceremony. |

## 7. AWS services used

| Service | Role | Where |
|---|---|---|
| **Amazon S3** | Presigned direct video upload; keyframe storage | `app/aws.py` |
| **Amazon Transcribe** | Hindi/Hinglish speech → word-level timestamps | `app/aws.py` |
| **Amazon Bedrock** | Claude Sonnet 5 multimodal reasoning over transcript + frames | `app/agent.py` |
| **AWS Strands Agents** | Agent orchestration, tool calling, structured output | `app/agent.py` |
| **Amazon DynamoDB** | Job status + recipe JSON | `app/store.py` |
| **Amazon CloudFront** | Low-latency keyframe/video delivery (optional) | `app/aws.py` |
| **Amazon Polly** | Hands-free Cook Mode narration, Indian neural voice | `app/main.py` |
| **AWS Amplify** | Frontend hosting | deploy target |

### On the India inference profile

The default model ID is **`in.anthropic.claude-sonnet-5`** — the India *geographic
cross-Region inference profile*. The `in.` prefix routes inference only between **ap-south-1
(Mumbai)** and **ap-south-2 (Hyderabad)**.

This isn't a performance tweak, it's a product decision. The input to this model is **video
frames of someone's grandmother in her own kitchen**. Keeping that inference inside India is
the right default for family footage, and it means the app can be offered to users with data
residency requirements without re-architecting.

## 8. Run it locally

**No AWS account needed.** The app ships with a working sample.

```bash
# backend
cd backend
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                   # leave MOCK_MODE=true
uvicorn app.main:app --reload --port 8000
```

```bash
# frontend — new terminal
cd frontend
cp .env.local.example .env.local
npm install
npm run dev
```

Open <http://localhost:3000> and click **Try Sample: Dadi's Gajar ka Halwa**.

- The sample loads from static JSON in `frontend/public/sample/` — **it works even with the
  backend switched off**, which is what you want five minutes before a demo.
- Uploading a video in demo mode walks through all four real pipeline stages and returns the
  sample recipe at the end.

Requirements: Node 18+, Python 3.10+, and `ffmpeg` on your PATH for live mode
(`brew install ffmpeg` / `apt install ffmpeg`).

## 9. Run it on real AWS

👉 **Follow [`AWS_SETUP.md`](./AWS_SETUP.md)** — a click-by-click guide written for someone
who has never opened the AWS console.

The short version:

1. IAM user with S3 + Transcribe + Bedrock + DynamoDB + Polly access; `aws configure`.
2. S3 bucket in `ap-south-1`, with CORS allowing `PUT` from your frontend origin.
3. Bedrock → **Model access** → enable **Claude Sonnet 5** in `ap-south-1`.
4. DynamoDB table `andaaz-se-jobs`, partition key `job_id` (String).
5. Fill `backend/.env`, set `MOCK_MODE=false`.
6. **Verify everything:**
   ```bash
   cd backend && python scripts/check_aws.py
   ```
   This tests credentials, bucket access, bucket CORS, Transcribe, a real Bedrock call,
   DynamoDB and Polly — and prints a specific fix for each failure. It also **lists the valid
   Claude inference profile IDs in your account**, so you never have to guess the model ID.

`GET /api/health` returns `"mode": "live"` when it worked, and the trace drawer badge turns
green.

## 10. Deploying

**Frontend → AWS Amplify.** Connect the repo, set app root to `frontend`, add environment
variable `NEXT_PUBLIC_API_URL` pointing at your backend. Then add the Amplify URL to the
bucket's CORS `AllowedOrigins` and to `CORS_ORIGINS` in the backend env.

**Backend → container.** `backend/Dockerfile` bakes in ffmpeg. Deploy to App Runner (easiest),
ECS Fargate, or a plain EC2 box. Give the task an IAM role with the same permissions as the
local user — don't ship access keys into the container.

```bash
cd backend && docker build -t andaaz-se-api . && docker run -p 8000:8000 --env-file .env andaaz-se-api
```

## 11. API reference

| Endpoint | Does |
|---|---|
| `GET /api/health` | `{ok, mode: "live"\|"demo", region, s3_bucket, bedrock_model_id, polly}` |
| `POST /api/upload-url` | `{filename, content_type}` → `{job_id, upload_url, s3_key}` |
| `POST /api/process` | `{job_id, s3_key, language}` → starts the background pipeline |
| `GET /api/jobs/{job_id}` | status + recipe when `COMPLETED` |
| `GET /api/sample` | the demo recipe, instantly |
| `POST /api/speak` | `{text, lang}` → MP3 from Polly (live mode only) |
| `PUT /api/mock-upload/{job_id}` | local stand-in for the presigned PUT (demo mode only) |

Job status flow: `UPLOADING → TRANSCRIBING → EXTRACTING_FRAMES → BUILDING_RECIPE → COMPLETED`
(or `FAILED`).

## 12. Project structure

```
andaaz-se/
├── README.md                      ← this file
├── AWS_SETUP.md                   ← click-by-click AWS guide
├── backend/
│   ├── app/
│   │   ├── main.py                FastAPI routes + CORS
│   │   ├── config.py              env loading, MOCK_MODE detection
│   │   ├── models.py              Pydantic: Step, Recipe, Ingredient, Trace, Job
│   │   ├── cues.py                weighted Hinglish cue detection + runtime spreading
│   │   ├── aws.py                 S3 presigning, Transcribe, public URLs
│   │   ├── frames.py              ffmpeg keyframe extraction
│   │   ├── agent.py               Strands agent, @tools, prompt, fallback
│   │   ├── pipeline.py            orchestration + trace building
│   │   ├── store.py               DynamoDB with local-JSON fallback
│   │   └── sample_data.py         the bundled Gajar ka Halwa demo
│   ├── scripts/
│   │   ├── check_aws.py           ⭐ AWS doctor — run this when anything breaks
│   │   └── make_sample_assets.py  regenerates the placeholder sample video/frames
│   ├── Dockerfile                 ffmpeg + uvicorn
│   └── .env.example
└── frontend/
    ├── app/
    │   ├── page.tsx               landing + upload
    │   ├── layout.tsx             shell
    │   └── recipe/[jobId]/page.tsx
    ├── components/
    │   ├── UploadFlow.tsx         drag-drop, presigned PUT, polling
    │   ├── ProcessingStepper.tsx  4-stage progress
    │   ├── RecipePlayer.tsx       split view, cook mode, state
    │   ├── Timeline.tsx           chapter marker pills
    │   ├── StepCard.tsx           quote, cue badge, confidence, checkpoint
    │   ├── FrameLightbox.tsx      3-frame comparison
    │   ├── TraceDrawer.tsx        AWS pipeline trace
    │   └── ShareCard.tsx          printable recipe card
    ├── lib/                       api.ts, types.ts, tts.ts
    └── public/sample/             bundled demo video, frames, recipe.json
```

## 13. AI tools used

Built with AI assistance, used deliberately rather than wholesale:

| Tool | Used for |
|---|---|
| **Claude (Anthropic)** — via Claude Code | Pair-programming the full stack: pipeline orchestration, the cue-detection scoring and runtime-spreading algorithm, React component architecture, and this documentation. Also used to review the codebase and identify the two correctness bugs noted below. |
| **Amazon Bedrock + Claude Sonnet 5** | Runtime inference. This is not a dev tool — it *is* the product's reasoning engine, reading the transcript and the keyframes to produce each interpreted quantity and visual checkpoint. |
| **AWS Strands Agents SDK** | Agent orchestration layer: tool calling and Pydantic-enforced structured output. |
| **Amazon Transcribe** | Runtime Hindi/Hinglish speech recognition with word-level timestamps. |
| **Amazon Polly** | Runtime neural TTS for hands-free Cook Mode. |

**What was not AI-generated:** the product thesis (that the quantity lives in the frame, not
the words), the cue weighting taxonomy and the Hinglish phrase list, the decision to keep
timestamps out of the model's hands, and the choice of the India inference profile. The
placeholder sample video is programmatically drawn (`make_sample_assets.py`), not
AI-generated imagery.

Two real bugs were found during an AI-assisted review and fixed before submission:
cue selection clustering every step into the opening minutes of a long video, and a
nearest-neighbour step↔cue merge that could map two steps onto the same keyframe.

## 14. Known limitations

Stated plainly, because a judge will find these anyway:

- **The bundled sample video is a placeholder.** It's programmatically drawn illustration with
  a "SAMPLE FOOTAGE" caption bar, not real kitchen footage. Replace
  `frontend/public/sample/*` with real footage before the final demo — see the regeneration
  note in `make_sample_assets.py`.
- **Transcribe accuracy on heavy Hinglish code-switching is the weakest link.** Mid-sentence
  switching between Hindi and English is genuinely hard; `language=auto` helps but isn't
  perfect. Bad transcription means missed cues.
- **Quantity estimates are estimates.** The confidence badge is honest about this. We do not
  claim gram-level accuracy, and the visual checkpoint is always the authoritative instruction.
- **The cue detector is rules-based, not learned.** It generalises across North Indian
  Hinglish cooking speech, but a regional vocabulary (Tamil, Bengali, Marathi) would need its
  pattern set extended. The weighting structure is built to make that a data change, not a
  code change.
- **No auth or rate limiting.** Fine for a hackathon, not fine for production.
- **Job state lives in a FastAPI background task.** A container restart mid-processing orphans
  that job. A real deployment would move this to SQS + a worker.
- **Max one video at a time per container**, in practice — ffmpeg and the agent pass are both
  CPU/latency heavy.
