"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import {
  ArrowLeft,
  Check,
  ChefHat,
  ChevronLeft,
  ChevronRight,
  FileText,
  Globe,
  Loader2,
  Mic,
  Pencil,
  Save,
  Scale,
  Share2,
  ShoppingBasket,
  Volume2,
  VolumeX,
  X,
} from "lucide-react";
import { getRecipe, translateRecipe, updateRecipe } from "@/lib/api";
import { scaleQuantity } from "@/lib/scale";
import { speak, stopSpeaking } from "@/lib/tts";
import type { Confidence, Recipe, Step } from "@/lib/types";
import FrameLightbox from "./FrameLightbox";
import ShareCard from "./ShareCard";
import StepCard from "./StepCard";
import StepTimer from "./StepTimer";
import Timeline from "./Timeline";
import RecipeHeader from "./RecipeHeader";

const SCALES = [0.5, 1, 2, 4] as const;

const TRANSLATE_LANGS = [
  { code: "en", label: "English" },
  { code: "hi", label: "Hindi (हिन्दी)" },
  { code: "ta", label: "Tamil (தமிழ்)" },
  { code: "bn", label: "Bengali (বাংলা)" },
  { code: "mr", label: "Marathi (मराठी)" },
  { code: "te", label: "Telugu (తెలుగు)" },
  { code: "gu", label: "Gujarati (ગુજરાતી)" },
  { code: "pa", label: "Punjabi (ਪੰਜਾਬੀ)" },
  { code: "kn", label: "Kannada (ಕನ್ನಡ)" },
  { code: "ml", label: "Malayalam (മലയാളം)" },
  { code: "es", label: "Spanish (Español)" },
  { code: "fr", label: "French (Français)" },
  { code: "ar", label: "Arabic (العربية)" },
  { code: "ja", label: "Japanese (日本語)" },
  { code: "de", label: "German (Deutsch)" },
] as const;

const stepText = (s: Step, scale: number) =>
  `Step ${s.step_number}. ${s.title}. Quantity: ${scaleQuantity(s.interpreted_quantity, scale)}. Look for: ${s.visual_checkpoint}`;

