import mimetypes
import uuid
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response

from . import config, frames, local_asr, store, translate
from .models import (
    AnalyzeTranscriptRequest,
    Job,
    JobStatus,
    ProcessRequest,
    TranslateRecipeRequest,
    UploadUrlRequest,
)
from .sample_data import get_sample_recipe

app = FastAPI(title="Andaaz Se API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS + ["http://127.0.0.1:3000"],
    allow_origin_regex=r"https://.*\.amplifyapp\.com",
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_DIR = config.DATA_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)


def _safe_id(raw: str) -> str:
    safe = "".join(ch for ch in Path(raw).name if ch.isalnum() or ch in ("-", "_"))
    if not safe:
        raise HTTPException(400, "Invalid job_id")
    return safe


def _guess_ext(filename: str, content_type: str) -> str:
    ext = Path(filename).suffix.lower()
    if ext and len(ext) <= 6 and ext[1:].isalnum():
        return ext
    ct = (content_type or "").split(";")[0].strip().lower()
    mapping = {
        "video/mp4": ".mp4",
        "video/webm": ".webm",
        "video/quicktime": ".mov",
        "video/x-matroska": ".mkv",
        "audio/webm": ".webm",
        "audio/mpeg": ".mp3",
        "audio/mp3": ".mp3",
        "audio/wav": ".wav",
        "audio/x-wav": ".wav",
        "audio/mp4": ".m4a",
        "audio/ogg": ".ogg",
    }
    return mapping.get(ct, ".mp4")


@app.get("/api/health")
def health():
    return {
        "ok": True,
        "mode": "live" if not config.MOCK_MODE else "local",
        "mock_mode": config.MOCK_MODE,
        "region": config.AWS_REGION,
        "s3_bucket": config.S3_BUCKET or None,
        "bedrock_model_id": config.BEDROCK_MODEL_ID,
        "dynamodb": config.DDB_TABLE or None,
        "polly": not config.MOCK_MODE,
        "ffmpeg_ready": frames.ffmpeg_available(),
        "whisper_ready": local_asr.whisper_available(),
    }


@app.post("/api/upload-url")
def upload_url(req: UploadUrlRequest):
    job_id = str(uuid.uuid4())
    ext = _guess_ext(req.filename, req.content_type)
    s3_key = f"raw-videos/{job_id}{ext}"
    store.save_job(
        Job(
            job_id=job_id,
            s3_key=s3_key,
            filename=req.filename,
            content_type=req.content_type,
            status=JobStatus.UPLOADING,
            message="Waiting for upload",
            mock=config.MOCK_MODE,
        )
    )
    if config.MOCK_MODE:
        url = f"{config.PUBLIC_API_URL}/api/mock-upload/{job_id}"
    else:
        from . import aws

        url = aws.presign_put(s3_key, req.content_type)
    return {"job_id": job_id, "upload_url": url, "s3_key": s3_key}


@app.put("/api/mock-upload/{job_id}")
async def mock_upload(job_id: str, request: Request):
    """Local media upload endpoint when S3 isn't configured (stores the real uploaded/recorded file)."""
    if not config.MOCK_MODE:
        raise HTTPException(404)
    safe_id = _safe_id(job_id)
    existing = store.get_job(safe_id)
    ext = Path(existing.s3_key).suffix if (existing and existing.s3_key) else ""
    if not ext:
        ext = _guess_ext("upload", request.headers.get("content-type", "video/mp4"))
    dest = UPLOAD_DIR / f"{safe_id}{ext}"
    with dest.open("wb") as f:
        async for chunk in request.stream():
            f.write(chunk)
    return Response(status_code=200)


@app.get("/api/media/{job_id}/source")
def get_local_source_media(job_id: str):
    """Stream the uploaded/recorded video or audio locally with Range support."""
    safe_id = _safe_id(job_id)
    matches = sorted(UPLOAD_DIR.glob(f"{safe_id}.*"))
    if not matches:
        raise HTTPException(404, "Source media not found")
    path = matches[0]
    media_type = mimetypes.guess_type(str(path))[0] or "application/octet-stream"
    return FileResponse(path, media_type=media_type)


@app.get("/api/media/{job_id}/frames/{filename}")
def get_local_frame(job_id: str, filename: str):
    """Serve an extracted JPEG keyframe from local processing."""
    safe_id = _safe_id(job_id)
    safe_name = Path(filename).name
    path = config.DATA_DIR / "keyframes" / safe_id / safe_name
    if not path.exists() or not path.is_file():
        raise HTTPException(404, "Frame not found")
    return FileResponse(path, media_type="image/jpeg")


