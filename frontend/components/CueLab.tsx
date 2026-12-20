"use client";

import { useState } from "react";
import { AlertCircle, CheckCircle2, Flame, Loader2, Sparkles, Wand2 } from "lucide-react";
import { analyzeTranscript } from "@/lib/api";
import type { TranscriptAnalysis } from "@/lib/types";

const PRESETS: { id: string; label: string; desc: string; duration: number; text: string }[] = [
  {
    id: "halwa-frontloaded",
    label: "12-min Halwa (front-loaded test)",
    desc: "Shows naive first-8 clustering vs bucket spreading across a full video",
    duration: 720,
    text: `[00:12] Pehle kadhai mein thoda sa desi ghee daalo.
[00:25] Phir thoda aur ghee daalna agar kadhai sookhi lage.
[00:38] Halka garam hone do, phir zara sa jeera mat daalna halwa hai.
[00:52] Ab aadha kilo gajar daalo aur halka bhoono.
[01:08] Thoda chalate rehna warna neeche lag sakta hai.
[01:24] Zara sa namak nahi, bas thodi si elaichi abhi rakh do side mein.
[01:40] Jab tak halka narm na ho, dheemi aanch par rakho.
[01:55] Ek chamach ghee aur daalo aur thoda sa bhoono.
[03:40] Ab itna doodh daalna ki gaajar doob jaaye.
[06:15] Dheemi aanch par pakne do jab tak doodh sookh na jaaye aur kinare chhodne lage.
[08:50] Jab rang badal jaaye aur khushboo aaye, samjho taiyaar hone wala hai.
[10:20] Ab swaad anusaar chini aur thoda sa mawa mila do.
[11:40] Upar se mutthi bhar kaju badaam aur chutki bhar elaichi daal do.`,
  },
  {
    id: "devanagari",
    label: "Devanagari Hindi (Transcribe hi-IN)",
    desc: "Proves real Devanagari cue matching + measurement hints",
    duration: 240,
    text: `[00:15] पहले कढ़ाई में थोड़ा सा घी गरम करें।
[00:48] अब प्याज डालें और सुनहरा होने तक धीमी आंच पर भूनें।
[01:25] इसमें चुटकी भर हल्दी और स्वाद अनुसार नमक डालें।
[02:10] इतना पानी डालें कि दाल अच्छे से डूब जाए।
[02:55] जब तक गाढ़ा न हो जाए और अच्छी खुशबू आने लगे, पकने दें।
[03:40] ऊपर से थोड़ा सा मक्खन और हरा धनिया डाल दें।`,
  },
  {
    id: "english-mix",
    label: "Hinglish code-switch",
    desc: "Mix of Hindi and English cues in one sentence",
    duration: 180,
    text: `[00:10] Add a pinch of hing and thoda sa jeera into hot oil.
[00:35] Saute until golden brown and raw smell disappears, bas halka bhoono.
[01:10] Pour in water roughly enough to cover the rice, itna ki doob jaaye.
[01:50] Cover and cook on low flame jab tak paani sookh jaaye.
[02:35] Finish with a handful of coriander and salt to taste.`,
  },
];

const KIND_STYLES: Record<string, string> = {
  quantity: "bg-terracotta-light text-terracotta-dark",
  doneness: "bg-sage/15 text-sage",
  technique: "bg-amber-100 text-amber-800",
  vague: "bg-sand text-charcoal-soft",
};

const fmt = (sec: number) => `${String(Math.floor(sec / 60)).padStart(2, "0")}:${String(Math.floor(sec % 60)).padStart(2, "0")}`;

