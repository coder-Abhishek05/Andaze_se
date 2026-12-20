import { Check, Loader2 } from "lucide-react";
import type { JobStatus } from "@/lib/types";

const STAGES: { key: JobStatus; label: string; hint: string }[] = [
  { key: "UPLOADING", label: "Upload media", hint: "Sending your recording to the pipeline" },
  { key: "TRANSCRIBING", label: "Transcribe speech", hint: "Multilingual speech-to-text with word timestamps" },
  { key: "EXTRACTING_FRAMES", label: "Extract transitions", hint: "Capturing 3 keyframes (t−1s, t, t+2s) around each cue" },
  { key: "BUILDING_RECIPE", label: "Parse & structure", hint: "Aligning ingredients, quantities & checkpoints" },
];

export default function ProcessingStepper({
  status,
  message,
  uploadPct,
}: {
  status: JobStatus;
  message?: string;
  uploadPct?: number;
}) {
  const idx = status === "COMPLETED" ? STAGES.length : Math.max(0, STAGES.findIndex((s) => s.key === status));
  return (
    <div className="space-y-4" role="status" aria-live="polite">
      <div className="flex items-center justify-between border-b border-charcoal/10 pb-3">
        <p className="font-serif text-lg font-bold">Analyzing your recording…</p>
        <span className="badge bg-terracotta-light text-terracotta-dark font-mono text-[11px]">
          Stage {Math.min(idx + 1, STAGES.length)}/{STAGES.length}
        </span>
      </div>
      <ol className="space-y-4">
        {STAGES.map((s, i) => {
          const done = i < idx;
          const active = i === idx;
          return (
            <li key={s.key} className="flex items-start gap-3">
              <span
                className={`mt-0.5 grid h-7 w-7 shrink-0 place-items-center rounded-full text-xs font-bold ${
                  done ? "bg-sage text-white" : active ? "bg-terracotta text-white shadow-sm" : "bg-sand text-charcoal-soft"
                }`}
              >
                {done ? <Check size={14} /> : active ? <Loader2 size={14} className="animate-spin" /> : i + 1}
              </span>
              <div className="flex-1">
                <p className={`font-semibold ${active || done ? "text-charcoal" : "text-charcoal-soft"}`}>{s.label}</p>
                <p className="text-sm text-charcoal-soft">{active && message ? message : s.hint}</p>
                {s.key === "UPLOADING" && active && typeof uploadPct === "number" && (
                  <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-sand">
                    <div className="h-full bg-terracotta transition-all" style={{ width: `${uploadPct}%` }} />
                  </div>
                )}
              </div>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
