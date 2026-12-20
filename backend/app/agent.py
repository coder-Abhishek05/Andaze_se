"""AWS Strands agent: reasons over transcript + keyframes (Bedrock multimodal) and returns
a validated Pydantic recipe. Falls back to a deterministic recipe if Bedrock is unavailable.
"""
from __future__ import annotations

import json
from pathlib import Path

from . import config
from .cues import Cue
from .models import AgentRecipe, Ingredient, Step, ToolCall

SYSTEM_PROMPT = """You are Andaaz Se, an expert multilingual home-cooking interpreter.
You receive the transcript of an informal cooking video or audio recording (in ANY language — Hindi,
Hinglish, Devanagari, Indian English, regional Indian languages, or international languages) plus
keyframes captured around each key cooking cue ("thoda sa", "itna ki doob jaaye", "until golden", etc.)
when video is available.

For EACH cue produce one recipe step:
- cue_index: the EXACT zero-based cue index provided (0, 1, 2, ...) so timestamps and frames align deterministically
- original_quote: the exact spoken line (do not translate or alter it)
- vague_cue_detected: the vague phrase or cooking cue itself
- interpreted_quantity: a practical home measurement (tbsp/tsp/cup/ml/minutes) WITH the
  scaling context it depends on, e.g. "~2 tbsp ghee (for 500 g grated carrots)"
- visual_checkpoint: what the dish should LOOK or SMELL like at that moment, grounded in
  the keyframes you can actually see (or sensory/aroma/texture cue if audio-only)
- dadi_tip: a short tip from the speaker if they gave one, else ''
- confidence: 'high' ONLY if the quantity or state is clearly visible on camera (or explicitly measured);
  otherwise 'visual_estimate'

Also produce an `ingredients` shopping list for the whole dish: every ingredient you can
identify from the transcript and frames, with a total quantity that is CONSISTENT with the
per-step quantities you gave.

Rules:
- Never invent steps that the transcript does not support.
- Never claim 'high' confidence for something you are inferring rather than seeing.
- Measurements must be usable by someone who owns only spoons and cups, not a scale.
Use the tools to look up each cue's context and the measurement conventions before answering."""

# Rough home-measurement conventions the agent can consult (grounding, not gospel).
# Includes both Roman Hinglish and Devanagari stems because Amazon Transcribe hi-IN
# emits Devanagari script.
_MEASURE_HINTS = {
    "thoda": "1-2 tbsp for fats/sweeteners, 1/4-1/2 tsp for spices; scale with batch size",
    "thodi": "1-2 tbsp for fats/sweeteners, 1/4-1/2 tsp for spices; scale with batch size",
    "थोड़ा": "1-2 tbsp for fats/sweeteners, 1/4-1/2 tsp for spices; scale with batch size",
    "थोड़ी": "1-2 tbsp for fats/sweeteners, 1/4-1/2 tsp for spices; scale with batch size",
    "zara": "smaller than thoda: about 1 tsp, or 1/4 tsp for spices",
    "ज़रा": "smaller than thoda: about 1 tsp, or 1/4 tsp for spices",
    "जरा": "smaller than thoda: about 1 tsp, or 1/4 tsp for spices",
    "chutki": "a pinch, about 1/8 tsp",
    "चुटकी": "a pinch, about 1/8 tsp",
    "mutthi": "a fistful, about 1/4 cup",
    "मुट्ठी": "a fistful, about 1/4 cup",
    "halka": "light / low heat, short time, stop before browning",
    "हल्का": "light / low heat, short time, stop before browning",
    "हल्की": "light / low heat, short time, stop before browning",
    "bhoono": "saute on medium flame, stirring, until the raw smell leaves (typically 6-10 min)",
    "bhuno": "saute on medium flame, stirring, until the raw smell leaves (typically 6-10 min)",
    "भून": "saute on medium flame, stirring, until the raw smell leaves (typically 6-10 min)",
    "doob": "liquid level just 1 cm above the solids, not swimming",
    "डूब": "liquid level just 1 cm above the solids, not swimming",
    "itna": "quantity defined by the visual end-state, not a fixed number -- describe the level",
    "इतना": "quantity defined by the visual end-state, not a fixed number -- describe the level",
    "इतनी": "quantity defined by the visual end-state, not a fixed number -- describe the level",
    "swad": "to taste: start with half the usual amount, adjust after 2 minutes",
    "स्वाद": "to taste: start with half the usual amount, adjust after 2 minutes",
    "gal": "cooked until a piece crushes easily against the side of the pan",
    "गल": "cooked until a piece crushes easily against the side of the pan",
    "gaadha": "thick enough to coat the back of a spoon and hold a line drawn through it",
    "गाढ़": "thick enough to coat the back of a spoon and hold a line drawn through it",
    "ubal": "a rolling boil: large bubbles breaking the surface continuously",
    "उबाल": "a rolling boil: large bubbles breaking the surface continuously",
    "mehek": "the raw smell is gone and a sweet/nutty aroma rises -- usually 1-2 min before it looks done",
    "महक": "the raw smell is gone and a sweet/nutty aroma rises -- usually 1-2 min before it looks done",
    "khushboo": "the raw smell is gone and a sweet/nutty aroma rises",
    "खुशबू": "the raw smell is gone and a sweet/nutty aroma rises",
    "rang": "colour shift is the signal; compare against the earlier frame rather than a clock",
    "रंग": "colour shift is the signal; compare against the earlier frame rather than a clock",
    "dheemi": "low flame, roughly 25-30% of max, expect 2-3x the time of medium",
    "धीमी": "low flame, roughly 25-30% of max, expect 2-3x the time of medium",
    "sookh": "no free liquid left; the mass pulls away from the sides of the pan",
    "सूख": "no free liquid left; the mass pulls away from the sides of the pan",
    "pinch": "a pinch, about 1/8 tsp",
    "handful": "a handful, about 1/4 cup",
    "to taste": "start with half the usual amount, adjust after 2 minutes",
    "golden": "warm light-gold edge without dark brown spots",
    "सुनहरा": "warm light-gold edge without dark brown spots",
}


