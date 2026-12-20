import Link from "next/link";
import { ArrowRight, ChefHat, Clock, Eye, Heart, Mic } from "lucide-react";

export default function AboutPage() {
  return (
    <main className="mx-auto max-w-4xl space-y-10 px-4 py-10 sm:px-6 lg:py-14">
      <section className="space-y-4">
        <span className="inline-flex items-center gap-2 rounded-full bg-terracotta-light/60 px-3.5 py-1 text-xs font-semibold text-terracotta-dark">
          <ChefHat size={14} /> Our Goal &amp; Vision
        </span>
        <h1 className="font-serif text-4xl font-bold leading-tight text-charcoal sm:text-5xl">
          Preserving home cooking{" "}
          <span className="italic text-terracotta-dark">andaaz</span>, one video at a time.
        </h1>
        <p className="text-base leading-relaxed text-charcoal-soft sm:text-lg">
          Indian home cooking isn&apos;t taught with measuring spoons—it&apos;s passed down through intuition.
          When someone records a family recipe, they say things like{" "}
          <em className="font-serif text-charcoal">&ldquo;thoda sa ghee daal do&rdquo;</em> or{" "}
          <em className="font-serif text-charcoal">&ldquo;jab tak rang badal jaaye&rdquo;</em>.
          A plain text transcript loses the most important part: what the pan actually looked like at that exact second.
        </p>
      </section>

      <section className="grid gap-5 sm:grid-cols-3">
        <div className="rounded-2xl border border-charcoal/10 bg-white p-5 shadow-sm">
          <Mic size={20} className="mb-3 text-terracotta-dark" />
          <h2 className="font-serif text-lg font-bold text-charcoal">Listen in any language</h2>
          <p className="mt-1.5 text-sm leading-relaxed text-charcoal-soft">
            Understands natural Hindi, Hinglish, and English home-cooking commentary without forcing rigid scripts.
          </p>
        </div>
        <div className="rounded-2xl border border-charcoal/10 bg-white p-5 shadow-sm">
          <Eye size={20} className="mb-3 text-terracotta-dark" />
          <h2 className="font-serif text-lg font-bold text-charcoal">Visual checkpoints</h2>
          <p className="mt-1.5 text-sm leading-relaxed text-charcoal-soft">
            Captures key video frames at every vague cue so first-time cooks can see the exact colour, texture, and sheen.
          </p>
        </div>
        <div className="rounded-2xl border border-charcoal/10 bg-white p-5 shadow-sm">
          <Clock size={20} className="mb-3 text-terracotta-dark" />
          <h2 className="font-serif text-lg font-bold text-charcoal">Hands-free Cook Mode</h2>
          <p className="mt-1.5 text-sm leading-relaxed text-charcoal-soft">
            Built-in timers, voice read-aloud, and distraction-free step cards designed for real kitchens.
          </p>
        </div>
      </section>

      <section className="flex flex-wrap items-center justify-between gap-4 rounded-3xl border border-charcoal/10 bg-gradient-to-r from-sand/80 to-terracotta-light/40 p-6 sm:p-8">
        <div className="space-y-1">
          <p className="flex items-center gap-1.5 font-serif text-xl font-bold text-charcoal">
            <Heart size={18} className="text-terracotta-dark" /> Ready to preserve a family recipe?
          </p>
          <p className="text-sm text-charcoal-soft">
            Upload or record a cooking video and get a step-by-step guide in minutes.
          </p>
        </div>
        <Link
          href="/"
          className="inline-flex items-center gap-2 rounded-full bg-terracotta-dark px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-terracotta"
        >
          Try Andaaz Se <ArrowRight size={15} />
        </Link>
      </section>
    </main>
  );
}
