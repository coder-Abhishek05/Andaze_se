"""On-demand recipe translation service.

Uses Amazon Translate when AWS is configured, or fast batched translation
locally, with disk caching so switching languages in the UI is instant.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import requests

from . import config
from .models import Recipe

SUPPORTED_LANGUAGES: dict[str, str] = {
    "en": "English",
    "hi": "Hindi (हिन्दी)",
    "ta": "Tamil (தமிழ்)",
    "bn": "Bengali (বাংলা)",
    "mr": "Marathi (मराठी)",
    "te": "Telugu (తెలుగు)",
    "gu": "Gujarati (ગુજરાતી)",
    "pa": "Punjabi (ਪੰਜਾਬੀ)",
    "kn": "Kannada (ಕನ್ನಡ)",
    "ml": "Malayalam (മലയാളം)",
    "es": "Spanish (Español)",
    "fr": "French (Français)",
    "ar": "Arabic (العربية)",
    "ja": "Japanese (日本語)",
    "de": "German (Deutsch)",
}

_SEP = "\n[[[SEP_AS]]]\n"


def _cache_path(job_id: str, lang: str) -> Path:
    cache_dir = config.DATA_DIR / "translations"
    cache_dir.mkdir(exist_ok=True)
    safe_id = "".join(ch for ch in job_id if ch.isalnum() or ch in ("-", "_")) or "job"
    safe_lang = "".join(ch for ch in lang.lower() if ch.isalnum() or ch == "-") or "en"
    return cache_dir / f"{safe_id}.{safe_lang}.json"


def _translate_batch_aws(texts: list[str], target_lang: str) -> list[str] | None:
    if config.MOCK_MODE:
        return None
    try:
        import boto3

        client = boto3.client("translate", region_name=config.AWS_REGION)
        out: list[str] = []
        for t in texts:
            if not t.strip():
                out.append(t)
                continue
            r = client.translate_text(Text=t[:9000], SourceLanguageCode="auto", TargetLanguageCode=target_lang)
            out.append(r["TranslatedText"])
        return out
    except Exception:
        return None


def _translate_batch_gtx(texts: list[str], target_lang: str) -> list[str] | None:
    if not texts:
        return []
    # Group strings into <= 3500-char chunks so an entire recipe takes 1-2 requests
    chunks: list[list[str]] = []
    cur: list[str] = []
    cur_len = 0
    for t in texts:
        add_len = len(t) + len(_SEP)
        if cur and cur_len + add_len > 3500:
            chunks.append(cur)
            cur = [t]
            cur_len = len(t)
        else:
            cur.append(t)
            cur_len += add_len
    if cur:
        chunks.append(cur)

    translated_all: list[str] = []
    for ch in chunks:
        joined = _SEP.join(ch)
        r = requests.get(
            "https://translate.googleapis.com/translate_a/single",
            params={"client": "gtx", "sl": "auto", "tl": target_lang, "dt": "t", "q": joined},
            timeout=12,
        )
        r.raise_for_status()
        body = r.json()
        full_text = "".join(seg[0] for seg in body[0] if seg and seg[0])
        parts = re.split(r"\s*\[\[\[SEP_AS\]\]\]\s*", full_text)
        if len(parts) == len(ch):
            translated_all.extend(p.strip() for p in parts)
        else:
            # Fallback per-item if separator was altered by translator
            for item in ch:
                if not item.strip():
                    translated_all.append(item)
                    continue
                ri = requests.get(
                    "https://translate.googleapis.com/translate_a/single",
                    params={"client": "gtx", "sl": "auto", "tl": target_lang, "dt": "t", "q": item},
                    timeout=10,
                )
                ri.raise_for_status()
                translated_all.append("".join(seg[0] for seg in ri.json()[0] if seg and seg[0]).strip())
    return translated_all


def translate_strings(texts: list[str], target_lang: str) -> list[str]:
    """Translate a list of strings using AWS Translate (when live) or gtx fallback."""
    if not texts:
        return []
    aws_res = _translate_batch_aws(texts, target_lang)
    if aws_res is not None:
        return aws_res
    try:
        gtx_res = _translate_batch_gtx(texts, target_lang)
        if gtx_res is not None and len(gtx_res) == len(texts):
            return gtx_res
    except Exception:
        pass
    try:
        from deep_translator import MyMemoryTranslator

        tr = MyMemoryTranslator(source="en-US", target=target_lang)
        return [tr.translate(t[:480]) if t.strip() else t for t in texts]
    except Exception as e:
        raise RuntimeError(f"Translation unavailable ({type(e).__name__}: {e})")


def translate_recipe(recipe: Recipe, target_lang: str, use_cache: bool = True) -> Recipe:
    """Return a translated copy of `recipe` in `target_lang`."""
    lang = target_lang.split("-")[0].strip().lower()
    if lang not in SUPPORTED_LANGUAGES:
        raise ValueError(f"Unsupported language code: {target_lang}")

    cp = _cache_path(recipe.job_id, lang)
    if use_cache and cp.exists():
        try:
            return Recipe.model_validate(json.loads(cp.read_text(encoding="utf-8")))
        except Exception:
            pass

    clone = recipe.model_copy(deep=True)
    buckets: list[str] = []
    setters: list[callable] = []

    def _queue(val: str, setter):
        if val and val.strip():
            buckets.append(val)
            setters.append(setter)

    _queue(clone.title, lambda v: setattr(clone, "title", v))
    _queue(clone.servings, lambda v: setattr(clone, "servings", v))

    for ing in clone.ingredients:
        _queue(ing.item, lambda v, o=ing: setattr(o, "item", v))
        if ing.quantity and ing.quantity != "as spoken":
            _queue(ing.quantity, lambda v, o=ing: setattr(o, "quantity", v))
        else:
            _queue(ing.quantity, lambda v, o=ing: setattr(o, "quantity", v))
        _queue(ing.note, lambda v, o=ing: setattr(o, "note", v))

    for st in clone.steps:
        _queue(st.title, lambda v, o=st: setattr(o, "title", v))
        _queue(st.original_quote, lambda v, o=st: setattr(o, "original_quote", v))
        _queue(st.vague_cue_detected, lambda v, o=st: setattr(o, "vague_cue_detected", v))
        _queue(st.interpreted_quantity, lambda v, o=st: setattr(o, "interpreted_quantity", v))
        _queue(st.visual_checkpoint, lambda v, o=st: setattr(o, "visual_checkpoint", v))
        _queue(st.dadi_tip, lambda v, o=st: setattr(o, "dadi_tip", v))

    for ln in clone.transcript:
        _queue(ln.text, lambda v, o=ln: setattr(o, "text", v))

    if buckets:
        translated = translate_strings(buckets, lang)
        for fn, val in zip(setters, translated):
            fn(val)

    clone.detected_language = lang
    try:
        cp.write_text(clone.model_dump_json(), encoding="utf-8")
    except Exception:
        pass
    return clone