export default function CueLab() {
  const [text, setText] = useState(PRESETS[0].text);
  const [duration, setDuration] = useState(PRESETS[0].duration);
  const [maxCues, setMaxCues] = useState(6);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<TranscriptAnalysis | null>(null);

  const run = async (overrideText?: string, overrideDur?: number, overrideMax?: number) => {
    setError(null);
    setLoading(true);
    try {
      const data = await analyzeTranscript(
        overrideText ?? text,
        overrideDur ?? duration,
        overrideMax ?? maxCues,
        6
      );
      setResult(data);
    } catch (e) {
      setError((e as Error).message || "Could not reach backend /api/analyze-transcript");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="rounded-2xl border border-charcoal/10 bg-white p-5 shadow-sm sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-serif text-2xl font-bold">Test any Hindi, Hinglish, or Devanagari transcript</h2>
            <p className="text-sm text-charcoal-soft">
              Calls the live backend <code className="rounded bg-sand px-1.5 py-0.5 font-mono text-xs">POST /api/analyze-transcript</code>{" "}
              endpoint using the exact same <code className="rounded bg-sand px-1.5 py-0.5 font-mono text-xs">detect_cues()</code> +{" "}
              <code className="rounded bg-sand px-1.5 py-0.5 font-mono text-xs">select_cues()</code> engine used in AWS mode.
            </p>
          </div>
          <span className="badge bg-sage/15 text-sage">
            <Sparkles size={12} /> 100% real computation
          </span>
        </div>

        {/* Presets */}
        <div className="mt-4 flex flex-wrap gap-2">
          {PRESETS.map((p) => (
            <button
              key={p.id}
              type="button"
              onClick={() => {
                setText(p.text);
                setDuration(p.duration);
                run(p.text, p.duration, maxCues);
              }}
              className="rounded-full border border-charcoal/15 bg-sand/60 px-3.5 py-1.5 text-xs font-semibold text-charcoal transition hover:border-terracotta hover:bg-terracotta-light/40"
              title={p.desc}
            >
              {p.label}
            </button>
          ))}
        </div>

        <textarea
          value={text}
          onChange={(e) => setText(e.target.value)}
          rows={9}
          aria-label="Cooking transcript input"
          placeholder="[00:15] Thoda sa ghee daalo aur jab tak rang badle bhoono..."
          className="mt-4 w-full rounded-xl border border-charcoal/20 bg-cream/60 p-3.5 font-mono text-sm leading-relaxed text-charcoal focus:border-terracotta focus:outline-none focus:ring-2 focus:ring-terracotta/25"
        />

        <div className="mt-4 flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-wrap items-center gap-4 text-sm">
            <label className="flex items-center gap-2 text-charcoal-soft">
              Video length (sec)
              <input
                type="number"
                min={0}
                max={7200}
                value={duration}
                onChange={(e) => setDuration(Number(e.target.value) || 0)}
                className="w-20 rounded-lg border border-charcoal/20 bg-white px-2.5 py-1 font-mono text-charcoal"
              />
            </label>
            <label className="flex items-center gap-2 text-charcoal-soft">
              Max cues
              <input
                type="range"
                min={3}
                max={12}
                value={maxCues}
                onChange={(e) => setMaxCues(Number(e.target.value))}
                className="accent-terracotta"
              />
              <span className="w-5 font-mono font-bold text-charcoal">{maxCues}</span>
            </label>
          </div>
          <button className="btn btn-primary" disabled={loading || !text.trim()} onClick={() => run()}>
            {loading ? <Loader2 size={16} className="animate-spin" /> : <Wand2 size={16} />}
            Analyze transcript live
          </button>
        </div>

        {error && (
          <p className="mt-4 flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-800">
            <AlertCircle size={16} className="shrink-0" /> {error}
          </p>
        )}
      </div>

      {result && (
        <div className="space-y-5">
          {/* Summary metrics */}
          <div className="grid gap-3 sm:grid-cols-4">
            {[
              { label: "Words parsed", val: result.word_count, sub: `over ${fmt(result.duration_sec)}` },
              { label: "Vague cues found", val: result.cues_detected, sub: `${result.cues_selected} selected` },
              {
                label: "Naive 'first N' coverage",
                val: `${result.coverage_naive_pct}%`,
                sub: "runtime buckets hit",
                bad: result.coverage_naive_pct < result.coverage_spread_pct,
              },
              {
                label: "Andaaz Se coverage",
                val: `${result.coverage_spread_pct}%`,
                sub: "runtime buckets hit",
                good: true,
              },
            ].map((m) => (
              <div key={m.label} className="rounded-2xl border border-charcoal/10 bg-white p-4 shadow-sm">
                <p className="text-xs font-semibold uppercase tracking-wide text-charcoal-soft">{m.label}</p>
                <p
                  className={`mt-1 font-serif text-3xl font-bold ${
                    m.good ? "text-sage" : m.bad ? "text-red-700" : "text-charcoal"
                  }`}
                >
                  {m.val}
                </p>
                <p className="text-xs text-charcoal-soft">{m.sub}</p>
              </div>
            ))}
          </div>

          {/* Visual runtime bucket comparison */}
          <div className="rounded-2xl border border-charcoal/10 bg-white p-5 shadow-sm">
            <h3 className="font-serif text-xl font-bold">Runtime distribution: why bucket spreading wins</h3>
            <p className="mt-1 text-sm text-charcoal-soft">
              Each dot is a detected vague cue across {fmt(result.duration_sec)}. Compare a naive &ldquo;first {result.max_cues} cues&rdquo;
              detector against Andaaz Se&apos;s equal-bucket scoring.
            </p>

            {[
              { label: `Naive first-${result.max_cues}`, key: "selected_by_naive" as const, color: "bg-red-500", pct: result.coverage_naive_pct },
              { label: `Andaaz Se spread`, key: "selected" as const, color: "bg-sage", pct: result.coverage_spread_pct },
            ].map((row) => (
              <div key={row.label} className="mt-4">
                <div className="mb-1.5 flex items-center justify-between text-xs font-semibold">
                  <span>{row.label}</span>
                  <span className={row.key === "selected" ? "text-sage" : "text-red-700"}>{row.pct}% of video covered</span>
                </div>
                <div className="relative h-9 overflow-hidden rounded-xl border border-charcoal/10 bg-sand/70">
                  {/* bucket dividers */}
                  {Array.from({ length: result.bucket_count }).map((_, b) => (
                    <div
                      key={b}
                      className="pointer-events-none absolute inset-y-0 border-l border-charcoal/10 first:border-l-0"
                      style={{ left: `${(b / result.bucket_count) * 100}%`, width: `${100 / result.bucket_count}%` }}
                    />
                  ))}
                  {result.cues.map((c) => {
                    const picked = c[row.key];
                    const left = Math.min(97, Math.max(2, (c.timestamp_sec / Math.max(1, result.duration_sec)) * 100));
                    return (
                      <span
                        key={c.index}
                        style={{ left: `${left}%` }}
                        title={`${c.timestamp_label} · "${c.phrase}" (score ${c.score})`}
                        className={`absolute top-1/2 -translate-x-1/2 -translate-y-1/2 rounded-full transition ${
                          picked
                            ? `z-10 h-4 w-4 ${row.color} ring-2 ring-white shadow`
                            : "h-2.5 w-2.5 bg-charcoal/25"
                        }`}
                      />
                    );
                  })}
                </div>
              </div>
            ))}
            <div className="mt-2 flex justify-between font-mono text-[11px] text-charcoal-soft">
              <span>00:00</span>
              <span>{fmt(result.duration_sec / 2)}</span>
              <span>{fmt(result.duration_sec)}</span>
            </div>
          </div>

          {/* Scored cue list */}
          <div className="space-y-2.5">
            <h3 className="font-serif text-xl font-bold">
              Scored cue breakdown ({result.cues_detected} detected)
            </h3>
            {result.cues.length === 0 ? (
              <p className="rounded-xl border border-charcoal/10 bg-white p-5 text-sm text-charcoal-soft">
                No Hindi/Hinglish vague cues found. Try words like &ldquo;thoda sa&rdquo;, &ldquo;jab tak&rdquo;, &ldquo;doob jaaye&rdquo;,
                &ldquo;bhoono&rdquo;, or Devanagari &ldquo;थोड़ा सा&rdquo;.
              </p>
            ) : (
              result.cues.map((c) => (
                <article
                  key={c.index}
                  className={`rounded-2xl border bg-white p-4 shadow-sm transition ${
                    c.selected ? "border-sage/50 ring-1 ring-sage/20" : "border-charcoal/10 opacity-75"
                  }`}
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="rounded bg-charcoal px-2 py-0.5 font-mono text-xs font-bold text-white">
                        {c.timestamp_label}
                      </span>
                      <span className="font-semibold text-terracotta-dark">&ldquo;{c.phrase}&rdquo;</span>
                      {c.kinds.map((k) => (
                        <span key={k} className={`badge ${KIND_STYLES[k] || "bg-sand text-charcoal-soft"}`}>
                          {k}
                        </span>
                      ))}
                      <span className="badge bg-sand text-charcoal-soft">{c.script}</span>
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="inline-flex items-center gap-1 rounded-full bg-sand px-2.5 py-0.5 font-mono text-xs font-bold text-charcoal">
                        <Flame size={12} className="text-terracotta" /> {c.score} pts
                      </span>
                      {c.selected ? (
                        <span className="badge bg-sage/15 text-sage">
                          <CheckCircle2 size={12} /> Selected · B{c.bucket + 1}
                        </span>
                      ) : (
                        <span className="badge bg-sand text-charcoal-soft">Dropped · B{c.bucket + 1}</span>
                      )}
                    </div>
                  </div>
                  <p className="mt-2 text-sm italic text-charcoal">&ldquo;{c.sentence}&rdquo;</p>
                  <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-charcoal-soft">
                    <span>Pattern weight: <b>+{c.pattern_score}</b></span>
                    <span>Ingredient proximity: <b>+{c.ingredient_bonus}</b></span>
                    <span>Instruction length: <b>+{c.length_bonus}</b></span>
                    {c.hints.length > 0 && (
                      <span className="w-full text-charcoal">
                        <b>Measurement convention:</b> {c.hints[0]}
                      </span>
                    )}
                  </div>
                </article>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
}
