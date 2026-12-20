"use client";

import { useEffect, useRef, useState } from "react";
import type { Step } from "@/lib/types";

interface Props {
  steps: Step[];
  duration: number;
  current: number;
  activeStep: number;
  done: Set<number>;
  onSeek: (sec: number) => void;
}

const PILL_PX = 30; // pill width incl. breathing room

export default function Timeline({ steps, duration, current, activeStep, done, onSeek }: Props) {
  const barRef = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(640);

  useEffect(() => {
    const el = barRef.current;
    if (!el) return;
    const measure = () => setWidth(el.clientWidth || 640);
    measure();
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const pct = duration > 0 ? Math.min(100, (current / duration) * 100) : 0;

  // True position of each step on the bar.
  const truePos = steps.map((s) => (duration > 0 ? Math.min(100, Math.max(0, (s.timestamp_sec / duration) * 100)) : 0));

  // Pills get nudged apart so two close timestamps can never hide each other.
  // Steps 4 and 5 used to disappear behind 3 and 6 whenever cues landed close together.
  const gap = ((PILL_PX + 4) / width) * 100;
  const half = (PILL_PX / 2 / width) * 100;
  const pos = [...truePos];
  for (let i = 1; i < pos.length; i++) {
    if (pos[i] - pos[i - 1] < gap) pos[i] = pos[i - 1] + gap;
  }
  if (pos.length && pos[pos.length - 1] > 100 - half) {
    pos[pos.length - 1] = 100 - half;
    for (let i = pos.length - 2; i >= 0; i--) {
      if (pos[i + 1] - pos[i] < gap) pos[i] = pos[i + 1] - gap;
    }
  }
  if (pos.length && pos[0] < half) {
    pos[0] = half;
    for (let i = 1; i < pos.length; i++) {
      if (pos[i] - pos[i - 1] < gap) pos[i] = pos[i - 1] + gap;
    }
  }

  return (
    <div className="mt-3 select-none">
      <div
        ref={barRef}
        className="relative h-2 cursor-pointer rounded-full bg-charcoal/10"
        onClick={(e) => {
          const r = e.currentTarget.getBoundingClientRect();
          onSeek(((e.clientX - r.left) / r.width) * duration);
        }}
        role="slider"
        aria-label="Video timeline"
        aria-valuemin={0}
        aria-valuemax={Math.round(duration)}
        aria-valuenow={Math.round(current)}
        tabIndex={0}
      >
        <div className="absolute inset-y-0 left-0 rounded-full bg-terracotta" style={{ width: `${pct}%` }} />
        {/* True step positions stay marked on the bar even when a pill is nudged. */}
        {truePos.map((p, i) => (
          <span
            key={steps[i].step_number}
            className="absolute top-1/2 h-3 w-0.5 -translate-x-1/2 -translate-y-1/2 rounded-full bg-charcoal/30"
            style={{ left: `${p}%` }}
            aria-hidden
          />
        ))}
      </div>

      <div className="relative mt-2.5 h-8">
        {steps.map((s, i) => {
          const active = i === activeStep;
          const isDone = done.has(s.step_number);
          return (
            <button
              key={s.step_number}
              onClick={() => onSeek(s.timestamp_sec)}
              title={`${s.timestamp_label} · ${s.title}`}
              aria-label={`Jump to step ${s.step_number}: ${s.title} at ${s.timestamp_label}`}
              aria-current={active ? "true" : undefined}
              style={{ left: `${pos[i]}%` }}
              className={`absolute -translate-x-1/2 rounded-full text-xs font-bold tabular-nums transition ${
                active
                  ? "z-10 scale-110 bg-terracotta text-white shadow-md"
                  : isDone
                  ? "bg-sage text-white shadow-sm"
                  : "bg-white text-charcoal shadow-sm ring-1 ring-charcoal/15 hover:ring-terracotta"
              }`}
            >
              <span className="grid h-7 w-7 place-items-center">{s.step_number}</span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
