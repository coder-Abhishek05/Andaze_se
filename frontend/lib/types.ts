export type Confidence = "high" | "visual_estimate";

export interface Step {
  step_number: number;
  cue_index?: number | null;
  title: string;
  timestamp_sec: number;
  timestamp_label: string;
  original_quote: string;
  vague_cue_detected: string;
  interpreted_quantity: string;
  visual_checkpoint: string;
  frame_url: string;
  frame_urls: string[];
  dadi_tip: string;
  confidence: Confidence;
}

export interface Ingredient {
  item: string;
  quantity: string;
  note: string;
}

export interface ToolCall {
  name: string;
  detail: string;
}

export interface TranscriptLine {
  start: number;
  end: number;
  label: string;
  text: string;
}

export interface Trace {
  mode: "live" | "local" | "demo";
  region: string;
  s3_bucket: string;
  s3_key: string;
  transcribe_job: string;
  transcribe_language: string;
  transcript_words: number;
  cues_detected: number;
  cues_selected: number;
  keyframe_timestamps: number[];
  keyframes_uploaded: number;
  keyframe_prefix: string;
  bedrock_model_id: string;
  agent_tool_calls: ToolCall[];
  agent_fallback: boolean;
  store: string;
  cloudfront: string;
  stage_ms: Record<string, number>;
  total_ms: number;
  notes: string[];
}

export interface Recipe {
  job_id: string;
  title: string;
  video_url: string;
  media_type?: "video" | "audio";
  detected_language?: string;
  duration_sec: number;
  servings: string;
  ingredients: Ingredient[];
  steps: Step[];
  transcript?: TranscriptLine[];
  trace?: Trace | null;
}

export type JobStatus =
  | "UPLOADING"
  | "TRANSCRIBING"
  | "EXTRACTING_FRAMES"
  | "BUILDING_RECIPE"
  | "COMPLETED"
  | "FAILED";

export interface Job {
  job_id: string;
  status: JobStatus;
  message?: string;
  error?: string | null;
  recipe?: Recipe | null;
}

export interface HealthInfo {
  ok: boolean;
  mode: "live" | "local" | "demo";
  mock_mode: boolean;
  region: string;
  s3_bucket: string | null;
  bedrock_model_id: string;
  dynamodb: string | null;
  polly: boolean;
  ffmpeg_ready?: boolean;
  whisper_ready?: boolean;
}

export interface JobSummary {
  job_id: string;
  status: JobStatus;
  title: string | null;
  steps: number;
  mode: "live" | "local" | "demo";
}

export interface AnalyzedCue {
  index: number;
  phrase: string;
  matched_phrases: string[];
  sentence: string;
  timestamp_sec: number;
  timestamp_label: string;
  kinds: string[];
  pattern_score: number;
  ingredient_bonus: number;
  length_bonus: number;
  score: number;
  bucket: number;
  selected: boolean;
  selected_by_naive: boolean;
  script: string;
  hints: string[];
}

export interface TranscriptAnalysis {
  duration_sec: number;
  has_explicit_timestamps: boolean;
  word_count: number;
  max_cues: number;
  bucket_count: number;
  cues_detected: number;
  cues_selected: number;
  coverage_spread_pct: number;
  coverage_naive_pct: number;
  cues: AnalyzedCue[];
}
