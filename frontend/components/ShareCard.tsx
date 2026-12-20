"use client";

import { useState } from "react";
import { Copy, Printer, X } from "lucide-react";
import type { Recipe } from "@/lib/types";

export function recipeToText(r: Recipe) {
  return [
    `${r.title}${r.servings ? ` (serves ${r.servings})` : ""}`,
    "",
    ...(r.ingredients?.length
      ? ["WHAT YOU'LL NEED", ...r.ingredients.map((g) => `- ${g.item}${g.quantity ? `: ${g.quantity}` : ""}${g.note ? ` (${g.note})` : ""}`), ""]
      : []),
    ...r.steps.map(
      (s) =>
        `${s.step_number}. ${s.title} [${s.timestamp_label}]\n   Quantity: ${s.interpreted_quantity}\n   Look for: ${s.visual_checkpoint}${s.dadi_tip ? `\n   Dadi's tip: ${s.dadi_tip}` : ""}`
    ),
    "",
    "Made with Andaaz Se",
  ].join("\n");
}

export default function ShareCard({ recipe, onClose }: { recipe: Recipe; onClose: () => void }) {
  const [copied, setCopied] = useState(false);
  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-charcoal/70 p-4 print:static print:inset-auto print:block print:bg-white print:p-0" onClick={onClose} role="dialog" aria-modal="true" aria-label="Recipe card">
      <div className="max-h-[90vh] w-full max-w-2xl overflow-auto rounded-2xl bg-white print:max-h-none print:max-w-none print:overflow-visible print:rounded-none" onClick={(e) => e.stopPropagation()}>
        <div className="no-print flex items-center justify-between gap-2 border-b border-charcoal/10 p-3">
          <p className="font-semibold">Recipe card</p>
          <div className="flex gap-2">
            <button
              className="btn btn-ghost"
              onClick={async () => {
                await navigator.clipboard.writeText(recipeToText(recipe));
                setCopied(true);
                setTimeout(() => setCopied(false), 1800);
              }}
            >
              <Copy size={14} /> {copied ? "Copied!" : "Copy text"}
            </button>
            <button className="btn btn-primary" onClick={() => window.print()}>
              <Printer size={14} /> Print / Save PDF
            </button>
            <button className="btn btn-ghost !px-3" onClick={onClose} aria-label="Close">
              <X size={14} />
            </button>
          </div>
        </div>
        <div id="print-card" className="p-6 text-charcoal">
          <p className="text-xs font-bold uppercase tracking-widest text-terracotta">Andaaz Se · visual recipe</p>
          <h2 className="font-serif text-3xl font-bold">{recipe.title}</h2>
          {recipe.servings && <p className="text-sm text-charcoal-soft">Serves {recipe.servings}</p>}
          {recipe.ingredients?.length > 0 && (
            <div className="mt-4" style={{ breakInside: "avoid" }}>
              <p className="font-serif text-lg font-bold">What you'll need</p>
              <ul className="mt-1 grid gap-x-6 text-sm sm:grid-cols-2">
                {recipe.ingredients.map((g, i) => (
                  <li key={i}>
                    <b>{g.item}</b>
                    {g.quantity ? ` — ${g.quantity}` : ""}
                    {g.note ? <span className="text-charcoal-soft"> ({g.note})</span> : null}
                  </li>
                ))}
              </ul>
            </div>
          )}
          <ol className="mt-5 space-y-4">
            {recipe.steps.map((s) => (
              <li key={s.step_number} className="flex gap-3" style={{ breakInside: "avoid" }}>
                {s.frame_url && (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img src={s.frame_url} alt="" className="h-20 w-32 shrink-0 rounded-lg object-cover" />
                )}
                <div className="text-sm">
                  <p className="font-serif text-base font-bold">
                    {s.step_number}. {s.title} <span className="font-sans text-xs font-normal text-charcoal-soft">({s.timestamp_label})</span>
                  </p>
                  <p><b>Quantity:</b> {s.interpreted_quantity}</p>
                  <p><b>Look for:</b> {s.visual_checkpoint}</p>
                  {s.dadi_tip && <p className="italic text-charcoal-soft">Dadi's tip: {s.dadi_tip}</p>}
                </div>
              </li>
            ))}
          </ol>
        </div>
      </div>
    </div>
  );
}
