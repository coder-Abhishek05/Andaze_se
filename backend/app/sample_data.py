"""Pre-built demo recipe: Dadi's Gajar ka Halwa. Powers /api/sample and demo-fallback mode."""
from . import config
from .models import Ingredient, Recipe, Step, ToolCall, Trace


def _label(sec: float) -> str:
    return f"{int(sec) // 60:02d}:{int(sec) % 60:02d}"


_RAW = [
    dict(
        title="Grate the carrots & set up the kadhai",
        t=12,
        quote="Pehle gaajar ko achhe se kaddukas kar lo, lagbhag aadha kilo, aur bhaari kadhai chadha do.",
        cue="lagbhag aadha kilo",
        qty="~500 g grated carrots (about 6–7 medium red carrots) — use a wide, heavy-bottomed kadhai",
        visual="Grated carrots should look fine and juicy, pressed lightly they release a little orange water.",
        tip="Lal desi gajar lena, wahi sabse meethi hoti hai.",
        conf="high",
    ),
    dict(
        title="Melt ghee & bloom the carrots",
        t=38,
        quote="Ab ismein thoda sa desi ghee daalo aur gajar ko halka bhoono jab tak rang badal na jaaye.",
        cue="thoda sa desi ghee",
        qty="~2 tbsp desi ghee (for 500 g grated carrots)",
        visual="Carrots glisten evenly with a light orange sheen — no ghee pooling at the bottom of the kadhai.",
        tip="Medium flame only, warna kinare brown ho jaate hain aur gajar narm nahi hoti.",
        conf="high",
    ),
    dict(
        title="Roast till fragrant",
        t=62,
        quote="Jab tak rang badal jaaye aur khushboo aaye, bhoonte raho. Chamcha chalate rehna.",
        cue="jab tak rang badal jaaye aur khushboo aaye",
        qty="~8–10 minutes on medium flame, stirring every 30 seconds",
        visual="Colour deepens from bright orange to a rich brick-orange; the raw 'kachchi' smell turns sweet and nutty.",
        tip="Khushboo pehchaan lo — jab kachchi gajar ki mehek chali jaaye, samjho ho gaya.",
        conf="visual_estimate",
    ),
    dict(
        title="Add milk until carrots just submerge",
        t=95,
        quote="Ab itna doodh daalna ki gaajar doob jaaye, bas.",
        cue="itna doodh ki gaajar doob jaaye",
        qty="~750 ml full-fat milk (the milk level should sit about 1 cm above the carrots)",
        visual="A thin white layer of milk visible on top; carrots just disappear beneath the surface, not swimming.",
        tip="Zyada doodh mat daalna, nahi toh pakane mein der lagegi.",
        conf="visual_estimate",
    ),
    dict(
        title="Simmer until milk is absorbed",
        t=122,
        quote="Dheemi aanch par pakne do, jab tak doodh sookh na jaaye aur kadhai ke kinare chhodne na lage.",
        cue="jab tak doodh sookh na jaaye",
        qty="~35–40 minutes on low-medium flame, stir every 2–3 minutes",
        visual="No visible liquid; halwa pulls away from the sides of the kadhai and leaves a clear trail when you drag the spoon.",
        tip="Kinare se chhodne lage tabhi aage badho — jaldi mat karna.",
        conf="visual_estimate",
    ),
    dict(
        title="Sweeten & enrich with mawa",
        t=148,
        quote="Ab swaad anusaar chini daalo, aur thoda sa mawa mila do.",
        cue="swaad anusaar chini",
        qty="~5–6 tbsp sugar (taste after 2 minutes) and ~3 tbsp crumbled mawa",
        visual="Sugar melts into a glossy, slightly looser halwa — it tightens again after 4–5 minutes of cooking.",
        tip="Chini daalne ke baad halwa patla hoga, ghabrana nahi, bhoonte jao.",
        conf="visual_estimate",
    ),
    dict(
        title="Garnish & finish with ghee",
        t=168,
        quote="Upar se kaju, badaam, elaichi aur ek chamach ghee. Garam garam parosna.",
        cue="ek chamach ghee",
        qty="~1 tbsp ghee, a small handful (10–12) chopped cashews & almonds, 3–4 crushed cardamom pods",
        visual="Halwa has a deep red-orange colour with a glossy shine; nuts are golden, not browned.",
        tip="Garam garam parosne ka maza hi alag hai.",
        conf="high",
    ),
]


