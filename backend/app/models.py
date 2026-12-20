from enum import Enum
from typing import Literal, Optional

from pydantic import BaseModel, Field


class JobStatus(str, Enum):
    UPLOADING = "UPLOADING"
    TRANSCRIBING = "TRANSCRIBING"
    EXTRACTING_FRAMES = "EXTRACTING_FRAMES"
    BUILDING_RECIPE = "BUILDING_RECIPE"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class Ingredient(BaseModel):
    item: str = Field(description="Ingredient name, e.g. 'Desi ghee'")
    quantity: str = Field(default="", description="Shopping-list amount, e.g. '3 tbsp'")
    note: str = Field(default="", description="Optional note, e.g. 'divided: 2 tbsp + 1 tbsp to finish'")


class Step(BaseModel):
    step_number: int
    cue_index: Optional[int] = Field(
        default=None,
        description="Zero-based index of the detected cue this step maps to (used for deterministic timestamp/frame join)",
    )
    title: str
    timestamp_sec: float
    timestamp_label: str
    original_quote: str = Field(description="Exact Hindi/Hinglish line from the transcript")
    vague_cue_detected: str = Field(description="The vague phrase, e.g. 'thoda sa desi ghee'")
    interpreted_quantity: str = Field(description="Practical home measurement, e.g. '~2 tbsp ghee (for 500g carrots)'")
    visual_checkpoint: str = Field(description="What the dish should LOOK like at this moment")
    frame_url: str = ""
    frame_urls: list[str] = Field(default_factory=list, description="Up to 3 keyframes around the cue")
    dadi_tip: str = ""
    confidence: Literal["high", "visual_estimate"] = "visual_estimate"


class ToolCall(BaseModel):
    """One Strands @tool invocation, recorded for the pipeline trace."""

    name: str
    detail: str = ""


class TranscriptLine(BaseModel):
    start: float
    end: float
    label: str
    text: str


class Trace(BaseModel):
    """What actually ran, surfaced to the UI so a judge can see real execution."""

    mode: Literal["live", "local", "demo"] = "demo"
    region: str = ""
    s3_bucket: str = ""
    s3_key: str = ""
    transcribe_job: str = ""
    transcribe_language: str = ""
    transcript_words: int = 0
    cues_detected: int = 0
    cues_selected: int = 0
    keyframe_timestamps: list[float] = Field(default_factory=list)
    keyframes_uploaded: int = 0
    keyframe_prefix: str = ""
    bedrock_model_id: str = ""
    agent_tool_calls: list[ToolCall] = Field(default_factory=list)
    agent_fallback: bool = False
    store: str = ""
    cloudfront: str = ""
    stage_ms: dict[str, int] = Field(default_factory=dict)
    total_ms: int = 0
    notes: list[str] = Field(default_factory=list)


class Recipe(BaseModel):
    job_id: str
    title: str
    video_url: str
    media_type: Literal["video", "audio"] = "video"
    detected_language: str = ""
    duration_sec: float
    servings: str = ""
    ingredients: list[Ingredient] = Field(default_factory=list)
    steps: list[Step]
    transcript: list[TranscriptLine] = Field(default_factory=list)
    trace: Optional[Trace] = None


class AgentRecipe(BaseModel):
    """What the Strands agent returns (job-specific fields are added by the pipeline)."""

    title: str
    servings: str = ""
    ingredients: list[Ingredient] = Field(default_factory=list)
    steps: list[Step]


class Job(BaseModel):
    job_id: str
    status: JobStatus = JobStatus.UPLOADING
    message: str = ""
    s3_key: str = ""
    filename: str = ""
    content_type: str = "video/mp4"
    language: str = "auto"
    error: Optional[str] = None
    recipe: Optional[Recipe] = None
    mock: bool = False


class UploadUrlRequest(BaseModel):
    filename: str
    content_type: str = "video/mp4"


class ProcessRequest(BaseModel):
    job_id: str
    s3_key: str
    language: str = "auto"


class AnalyzeTranscriptRequest(BaseModel):
    transcript: str = Field(..., min_length=1, max_length=30000)
    duration_sec: float = Field(default=0.0, ge=0.0, le=7200.0)
    max_cues: int = Field(default=8, ge=1, le=16)
    min_gap: float = Field(default=6.0, ge=0.0, le=120.0)


class TranslateRecipeRequest(BaseModel):
    target_lang: str = Field(..., min_length=2, max_length=10)
