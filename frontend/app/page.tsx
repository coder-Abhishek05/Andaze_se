import { Suspense } from "react";
import { Clock, Eye, Film } from "lucide-react";
import RecentRecipes from "@/components/RecentRecipes";
import UploadFlow from "@/components/UploadFlow";

const HIGHLIGHTS = [
  { i: Film, label: "Video to Recipe" },
  { i: Clock, label: "Timed Steps" },
  { i: Eye, label: "Visual Checkpoints" },
];

export default function Home() {
  return (
    <main className="mx-auto max-w-7xl space-y-12 px-4 py-8 sm:px-6 lg:py-12">
      {/* HERO SECTION */}
      <section
        className="relative overflow-hidden rounded-3xl border border-charcoal/10 bg-cover bg-center p-6 shadow-sm sm:p-10 lg:p-12"
        style={{ backgroundImage: "url('/images/hero-biryani.jpg')" }}
      >
        <div className="pointer-events-none absolute inset-0 bg-gradient-to-r from-cream/95 via-cream/80 to-cream/25" />
        <div className="relative z-10 grid items-center gap-8 lg:grid-cols-[1.08fr_1fr] lg:gap-12">
          {/* LEFT: Headline + description + 3 highlights */}
          <div className="space-y-6">
            <h1 className="font-serif text-4xl font-bold leading-[1.1] tracking-tight text-charcoal sm:text-5xl lg:text-[3.4rem]">
              Turn any cooking video into a{" "}
              <span className="italic text-terracotta-dark underline decoration-terracotta/50 decoration-2 underline-offset-8">
                step-by-step recipe
              </span>
            </h1>

            <p className="max-w-xl text-base leading-relaxed text-charcoal-soft sm:text-lg">
              Upload or record a cooking video or audio, and get a clear recipe with ingredients, timings, and visual
              steps — in your language.
            </p>

            <div id="how-it-works" className="flex flex-wrap items-center gap-3 pt-2">
              {HIGHLIGHTS.map(({ i: Icon, label }) => (
                <span
                  key={label}
                  className="inline-flex items-center gap-2 rounded-xl border border-charcoal/10 bg-white/90 px-3.5 py-2 text-sm font-medium text-charcoal shadow-sm"
                >
                  <Icon size={16} className="text-terracotta-dark" />
                  {label}
                </span>
              ))}
            </div>
          </div>

          {/* RIGHT: Upload / Record studio */}
          <div id="upload-studio" className="scroll-mt-24">
            <UploadFlow />
          </div>
        </div>
      </section>

      {/* MY RECIPES SECTION */}
      <Suspense fallback={null}>
        <RecentRecipes />
      </Suspense>
    </main>
  );
}