@app.post("/api/process")
def process(req: ProcessRequest, bg: BackgroundTasks):
    from . import pipeline

    job = store.get_job(req.job_id) or Job(job_id=req.job_id)
    job.s3_key, job.language, job.mock = req.s3_key, req.language, config.MOCK_MODE
    job.status, job.message, job.error = JobStatus.TRANSCRIBING, "Starting pipeline…", None
    store.save_job(job)
    bg.add_task(pipeline.run_local if config.MOCK_MODE else pipeline.run_real, job)
    return {"job_id": job.job_id, "status": job.status}


@app.get("/api/jobs")
def list_recent_jobs(limit: int = 8):
    """Return recent completed jobs (without dumping full video payloads)."""
    jobs = store.list_jobs(limit=25)
    items = []
    for j in jobs:
        if j.status != JobStatus.COMPLETED or not j.recipe:
            continue
        thumb = None
        if j.recipe.steps and j.recipe.steps[0].frame_urls:
            thumb = j.recipe.steps[0].frame_urls[0]
        items.append(
            {
                "job_id": j.job_id,
                "status": j.status,
                "title": j.recipe.title,
                "steps": len(j.recipe.steps),
                "mode": j.recipe.trace.mode if j.recipe.trace else ("local" if j.mock else "live"),
                "thumbnail_url": thumb,
            }
        )
        if len(items) >= max(1, min(limit, 25)):
            break
    return {"jobs": items}


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str):
    if job_id == "sample-halwa":
        return {"job_id": job_id, "status": JobStatus.COMPLETED, "message": "Sample", "recipe": get_sample_recipe()}
    job = store.get_job(job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    return job


class RecipePatch(BaseModel):
    title: str | None = None
    steps: list[dict] | None = None


@app.patch("/api/jobs/{job_id}/recipe")
def update_recipe(job_id: str, body: RecipePatch):
    """Allow the user to edit the recipe title or individual step fields."""
    job = store.get_job(job_id)
    if not job or not job.recipe:
        raise HTTPException(404, "Recipe not found")
    if body.title is not None and body.title.strip():
        job.recipe.title = body.title.strip()
    if body.steps:
        by_num = {s.step_number: s for s in job.recipe.steps}
        for patch in body.steps:
            st = by_num.get(patch.get("step_number"))
            if not st:
                continue
            for field in ("title", "interpreted_quantity", "visual_checkpoint", "dadi_tip"):
                if field in patch and patch[field] is not None:
                    setattr(st, field, str(patch[field]).strip())
    store.save_job(job)
    return job.recipe


@app.post("/api/jobs/{job_id}/translate")
def translate_job_recipe(job_id: str, req: TranslateRecipeRequest):
    """Translate any recipe (sample or processed recording) into the user's chosen language."""
    if job_id == "sample-halwa":
        base_recipe = get_sample_recipe()
    else:
        job = store.get_job(job_id)
        if not job or not job.recipe:
            raise HTTPException(404, "Recipe not found")
        base_recipe = job.recipe

    lang = req.target_lang.split("-")[0].strip().lower()
    if lang == "en" and (base_recipe.detected_language or "en") == "en":
        return base_recipe
    try:
        return translate.translate_recipe(base_recipe, lang)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(502, str(e))


@app.get("/api/languages")
def supported_languages():
    return {"languages": [{"code": k, "label": v} for k, v in translate.SUPPORTED_LANGUAGES.items()]}


@app.post("/api/analyze-transcript")
def analyze_transcript(req: AnalyzeTranscriptRequest):
    """Run the REAL Hinglish/Devanagari cue detector + bucket spreader on any pasted transcript."""
    from .agent import lookup_measure_hints
    from .cues import analyze_transcript_text

    return analyze_transcript_text(
        transcript=req.transcript,
        duration_sec=req.duration_sec,
        max_cues=req.max_cues,
        min_gap=req.min_gap,
        hint_fn=lookup_measure_hints,
    )


@app.get("/api/sample")
def sample():
    return get_sample_recipe()


@app.post("/api/speak")
def speak(body: dict):
    """Optional Amazon Polly TTS for Hands-Free Cook Mode. Frontend falls back to browser TTS."""
    if config.MOCK_MODE:
        raise HTTPException(501, "Polly unavailable without AWS credentials")
    import boto3

    text = str(body.get("text", ""))[:1500].strip()
    if not text:
        raise HTTPException(400, "Text is required")
    lang = str(body.get("lang", "auto"))
    if lang not in ("hi-IN", "en-IN"):
        has_devanagari = any("\u0900" <= ch <= "\u097F" for ch in text)
        lang = "hi-IN" if has_devanagari else "en-IN"
    r = boto3.client("polly", region_name=config.AWS_REGION).synthesize_speech(
        Text=text, OutputFormat="mp3", VoiceId="Kajal", Engine="neural", LanguageCode=lang
    )
    return Response(r["AudioStream"].read(), media_type="audio/mpeg")
