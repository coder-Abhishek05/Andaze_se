"use client";

import { useState } from "react";
import { Activity, ChevronDown, Cpu, Database, Film, Mic, Radio, Server, Wrench } from "lucide-react";
import type { Trace } from "@/lib/types";

const fmt = (sec: number) => `${String(Math.floor(sec / 60)).padStart(2, "0")}:${String(Math.floor(sec % 60)).padStart(2, "0")}`;
const ms = (n?: number) => (n == null ? "—" : n >= 1000 ? `${(n / 1000).toFixed(1)}s` : `${n}ms`);

function Row({ icon: Icon, label, children }: { icon: React.ElementType; label: string; children: React.ReactNode }) {
  return (
    <div className="flex gap-3 border-t border-charcoal/10 py-2.5 first:border-t-0">
      <Icon size={16} className="mt-0.5 shrink-0 text-terracotta" />
      <div className="min-w-0 flex-1">
        <p className="text-xs font-semibold uppercase tracking-wide text-charcoal-soft">{label}</p>
        <div className="mt-0.5 break-words text-sm">{children}</div>
      </div>
    </div>
  );
}

const Mono = ({ children }: { children: React.ReactNode }) => (
  <code className="break-all rounded bg-sand px-1.5 py-0.5 font-mono text-[12px]">{children}</code>
);

export default function TraceDrawer({ trace }: { trace: Trace }) {
  const [open, setOpen] = useState(false);
  const live = trace.mode === "live";
  const local = trace.mode === "local";

  return (
    <section className="no-print rounded-2xl border border-charcoal/10 bg-white shadow-sm">
      <button
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        className="flex w-full items-center gap-3 p-4 text-left"
      >
        <Activity size={18} className="shrink-0 text-terracotta" />
        <span className="flex-1 font-semibold">Pipeline &amp; AWS Execution Trace</span>
        <span
          className={`badge ${
            live
              ? "bg-sage/15 text-sage"
              : local
              ? "bg-charcoal text-cream"
              : "bg-amber-100 text-amber-800"
          }`}
          title={
            live
              ? "This recipe was produced by real AWS service calls"
              : local
              ? "Processed your real video/audio locally with Whisper + ffmpeg"
              : "Bundled offline sample recipe"
          }
        >
          <Radio size={12} /> {live ? "LIVE AWS" : local ? "Offline engine" : "Demo sample"}
        </span>
        <ChevronDown size={18} className={`shrink-0 text-charcoal-soft transition ${open ? "rotate-180" : ""}`} />
      </button>

      {open && (
        <div className="px-4 pb-4">
          {local && (
            <p className="mb-3 rounded-xl bg-sand p-3 text-sm text-charcoal">
              <b>Real media processed:</b> Your actual uploaded or recorded file was transcribed with <b>faster-whisper</b>,
              parsed for cooking steps/ingredients, and frame-extracted with <b>ffmpeg</b>. Add AWS credentials +{" "}
              <Mono>S3_BUCKET</Mono> in <Mono>backend/.env</Mono> to switch this same pipeline onto Amazon S3, Transcribe,
              Bedrock Strands, DynamoDB &amp; Polly.
            </p>
          )}
          {!live && !local && (
            <p className="mb-3 rounded-xl bg-amber-50 p-2.5 text-sm text-amber-900">
              Bundled sample recipe (<Mono>sample-halwa</Mono>). Upload or record your own video/audio on the home page to
              process real media.
            </p>
          )}

          <Row icon={Server} label={live ? "Amazon S3" : "Media Source"}>
            <p>
              source <Mono>{trace.s3_key || "—"}</Mono>
            </p>
            <p className="mt-1 text-charcoal-soft">
              storage <Mono>{trace.s3_bucket || "—"}</Mono> · region <Mono>{trace.region}</Mono>
            </p>
          </Row>

          <Row icon={Mic} label={live ? "Amazon Transcribe" : "Speech Recognition"}>
            <p>
              engine <Mono>{trace.transcribe_job || "—"}</Mono>
            </p>
            <p className="mt-1 text-charcoal-soft">
              language <Mono>{trace.transcribe_language}</Mono> · {trace.transcript_words.toLocaleString()} words with
              word-level timestamps · {ms(trace.stage_ms?.transcribe)}
            </p>
          </Row>

          <Row icon={Film} label="Cue detection + ffmpeg keyframes">
            <p>
              <b>{trace.cues_detected}</b> cues detected → <b>{trace.cues_selected}</b> selected across the runtime
            </p>
            {trace.keyframe_timestamps.length > 0 && (
              <p className="mt-1.5 flex flex-wrap gap-1">
                {trace.keyframe_timestamps.map((t, i) => (
                  <span key={i} className="rounded bg-terracotta-light px-1.5 py-0.5 font-mono text-[11px] text-terracotta-dark">
                    {fmt(t)}
                  </span>
                ))}
              </p>
            )}
            <p className="mt-1 text-charcoal-soft">
              {trace.keyframes_uploaded} frames → <Mono>{trace.keyframe_prefix || "—"}</Mono> · {ms(trace.stage_ms?.keyframes)}
            </p>
          </Row>

          <Row icon={Cpu} label="Recipe Reasoning (Strands Agent / Parser)">
            <p>
              model <Mono>{trace.bedrock_model_id}</Mono>
            </p>
            <p className="mt-1 text-charcoal-soft">
              {trace.agent_fallback
                ? `Deterministic transcript & cue parser (${ms(trace.stage_ms?.agent)})`
                : `AWS Strands multimodal pass over transcript + frames · ${ms(trace.stage_ms?.agent)}`}
            </p>
          </Row>

          {trace.agent_tool_calls.length > 0 && (
            <Row icon={Wrench} label={`Parser / Agent calls (${trace.agent_tool_calls.length})`}>
              <ol className="space-y-1">
                {trace.agent_tool_calls.map((c, i) => (
                  <li key={i} className="flex gap-2">
                    <span className="font-mono text-[11px] text-charcoal-soft">{String(i + 1).padStart(2, "0")}</span>
                    <span>
                      <Mono>{c.name}</Mono> <span className="text-charcoal-soft">{c.detail}</span>
                    </span>
                  </li>
                ))}
              </ol>
            </Row>
          )}

          <Row icon={Database} label="Persistence & delivery">
            <p>{trace.store}</p>
            <p className="mt-1 text-charcoal-soft">Delivery: {trace.cloudfront}</p>
          </Row>

          {trace.notes.length > 0 && (
            <ul className="mt-3 space-y-1 rounded-lg bg-sand p-3 text-sm text-charcoal-soft">
              {trace.notes.map((n, i) => (
                <li key={i}>• {n}</li>
              ))}
            </ul>
          )}

          <p className="mt-3 text-right font-mono text-xs text-charcoal-soft">total {ms(trace.total_ms)}</p>
        </div>
      )}
    </section>
  );
}
