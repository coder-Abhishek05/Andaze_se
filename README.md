# Andaaz Se

**Turn any cooking video into a step-by-step recipe.** An agentic AI cooking platform that converts informal Hindi, Hinglish, and English home-cooking videos or voice recordings into structured, interactive recipes with **visual checkpoints** for every vague spoken cue.

Built for **AWS Winter Hacks 2026**.

---

## 1. The Problem

Indian home cooking isn't taught with measuring spoons—it's passed down through **andaaz** (intuition). When someone records a family recipe, the instructions sound like:

- *"Thoda sa ghee daal do"* — add a little ghee
- *"Itna doodh daalna ki gaajar doob jaaye"* — add enough milk that the carrots submerge
- *"Jab tak rang badal jaaye aur khushboo aaye, bhoono"* — roast until the colour changes and it smells fragrant

A first-time cook gets stuck because:
1. **The audio alone is not the instruction.** The real measurement and doneness test live in the *video frame*, not in the words.
2. **Video is a poor interface for cooking.** Pausing, scrubbing, and replaying a 15-minute video with messy hands is frustrating.
3. **Vagueness is load-bearing.** "Thoda sa" depends on batch size and the pan—you have to show the visual end-state the cook is aiming for.

---

## 2. What Andaaz Se Does

- **Upload or Record**: Drag in a video/audio file, record live video (with full-screen rear-camera support on mobile), or record audio directly in the browser.
- **Listen**: Transcribes Hindi, Hinglish, and English commentary with word-level timestamps (**Amazon Transcribe** with local `faster-whisper` fallback).
- **Detect**: A weighted cue detector finds phrases that hide quantities, durations, or doneness tests—spread across the entire video runtime (`backend/app/cues.py`).
- **Look**: `ffmpeg` extracts 3 transition keyframes (`t-1s`, `t`, `t+2s`) around each selected cue and uploads them to **Amazon S3**.
- **Reason**: An **AWS Strands Agent** on **Amazon Bedrock (`Claude Sonnet 4.6`)** reads the transcript and inspects the extracted frames to produce practical measurements, visual checkpoints, and cooking tips.
- **Cook**: A split-view recipe player with synced video, chapter markers, an interactive ingredient checklist with batch scaling (`0.5×`–`4×`), a hands-free **Cook Mode** with timers and voice read-aloud (**Amazon Polly** / browser TTS), and a printable **Share Card**.
- **My Recipes & Search**: Saved recipes persist in **Amazon DynamoDB** (`andaaz-se-jobs`) and appear on the home page with live title search.

---

## 3. Architecture & AWS Services

| Service | Role | Where |
|---|---|---|
| **Amazon S3** | Presigned direct video uploads & keyframe storage | `backend/app/aws.py` |
| **Amazon Bedrock** | `global.anthropic.claude-sonnet-4-6` multimodal reasoning | `backend/app/agent.py` |
| **AWS Strands Agents** | Agent orchestration, tool calling & Pydantic structured output | `backend/app/agent.py` |
| **Amazon Transcribe** | Hindi/Hinglish/English speech-to-text (with `faster-whisper` fallback) | `backend/app/aws.py`, `local_asr.py` |
| **Amazon DynamoDB** | Job status & recipe persistence (`andaaz-se-jobs`) | `backend/app/store.py` |
| **Amazon Polly** | Neural text-to-speech for hands-free Cook Mode | `backend/app/main.py` |

---

## 4. Run Locally

### Backend (FastAPI)
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```

### Frontend (Next.js)
```bash
cd frontend
cp .env.local.example .env.local
npm install
npm run dev
```

Open <http://localhost:3000>.

### Connect to Live AWS
1. Follow [`AWS_SETUP.md`](./AWS_SETUP.md) to create your IAM user, S3 bucket (with CORS), DynamoDB table (`andaaz-se-jobs`), and Bedrock model access (`ap-south-1`).
2. Update `backend/.env` with `MOCK_MODE=false`, `S3_BUCKET`, `BEDROCK_MODEL_ID=global.anthropic.claude-sonnet-4-6`, and your AWS credentials.
3. Verify your setup:
   ```bash
   cd backend && python scripts/check_aws.py
   ```

---

## 5. Project Structure

```text
andaaz-se-v3/
├── README.md
├── AWS_SETUP.md
├── backend/
│   ├── app/
│   │   ├── main.py          # FastAPI routes + CORS
│   │   ├── config.py        # Environment & AWS config
│   │   ├── models.py        # Pydantic schemas
│   │   ├── cues.py          # Hinglish cue detection & runtime spreading
│   │   ├── aws.py           # S3 presigning, Transcribe, Polly
│   │   ├── frames.py        # ffmpeg keyframe & audio extraction
│   │   ├── local_asr.py     # faster-whisper multilingual fallback
│   │   ├── agent.py         # AWS Strands Agent + Bedrock
│   │   ├── pipeline.py      # Background job orchestration
│   │   ├── steps.py         # Offline step derivation
│   │   └── store.py         # DynamoDB + local JSON fallback
│   ├── scripts/
│   │   └── check_aws.py     # AWS readiness check
│   ├── Dockerfile
│   └── requirements.txt
└── frontend/
    ├── app/
    │   ├── page.tsx         # Landing page + Upload Studio + My Recipes
    │   ├── about/page.tsx   # Project goal & vision
    │   ├── layout.tsx       # Navigation & shell
    │   └── recipe/[jobId]/  # Split-view recipe player
    ├── components/
    │   ├── UploadFlow.tsx   # Drag-drop, rear-camera video & audio recording
    │   ├── RecentRecipes.tsx# My Recipes grid with search & thumbnails
    │   ├── SearchBar.tsx    # Live recipe title search
    │   ├── RecipePlayer.tsx # Video player, steps, Cook Mode
    │   ├── StepCard.tsx     # Quantity, visual checkpoint, 3-frame preview
    │   ├── StepTimer.tsx    # Built-in cooking timers
    │   ├── FrameLightbox.tsx# 3-frame transition comparison
    │   └── ShareCard.tsx    # Printable/shareable recipe card
    └── lib/                 # API client, types, TTS, scaling
```