def lookup_measure_hints(phrase: str) -> list[str]:
    """Deduplicated measurement conventions matching Roman or Devanagari cues."""
    p = phrase.lower()
    seen: set[str] = set()
    hits: list[str] = []
    for k, v in _MEASURE_HINTS.items():
        if k in p and v not in seen:
            seen.add(v)
            hits.append(v)
    return hits


def build_agent(cues: list[Cue], frame_urls: dict[int, list[str]], sink: list[ToolCall], model_id: str | None = None):
    """Build the Strands agent. Every @tool call is appended to `sink` for the UI trace."""
    from strands import Agent, tool
    from strands.models import BedrockModel

    @tool
    def get_cue_context(cue_index: int) -> str:
        """Return the transcript sentence, timestamp and keyframe URLs for a detected cue.

        Args:
            cue_index: zero-based index of the cue.
        """
        if not 0 <= cue_index < len(cues):
            sink.append(ToolCall(name="get_cue_context", detail=f"cue_index={cue_index} (out of range)"))
            return "invalid cue_index"
        c = cues[cue_index]
        sink.append(
            ToolCall(
                name="get_cue_context",
                detail=f"cue {cue_index} @ {int(c.start) // 60:02d}:{int(c.start) % 60:02d} — “{c.phrase}”",
            )
        )
        return json.dumps(
            {
                "cue_index": cue_index,
                "phrase": c.phrase,
                "kinds": c.kinds,
                "timestamp_sec": round(c.start, 1),
                "sentence": c.sentence,
                "frame_urls": frame_urls.get(cue_index, []),
            },
            ensure_ascii=False,
        )

    @tool
    def measurement_hint(vague_phrase: str) -> str:
        """Look up common home-cooking measurement conventions for a vague Hindi/Hinglish phrase.

        Args:
            vague_phrase: the vague phrase, e.g. 'thoda sa' or 'doob jaaye'.
        """
        hits = lookup_measure_hints(vague_phrase)
        sink.append(ToolCall(name="measurement_hint", detail=f"“{vague_phrase}” → {len(hits)} convention(s)"))
        return "; ".join(hits) or "No stored convention; infer from batch size and the keyframes."

    model = BedrockModel(
        model_id=model_id or config.BEDROCK_MODEL_ID,
        region_name=config.AWS_REGION,
        temperature=0.2,
    )
    return Agent(model=model, system_prompt=SYSTEM_PROMPT, tools=[get_cue_context, measurement_hint])


