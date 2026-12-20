import type { HealthInfo, Job, JobSummary, Recipe, TranscriptAnalysis } from "./types";

export const API = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");
export const SAMPLE_ID = "sample-halwa";

async function j<T>(res: Response): Promise<T> {
  if (!res.ok) throw new Error(`${res.status} ${await res.text().catch(() => res.statusText)}`);
  return res.json();
}

export async function getUploadUrl(file: File) {
  return j<{ job_id: string; upload_url: string; s3_key: string }>(
    await fetch(`${API}/api/upload-url`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ filename: file.name, content_type: file.type || "video/mp4" }),
    })
  );
}

/** PUT straight to S3 (or the local mock endpoint) with progress. */
export function putFile(url: string, file: File, onProgress: (pct: number) => void): Promise<void> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("PUT", url);
    xhr.setRequestHeader("Content-Type", file.type || "video/mp4");
    xhr.upload.onprogress = (e) => e.lengthComputable && onProgress(Math.round((e.loaded / e.total) * 100));
    xhr.onload = () => (xhr.status >= 200 && xhr.status < 300 ? resolve() : reject(new Error(`Upload failed (${xhr.status})`)));
    xhr.onerror = () => reject(new Error("Upload failed (network/CORS). Check the S3 bucket CORS config."));
    xhr.send(file);
  });
}

export async function startProcessing(job_id: string, s3_key: string, language: string) {
  return j<{ job_id: string; status: string }>(
    await fetch(`${API}/api/process`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ job_id, s3_key, language }),
    })
  );
}

export async function getJob(jobId: string): Promise<Job> {
  return j<Job>(await fetch(`${API}/api/jobs/${jobId}`, { cache: "no-store" }));
}

/** The sample works with no backend at all (static JSON shipped in /public). */
export async function getRecipe(jobId: string): Promise<Recipe> {
  if (jobId === SAMPLE_ID) {
    return j<Recipe>(await fetch("/sample/recipe.json"));
  }
  const job = await getJob(jobId);
  if (job.status === "FAILED") throw new Error(job.error || "Processing failed");
  if (job.status !== "COMPLETED" || !job.recipe) throw new Error("Recipe is not ready yet");
  return job.recipe;
}

export async function pollyAvailable(): Promise<boolean> {
  try {
    const r = await fetch(`${API}/api/health`);
    return !!(await r.json()).polly;
  } catch {
    return false;
  }
}

export async function getHealth(): Promise<HealthInfo | null> {
  try {
    const r = await fetch(`${API}/api/health`, { cache: "no-store" });
    if (!r.ok) return null;
    return r.json();
  } catch {
    return null;
  }
}

export async function listJobs(limit = 6): Promise<JobSummary[]> {
  try {
    const r = await fetch(`${API}/api/jobs?limit=${limit}`, { cache: "no-store" });
    if (!r.ok) return [];
    const data = await r.json();
    return Array.isArray(data.jobs) ? data.jobs : [];
  } catch {
    return [];
  }
}

export async function analyzeTranscript(
  transcript: string,
  duration_sec = 0,
  max_cues = 8,
  min_gap = 6
): Promise<TranscriptAnalysis> {
  return j<TranscriptAnalysis>(
    await fetch(`${API}/api/analyze-transcript`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ transcript, duration_sec, max_cues, min_gap }),
    })
  );
}

export async function updateRecipe(
  jobId: string,
  patch: {
    title?: string;
    steps?: Array<{
      step_number: number;
      title?: string;
      interpreted_quantity?: string;
      visual_checkpoint?: string;
      dadi_tip?: string | null;
    }>;
  },
): Promise<Recipe> {
  return j<Recipe>(
    await fetch(`${API}/api/jobs/${jobId}/recipe`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(patch),
    }),
  );
}

export async function translateRecipe(jobId: string, targetLang: string): Promise<Recipe> {
  return j<Recipe>(
    await fetch(`${API}/api/jobs/${jobId}/translate`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ target_lang: targetLang }),
    })
  );
}
