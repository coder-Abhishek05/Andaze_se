"use client";

import { forwardRef } from "react";
import { Check, ChevronDown, Clock, Columns3, Eye, Lightbulb, Ruler, Volume2 } from "lucide-react";
import { scaleQuantity } from "@/lib/scale";
import type { Step } from "@/lib/types";
import StepTimer from "./StepTimer";

interface Props {
  step: Step;
  active: boolean;
  done: boolean;
  scale?: number;
  onToggle: () => void;
  onSeek: () => void;
  onOpenFrame: () => void;
  onSpeak: () => void;
}

/** Only show the spoken line if it is clean enough to be worth reading. */
function quoteIsClean(q: string): boolean {
  if (!q) return false;
  if (q.trim().split(/\s+/).length < 4) return false;
  // Arabic/Urdu, Cyrillic, CJK, Thai, Hebrew — never legitimate here.
  if (/[\u0600-\u06FF\u0400-\u04FF\u4E00-\u9FFF\u0E00-\u0E7F\u0590-\u05FF]/.test(q)) return false;
  const toks = q.toLowerCase().split(/\s+/);
  for (let i = 0; i < toks.length - 2; i++) {
    if (toks[i] && toks[i] === toks[i + 1] && toks[i] === toks[i + 2]) return false;
  }
  return true;
}

const StepCard = forwardRef<HTMLElement, Props>(function StepCard(
  { step, active, done, scale = 1, onToggle, onSeek, onOpenFrame, onSpeak },
  ref
) {
  const high = step.confidence === "high";
  const scaledQty = scaleQuantity(step.interpreted_quantity, scale);
  const frameCount = step.frame_urls?.length || (step.frame_url ? 1 : 0);
  const showQuote = quoteIsClean(step.original_quote);

  return (
    <article
      ref={ref}
      id={`step-${step.step_number}`}
      className={`scroll-mt-24 rounded-2xl border bg-white p-5 shadow-sm transition ${
        active ? "border-terracotta shadow-md ring-2 ring-terracotta/20" : "border-charcoal/10 hover:border-charcoal/20"
      } ${done ? "opacity-70" : ""}`}
    >
      {/* Title row */}
      <header className="flex items-start gap-3">
        <button
          onClick={onToggle}
          role="checkbox"
          aria-checked={done}
          aria-label={`Mark step ${step.step_number} as done`}
          className={`mt-0.5 grid h-6 w-6 shrink-0 place-items-center rounded-md border-2 transition ${
            done ? "border-sage bg-sage text-white" : "border-charcoal/25 hover:border-terracotta"
          }`}
        >
          {done && <Check size={14} />}
        </button>

        <div className="min-w-0 flex-1">
          <p className="font-mono text-[10px] font-bold uppercase tracking-[0.12em] text-terracotta">
            Step {step.step_number}
          </p>
          <h3
            className={`mt-0.5 font-serif text-[1.3rem] font-bold leading-snug tracking-tight ${
              done ? "text-charcoal-soft line-through decoration-sage/60" : "text-charcoal"
            }`}
          >
            {step.title}
          </h3>
        </div>

        <div className="flex shrink-0 items-center gap-1.5">
          <button
            onClick={onSpeak}
            className="grid h-8 w-8 place-items-center rounded-full border border-charcoal/15 text-charcoal-soft transition hover:border-terracotta hover:text-terracotta"
            aria-label="Read this step aloud"
          >
            <Volume2 size={14} />
          </button>
          <button
            onClick={onSeek}
            className="inline-flex items-center gap-1 rounded-full border border-charcoal/15 px-2.5 py-1.5 font-mono text-xs font-semibold text-charcoal-soft transition hover:border-terracotta hover:text-terracotta"
            aria-label={`Jump video to ${step.timestamp_label}`}
          >
            <Clock size={12} /> {step.timestamp_label}
          </button>
        </div>
      </header>

      {/* Body: instruction + thumbnail */}
      <div className="mt-4 grid gap-4 sm:grid-cols-[1fr_168px]">
        <div className="space-y-3">
          {/* Quantity badge — the headline answer */}
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1.5 rounded-lg bg-terracotta-light/70 px-2.5 py-1.5 text-sm font-bold text-terracotta-dark">
              <Ruler size={14} /> {scaledQty}
            </span>
            <span
              className={`badge ${high ? "bg-sage/15 text-sage" : "bg-amber-100/80 text-amber-800"}`}
              title={
                high
                  ? "The amount or state is clearly visible on camera"
                  : "Partly hidden or only spoken — treat as an estimate"
              }
            >
              {high ? "High confidence" : "Visual estimate"}
            </span>
            <StepTimer text={step.interpreted_quantity} compact />
          </div>

          {/* What to look for */}
          <p className="flex gap-2 text-[15px] leading-relaxed text-charcoal">
            <Eye size={17} className="mt-0.5 shrink-0 text-terracotta" />
            <span>
              <span className="font-semibold">Look for: </span>
              {step.visual_checkpoint}
            </span>
          </p>

          {step.dadi_tip && (
            <p className="flex gap-2 rounded-xl bg-sand/70 px-3 py-2 text-[13px] leading-relaxed text-charcoal-soft">
              <Lightbulb size={14} className="mt-0.5 shrink-0 text-terracotta" />
              <span>
                <span className="font-semibold text-charcoal">Tip: </span>
                {step.dadi_tip}
              </span>
            </p>
          )}
        </div>

        {/* Thumbnail — button sits BELOW the image, never covering it */}
        {step.frame_url && (
          <div className="space-y-1.5">
            <button
              onClick={onOpenFrame}
              className="group block w-full overflow-hidden rounded-xl ring-1 ring-charcoal/10 transition hover:ring-terracotta"
              aria-label="Enlarge the visual checkpoint"
            >
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={step.frame_url}
                alt={`What the pan looks like: ${step.visual_checkpoint}`}
                className="aspect-[4/3] w-full object-cover transition group-hover:scale-[1.03]"
              />
            </button>
            {frameCount > 1 && (
              <button
                onClick={onOpenFrame}
                className="flex w-full items-center justify-center gap-1.5 rounded-lg border border-charcoal/15 py-1.5 text-[11px] font-semibold text-charcoal-soft transition hover:border-terracotta hover:text-terracotta"
              >
                <Columns3 size={12} /> Compare {frameCount} frames
              </button>
            )}
          </div>
        )}
      </div>

      {/* Spoken line — subtle, collapsed, and only when it is clean text */}
      {showQuote && (
        <details className="group mt-3 border-t border-charcoal/10 pt-2.5">
          <summary className="flex cursor-pointer list-none items-center gap-1.5 font-mono text-[10px] font-semibold uppercase tracking-[0.1em] text-charcoal-soft transition hover:text-terracotta">
            <ChevronDown size={12} className="transition group-open:rotate-180" />
            What she said
            {step.vague_cue_detected && (
              <span className="ml-1 font-sans normal-case tracking-normal text-terracotta">
                &ldquo;{step.vague_cue_detected}&rdquo;
              </span>
            )}
          </summary>
          <p className="mt-2 font-serif text-[13px] italic leading-relaxed text-charcoal-soft">
            {step.original_quote}
          </p>
        </details>
      )}
    </article>
  );
});

export default StepCard;
