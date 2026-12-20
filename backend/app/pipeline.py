"""Processing pipeline: Transcribe (Amazon Transcribe or local Whisper) -> cue & recipe parser
-> ffmpeg keyframes -> AWS Strands agent on Bedrock (or local parser) -> store.

Every stage records into a Trace so the UI honestly shows whether the job ran on
LIVE AWS services or the REAL LOCAL ENGINE (Whisper + ffmpeg). Only the explicit
"Try Sample" button returns the bundled Gajar ka Halwa demo.
"""
import tempfile
import time
import traceback
from pathlib import Path

from . import agent as agent_mod
from . import config, frames, local_asr, store
from .cues import Cue, extract_instruction_cues, split_sentences
from .models import Job, JobStatus, Recipe, ToolCall, Trace, TranscriptLine


def _set(job: Job, status: JobStatus, message: str = "") -> None:
    job.status = status
    job.message = message
    store.save_job(job)


def _fmt(sec: float) -> str:
    return f"{int(sec) // 60:02d}:{int(sec) % 60:02d}"


def _build_transcript_lines(words: list[dict]) -> tuple[list[dict], list[TranscriptLine]]:
    sentences = split_sentences(words)
    lines = [
        TranscriptLine(
            start=round(s["start"], 2),
            end=round(s["end"], 2),
            label=_fmt(s["start"]),
            text=s["text"],
        )
        for s in sentences
    ]
    return sentences, lines