export default function RecipePlayer({ jobId }: { jobId: string }) {
  const [recipe, setRecipe] = useState<Recipe | null>(null);
  const [originalRecipe, setOriginalRecipe] = useState<Recipe | null>(null);
  const [uiLang, setUiLang] = useState<string>("en");
  const [translating, setTranslating] = useState(false);
  const [translateErr, setTranslateErr] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [current, setCurrent] = useState(0);
  const [duration, setDuration] = useState(0);
  const [videoErr, setVideoErr] = useState(false);
  const [done, setDone] = useState<Set<number>>(new Set());
  const [checkedIng, setCheckedIng] = useState<Set<number>>(new Set());
  const [follow, setFollow] = useState(true);
  const [scale, setScale] = useState<number>(1);
  const [filter, setFilter] = useState<"all" | Confidence>("all");
  const [showTranscript, setShowTranscript] = useState(false);
  const [lightbox, setLightbox] = useState<Step | null>(null);
  const [share, setShare] = useState(false);
  const [cook, setCook] = useState(false);
  const [cookIdx, setCookIdx] = useState(0);
  const [editing, setEditing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [draftTitle, setDraftTitle] = useState(recipe.title);
  const [draftSteps, setDraftSteps] = useState(recipe.steps);
  const [handsFree, setHandsFree] = useState(true);

  const mediaRef = useRef<HTMLMediaElement | null>(null);
  const cards = useRef<Record<number, HTMLElement | null>>({});
  const lastActive = useRef(-1);
  const storeKey = `andaaz:done:${jobId}`;
  const ingStoreKey = `andaaz:ing:${jobId}`;

  useEffect(() => {
    getRecipe(jobId)
      .then((r) => {
        setRecipe(r);
        setOriginalRecipe(r);
        setUiLang(r.detected_language || "en");
        setDuration(r.duration_sec);
      })
      .catch((e) => setError((e as Error).message));
  }, [jobId]);

  useEffect(() => {
    try {
      const raw = localStorage.getItem(storeKey);
      if (raw) setDone(new Set(JSON.parse(raw)));
      const rawIng = localStorage.getItem(ingStoreKey);
      if (rawIng) setCheckedIng(new Set(JSON.parse(rawIng)));
    } catch {}
  }, [storeKey, ingStoreKey]);

  const toggle = useCallback(
    (n: number) =>
      setDone((prev) => {
        const next = new Set(prev);
        next.has(n) ? next.delete(n) : next.add(n);
        try {
          localStorage.setItem(storeKey, JSON.stringify([...next]));
        } catch {}
        return next;
      }),
    [storeKey]
  );

  const toggleIng = (idx: number) =>
    setCheckedIng((prev) => {
      const next = new Set(prev);
      next.has(idx) ? next.delete(idx) : next.add(idx);
      try {
        localStorage.setItem(ingStoreKey, JSON.stringify([...next]));
      } catch {}
      return next;
    });

  const steps = recipe?.steps ?? [];
  const visibleSteps = useMemo(
    () => (filter === "all" ? steps : steps.filter((s) => s.confidence === filter)),
    [steps, filter]
  );
  const highCount = useMemo(() => steps.filter((s) => s.confidence === "high").length, [steps]);
  const estCount = steps.length - highCount;

  const activeStep = useMemo(() => {
    let a = -1;
    steps.forEach((s, i) => {
      if (s.timestamp_sec <= current + 0.4) a = i;
    });
    return a;
  }, [steps, current]);

  // follow the video/audio: scroll the active card into view when it changes
  useEffect(() => {
    if (!follow || cook || activeStep < 0 || activeStep === lastActive.current) return;
    lastActive.current = activeStep;
    if (mediaRef.current && !mediaRef.current.paused) {
      cards.current[steps[activeStep].step_number]?.scrollIntoView({ behavior: "smooth", block: "center" });
    }
  }, [activeStep, follow, cook, steps]);

  const seek = useCallback((sec: number) => {
    const m = mediaRef.current;
    if (!m) return;
    m.currentTime = Math.max(0, sec);
    m.play().catch(() => {});
  }, []);

  const handleTranslate = async (langCode: string) => {
    setUiLang(langCode);
    setTranslateErr(null);
    if (!recipe) return;
    if (langCode === "en" && originalRecipe && (originalRecipe.detected_language || "en") === "en") {
      setRecipe(originalRecipe);
      return;
    }
    setTranslating(true);
    try {
      const translated = await translateRecipe(jobId, langCode);
      setRecipe(translated);
    } catch (e) {
      setTranslateErr((e as Error).message || "Translation failed");
    } finally {
      setTranslating(false);
    }
  };

  // cook mode: read aloud on step change
  useEffect(() => {
    if (cook && handsFree && steps[cookIdx]) speak(stepText(steps[cookIdx], scale));
    if (!cook) stopSpeaking();
    return () => stopSpeaking();
  }, [cook, handsFree, cookIdx, steps, scale]);

  // cook mode keyboard navigation
  useEffect(() => {
    if (!cook) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setCook(false);
      else if (e.key === "ArrowRight") setCookIdx((i) => Math.min(steps.length - 1, i + 1));
      else if (e.key === "ArrowLeft") setCookIdx((i) => Math.max(0, i - 1));
      else if (e.key === "r" && steps[cookIdx]) speak(stepText(steps[cookIdx], scale));
      else if (e.key === " ") {
        e.preventDefault();
        if (steps[cookIdx]) {
          toggle(steps[cookIdx].step_number);
          if (cookIdx < steps.length - 1) setCookIdx((i) => i + 1);
          else setCook(false);
        }
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [cook, cookIdx, steps, scale, toggle]);

  if (error)
    return (
      <div className="mx-auto max-w-xl p-10 text-center">
        <p className="font-serif text-2xl font-bold">Couldn&apos;t load this recipe</p>
        <p className="mt-2 text-charcoal-soft">{error}</p>
        <Link href="/" className="btn btn-primary mt-5">
          Back home
        </Link>
      </div>
    );
  if (!recipe)
    return (
      <div className="grid min-h-[50vh] place-items-center text-charcoal-soft">
        <Loader2 className="animate-spin" />
      </div>
    );

  const isAudio = recipe.media_type === "audio";
  const progress = steps.length > 0 ? Math.round((done.size / steps.length) * 100) : 0;
  const cs = steps[cookIdx];
  const transcriptLines = recipe.transcript ?? [];

  return (
    <main className="mx-auto max-w-7xl px-4 py-6 sm:px-5">
      <div className="no-print mb-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <Link href="/" className="mb-1 inline-flex items-center gap-1 text-sm text-charcoal-soft hover:text-terracotta">
            <ArrowLeft size={14} /> New recording / upload
          </Link>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {/* Language switcher + instant translate button */}
          <div className="flex items-center gap-1 rounded-full border border-charcoal/15 bg-white/90 px-2.5 py-1 shadow-sm">
            <Globe size={14} className="text-terracotta" />
            <select
              value={uiLang}
              onChange={(e) => handleTranslate(e.target.value)}
              disabled={translating}
              aria-label="Output language"
              className="bg-transparent pr-1 text-xs font-semibold text-charcoal focus:outline-none"
            >
              {TRANSLATE_LANGS.map((l) => (
                <option key={l.code} value={l.code}>
                  {l.label}
                </option>
              ))}
            </select>
            <button
              type="button"
              disabled={translating}
              onClick={() => handleTranslate(uiLang)}
              className="rounded-full bg-terracotta-light px-2.5 py-1 text-[11px] font-bold text-terracotta-dark transition hover:bg-terracotta hover:text-white disabled:opacity-50"
            >
              {translating ? "Translating…" : "Translate"}
            </button>
          </div>
          <button
            className="btn btn-primary"
            onClick={() => {
              setCookIdx(Math.max(0, activeStep));
              setCook(true);
            }}
          >
            <ChefHat size={16} /> Cook mode
          </button>
          <button className="btn btn-ghost" onClick={() => setShare(true)}>
            <Share2 size={16} /> Share card
          </button>
          <button
            className="btn btn-ghost"
            onClick={() => {
              if (!editing) {
                setDraftTitle(recipe.title);
                setDraftSteps(recipe.steps);
              }
              setEditing((v) => !v);
            }}
          >
            <Pencil size={15} /> {editing ? "Cancel edit" : "Edit recipe"}
          </button>
          {editing && (
            <button
              className="btn btn-primary"
              disabled={saving}
              onClick={async () => {
                setSaving(true);
                try {
                  const updated = await updateRecipe(jobId, {
                    title: draftTitle,
                    steps: draftSteps.map((s) => ({
                      step_number: s.step_number,
                      title: s.title,
                      interpreted_quantity: s.interpreted_quantity,
                      visual_checkpoint: s.visual_checkpoint,
                      dadi_tip: s.dadi_tip ?? "",
                    })),
                  });
                  onTranslated(updated);
                  setEditing(false);
                } finally {
                  setSaving(false);
                }
              }}
            >
              <Save size={15} /> {saving ? "Saving…" : "Save changes"}
            </button>
          )}
        </div>
      </div>

      {translateErr && (
        <p className="no-print mb-3 rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
          {translateErr}
        </p>
      )}

      {editing && (
        <div className="no-print mb-6 space-y-4 rounded-2xl border border-terracotta/30 bg-white p-5 shadow-sm">
          <div>
            <label className="mb-1 block text-xs font-bold uppercase tracking-wider text-charcoal-soft">
              Recipe Title
            </label>
            <input
              type="text"
              value={draftTitle}
              onChange={(e) => setDraftTitle(e.target.value)}
              className="w-full rounded-xl border border-charcoal/15 bg-cream/50 px-3.5 py-2 font-serif text-lg font-bold text-charcoal outline-none focus:border-terracotta"
            />
          </div>
          <div className="space-y-3">
            {draftSteps.map((st, idx) => (
              <div key={st.step_number} className="space-y-2 rounded-xl border border-charcoal/10 bg-cream/40 p-3.5">
                <p className="text-xs font-bold uppercase tracking-wider text-terracotta-dark">
                  Step {st.step_number}
                </p>
                <input
                  type="text"
                  value={st.title}
                  onChange={(e) =>
                    setDraftSteps((prev) =>
                      prev.map((x, i) => (i === idx ? { ...x, title: e.target.value } : x)),
                    )
                  }
                  placeholder="Step title"
                  className="w-full rounded-lg border border-charcoal/15 bg-white px-3 py-1.5 text-sm font-semibold text-charcoal outline-none focus:border-terracotta"
                />
                <input
                  type="text"
                  value={st.interpreted_quantity}
                  onChange={(e) =>
                    setDraftSteps((prev) =>
                      prev.map((x, i) => (i === idx ? { ...x, interpreted_quantity: e.target.value } : x)),
                    )
                  }
                  placeholder="Quantity / duration"
                  className="w-full rounded-lg border border-charcoal/15 bg-white px-3 py-1.5 text-sm text-charcoal outline-none focus:border-terracotta"
                />
                <textarea
                  rows={2}
                  value={st.visual_checkpoint}
                  onChange={(e) =>
                    setDraftSteps((prev) =>
                      prev.map((x, i) => (i === idx ? { ...x, visual_checkpoint: e.target.value } : x)),
                    )
                  }
                  placeholder="Visual checkpoint (what to look for)"
                  className="w-full rounded-lg border border-charcoal/15 bg-white px-3 py-1.5 text-sm text-charcoal outline-none focus:border-terracotta"
                />
                <input
                  type="text"
                  value={st.dadi_tip ?? ""}
                  onChange={(e) =>
                    setDraftSteps((prev) =>
                      prev.map((x, i) => (i === idx ? { ...x, dadi_tip: e.target.value } : x)),
                    )
                  }
                  placeholder="Cooking tip (optional)"
                  className="w-full rounded-lg border border-charcoal/15 bg-white px-3 py-1.5 text-sm text-charcoal outline-none focus:border-terracotta"
                />
              </div>
            ))}
          </div>
        </div>
      )}

      <RecipeHeader
        recipe={recipe}
        steps={steps}
        doneCount={done.size}
        servingsLabel={recipe.servings ? scaleQuantity(recipe.servings, scale) : ""}
      />

      {recipe.trace && (
        <div className="mb-5">
        </div>
      )}

      {/* Utility bar: Batch scaler + confidence filter */}
      <div className="no-print mb-5 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-charcoal/10 bg-white/90 px-4 py-3 shadow-sm">
        <div className="flex flex-wrap items-center gap-2">
          <span className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wide text-charcoal-soft">
            <Scale size={14} className="text-terracotta" /> Scale batch
          </span>
          <div className="flex rounded-full border border-charcoal/15 bg-sand p-0.5 text-xs font-bold">
            {SCALES.map((s) => (
              <button
                key={s}
                type="button"
                onClick={() => setScale(s)}
                className={`rounded-full px-3 py-1 transition ${
                  scale === s ? "bg-terracotta text-white shadow-sm" : "text-charcoal-soft hover:text-charcoal"
                }`}
              >
                {s}×
              </button>
            ))}
          </div>
          {scale !== 1 && (
            <span className="text-[11px] text-amber-800">
              Visual end-state stays your guide — cooking times don&apos;t scale linearly.
            </span>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-1.5 text-xs font-semibold">
          {(
            [
              ["all", `All (${steps.length})`],
              ["high", `High confidence (${highCount})`],
              ["visual_estimate", `Visual estimate (${estCount})`],
            ] as const
          ).map(([key, label]) => (
            <button
              key={key}
              type="button"
              onClick={() => setFilter(key)}
              className={`rounded-full border px-3 py-1 transition ${
                filter === key
                  ? "border-charcoal bg-charcoal text-white"
                  : "border-charcoal/15 bg-white text-charcoal-soft hover:border-terracotta hover:text-charcoal"
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1.05fr)_minmax(0,1fr)]">
        {/* LEFT: sticky video or audio studio player + synchronized transcript */}
        <div className="no-print space-y-4 lg:sticky lg:top-20 lg:self-start">
          <div className="overflow-hidden rounded-2xl bg-charcoal shadow-lg">
            {videoErr ? (
              <div className="grid aspect-video place-items-center p-6 text-center text-sm text-cream">
                Media link expired or unavailable. Re-run processing to refresh it.
              </div>
            ) : isAudio ? (
              <div className="space-y-4 p-6 text-cream">
                <div className="flex items-center gap-3">
                  <span className="grid h-12 w-12 place-items-center rounded-2xl bg-terracotta text-white">
                    <Mic size={22} />
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="font-mono text-[11px] uppercase tracking-wider text-terracotta-light">
                      Audio Recording · {recipe.detected_language || "multilingual"}
                    </p>
                    <p className="truncate font-serif text-lg font-bold">
                      {activeStep >= 0 && steps[activeStep] ? steps[activeStep].title : recipe.title}
                    </p>
                  </div>
                </div>
                <audio
                  ref={(el) => {
                    mediaRef.current = el;
                  }}
                  src={recipe.video_url}
                  controls
                  preload="metadata"
                  className="w-full"
                  onTimeUpdate={(e) => setCurrent(e.currentTarget.currentTime)}
                  onLoadedMetadata={(e) =>
                    Number.isFinite(e.currentTarget.duration) && e.currentTarget.duration > 0 && setDuration(e.currentTarget.duration)
                  }
                  onError={() => setVideoErr(true)}
                />
              </div>
            ) : (
              <video
                ref={(el) => {
                  mediaRef.current = el;
                }}
                src={recipe.video_url}
                controls
                playsInline
                preload="metadata"
                className="aspect-video w-full"
                onTimeUpdate={(e) => setCurrent(e.currentTarget.currentTime)}
                onLoadedMetadata={(e) =>
                  Number.isFinite(e.currentTarget.duration) && e.currentTarget.duration > 0 && setDuration(e.currentTarget.duration)
                }
                onError={() => setVideoErr(true)}
              />
            )}
          </div>

          <Timeline
            steps={steps}
            duration={duration || recipe.duration_sec}
            current={current}
            activeStep={activeStep}
            done={done}
            onSeek={seek}
          />

          <label className="flex items-center gap-2 text-sm text-charcoal-soft">
            <input type="checkbox" checked={follow} onChange={(e) => setFollow(e.target.checked)} className="accent-terracotta" />
            Auto-scroll steps while playing
          </label>

          {/* Synchronized spoken transcript */}
          {transcriptLines.length > 0 && (
            <div className="rounded-2xl border border-charcoal/10 bg-white p-4 shadow-sm">
              <button
                type="button"
                onClick={() => setShowTranscript((v) => !v)}
                className="flex w-full items-center justify-between text-left"
              >
                <span className="flex items-center gap-2 font-serif text-base font-bold">
                  <FileText size={16} className="text-terracotta" /> Parsed Speech Transcript ({transcriptLines.length} lines)
                </span>
                <span className="text-xs font-semibold text-terracotta">{showTranscript ? "Hide" : "Show"}</span>
              </button>
              {showTranscript && (
                <ul className="mt-3 max-h-64 space-y-1.5 overflow-y-auto pr-1 text-sm">
                  {transcriptLines.map((ln, idx) => {
                    const isNow = current >= ln.start - 0.3 && current <= ln.end + 0.8;
                    return (
                      <li key={idx}>
                        <button
                          type="button"
                          onClick={() => seek(ln.start)}
                          className={`flex w-full items-start gap-2 rounded-xl px-2.5 py-1.5 text-left transition ${
                            isNow ? "bg-terracotta-light/60 font-medium text-charcoal" : "hover:bg-sand/70 text-charcoal-soft"
                          }`}
                        >
                          <span className="mt-0.5 shrink-0 font-mono text-[11px] font-bold text-terracotta">
                            {ln.label}
                          </span>
                          <span className="text-charcoal">{ln.text}</span>
                        </button>
                      </li>
                    );
                  })}
                </ul>
              )}
            </div>
          )}
        </div>

        {/* RIGHT: ingredients + step cards */}
        <div className="space-y-4">
          {recipe.ingredients?.length > 0 && (
            <details className="rounded-2xl border border-charcoal/10 bg-white p-5 shadow-sm" open>
              <summary className="flex cursor-pointer items-center gap-2 font-serif text-xl font-bold">
                <ShoppingBasket size={18} className="text-terracotta" />
                What you&apos;ll need{scale !== 1 ? ` (${scale}×)` : ""}
                <span className="ml-auto font-sans text-sm font-normal text-charcoal-soft">
                  {checkedIng.size}/{recipe.ingredients.length} ready
                </span>
              </summary>
              <ul className="mt-3 divide-y divide-charcoal/10">
                {recipe.ingredients.map((g, i) => {
                  const checked = checkedIng.has(i);
                  return (
                    <li key={i} className="py-2">
                      <button
                        type="button"
                        onClick={() => toggleIng(i)}
                        className="flex w-full items-start gap-2.5 text-left"
                      >
                        <span
                          className={`mt-0.5 grid h-5 w-5 shrink-0 place-items-center rounded border transition ${
                            checked ? "border-sage bg-sage text-white" : "border-charcoal/25 hover:border-terracotta"
                          }`}
                        >
                          {checked && <Check size={12} />}
                        </span>
                        <span className={checked ? "opacity-55 line-through" : ""}>
                          <span className="font-semibold">{g.item}</span>
                          {g.quantity && (
                            <span className="ml-2 font-medium text-terracotta-dark">
                              {scaleQuantity(g.quantity, scale)}
                            </span>
                          )}
                          {g.note && (
                            <span className="block text-xs text-charcoal-soft">{scaleQuantity(g.note, scale)}</span>
                          )}
                        </span>
                      </button>
                    </li>
                  );
                })}
              </ul>
            </details>
          )}

          {visibleSteps.length === 0 ? (
            <p className="rounded-2xl border border-charcoal/10 bg-white p-6 text-center text-sm text-charcoal-soft">
              No steps match this filter.
            </p>
          ) : (
            visibleSteps.map((s) => {
              const originalIndex = steps.findIndex((x) => x.step_number === s.step_number);
              return (
                <StepCard
                  key={s.step_number}
                  ref={(el) => {
                    cards.current[s.step_number] = el;
                  }}
                  step={s}
                  scale={scale}
                  active={originalIndex === activeStep}
                  done={done.has(s.step_number)}
                  onToggle={() => toggle(s.step_number)}
                  onSeek={() => seek(s.timestamp_sec)}
                  onOpenFrame={() => setLightbox(s)}
                  onSpeak={() => speak(stepText(s, scale))}
                />
              );
            })
          )}
        </div>
      </div>

      {lightbox && (
        <FrameLightbox step={lightbox} onClose={() => setLightbox(null)} onSeek={() => seek(lightbox.timestamp_sec)} />
      )}
      {share && <ShareCard recipe={recipe} onClose={() => setShare(false)} />}

      {/* Hands-free cook mode */}
      {cook && cs && (
        <div className="no-print fixed inset-0 z-40 flex flex-col bg-cream">
          <div className="flex items-center justify-between border-b border-charcoal/10 p-4">
            <div>
              <p className="font-semibold text-terracotta">
                Cook mode · step {cs.step_number} of {steps.length}
                {scale !== 1 ? ` · ${scale}× batch` : ""}
              </p>
              <p className="hidden text-xs text-charcoal-soft sm:block">
                Keys: <kbd className="rounded bg-sand px-1">←</kbd>/<kbd className="rounded bg-sand px-1">→</kbd> step ·{" "}
                <kbd className="rounded bg-sand px-1">Space</kbd> done &amp; next · <kbd className="rounded bg-sand px-1">R</kbd> repeat ·{" "}
                <kbd className="rounded bg-sand px-1">Esc</kbd> exit
              </p>
            </div>
            <div className="flex gap-2">
              <button className="btn btn-ghost" onClick={() => setHandsFree((h) => !h)} aria-pressed={handsFree}>
                {handsFree ? <Volume2 size={16} /> : <VolumeX size={16} />} {handsFree ? "Reading aloud" : "Muted"}
              </button>
              <button className="btn btn-ghost !px-3" onClick={() => setCook(false)} aria-label="Exit cook mode">
                <X size={16} />
              </button>
            </div>
          </div>
          <div className="mx-auto flex w-full max-w-3xl flex-1 flex-col justify-start gap-5 overflow-y-auto p-6">
            {cs.frame_url && (
              // eslint-disable-next-line @next/next/no-img-element
              <img src={cs.frame_url} alt="" className="max-h-[34vh] w-full shrink-0 rounded-2xl object-cover shadow-md" />
            )}
            <div className="flex flex-wrap items-center gap-3">
              <h2 className="font-serif text-3xl font-bold sm:text-4xl">{cs.title}</h2>
              <StepTimer text={cs.interpreted_quantity} compact />
            </div>
            <p className="text-xl">
              <b>Use:</b> {scaleQuantity(cs.interpreted_quantity, scale)}
            </p>
            <p className="text-xl">
              <b>Look for:</b> {cs.visual_checkpoint}
            </p>
            {cs.dadi_tip && <p className="rounded-xl bg-terracotta-light/60 p-3.5 text-lg">Dadi&apos;s tip: {cs.dadi_tip}</p>}
          </div>
          <div className="flex items-center justify-between gap-3 border-t border-charcoal/10 p-4">
            <button
              className="btn btn-ghost !px-6 !py-4 text-base"
              disabled={cookIdx === 0}
              onClick={() => setCookIdx((i) => i - 1)}
            >
              <ChevronLeft /> Back
            </button>
            <button className="btn btn-ghost" onClick={() => speak(stepText(cs, scale))}>
              <Volume2 size={16} /> Repeat
            </button>
            <button
              className="btn btn-primary !px-6 !py-4 text-base"
              onClick={() => {
                toggle(cs.step_number);
                if (cookIdx < steps.length - 1) setCookIdx((i) => i + 1);
                else setCook(false);
              }}
            >
              {cookIdx < steps.length - 1 ? "Done, next" : "Finish"} <ChevronRight />
            </button>
          </div>
        </div>
      )}
    </main>
  );
}