def _fmt(sec: float) -> str:
    return f"{int(sec) // 60:02d}:{int(sec) % 60:02d}"


def run_agent(
    cues: list[Cue],
    frame_paths: dict[int, list[Path]],
    frame_urls: dict[int, list[str]],
    transcript_text: str,
    sink: list[ToolCall] | None = None,
) -> AgentRecipe:
    sink = sink if sink is not None else []
    agent = build_agent(cues, frame_urls, sink)
    blocks: list[dict] = [
        {
            "text": (
                "Full transcript:\n" + transcript_text[:12000] + "\n\nDetected cues:\n"
                + "\n".join(f"{i}: [{_fmt(c.start)}] {c.phrase} :: {c.sentence}" for i, c in enumerate(cues))
                + "\n\nKeyframes for each cue follow. Call the tools for each cue, then summarise your reasoning."
            )
        }
    ]
    for i, paths in frame_paths.items():
        blocks.append({"text": f"Cue {i} keyframes (t-1s, t, t+2s):"})
        for p in paths[:3]:
            blocks.append({"image": {"format": "jpeg", "source": {"bytes": p.read_bytes()}}})
    agent(blocks)  # tool-using multimodal reasoning pass
    return agent.structured_output(
        AgentRecipe,
        "Now return the final recipe: one step per cue in cue order, steps numbered from 1, "
        "setting cue_index to the exact zero-based index (0..N-1) of the cue it came from. "
        "Include the consolidated ingredients list. Leave frame_url fields empty; the system fills them.",
    )


def fallback_recipe(
    cues: list[Cue],
    title: str = "",
    sentences: list[dict] | None = None,
    filename: str = "",
    has_video: bool = True,
    bedrock_note: str = "Parsed directly from transcript + media timestamps",
) -> AgentRecipe:
    """Deterministic recipe builder from real parsed cues, ingredients, and spoken sentences."""
    from .cues import EXPLICIT_MEASURE_RX, extract_ingredients_from_sentences, infer_recipe_title
    from .steps import derive_step

    sents = sentences or [{"text": c.sentence, "start": c.start, "end": c.end} for c in cues]
    resolved_title = title or infer_recipe_title(sents, filename=filename)
    parsed_ings = extract_ingredients_from_sentences(sents, hint_fn=lookup_measure_hints)

    steps = []
    for i, c in enumerate(cues):
        hits = lookup_measure_hints(c.phrase) or lookup_measure_hints(c.sentence)
        m_exp = EXPLICIT_MEASURE_RX.findall(c.sentence)
        if m_exp:
            qty = f"{', '.join(dict.fromkeys(m_exp))} (as spoken)"
            conf = "high"
        elif hits:
            qty = hits[0]
            conf = "visual_estimate"
        else:
            qty = ""
            conf = "visual_estimate"

        # Title, fallback quantity and checkpoint all come from what was actually said.
        step_title, qty_fallback, checkpoint = derive_step(
            c.sentence, c.phrase, index=i, has_video=has_video
        )
        if not qty:
            qty = qty_fallback

        # Include immediate surrounding spoken context so cut-off fragments read as complete explanations.
        context_parts = [
            s["text"].strip()
            for s in sents
            if abs(float(s.get("start", 0)) - c.start) <= 8.0 and s.get("text", "").strip()
        ]
        full_quote = " ".join(dict.fromkeys(context_parts)) if context_parts else c.sentence

        steps.append(
            Step(
                step_number=i + 1,
                cue_index=i,
                title=step_title,
                timestamp_sec=c.start,
                timestamp_label=_fmt(c.start),
                original_quote=full_quote,
                vague_cue_detected=c.phrase,
                interpreted_quantity=qty,
                visual_checkpoint=checkpoint,
                confidence=conf,
            )
        )

    ingredients = (
        [Ingredient(item=g["item"], quantity=g["quantity"], note=g["note"]) for g in parsed_ings]
        if parsed_ings
        else [Ingredient(item="Ingredients mentioned in audio", quantity="see transcript", note=bedrock_note)]
    )
    return AgentRecipe(
        title=resolved_title,
        steps=steps,
        ingredients=ingredients,
    )
