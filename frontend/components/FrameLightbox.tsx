"use client";

import { useEffect, useState } from "react";
import { ChevronLeft, ChevronRight, Columns3, PlayCircle, SlidersHorizontal, Square, X } from "lucide-react";
import type { Step } from "@/lib/types";

const OFFSETS = ["1s before", "the moment she says it", "2s after"];
type ViewMode = "compare" | "slider" | "single";

export default function FrameLightbox({ step, onClose, onSeek }: { step: Step; onClose: () => void; onSeek: () => void }) {
  const frames = (step.frame_urls?.length ? step.frame_urls : [step.frame_url]).filter(Boolean);
  const multi = frames.length > 1;
  const [mode, setMode] = useState<ViewMode>(multi ? "compare" : "single");
  const [i, setI] = useState(Math.min(1, frames.length - 1));
  const [split, setSplit] = useState(50);

  useEffect(() => {
    const k = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
      if (e.key === "c" && multi) setMode((m) => (m === "compare" ? "slider" : m === "slider" ? "single" : "compare"));
      if (mode === "single") {
        if (e.key === "ArrowRight") setI((x) => Math.min(frames.length - 1, x + 1));
        if (e.key === "ArrowLeft") setI((x) => Math.max(0, x - 1));
      }
    };
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [frames.length, onClose, mode, multi]);

  const label = (n: number) => (frames.length === 3 ? OFFSETS[n] : `frame ${n + 1}`);
  const beforeFrame = frames[0];
  const afterFrame = frames[frames.length - 1];

  return (
    <div
      className="no-print fixed inset-0 z-50 grid place-items-center bg-charcoal/85 p-4 backdrop-blur-sm"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-label="Visual checkpoint frames"
    >
      <div
        className={`w-full ${mode === "compare" ? "max-w-6xl" : "max-w-4xl"} overflow-hidden rounded-2xl bg-cream shadow-2xl`}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-charcoal/10 px-4 py-2.5">
          <p className="text-sm font-semibold text-terracotta">
            Step {step.step_number} · “{step.vague_cue_detected}”
          </p>
          <div className="flex flex-wrap items-center gap-1.5">
            {multi && (
              <div className="flex rounded-full border border-charcoal/15 bg-sand p-0.5 text-xs font-semibold">
                <button
                  onClick={() => setMode("compare")}
                  className={`inline-flex items-center gap-1 rounded-full px-3 py-1 transition ${
                    mode === "compare" ? "bg-white text-charcoal shadow-sm" : "text-charcoal-soft hover:text-charcoal"
                  }`}
                >
                  <Columns3 size={13} /> 3-frame
                </button>
                <button
                  onClick={() => setMode("slider")}
                  className={`inline-flex items-center gap-1 rounded-full px-3 py-1 transition ${
                    mode === "slider" ? "bg-white text-charcoal shadow-sm" : "text-charcoal-soft hover:text-charcoal"
                  }`}
                >
                  <SlidersHorizontal size={13} /> Transition
                </button>
                <button
                  onClick={() => setMode("single")}
                  className={`inline-flex items-center gap-1 rounded-full px-3 py-1 transition ${
                    mode === "single" ? "bg-white text-charcoal shadow-sm" : "text-charcoal-soft hover:text-charcoal"
                  }`}
                >
                  <Square size={12} /> Single
                </button>
              </div>
            )}
            <button className="btn btn-ghost !px-3 !py-1.5" onClick={onClose} aria-label="Close">
              <X size={16} />
            </button>
          </div>
        </div>

        {mode === "compare" && multi && (
          <div className="bg-black p-2.5">
            <div className={`grid gap-2 ${frames.length === 3 ? "sm:grid-cols-3" : "sm:grid-cols-2"}`}>
              {frames.map((f, n) => (
                <figure key={n} className="group relative overflow-hidden rounded-lg">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src={f} alt={`${label(n)} — ${step.visual_checkpoint}`} className="max-h-[52vh] w-full object-contain" />
                  <figcaption
                    className={`absolute bottom-1.5 left-1.5 rounded px-2 py-0.5 text-[11px] font-bold ${
                      n === 1 || frames.length === 1 ? "bg-terracotta text-white" : "bg-charcoal/80 text-cream"
                    }`}
                  >
                    {label(n)}
                  </figcaption>
                </figure>
              ))}
            </div>
            <p className="px-1 pb-1 pt-2 text-center text-xs text-cream/70">
              Watch the colour and texture change across the three frames — or switch to <b>Transition</b> to scrub before vs after.
            </p>
          </div>
        )}

        {mode === "slider" && multi && (
          <div className="bg-black p-4">
            <div className="relative mx-auto aspect-video max-h-[56vh] w-full select-none overflow-hidden rounded-xl bg-charcoal">
              {/* AFTER image (full base) */}
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={afterFrame}
                alt={`2s after — ${step.visual_checkpoint}`}
                className="absolute inset-0 h-full w-full object-contain"
                draggable={false}
              />
              {/* BEFORE image (clipped overlay) */}
              <div
                className="absolute inset-0 overflow-hidden"
                style={{ clipPath: `inset(0 ${100 - split}% 0 0)` }}
              >
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={beforeFrame}
                  alt={`1s before — ${step.visual_checkpoint}`}
                  className="h-full w-full object-contain"
                  draggable={false}
                />
              </div>
              {/* Vertical divider */}
              <div
                className="pointer-events-none absolute inset-y-0 w-0.5 bg-white shadow-[0_0_8px_rgba(0,0,0,0.6)]"
                style={{ left: `${split}%` }}
              >
                <span className="absolute left-1/2 top-1/2 grid h-9 w-9 -translate-x-1/2 -translate-y-1/2 place-items-center rounded-full border-2 border-white bg-terracotta text-white shadow-lg">
                  <SlidersHorizontal size={14} />
                </span>
              </div>
              <span className="pointer-events-none absolute left-3 top-3 rounded-md bg-charcoal/80 px-2 py-1 text-xs font-bold text-cream">
                {frames.length === 3 ? "1s before" : "Before"}
              </span>
              <span className="pointer-events-none absolute right-3 top-3 rounded-md bg-terracotta px-2 py-1 text-xs font-bold text-white">
                {frames.length === 3 ? "2s after" : "After"}
              </span>
              <input
                type="range"
                min={0}
                max={100}
                value={split}
                onChange={(e) => setSplit(Number(e.target.value))}
                aria-label="Drag to compare before and after frames"
                className="absolute inset-0 h-full w-full cursor-ew-resize opacity-0"
              />
            </div>
            <p className="mt-2.5 text-center text-xs text-cream/70">
              Drag left ↔ right across the pan to inspect the exact visual transition ({split}% before).
            </p>
          </div>
        )}

        {mode === "single" && (
          <div className="relative bg-black">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={frames[i]} alt={`${label(i)} — ${step.visual_checkpoint}`} className="max-h-[60vh] w-full object-contain" />
            {multi && (
              <>
                <button
                  onClick={() => setI((x) => Math.max(0, x - 1))}
                  disabled={i === 0}
                  className="absolute left-3 top-1/2 -translate-y-1/2 rounded-full bg-charcoal/70 p-2 text-white disabled:opacity-30"
                  aria-label="Previous frame"
                >
                  <ChevronLeft size={18} />
                </button>
                <button
                  onClick={() => setI((x) => Math.min(frames.length - 1, x + 1))}
                  disabled={i === frames.length - 1}
                  className="absolute right-3 top-1/2 -translate-y-1/2 rounded-full bg-charcoal/70 p-2 text-white disabled:opacity-30"
                  aria-label="Next frame"
                >
                  <ChevronRight size={18} />
                </button>
                <span className="absolute bottom-2 left-1/2 -translate-x-1/2 rounded bg-charcoal/80 px-2 py-0.5 text-[11px] font-bold text-cream">
                  {label(i)}
                </span>
              </>
            )}
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-4 p-4">
          <div className="min-w-0 flex-1 space-y-1">
            <p className="text-[15px]">
              <b>Look for: </b>
              {step.visual_checkpoint}
            </p>
            <p className="text-sm text-charcoal-soft">
              <b>Interpreted: </b>
              {step.interpreted_quantity}
            </p>
          </div>
          <div className="flex flex-col items-end gap-1.5">
            <button
              className="btn btn-primary"
              onClick={() => {
                onSeek();
                onClose();
              }}
            >
              <PlayCircle size={16} /> Seek video to {step.timestamp_label}
            </button>
            <span className="text-[11px] text-charcoal-soft">
              Keys: <kbd className="rounded bg-sand px-1">C</kbd> switch view · <kbd className="rounded bg-sand px-1">Esc</kbd> close
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
