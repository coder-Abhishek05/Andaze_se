"use client";

import { Clock, Globe, ListChecks, Timer, Users } from "lucide-react";
import { parseTimer } from "@/lib/scale";
import type { Recipe, Step } from "@/lib/types";

const LANG_NAME: Record<string, string> = {
  hi: "Hindi", "hi-IN": "Hindi", en: "English", "en-IN": "Indian English", ta: "Tamil",
  bn: "Bengali", mr: "Marathi", te: "Telugu", gu: "Gujarati", pa: "Punjabi",
  es: "Spanish", fr: "French", ur: "Hindi",
};

function Stat({ icon: Icon, label, value }: { icon: React.ElementType; label: string; value: string }) {
  return (
    <div className="flex items-center gap-2.5">
      <span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-terracotta-light/60 text-terracotta">
        <Icon size={16} />
      </span>
      <div className="min-w-0">
        <p className="font-mono text-[10px] font-semibold uppercase tracking-[0.1em] text-charcoal-soft">{label}</p>
        <p className="truncate text-sm font-bold text-charcoal">{value}</p>
      </div>
    </div>
  );
}

export default function RecipeHeader({
  recipe,
  steps,
  doneCount,
  servingsLabel,
}: {
  recipe: Recipe;
  steps: Step[];
  doneCount: number;
  servingsLabel: string;
}) {
  // Estimated time comes from timings the cook actually stated, never invented.
  // If nobody stated one, we show the clip length and say so.
  const stated = steps
    .map((s) => parseTimer(s.interpreted_quantity)?.seconds ?? 0)
    .reduce((a, b) => a + b, 0);
  const timeValue = stated
    ? stated >= 3600
      ? `~${Math.round((stated / 3600) * 10) / 10} hr`
      : `~${Math.max(1, Math.round(stated / 60))} min`
    : recipe.duration_sec
    ? `${Math.max(1, Math.round(recipe.duration_sec / 60))} min clip`
    : "—";
  const timeLabel = stated ? "Hands-on time" : "Source length";

  const langCode = (recipe.detected_language || "").toLowerCase();
  const langValue = LANG_NAME[langCode] || LANG_NAME[langCode.split("-")[0]] || (langCode ? langCode : "—");
  const pct = steps.length ? Math.round((doneCount / steps.length) * 100) : 0;

  return (
    <section className="mb-5 overflow-hidden rounded-3xl border border-charcoal/10 bg-white shadow-sm">
      <div className="p-5 sm:p-6">
        <h1 className="font-serif text-3xl font-bold leading-tight tracking-tight sm:text-[2.15rem]">
          {recipe.title}
        </h1>

        <div className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Stat icon={Clock} label={timeLabel} value={timeValue} />
          <Stat icon={Users} label="Servings" value={servingsLabel || "—"} />
          <Stat icon={ListChecks} label="Steps" value={`${steps.length} checkpoints`} />
          <Stat icon={Globe} label="Spoken in" value={langValue} />
        </div>
      </div>

      <div className="flex items-center gap-3 border-t border-charcoal/10 bg-sand/40 px-5 py-3 sm:px-6">
        <Timer size={14} className="shrink-0 text-charcoal-soft" />
        <p className="shrink-0 text-xs font-semibold text-charcoal-soft">
          {doneCount} of {steps.length} done
        </p>
        <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-charcoal/10">
          <div className="h-full rounded-full bg-sage transition-all" style={{ width: `${pct}%` }} />
        </div>
        <span className="shrink-0 font-mono text-[11px] text-charcoal-soft">{pct}%</span>
      </div>
    </section>
  );
}
