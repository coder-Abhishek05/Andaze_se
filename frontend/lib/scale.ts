/** Smart kitchen quantity scaling + cooking-duration parsing.
 *
 * Notice we NEVER scale temperatures or times (a 2x batch doesn't boil twice as hot),
 * matching Andaaz Se's core rule: visual checkpoints stay authoritative.
 */

const UNIT_RX =
  /(~?\s*)(\d+(?:\.\d+)?|\d+\s*\/\s*\d+)(\s*[–-]\s*(\d+(?:\.\d+)?|\d+\s*\/\s*\d+))?\s*(kg|g|grams?|ml|l|litres?|liters?|tbsp|tsp|cups?|pods?|medium|large|small|bowls?|pieces?|cloves?|pinch(?:es)?|handfuls?)\b/gi;

const TIMER_RX = /(\d+)\s*(?:[–-]\s*(\d+))?\s*(minutes?|mins?|seconds?|secs?|hours?|hrs?)\b/i;

function parseNum(raw: string): number {
  const s = raw.trim();
  if (s.includes("/")) {
    const [a, b] = s.split("/").map((x) => parseFloat(x.trim()));
    return b ? a / b : a;
  }
  return parseFloat(s);
}

function fmtNum(n: number): string {
  const rounded = Math.round(n * 100) / 100;
  if (Number.isInteger(rounded)) return String(rounded);
  const abs = Math.abs(rounded - Math.floor(rounded));
  const whole = Math.floor(rounded);
  const fracMap: [number, string][] = [
    [0.25, "¼"],
    [0.33, "⅓"],
    [0.5, "½"],
    [0.67, "⅔"],
    [0.75, "¾"],
  ];
  for (const [val, sym] of fracMap) {
    if (Math.abs(abs - val) < 0.04) {
      return whole > 0 ? `${whole}${sym}` : sym;
    }
  }
  return rounded % 0.1 === 0 ? rounded.toFixed(1) : String(Math.round(rounded * 10) / 10);
}

function normalizeUnit(val: number, unit: string): [number, string] {
  const u = unit.toLowerCase();
  if ((u === "g" || u === "gram" || u === "grams") && val >= 1000) {
    return [val / 1000, "kg"];
  }
  if (u === "ml" && val >= 1000) {
    return [val / 1000, "L"];
  }
  return [val, unit];
}

export function scaleQuantity(text: string, factor: number): string {
  if (!text || factor === 1) return text;
  return text.replace(UNIT_RX, (match, prefix, a, rangePart, b, unit) => {
    const numA = parseNum(a) * factor;
    if (Number.isNaN(numA)) return match;
    if (rangePart && b) {
      const numB = parseNum(b) * factor;
      const [scaledB, outUnit] = normalizeUnit(numB, unit);
      const scaledA = outUnit !== unit && (unit.toLowerCase().startsWith("g") || unit.toLowerCase() === "ml")
        ? numA / 1000
        : numA;
      return `${prefix}${fmtNum(scaledA)}–${fmtNum(scaledB)} ${outUnit}`;
    }
    const [scaledA, outUnit] = normalizeUnit(numA, unit);
    return `${prefix}${fmtNum(scaledA)} ${outUnit}`;
  });
}

export interface ParsedTimer {
  label: string;
  seconds: number;
}

export function parseTimer(text: string): ParsedTimer | null {
  if (!text) return null;
  const m = text.match(TIMER_RX);
  if (!m) return null;
  const lo = parseInt(m[1], 10);
  const hi = m[2] ? parseInt(m[2], 10) : null;
  const unit = m[3].toLowerCase();
  const base = hi ? Math.round((lo + hi) / 2) : lo;
  if (!base || base <= 0) return null;
  if (unit.startsWith("h")) {
    return { label: `${hi ? `${lo}–${hi}` : lo} hr`, seconds: base * 3600 };
  }
  if (unit.startsWith("s")) {
    return { label: `${hi ? `${lo}–${hi}` : lo} sec`, seconds: base };
  }
  return { label: `${hi ? `${lo}–${hi}` : lo} min`, seconds: base * 60 };
}

export function formatCountdown(sec: number): string {
  const s = Math.max(0, Math.floor(sec));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const r = s % 60;
  if (h > 0) return `${h}:${String(m).padStart(2, "0")}:${String(r).padStart(2, "0")}`;
  return `${String(m).padStart(2, "0")}:${String(r).padStart(2, "0")}`;
}

export function playChime() {
  if (typeof window === "undefined") return;
  try {
    const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
    const ctx = new AudioCtx();
    [523.25, 659.25, 783.99].forEach((freq, i) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = "sine";
      osc.frequency.value = freq;
      gain.gain.setValueAtTime(0.001, ctx.currentTime + i * 0.14);
      gain.gain.exponentialRampToValueAtTime(0.18, ctx.currentTime + i * 0.14 + 0.04);
      gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + i * 0.14 + 0.45);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(ctx.currentTime + i * 0.14);
      osc.stop(ctx.currentTime + i * 0.14 + 0.5);
    });
  } catch {
    /* ignore audio errors */
  }
}
