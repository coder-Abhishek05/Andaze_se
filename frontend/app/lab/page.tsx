import Link from "next/link";
import { ArrowLeft, FlaskConical } from "lucide-react";
import CueLab from "@/components/CueLab";

export default function LabPage() {
  return (
    <main className="mx-auto max-w-5xl px-5 py-8 sm:py-10">
      <Link href="/" className="mb-3 inline-flex items-center gap-1 text-sm text-charcoal-soft hover:text-terracotta">
        <ArrowLeft size={14} /> Back to home
      </Link>
      <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="badge mb-2 bg-terracotta-light text-terracotta-dark">
            <FlaskConical size={12} /> Interactive engine inspector
          </p>
          <h1 className="font-serif text-3xl font-bold sm:text-4xl">Live Hinglish Cue Lab</h1>
          <p className="mt-1 max-w-2xl text-charcoal-soft">
            Watch how Andaaz Se catches vague Roman Hinglish &amp; Devanagari cues, scores them, and spreads checkpoints across
            an entire cooking video so steps never pile up in the opening minutes.
          </p>
        </div>
      </div>
      <CueLab />
    </main>
  );
}
