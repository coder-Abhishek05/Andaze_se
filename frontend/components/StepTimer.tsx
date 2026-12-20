"use client";

import { useEffect, useState } from "react";
import { Pause, Play, RotateCcw, Timer } from "lucide-react";
import { formatCountdown, parseTimer, playChime } from "@/lib/scale";

export default function StepTimer({ text, compact = false }: { text: string; compact?: boolean }) {
  const parsed = parseTimer(text);
  const [remaining, setRemaining] = useState<number>(parsed?.seconds ?? 0);
  const [running, setRunning] = useState(false);
  const [finished, setFinished] = useState(false);

  useEffect(() => {
    setRemaining(parsed?.seconds ?? 0);
    setRunning(false);
    setFinished(false);
  }, [parsed?.seconds]);

  useEffect(() => {
    if (!running) return;
    const id = window.setInterval(() => {
      setRemaining((prev) => {
        if (prev <= 1) {
          setRunning(false);
          setFinished(true);
          playChime();
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
    return () => window.clearInterval(id);
  }, [running]);

  if (!parsed) return null;

  const pct = parsed.seconds > 0 ? ((parsed.seconds - remaining) / parsed.seconds) * 100 : 0;

  return (
    <div
      className={`inline-flex items-center gap-2 rounded-full border px-3 py-1.5 text-xs font-semibold transition ${
        finished
          ? "border-sage bg-sage/15 text-sage animate-pulse"
          : running
          ? "border-terracotta bg-terracotta-light/60 text-terracotta-dark"
          : "border-charcoal/15 bg-sand/70 text-charcoal"
      } ${compact ? "" : "mt-2"}`}
    >
      <Timer size={13} className={running ? "text-terracotta" : ""} />
      <span className="font-mono tabular-nums">
        {finished ? "Done! Check pan" : formatCountdown(remaining)}
      </span>
      {!running && !finished && remaining === parsed.seconds && (
        <span className="hidden font-normal text-charcoal-soft sm:inline">({parsed.label})</span>
      )}
      {!finished && (
        <button
          type="button"
          onClick={() => setRunning((r) => !r)}
          className="grid h-5 w-5 place-items-center rounded-full bg-white text-charcoal shadow-sm hover:text-terracotta"
          aria-label={running ? "Pause timer" : "Start timer"}
        >
          {running ? <Pause size={10} /> : <Play size={10} />}
        </button>
      )}
      {(running || remaining < parsed.seconds) && (
        <button
          type="button"
          onClick={() => {
            setRunning(false);
            setFinished(false);
            setRemaining(parsed.seconds);
          }}
          className="grid h-5 w-5 place-items-center rounded-full bg-white text-charcoal-soft shadow-sm hover:text-charcoal"
          aria-label="Reset timer"
        >
          <RotateCcw size={10} />
        </button>
      )}
      {running && (
        <span className="h-1.5 w-10 overflow-hidden rounded-full bg-white/80">
          <span className="block h-full bg-terracotta transition-all" style={{ width: `${pct}%` }} />
        </span>
      )}
    </div>
  );
}
