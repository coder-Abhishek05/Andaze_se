# Round 2 — 20 Dec 2026

## 1. Transcription & mixed-script gibberish
- `app/local_asr.py`: Whisper model default `base` → `small`; `task="translate"` so output
  is English; `ur`/`pa`/`fa` remapped to `hi` (Hindi/Urdu confusion is what produced Arabic
  script); if an auto pass still drifts it is re-run pinned to Hindi, once; `beam_size=5`.
- `app/quality.py` (new): sanitizer + gate. Strips Arabic/Urdu, Cyrillic, CJK, Thai, Hebrew,
  Tamil/Telugu/Bengali tokens; collapses stutter runs; rejects a line if it has foreign
  script, repeats a token 3×, scores <30% recognisable words, or is >45% unpronounceable.
- `app/cues.py`: the gate runs **before** step building, title inference and ingredient
  parsing, so garbage can neither become a step nor name the dish.
- Default capture language is now **Hindi / Hinglish**, not "Auto-detect ANY language"
  (auto is still available, labelled "less accurate"). Duplicate entries in the language
  list removed.
- Dish title: specific multi-word dishes now beat repeated generic words
  ("butter chicken" ×1 used to lose to "chicken" ×6). Returns **Butter Chicken**.
- `app/steps.py` (new): step titles, fallback quantities and visual checkpoints are all
  derived from the spoken sentence via a cooking-action table, with stated doneness cues
  overriding. "Step 3: Why paar paar" and the two hard-coded strings are gone:
    "ab ismein thoda sa ghee daalo… jab tak rang badal na jaaye"
      → **Roast until fragrant** · "Keep it moving on medium flame"
      · "The colour has shifted a clear shade darker than when you started."

## 2. Hero
Headline and subheadline replaced with your exact copy. The before/after card is now a
single-line example pill: *"thoda sa ghee" → ~2 tbsp ghee · 00:38 · glossy sheen, no pooling*.

## 3. Recipe player
- **Transcript collapsed by default** behind its existing toggle.
- **`components/RecipeHeader.tsx` (new)**: prominent card with dish name, hands-on time,
  servings, step count, spoken language, and the progress bar. Time is summed from timings
  the cook actually stated; when none were stated it shows the clip length and says so,
  rather than inventing a number. The ingredients checklist stays at the top of the right
  column.
- **Step cards rebuilt**: English title + timestamp badge; **quantity badge** as the
  headline answer; confidence chip; "Look for:" line; tip in muted text; thumbnail with
  **"Compare 3 frames" below the image, no longer covering it**; the spoken quote is
  collapsed under a small muted "What she said" toggle — and is suppressed entirely if the
  quote still contains foreign script or stutter.
- **`components/Timeline.tsx` rewritten**: pills are nudged apart when timestamps cluster,
  so 4 and 5 can no longer hide behind 3 and 6. True positions stay marked as ticks on the
  bar so the nudge never misleads. Bar is now keyboard-focusable with ARIA values.

## 4. AWS readiness
`BEDROCK_MODEL_ID` flows config → agent → trace → `/api/health` (default
`in.anthropic.claude-sonnet-5`). The black "LOCAL AI ENGINE" pill is now a quiet outlined
"Offline mode"; the trace badge reads "Offline engine".

## Verified
`next build` clean. 0 page errors and 0 HTTP ≥400 across `/`, `/recipe/[id]`, `/lab`.
Backend modules import; title, quantity, ingredient, gibberish and step-derivation tests pass.

## Still outstanding (not code)
- The bundled sample video is still the cartoon placeholder — replace `frontend/public/sample/*`.
- The live AWS path has never been run. `python backend/scripts/check_aws.py` will say what's missing.
- `small` is ~2–3× slower than `base` on CPU. `WHISPER_MODEL=base` in `backend/.env` reverts it,
  at the cost of some garbling returning.