def _silent_fallback_cues(duration: float, is_video: bool) -> list[Cue]:
    """If a clip has no detectable speech, sample evenly spaced visual checkpoints."""
    dur = max(4.0, duration or 12.0)
    count = min(5, max(2, int(dur // 8) + 1))
    out: list[Cue] = []
    for i in range(count):
        t = round((dur * (i + 0.5)) / count, 1)
        out.append(
            Cue(
                phrase=f"visual checkpoint {i + 1}",
                start=t,
                end=min(dur, t + 2.0),
                sentence="(No speech detected in clip — visual checkpoint sampled from video timeline)"
                if is_video
                else "(No speech detected in recording)",
                score=1,
                kinds=["visual"],
            )
        )
    return out


def merge_steps_with_cues(steps, cues, frame_urls: dict[int, list[str]], notes: list[str]):
    """Join LLM-produced steps back to pipeline-owned cues deterministically.

    Timestamps and frame URLs NEVER come from the model. If the model supplies
    a valid `cue_index`, we join strictly by that ID so a dropped or reordered
    step can never shift subsequent steps onto the wrong keyframe. Otherwise we
    fall back to positional matching in order.
    """
    used_cues: set[int] = set()
    merged = []

    has_explicit_ids = any(
        s.cue_index is not None and 0 <= s.cue_index < len(cues) for s in steps
    )

    if has_explicit_ids:
        for step in steps:
            idx = step.cue_index
            if idx is not None and 0 <= idx < len(cues) and idx not in used_cues:
                used_cues.add(idx)
                c = cues[idx]
                step.cue_index = idx
                step.timestamp_sec = c.start
                step.timestamp_label = _fmt(c.start)
                step.frame_urls = frame_urls.get(idx, [])
                step.frame_url = (
                    step.frame_urls[1]
                    if len(step.frame_urls) > 1
                    else (step.frame_urls[0] if step.frame_urls else "")
                )
                merged.append(step)
            else:
                notes.append(
                    f"Dropped duplicate or out-of-range cue_index={idx} from step '{step.title}'."
                )
    else:
        steps_sorted = sorted(steps, key=lambda s: s.timestamp_sec)
        for i, step in enumerate(steps_sorted):
            if i < len(cues):
                used_cues.add(i)
                c = cues[i]
                step.cue_index = i
                step.timestamp_sec = c.start
                step.timestamp_label = _fmt(c.start)
                step.frame_urls = frame_urls.get(i, [])
                step.frame_url = (
                    step.frame_urls[1]
                    if len(step.frame_urls) > 1
                    else (step.frame_urls[0] if step.frame_urls else "")
                )
                merged.append(step)
            else:
                step.timestamp_label = _fmt(step.timestamp_sec)
                step.frame_urls, step.frame_url = [], ""
                merged.append(step)

    missing = [i for i in range(len(cues)) if i not in used_cues]
    if missing:
        notes.append(
            f"Model omitted {len(missing)} cue(s) ({missing}); left out rather than misaligning keyframes."
        )

    merged.sort(key=lambda s: s.timestamp_sec)
    for n, s in enumerate(merged, 1):
        s.step_number = n
    return merged


def _find_uploaded_media(job_id: str, s3_key: str) -> Path:
    upload_dir = config.DATA_DIR / "uploads"
    safe_id = "".join(ch for ch in job_id if ch.isalnum() or ch in ("-", "_"))
    ext = Path(s3_key).suffix if s3_key else ""
    if ext:
        cand = upload_dir / f"{safe_id}{ext}"
        if cand.exists():
            return cand
    matches = sorted(upload_dir.glob(f"{safe_id}.*"))
    if matches:
        return matches[0]
    mp4 = upload_dir / f"{safe_id}.mp4"
    if mp4.exists():
        return mp4
    raise FileNotFoundError(f"Uploaded media not found for job {job_id}")


def _bedrock_creds_present() -> bool:
    try:
        import boto3

        return boto3.Session(region_name=config.AWS_REGION).get_credentials() is not None
    except Exception:
        return False


def run_local(job: Job) -> None:
    """Real local pipeline (Whisper multilingual ASR + ffmpeg keyframes + cue/recipe parser).

    Runs when S3/AWS isn't configured yet — processes the ACTUAL uploaded or recorded
    video/audio in any language rather than returning a hardcoded sample.
    """
    t_start = time.time()
    tool_calls: list[ToolCall] = []
    trace = Trace(
        mode="local",
        region=config.AWS_REGION,
        s3_bucket="(local storage — configure S3_BUCKET for AWS)",
        s3_key=job.s3_key,
        transcribe_job="faster-whisper (local multilingual ASR)",
        transcribe_language=job.language,
        bedrock_model_id=config.BEDROCK_MODEL_ID,
        cloudfront="(local media endpoint)",
        store="local JSON files",
        agent_tool_calls=tool_calls,
    )
    try:
        media_path = _find_uploaded_media(job.job_id, job.s3_key)
        is_video = frames.has_video_stream(media_path)
        duration = frames.probe_duration(media_path)

        # ---- 1. Extract 16kHz WAV + transcribe/translate to clean English ---
        _set(
            job,
            JobStatus.TRANSCRIBING,
            f"Transcribing {'video' if is_video else 'audio'} speech ({job.language}) into English with Whisper…",
        )
        t = time.time()
        with tempfile.TemporaryDirectory() as td:
            wav_path = Path(td) / "audio.wav"
            frames.extract_audio_wav(media_path, wav_path)
            words, detected_lang, prob = local_asr.transcribe_media(
                wav_path, language=job.language, output_english=True
            )
        trace.stage_ms["transcribe"] = int((time.time() - t) * 1000)
        trace.transcribe_language = f"{detected_lang} ({round(prob * 100)}%) → en"
        trace.transcript_words = len(words)

        sentences, transcript_lines = _build_transcript_lines(words)
        transcript_text = " ".join(w["word"] for w in words)

        if duration <= 0 and words:
            duration = max(1.0, words[-1]["end"] + 1.0)

        # ---- 2. Detect cues / instructions across the runtime --------------
        cues, vague_count = extract_instruction_cues(words, duration, max_cues=8)
        if not cues:
            cues = _silent_fallback_cues(duration, is_video)
            trace.notes.append(
                "No spoken words detected in recording; extracted visual checkpoints evenly across the timeline."
            )
        else:
            trace.notes.append(
                f"Detected language '{detected_lang}' ({len(words)} words, {vague_count} vague cue matches → {len(cues)} recipe steps)."
            )

        trace.cues_detected = vague_count if vague_count > 0 else len(cues)
        trace.cues_selected = len(cues)
        trace.keyframe_timestamps = [round(c.start, 1) for c in cues]

        # ---- 3. Real keyframes with ffmpeg (for video inputs) --------------
        frame_paths: dict[int, list[Path]] = {}
        frame_urls: dict[int, list[str]] = {}
        t = time.time()
        if is_video:
            _set(job, JobStatus.EXTRACTING_FRAMES, f"Extracting 3 transition frames for {len(cues)} checkpoints…")
            kf_dir = config.DATA_DIR / "keyframes" / job.job_id
            kf_dir.mkdir(parents=True, exist_ok=True)
            saved = 0
            for i, c in enumerate(cues):
                paths = frames.extract_frames(media_path, c.start, kf_dir, f"cue{i}", duration)
                frame_paths[i] = paths
                frame_urls[i] = [f"{config.PUBLIC_API_URL}/api/media/{job.job_id}/frames/{p.name}" for p in paths]
                saved += len(paths)
            trace.keyframes_uploaded = saved
            trace.keyframe_prefix = f"/api/media/{job.job_id}/frames/"
        else:
            _set(job, JobStatus.EXTRACTING_FRAMES, "Audio-only recording — indexing spoken timestamps…")
            trace.notes.append("Audio-only recording: skipped video frame extraction and built audio checkpoint cards.")
        trace.stage_ms["keyframes"] = int((time.time() - t) * 1000)

        # ---- 4. Build recipe (Bedrock Strands if creds exist, else real parser)
        _set(job, JobStatus.BUILDING_RECIPE, "Parsing ingredients, measurements & cooking steps…")
        t = time.time()
        used_bedrock = False
        if _bedrock_creds_present() and not config.MOCK_MODE:
            try:
                result = agent_mod.run_agent(cues, frame_paths, frame_urls, transcript_text, sink=tool_calls)
                used_bedrock = True
            except Exception as e:
                trace.notes.append(f"Bedrock unavailable ({type(e).__name__}); used local transcript parser.")

        if not used_bedrock:
            trace.agent_fallback = True
            # Log tool-like hint lookups so the Trace drawer reflects real parsing steps
            for idx, c in enumerate(cues):
                hints = agent_mod.lookup_measure_hints(c.phrase) or agent_mod.lookup_measure_hints(c.sentence)
                tool_calls.append(
                    ToolCall(
                        name="local_cue_parser",
                        detail=f"cue {idx} @ {_fmt(c.start)} — “{c.phrase}” → {len(hints)} convention(s)",
                    )
                )
            result = agent_mod.fallback_recipe(
                cues,
                sentences=sentences,
                filename=job.filename,
                has_video=is_video,
                bedrock_note="Run with AWS credentials + Bedrock to upgrade to Claude Strands multimodal reasoning",
            )
        trace.stage_ms["agent"] = int((time.time() - t) * 1000)
        trace.agent_tool_calls = tool_calls

        merged = merge_steps_with_cues(result.steps, cues, frame_urls, trace.notes)
        trace.total_ms = int((time.time() - t_start) * 1000)

        job.recipe = Recipe(
            job_id=job.job_id,
            title=result.title,
            servings=result.servings,
            ingredients=result.ingredients,
            video_url=f"{config.PUBLIC_API_URL}/api/media/{job.job_id}/source",
            media_type="video" if is_video else "audio",
            detected_language="en",
            duration_sec=duration,
            steps=merged,
            transcript=transcript_lines,
            trace=trace,
        )
        job.mock = True
        _set(job, JobStatus.COMPLETED, "Recipe parsed from your recording")
    except Exception as e:
        traceback.print_exc()
        job.error = str(e)
        trace.total_ms = int((time.time() - t_start) * 1000)
        trace.notes.append(f"Failed: {e}")
        _set(job, JobStatus.FAILED, "Local processing failed")


def run_real(job: Job) -> None:
    from . import aws

    t_start = time.time()
    tool_calls: list[ToolCall] = []
    trace = Trace(
        mode="live",
        region=config.AWS_REGION,
        s3_bucket=config.S3_BUCKET,
        s3_key=job.s3_key,
        transcribe_language=job.language,
        bedrock_model_id=config.BEDROCK_MODEL_ID,
        cloudfront=config.CLOUDFRONT_DOMAIN or "(not configured — using presigned S3 URLs)",
        store=f"DynamoDB · {config.DDB_TABLE}" if config.DDB_TABLE else "local JSON files",
        agent_tool_calls=tool_calls,
    )
    try:
        # ---- 1. Amazon Transcribe (with local Whisper fallback) -------------
        _set(job, JobStatus.TRANSCRIBING, "Transcribing audio with Amazon Transcribe…")
        t = time.time()
        try:
            words, tjob = aws.run_transcribe(job.job_id, job.s3_key, job.language)
            trace.transcribe_job = tjob
        except Exception as e:
            print(f"[pipeline] Amazon Transcribe unavailable ({type(e).__name__}), falling back to local Whisper: {e}")
            _set(job, JobStatus.TRANSCRIBING, "Amazon Transcribe unavailable; transcribing with local Whisper…")
            with tempfile.TemporaryDirectory() as td_asr:
                ext_asr = Path(job.s3_key).suffix or ".mp4"
                media_asr = Path(td_asr) / f"media{ext_asr}"
                wav_asr = Path(td_asr) / "audio.wav"
                aws.s3().download_file(config.S3_BUCKET, job.s3_key, str(media_asr))
                frames.extract_audio_wav(media_asr, wav_asr)
                words, detected_lang, prob = local_asr.transcribe_media(
                    wav_asr, language=job.language, output_english=True
                )
            trace.transcribe_job = "faster-whisper (fallback)"
            trace.transcribe_language = f"{detected_lang} ({round(prob * 100)}%) → en"
            trace.notes.append(f"Amazon Transcribe unavailable ({type(e).__name__}); used local Whisper.")
        trace.transcript_words = len(words)
        trace.stage_ms["transcribe"] = int((time.time() - t) * 1000)

        sentences, transcript_lines = _build_transcript_lines(words)
        transcript_text = " ".join(w["word"] for w in words)

        # ---- 2. Download media + extract keyframes -------------------------
        _set(job, JobStatus.EXTRACTING_FRAMES, "Analyzing media & extracting keyframes…")
        t = time.time()
        frame_paths: dict[int, list[Path]] = {}
        frame_urls: dict[int, list[str]] = {}
        is_video = True
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            ext = Path(job.s3_key).suffix or ".mp4"
            media = tmp / f"media{ext}"
            aws.s3().download_file(config.S3_BUCKET, job.s3_key, str(media))
            is_video = frames.has_video_stream(media)
            duration = frames.probe_duration(media)
            if duration <= 0 and words:
                duration = max(1.0, words[-1]["end"] + 1.0)

            cues, vague_count = extract_instruction_cues(words, duration, max_cues=8)
            if not cues:
                cues = _silent_fallback_cues(duration, is_video)
            trace.cues_detected = vague_count if vague_count > 0 else len(cues)
            trace.cues_selected = len(cues)
            trace.keyframe_timestamps = [round(c.start, 1) for c in cues]
            trace.keyframe_prefix = f"s3://{config.S3_BUCKET}/keyframes/{job.job_id}/"
            trace.notes.append(
                f"{trace.cues_detected} cues found across {_fmt(duration)}; "
                f"kept {len(cues)} spread over the full runtime."
            )

            uploaded = 0
            if is_video:
                _set(job, JobStatus.EXTRACTING_FRAMES, f"Extracting keyframes for {len(cues)} cues…")
                for i, c in enumerate(cues):
                    paths = frames.extract_frames(media, c.start, tmp / "frames", f"cue{i}", duration)
                    frame_paths[i] = paths
                    urls = []
                    for p in paths:
                        key = f"keyframes/{job.job_id}/{p.name}"
                        aws.s3().upload_file(str(p), config.S3_BUCKET, key, ExtraArgs={"ContentType": "image/jpeg"})
                        urls.append(aws.public_url(key))
                        uploaded += 1
                    frame_urls[i] = urls
            trace.keyframes_uploaded = uploaded
            trace.stage_ms["keyframes"] = int((time.time() - t) * 1000)

            # ---- 3. Strands agent on Bedrock ------------------------------
            _set(job, JobStatus.BUILDING_RECIPE, "Strands agent is reasoning over transcript + frames…")
            t = time.time()
            try:
                result = agent_mod.run_agent(cues, frame_paths, frame_urls, transcript_text, sink=tool_calls)
            except Exception as e:
                print(f"[pipeline] agent failed, using transcript parser: {e}")
                traceback.print_exc()
                trace.agent_fallback = True
                trace.notes.append(f"Bedrock call failed ({type(e).__name__}), built the recipe from parsed transcript.")
                result = agent_mod.fallback_recipe(
                    cues, sentences=sentences, filename=job.filename, has_video=is_video
                )
            trace.stage_ms["agent"] = int((time.time() - t) * 1000)
        trace.agent_tool_calls = tool_calls

        merged = merge_steps_with_cues(result.steps, cues, frame_urls, trace.notes)
        trace.total_ms = int((time.time() - t_start) * 1000)
        job.recipe = Recipe(
            job_id=job.job_id,
            title=result.title,
            servings=result.servings,
            ingredients=result.ingredients,
            video_url=aws.public_url(job.s3_key),
            media_type="video" if is_video else "audio",
            detected_language=job.language,
            duration_sec=duration,
            steps=merged,
            transcript=transcript_lines,
            trace=trace,
        )
        _set(job, JobStatus.COMPLETED, "Recipe ready")
    except Exception as e:
        traceback.print_exc()
        job.error = str(e)
        trace.total_ms = int((time.time() - t_start) * 1000)
        trace.notes.append(f"Failed: {e}")
        if job.recipe:
            job.recipe.trace = trace
        _set(job, JobStatus.FAILED, "Processing failed")
