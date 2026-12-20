import type { Metadata } from "next";
import Link from "next/link";
import { Bell, BookOpen, ChefHat, Home, Info, User } from "lucide-react";
import SearchBar from "@/components/SearchBar";
import "./globals.css";

export const metadata: Metadata = {
  title: "Andaaz Se — From Video to Recipe",
  description:
    "Upload or record any cooking video or audio in any language. Get structured ingredients, timings, and visual checkpoints.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-cream font-sans text-charcoal antialiased">
        <header className="no-print sticky top-0 z-30 border-b border-charcoal/10 bg-cream/90 backdrop-blur-md">
          <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-3 sm:px-6">
            <Link href="/" className="flex items-center gap-2.5">
              <span className="grid h-10 w-10 place-items-center rounded-xl bg-gradient-to-br from-terracotta to-terracotta-dark text-white shadow-sm">
                <ChefHat size={20} />
              </span>
              <span className="leading-tight">
                <span className="block font-serif text-xl font-bold tracking-tight text-charcoal">Andaaz Se</span>
                <span className="hidden text-[11px] font-medium text-charcoal-soft sm:block">From Video to Recipe</span>
              </span>
            </Link>

            <nav className="hidden items-center gap-1.5 md:flex" aria-label="Primary navigation">
              <Link
                href="/"
                className="inline-flex items-center gap-1.5 rounded-full bg-terracotta-dark px-4 py-1.5 text-sm font-semibold text-white shadow-sm transition hover:bg-terracotta"
              >
                <Home size={14} /> Home
              </Link>
              <Link
                href="/#recent-recipes"
                className="inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-sm font-medium text-charcoal-soft transition hover:bg-sand hover:text-charcoal"
              >
                <BookOpen size={14} /> My Recipes
              </Link>
              <Link
                href="/about"
                className="inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-sm font-medium text-charcoal-soft transition hover:bg-sand hover:text-charcoal"
              >
                <Info size={14} /> About
              </Link>
            </nav>

            <div className="flex items-center gap-2 sm:gap-3">
              <SearchBar />
              <button
                type="button"
                aria-label="Notifications"
                className="grid h-9 w-9 place-items-center rounded-full border border-charcoal/10 bg-white text-charcoal-soft transition hover:bg-sand hover:text-charcoal"
              >
                <Bell size={16} />
              </button>
              <button
                type="button"
                aria-label="Profile"
                className="grid h-9 w-9 place-items-center rounded-full border border-terracotta/30 bg-terracotta-light/60 text-terracotta-dark transition hover:bg-terracotta-light"
              >
                <User size={16} />
              </button>
            </div>
          </div>

          {/* Mobile navigation row */}
          <nav className="flex items-center justify-center gap-2 border-t border-charcoal/5 px-4 py-2 md:hidden" aria-label="Mobile navigation">
            <Link href="/" className="inline-flex items-center gap-1 rounded-full bg-terracotta-dark px-3 py-1 text-xs font-semibold text-white">
              <Home size={12} /> Home
            </Link>
            <Link href="/#recent-recipes" className="inline-flex items-center gap-1 rounded-full px-3 py-1 text-xs font-medium text-charcoal-soft hover:bg-sand">
              <BookOpen size={12} /> My Recipes
            </Link>
            <Link href="/about" className="inline-flex items-center gap-1 rounded-full px-3 py-1 text-xs font-medium text-charcoal-soft hover:bg-sand">
              <Info size={12} /> About
            </Link>
          </nav>
        </header>
        {children}
      </body>
    </html>
  );
}
