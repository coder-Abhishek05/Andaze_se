"use client";

import { useEffect, useState } from "react";
import { CheckCircle2, Cpu, Radio, XCircle } from "lucide-react";
import { getHealth } from "@/lib/api";
import type { HealthInfo } from "@/lib/types";

export default function StatusPill() {
  const [health, setHealth] = useState<HealthInfo | null | undefined>(undefined);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    getHealth().then(setHealth);
  }, []);

  if (health === undefined) {
    return <span className="hidden h-7 w-28 animate-pulse rounded-full bg-sand sm:inline-block" />;
  }

  if (health === null) {
    return (
      <span
        className="badge border border-charcoal/15 bg-sand text-charcoal-soft"
        title="Backend unreachable — the bundled sample still works offline"
      >
        <Radio size={11} /> Offline
      </span>
    );
  }

  const live = health.mode === "live";
  const pillStyle = live
    ? "bg-sage/15 text-sage border border-sage/30"
    : "bg-white text-charcoal-soft border border-charcoal/20";

  return (
    <div className="relative">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className={`badge cursor-pointer transition hover:opacity-90 ${pillStyle}`}
        aria-expanded={open}
        title="Click to inspect AWS & Media Engine readiness"
      >
        <Radio size={11} className={live ? "animate-pulse" : ""} />
        <span>{live ? `LIVE AWS · ${health.region}` : "Offline mode"}</span>
      </button>

      {open && (
        <div className="absolute right-0 mt-2 w-80 rounded-2xl border border-charcoal/15 bg-white p-4 text-xs shadow-xl">
          <div className="flex items-center justify-between border-b border-charcoal/10 pb-2">
            <span className="flex items-center gap-1.5 font-bold text-charcoal">
              <Cpu size={14} className="text-terracotta" /> Pipeline Telemetry
            </span>
            <span className="font-mono text-[11px] text-charcoal-soft">{health.region}</span>
          </div>

          <ul className="mt-2.5 space-y-1.5">
            {[
              { label: "ffmpeg frame & audio engine", ok: !!health.ffmpeg_ready },
              { label: "Whisper multilingual ASR", ok: !!health.whisper_ready },
              { label: "Amazon S3 bucket", ok: live && !!health.s3_bucket, note: health.s3_bucket || "not configured" },
              { label: "Amazon Transcribe", ok: live, note: live ? "ready" : "needs AWS creds + S3" },
              { label: "Amazon Bedrock · Strands", ok: live, note: health.bedrock_model_id },
              { label: "Amazon DynamoDB", ok: live && !!health.dynamodb, note: health.dynamodb || "local JSON" },
              { label: "Amazon Polly neural TTS", ok: !!health.polly, note: health.polly ? "Kajal voice" : "browser TTS fallback" },
            ].map((row) => (
              <li key={row.label} className="flex items-center justify-between gap-2">
                <span className="flex items-center gap-1.5 text-charcoal">
                  {row.ok ? (
                    <CheckCircle2 size={13} className="shrink-0 text-sage" />
                  ) : (
                    <XCircle size={13} className="shrink-0 text-amber-600" />
                  )}
                  {row.label}
                </span>
                {row.note && <span className="truncate font-mono text-[10px] text-charcoal-soft">{row.note}</span>}
              </li>
            ))}
          </ul>

          {!live && (
            <p className="mt-3 rounded-xl bg-sand/80 p-2.5 leading-relaxed text-charcoal-soft">
              Uploads &amp; live recordings run on the <strong className="text-charcoal">real local Whisper + ffmpeg engine</strong>.
              Set AWS credentials + <code className="font-mono">S3_BUCKET</code> in{" "}
              <code className="font-mono">backend/.env</code> to run full live AWS.
            </p>
          )}
        </div>
      )}
    </div>
  );
}
