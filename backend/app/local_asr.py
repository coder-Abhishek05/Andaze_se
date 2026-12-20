"""Local multilingual speech-to-text using faster-whisper.

Translates speech from ANY language into clean English by default (`task="translate"`),
with `condition_on_previous_text=False` to avoid Whisper repetition loops and a
cooking-domain prompt to anchor culinary terms.
"""
from __future__ import annotations

import os
import threading
from pathlib import Path

from .quality import clean_sentence, has_foreign_script, strip_foreign_script

_MODEL_LOCK = threading.Lock()
_MODEL_INSTANCE = None
_MODEL_NAME = os.getenv("WHISPER_MODEL", "small")

_COOKING_PROMPT = (
    "Home cooking recipe video: butter chicken, paneer, masala, ghee, oil, butter, "
    "onion, tomato, ginger garlic paste, yogurt, cream, spices, salt, water, milk, "
    "marinate, fry, roast, simmer, boil, medium flame, tablespoon, teaspoon, cup, kilo."
)


def whisper_available() -> bool:
    try:
        import faster_whisper  # noqa: F401

        return True
    except Exception:
        return False


def _get_model():
    global _MODEL_INSTANCE
    with _MODEL_LOCK:
        if _MODEL_INSTANCE is None:
            from faster_whisper import WhisperModel

            _MODEL_INSTANCE = WhisperModel(_MODEL_NAME, device="cpu", compute_type="int8")
        return _MODEL_INSTANCE


# Hindi and Urdu are acoustically near-identical. Whisper frequently labels Hindi
# kitchen audio as Urdu and then emits Arabic script, which is the "other language"
# users see in their recipes. We never want Urdu script out of this app.
_URDU_LIKE = {"ur", "pa", "fa"}


def _normalize_lang(language: str) -> str | None:
    if not language or language.lower() == "auto":
        return None
    code = language.split("-")[0].strip().lower()
    if code in _URDU_LIKE:
        code = "hi"
    return code or None


def transcribe_media(
    wav_path: Path,
    language: str = "auto",
    output_english: bool = True,
) -> tuple[list[dict], str, float]:
    """Transcribe or translate 16kHz mono WAV into word-level timestamps.

    When `output_english=True` (default), Whisper translates any spoken language
    into clean English so downstream recipe steps, titles, and ingredients never
    contain mixed/garbled scripts (e.g. Urdu/Tamil/Chinese drift).
    """
    model = _get_model()
    lang = _normalize_lang(language)
    task = "translate" if output_english else "transcribe"

    def _run(force_lang):
        return model.transcribe(
            str(wav_path),
            language=force_lang,
            task=task,
            word_timestamps=True,
            vad_filter=True,
            vad_parameters={"min_silence_duration_ms": 400},
            condition_on_previous_text=False,
            no_speech_threshold=0.6,
            beam_size=5,
            temperature=[0.0, 0.2, 0.4],
            initial_prompt=_COOKING_PROMPT,
        )

    segments, info = _run(lang)
    segments = list(segments)

    # Urdu-drift guard: if auto-detect landed on an Urdu-like label, or any Arabic
    # script made it into the output, redo the pass pinned to Hindi. One retry only.
    detected = (getattr(info, "language", "") or "").lower()
    drifted = detected in _URDU_LIKE or any(has_foreign_script(s.text or "") for s in segments)
    if lang is None and drifted:
        segments, info = _run("hi")
        segments = list(segments)

    words: list[dict] = []
    for seg in segments:
        seg_words = getattr(seg, "words", None) or []
        if seg_words:
            for w in seg_words:
                txt = strip_foreign_script((w.word or "").strip(), keep_devanagari=not output_english)
                if not txt:
                    continue
                words.append(
                    {
                        "word": txt,
                        "start": float(w.start if w.start is not None else seg.start),
                        "end": float(w.end if w.end is not None else seg.end),
                    }
                )
        else:
            tokens = clean_sentence(seg.text or "", keep_devanagari=not output_english).split()
            if not tokens:
                continue
            dur = max(0.1, float(seg.end) - float(seg.start))
            step = dur / len(tokens)
            for idx, tok in enumerate(tokens):
                words.append(
                    {
                        "word": tok,
                        "start": round(float(seg.start) + idx * step, 2),
                        "end": round(float(seg.start) + (idx + 1) * step * 0.9, 2),
                    }
                )

    detected_lang = (getattr(info, "language", "") or (lang or "en")).lower()
    if detected_lang in _URDU_LIKE:
        detected_lang = "hi"
    prob = float(getattr(info, "language_probability", 1.0) or 0.0)
    return words, detected_lang, prob
