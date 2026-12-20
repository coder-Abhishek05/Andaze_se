import { API, pollyAvailable } from "./api";

let polly: boolean | null = null;
let audio: HTMLAudioElement | null = null;
let currentUrl: string | null = null;

function detectLang(text: string, fallback: string): string {
  if (/[\u0900-\u097F]/.test(text)) return "hi-IN";
  if (/[\u0B80-\u0BFF]/.test(text)) return "ta-IN";
  if (/[\u0980-\u09FF]/.test(text)) return "bn-IN";
  if (/[\u0C00-\u0C7F]/.test(text)) return "te-IN";
  if (/[\u0A80-\u0AFF]/.test(text)) return "gu-IN";
  if (/[\u0600-\u06FF]/.test(text)) return "ar-SA";
  if (/[\u3040-\u30FF\u4E00-\u9FFF]/.test(text)) return "ja-JP";
  return fallback;
}

export function stopSpeaking() {
  if (typeof window === "undefined") return;
  window.speechSynthesis?.cancel();
  if (audio) {
    audio.pause();
    audio = null;
  }
  if (currentUrl) {
    URL.revokeObjectURL(currentUrl);
    currentUrl = null;
  }
}

/** Hands-free cook mode: Amazon Polly (Kajal neural voice) when AWS is live, else browser TTS. */
export async function speak(text: string, lang = "en-IN") {
  stopSpeaking();
  const resolvedLang = detectLang(text, lang);
  const pollyLang = resolvedLang === "hi-IN" ? "hi-IN" : "en-IN";
  if (polly === null) polly = await pollyAvailable();
  if (polly && (resolvedLang === "en-IN" || resolvedLang === "hi-IN")) {
    try {
      const res = await fetch(`${API}/api/speak`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text, lang: pollyLang }),
      });
      if (res.ok) {
        currentUrl = URL.createObjectURL(await res.blob());
        audio = new Audio(currentUrl);
        audio.onended = () => stopSpeaking();
        await audio.play();
        return;
      }
    } catch {
      /* fall through to browser TTS */
    }
  }
  if (typeof window !== "undefined" && window.speechSynthesis) {
    const u = new SpeechSynthesisUtterance(text);
    u.lang = resolvedLang;
    u.rate = 0.95;
    window.speechSynthesis.speak(u);
  }
}
