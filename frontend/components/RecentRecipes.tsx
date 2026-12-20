"use client";

import { useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import Link from "next/link";
import { ArrowRight, BookOpen, ChevronRight, Clock, ListChecks, UtensilsCrossed } from "lucide-react";
import { listJobs } from "@/lib/api";
import type { JobSummary } from "@/lib/types";

export default function RecentRecipes() {
  const [jobs, setJobs] = useState<JobSummary[]>([]);
  const [showAll, setShowAll] = useState(false);
  const searchParams = useSearchParams();
  const q = (searchParams.get("q") || "").trim().toLowerCase();

  useEffect(() => {
    listJobs(12).then((list) => setJobs(list.filter((j) => j.status === "COMPLETED" && j.title)));
  }, []);

  const filtered = q ? jobs.filter((j) => (j.title || "").toLowerCase().includes(q)) : jobs;
  const visible = showAll || q ? filtered : filtered.slice(0, 3);

  return (
    <section id="recent-recipes" className="scroll-mt-24 space-y-4">
      <div className="flex items-center justify-between gap-4">
        <h2 className="flex items-center gap-2.5 font-serif text-2xl font-bold text-charcoal">
          <span className="grid h-8 w-8 place-items-center rounded-lg bg-terracotta-light/70 text-terracotta-dark">
            <BookOpen size={17} />
          </span>
          My Recipes
        </h2>
        {jobs.length > 3 && (
          <button
            type="button"
            onClick={() => setShowAll((v) => !v)}
            className="inline-flex items-center gap-1 text-sm font-semibold text-terracotta-dark transition hover:text-terracotta"
          >
            {showAll ? "Show less" : "View All"} <ArrowRight size={14} />
          </button>
        )}
      </div>

      {filtered.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-charcoal/15 bg-white/80 p-8 text-center shadow-sm">
          <UtensilsCrossed size={28} className="mx-auto mb-2 text-terracotta" />
          <p className="font-serif text-lg font-bold text-charcoal">
            {q ? `No recipes matching "${q}"` : "No saved recipes yet"}
          </p>
          <p className="mt-1 text-sm text-charcoal-soft">
            {q ? "Try a different recipe name." : "Upload or record your first cooking video above to see your recipes here."}
          </p>
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {visible.map((j) => (
            <Link
              key={j.job_id}
              href={`/recipe/${j.job_id}`}
              className="group flex flex-col justify-between overflow-hidden rounded-2xl border border-charcoal/10 bg-white shadow-sm transition hover:-translate-y-0.5 hover:border-terracotta/50 hover:shadow-md"
            >
              <div className="relative h-32 w-full overflow-hidden bg-sand">
                <img
                  src={
                    (j as JobSummary & { thumbnail_url?: string | null }).thumbnail_url ||
                    `https://loremflickr.com/600/400/${encodeURIComponent(
                      (j.title || "indian food")
                        .replace(/\([^)]*\)/g, "")
                        .replace(/\b[\w']+['’]s\b/gi, "")
                        .replace(/\bby\s+[\w\s]+$/i, "")
                        .replace(/\s+/g, " ")
                        .trim() || "indian food"
                    )},food`
                  }
                  alt={j.title || "Recipe"}
                  onError={(e) => {
                    e.currentTarget.src = "/images/default-recipe.jpg";
                  }}
                  className="h-full w-full object-cover transition duration-300 group-hover:scale-105"
                />
                <span className="absolute bottom-2.5 left-3 rounded-full bg-white/90 px-2.5 py-0.5 text-[11px] font-semibold text-sage shadow-sm">
                  Ready
                </span>
              </div>

              <div className="flex items-center justify-between gap-2 p-4">
                <div className="min-w-0">
                  <p className="truncate font-serif text-base font-bold text-charcoal group-hover:text-terracotta-dark">
                    {j.title}
                  </p>
                  <p className="mt-1 flex items-center gap-3 text-xs text-charcoal-soft">
                    <span className="inline-flex items-center gap-1">
                      <ListChecks size={12} className="text-terracotta" /> {j.steps} steps
                    </span>
                    <span className="inline-flex items-center gap-1">
                      <Clock size={12} className="text-terracotta" /> ~{Math.max(5, j.steps * 3)} min
                    </span>
                  </p>
                </div>
                <span className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-sand text-charcoal-soft transition group-hover:bg-terracotta group-hover:text-white">
                  <ChevronRight size={16} />
                </span>
              </div>
            </Link>
          ))}

          {/* Explore more card */}
          {!showAll && (
            <button
              type="button"
              onClick={() => setShowAll(true)}
              className="flex flex-col justify-center rounded-2xl border border-charcoal/10 bg-gradient-to-br from-sand/80 to-terracotta-light/30 p-5 text-left transition hover:border-terracotta/40"
            >
              <span className="mb-2 grid h-9 w-9 place-items-center rounded-xl bg-white text-terracotta shadow-sm">
                <UtensilsCrossed size={18} />
              </span>
              <p className="font-serif text-base font-bold text-charcoal">Explore more recipes!</p>
              <p className="mt-1 text-xs leading-relaxed text-charcoal-soft">
                View all available recipes in your collection.
              </p>
            </button>
          )}
        </div>
      )}
    </section>
  );
}