_INGREDIENTS = [
    Ingredient(item="Red desi carrots (gajar)", quantity="500 g", note="grated — about 6–7 medium"),
    Ingredient(item="Desi ghee", quantity="3 tbsp", note="2 tbsp to roast + 1 tbsp to finish"),
    Ingredient(item="Full-fat milk", quantity="750 ml", note="enough to just submerge the carrots"),
    Ingredient(item="Sugar", quantity="5–6 tbsp", note="'swaad anusaar' — taste after 2 minutes"),
    Ingredient(item="Mawa / khoya", quantity="3 tbsp", note="crumbled"),
    Ingredient(item="Cashews & almonds", quantity="10–12, chopped"),
    Ingredient(item="Green cardamom (elaichi)", quantity="3–4 pods", note="crushed"),
]


def get_sample_trace() -> Trace:
    """Trace shown for the bundled demo. Honestly labelled mode='demo' — nothing here
    claims a live AWS call; it mirrors the shape a real run produces."""
    return Trace(
        mode="demo",
        region=config.AWS_REGION,
        s3_bucket="(demo — no bucket called)",
        s3_key="sample/gajar-halwa.mp4",
        transcribe_job="(demo — transcript bundled with the app)",
        transcribe_language="hi-IN",
        transcript_words=412,
        cues_detected=31,
        cues_selected=7,
        keyframe_timestamps=[12.0, 38.0, 62.0, 95.0, 122.0, 148.0, 168.0],
        keyframes_uploaded=7,
        keyframe_prefix="/sample/frame-*.jpg (bundled)",
        bedrock_model_id=config.BEDROCK_MODEL_ID,
        agent_tool_calls=[
            ToolCall(name="get_cue_context", detail="cue 1 @ 00:38 — “thoda sa”"),
            ToolCall(name="measurement_hint", detail="“thoda sa desi ghee” → 1 convention(s)"),
            ToolCall(name="get_cue_context", detail="cue 3 @ 01:35 — “itna”"),
            ToolCall(name="measurement_hint", detail="“itna doodh ki gaajar doob jaaye” → 2 convention(s)"),
        ],
        store="local JSON files",
        cloudfront="(not configured — using presigned S3 URLs)",
        stage_ms={"transcribe": 2000, "keyframes": 2000, "agent": 2000},
        notes=[
            "Demo fallback: no AWS credentials detected, so the bundled sample recipe was returned.",
            "Set S3_BUCKET + AWS credentials in backend/.env to run the live pipeline.",
        ],
    )


def get_sample_recipe(job_id: str = "sample-halwa", base: str = "/sample") -> Recipe:
    steps = []
    for i, s in enumerate(_RAW, 1):
        # Three real keyframes pulled from the sample video at t-1s, t, t+2s --
        # the same offsets the live ffmpeg stage uses, so the compare view is demoable.
        trio = [f"{base}/frame-{i}-{k}.jpg" for k in ("a", "b", "c")]
        frame = trio[1]
        steps.append(
            Step(
                step_number=i,
                title=s["title"],
                timestamp_sec=s["t"],
                timestamp_label=_label(s["t"]),
                original_quote=s["quote"],
                vague_cue_detected=s["cue"],
                interpreted_quantity=s["qty"],
                visual_checkpoint=s["visual"],
                frame_url=frame,
                frame_urls=trio,
                dadi_tip=s["tip"],
                confidence=s["conf"],
            )
        )
    return Recipe(
        job_id=job_id,
        title="Dadi's Winter Gajar ka Halwa",
        video_url=f"{base}/gajar-halwa.mp4",
        duration_sec=180,
        servings="4 bowls",
        detected_language="hi",
        ingredients=_INGREDIENTS,
        steps=steps,
        trace=get_sample_trace(),
    )
