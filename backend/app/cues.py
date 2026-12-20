"""Vague-cue detector for Hindi / Hinglish (Devanagari + Roman) cooking speech.

Two separate jobs, deliberately kept apart:

1. detect_cues()  -- find EVERY spoken phrase that leaves a quantity, a duration
   or a doneness test unstated. On a real 10-minute video this fires 30-60 times.
2. select_cues()  -- pick the handful worth turning into recipe steps, spread
   across the WHOLE runtime. Without this, a 12-minute video yields ten steps
   that all live in the first two minutes, because vague speech is densest when
   the cook is still assembling ingredients.

Each pattern carries a weight. A phrase that hides a *quantity* ("thoda sa ghee")
or a *doneness test* ("jab tak rang badal jaaye") is what this product exists to
solve, so it outranks a filler "halka" or "some".
"""
import re
from dataclasses import dataclass, field

# (weight, label, regex) -- weight 3 = the core problem, 1 = vague but incidental.
CUE_PATTERNS: list[tuple[int, str, str]] = [
    # --- 3: an unstated QUANTITY -------------------------------------------
    (3, "quantity", r"thoda\s*sa|thodi\s*si|thoda\s*aur|thodi\s*aur|\bthoda\b|\bthodi\b"),
    (3, "quantity", r"zara\s*sa|zara\s*si"),
    (3, "quantity", r"chutki\s*bhar|\bchutki\b"),
    (3, "quantity", r"mutthi\s*bhar|muthi\s*bhar"),
    (3, "quantity", r"\bandaaz\b|andaze?\s*se"),
    (3, "quantity", r"swa[ad]d?\s*anusaa?r|namak\s*swa[ad]d?"),
    (3, "quantity", r"\bitna\b|\butna\b|\bjitna\b|\bitni\b|\bjitni\b"),
    (3, "quantity", r"a\s*pinch|a\s*handful|a\s*couple\s*of|to\s*taste|as\s*(?:much|needed)"),
    (3, "quantity", r"थोड़ा\s*सा|थोड़ी\s*सी|थोड़ा|थोड़ी|इतना|इतनी|चुटकी|मुट्ठी\s*भर|स्वाद\s*अनुसार"),
    # --- 3: an unstated DONENESS TEST --------------------------------------
    (3, "doneness", r"jab\s*tak|jab\s*talak"),
    (3, "doneness", r"doob\s*jaaye|dub\s*jaaye"),
    (3, "doneness", r"rang\s*(?:badal|badle|aa\s*jaaye)"),
    (3, "doneness", r"gal\s*jaaye|gal\s*na\s*jaaye|galne"),
    (3, "doneness", r"gaadha|gadha\s*ho|gaadhi"),
    (3, "doneness", r"sookh\s*jaaye|sukh\s*jaaye"),
    (3, "doneness", r"mehek|khushboo|khushbu"),
    (3, "doneness", r"\bubal\b|ubaal|ubalne|boil\s*(?:aa|tak)"),
    (3, "doneness", r"chhod\s*ne?\s*lage|kinare\s*chhod"),
    (3, "doneness", r"enough\s*to|until\s*(?:it|they|the)|till\s*(?:it|they|the)"),
    (3, "doneness", r"जब\s*तक|डूब\s*जाए|रंग\s*बदल|गल\s*जाए|गाढ़ा|सूख\s*जाए|महक|खुशबू|उबाल"),
    # --- 2: TECHNIQUE / HEAT with no stated duration ------------------------
    (2, "technique", r"bhoono|bhuno|bhoonte|bhunte|\bbhun\b|bhunna"),
    (2, "technique", r"dheemi\s*aanch|dhimi\s*aanch|halki\s*aanch|tez\s*aanch|medium\s*(?:flame|aanch)"),
    (2, "technique", r"sunhera|sunehra|golden\s*(?:brown)?"),
    (2, "technique", r"pakao|pakne\s*do|pakaye|chalate\s*rehna|hilate\s*raho"),
    (2, "technique", r"भूनो|भूनें|धीमी\s*आंच|हल्की\s*आंच|पकने\s*दो|सुनहरा"),
    # --- 1: vague, but often incidental ------------------------------------
    (1, "vague", r"halka\s*sa|halki\s*si|\bhalka\b|\bhalki\b"),
    (1, "vague", r"a\s*little|a\s*bit|\bsome\b|\bkam\b|\bzyada\b|roughly|approximately"),
    (1, "vague", r"हल्का|हल्की|कम|ज़्यादा|ज्यादा"),
]
_COMPILED = [(w, lab, re.compile(p, re.IGNORECASE)) for w, lab, p in CUE_PATTERNS]

# A cue sitting next to a named ingredient is far more likely to be a real step
# ("thoda sa GHEE") than a filler aside ("thoda ruko").
# Word boundaries (\b) prevent false matches like "oil" inside "boil".
INGREDIENT_HINT = re.compile(
    r"\b(?:ghee|tel|oil|doodh|milk|chini|sugar|namak|salt|paani|water|aata|atta|maida|flour|gajar|carrot|"
    r"pyaz|pyaaz|onion|tamatar|tomato|adrak|ginger|lehsun|garlic|haldi|turmeric|mirch|chilli|pepper|"
    r"jeera|cumin|dhania|coriander|masala|dahi|curd|yogurt|malai|cream|mawa|khoya|paneer|besan|chawal|rice|"
    r"dal|daal|lentil|elaichi|cardamom|kaju|badaam|nuts|makhan|butter|egg|anda|bread|cheese|pasta|noodles|"
    r"tea|chai|patti|coffee|potato|aloo|chicken|lemon|nimbu|honey|sauce|soy|vinegar|baking)\b|"
    r"घी|तेल|दूध|चीनी|नमक|पानी|गाजर|प्याज|टमाटर|अदरक|लहसुन|हल्दी|मिर्च|जीरा|धनिया|मसाला|दही|मलाई|मावा|पनीर|चावल|दाल|इलायची|काजू|बादाम|मक्खन|चाय|पत्ती|अंडा|आलू",
    re.IGNORECASE,
)

# General multilingual cooking action / explicit quantity / timing patterns so
# recipes in ANY language (even with few Hindi vague cues) parse into steps.
COOKING_ACTION_RX = re.compile(
    r"\b(?:add|mix|stir|pour|heat|boil|simmer|fry|saute|sauté|roast|cook|bake|chop|slice|grate|whisk|"
    r"beat|knead|cover|drain|serve|garnish|temper|melt|toast|steam|crush|grind|blend|marinate|"
    r"daal|daalo|daalna|milao|mila|paka|pakao|chalao|chala|kaat|kato|ubal|bhoon|bhuno|sek|seko|tadka|"
    r"añadir|mezclar|cocinar|hervir|freír|agregar|ajouter|cuire|mélanger|chauffer|verser)\b|"
    r"डाल|मिला|पका|चला|काट|उबाल|भून|गरम|सेक|तड़का",
    re.IGNORECASE,
)

EXPLICIT_MEASURE_RX = re.compile(
    r"((?:\d+(?:\.\d+)?(?:\s*[-/–]\s*\d+(?:\.\d+)?)?|one|two|three|four|five|six|half|quarter|ek|do|teen|aadha)\s*(?:kilo(?:grams?)?|kg|g|grams?|mg|ml|l|liters?|litres?|tbsp|tablespoons?|tsp|teaspoons?|chammach|chamach|cups?|mins?|minutes?|secs?|seconds?|hrs?|hours?|pieces?|cloves?|pinch|drops?))\b",
    re.IGNORECASE,
)


from .quality import clean_sentence, is_gibberish

# Hinglish spoken quantities. Whisper spells the spoon a dozen ways (chammach,
# chammac, chamach), and an adjective usually sits between the number and the unit
# ("ek BADA chammac"), which is why the strict unit regex never fired.
_NUMWORD = {
    "ek": "1", "one": "1", "do": "2", "two": "2", "teen": "3", "three": "3",
    "char": "4", "chaar": "4", "four": "4", "paanch": "5", "panch": "5", "five": "5",
    "aadha": "1/2", "adha": "1/2", "half": "1/2", "dedh": "1.5",
}
_SPOON = r"chammach(?:on)?s?|chammacs?|chamachs?|chamchs?|chammcs?|spoons?|tablespoons?|teaspoons?"
HINGLISH_QTY_RX = re.compile(
    r"\b(ek|do|teen|char|chaar|paanch|panch|aadha|adha|dedh|half|one|two|three|four|five|\d+\s*/\s*\d+|\d+(?:\.\d+)?)\s*(?:a|an|of)?\s*"
    r"(bada|bade|badi|bhari|big|large|heaped|heaping|full|chota|chhota|chote|chhote|choti|chhoti|small|little|level|bhar)?\s*"
    r"(" + _SPOON + r"|tablespoon|tbsp|teaspoon|tsp|cups?|katori|glass|kilo|kg|grams?|g|ml|litres?|liters?|l|pinch|chutki|mutthi)\b",
    re.IGNORECASE,
)
_BIG = {"bada", "bade", "badi", "bhari", "big", "large", "heaped", "heaping", "full"}
_SMALL = {"chota", "chhota", "chote", "chhote", "choti", "chhoti", "small", "little", "level"}


def normalize_quantity(match: re.Match) -> tuple[str, str]:
    """('ek','bada','chammac') -> ('1 tbsp', "spoken as 'ek bada chammac'")."""
    num_raw, size, unit_raw = match.group(1), (match.group(2) or "").lower(), match.group(3).lower()
    num = _NUMWORD.get(num_raw.lower(), num_raw)
    if re.fullmatch(_SPOON, unit_raw, re.IGNORECASE):
        unit = "tsp" if size in _SMALL else "tbsp"
    elif unit_raw in ("chutki", "pinch"):
        unit, num = "pinch", num if num != "1" else "a"
    elif unit_raw == "mutthi":
        unit, num = "handful (~1/4 cup)", num if num != "1" else "a"
    elif unit_raw == "katori":
        unit = "katori (~1 cup)"
    elif unit_raw in ("grams", "gram"):
        unit = "g"
    elif unit_raw in ("litres", "liters"):
        unit = "l"
    elif unit_raw.startswith("cup"):
        unit = "cup" if num == "1" or "/" in num else "cups"
    else:
        unit = unit_raw
    return f"{num} {unit}".strip(), f"spoken as '{match.group(0).strip()}'"


# 'daal/dal' is the verb "to add" far more often than it is lentils in spoken recipes.
# "namak dal leenge" = "we'll add salt", not "salt lentils".
# Hinglish and English names for the same thing must collapse to one shopping-list
# line: "Namak 1 tsp" + "Salt to taste" is one ingredient, not two.
_CANONICAL = {
    "namak": "Salt", "salt": "Salt", "doodh": "Milk", "milk": "Milk",
    "tel": "Oil", "oil": "Oil", "chini": "Sugar", "sugar": "Sugar",
    "paani": "Water", "water": "Water", "dahi": "Yogurt (dahi)", "curd": "Yogurt (dahi)",
    "yogurt": "Yogurt (dahi)", "pyaz": "Onion", "pyaaz": "Onion", "onion": "Onion",
    "tamatar": "Tomato", "tomato": "Tomato", "adrak": "Ginger", "ginger": "Ginger",
    "lehsun": "Garlic", "garlic": "Garlic", "haldi": "Turmeric", "turmeric": "Turmeric",
    "mirch": "Chilli", "chilli": "Chilli", "jeera": "Cumin (jeera)", "cumin": "Cumin (jeera)",
    "dhania": "Coriander", "coriander": "Coriander", "makhan": "Butter", "butter": "Butter",
    "malai": "Cream", "cream": "Cream", "aloo": "Potato", "potato": "Potato",
    "gajar": "Carrot", "carrot": "Carrot", "chawal": "Rice", "rice": "Rice",
    "anda": "Egg", "egg": "Egg", "atta": "Atta (wheat flour)", "aata": "Atta (wheat flour)",
    "nimbu": "Lemon", "lemon": "Lemon", "elaichi": "Cardamom", "cardamom": "Cardamom",
    "mawa": "Mawa / khoya", "khoya": "Mawa / khoya",
}


_DAL_AS_VERB_RX = re.compile(
    r"\b(?:dal|daal)\s+(?:do|denge|dena|dete|deti|diya|diye|le|lo|lenge|leenge|kar|karo|karenge|dijiye|dalo)\b",
    re.IGNORECASE,
)


@dataclass
class Cue:
    phrase: str
    start: float
    end: float
    sentence: str
    score: int = 0
    kinds: list[str] = field(default_factory=list)
    ingredient_bonus: int = 0
    length_bonus: int = 0
    pattern_score: int = 0
    matched_phrases: list[str] = field(default_factory=list)


def split_sentences(words: list[dict], max_words: int = 26) -> list[dict]:
    """Group word items into crisp, readable sentence segments by pauses, punctuation, or max length.

    words: [{"word": str, "start": float, "end": float}]
    """
    segs, cur = [], []
    for w in words:
        if cur:
            gap = w["start"] - cur[-1]["end"]
            prev_word = cur[-1]["word"]
            ends_sentence = prev_word.endswith((".", "।", "?", "!"))
            clause_break = len(cur) >= 14 and (gap > 0.4 or prev_word.endswith(","))
            too_long = len(cur) >= max_words
            if gap > 0.75 or ends_sentence or clause_break or too_long:
                segs.append(cur)
                cur = []
        cur.append(w)
    if cur:
        segs.append(cur)
    return [{"text": " ".join(x["word"] for x in s), "start": s[0]["start"], "end": s[-1]["end"]} for s in segs]


def detect_cues(words: list[dict]) -> list[Cue]:
    """Every vague cue in the transcript, scored. No filtering -- see select_cues()."""
    cues: list[Cue] = []
    for seg in split_sentences(words):
        text = seg["text"]
        hits, kinds, score = [], [], 0
        for weight, label, rx in _COMPILED:
            m = rx.search(text)
            if not m:
                continue
            hits.append((weight, m.group(0)))
            if label not in kinds:
                kinds.append(label)
            score += weight
        if not hits:
            continue
        pattern_score = score
        ing_bonus = 2 if INGREDIENT_HINT.search(text) else 0
        len_bonus = 1 if 6 <= len(text.split()) <= 40 else 0  # usable instruction, not a stray word or ramble
        score += ing_bonus + len_bonus
        phrase = max(hits, key=lambda h: h[0])[1]  # show the strongest match
        matched = list(dict.fromkeys(h[1].strip() for h in hits))
        cues.append(
            Cue(
                phrase=phrase.strip(),
                start=seg["start"],
                end=seg["end"],
                sentence=text,
                score=score,
                kinds=kinds,
                ingredient_bonus=ing_bonus,
                length_bonus=len_bonus,
                pattern_score=pattern_score,
                matched_phrases=matched,
            )
        )
    return cues


def select_cues(cues: list[Cue], duration: float, max_cues: int = 8, min_gap: float = 6.0) -> list[Cue]:
    """Pick up to max_cues, spread across the whole runtime, best-scoring per slice.

    Splits the video into max_cues equal time slices and takes the highest-scoring
    cue in each. Empty slices are backfilled with the best remaining cues, so a
    video with all its vague speech up front still yields a full recipe.
    """
    if not cues:
        return []
    if duration <= 0:
        duration = cues[-1].start + 1.0
    n = max(1, min(max_cues, len(cues)))

    buckets: list[list[Cue]] = [[] for _ in range(n)]
    for c in cues:
        buckets[min(n - 1, int((c.start / duration) * n))].append(c)

    picked: list[Cue] = []
    for b in buckets:
        if b:
            picked.append(max(b, key=lambda c: (c.score, -c.start)))

    # Backfill empty slices with the best cues we haven't taken yet.
    if len(picked) < max_cues:
        taken = {id(c) for c in picked}
        for c in sorted(cues, key=lambda c: -c.score):
            if len(picked) >= max_cues:
                break
            if id(c) not in taken:
                picked.append(c)
                taken.add(id(c))

    # Enforce spacing on the final ordered list so two steps never land together.
    # For short clips (< 45s), scale min_gap down so real sequential steps aren't discarded.
    effective_gap = min(min_gap, max(1.5, duration / max(2, max_cues + 1))) if duration > 0 else min_gap
    picked.sort(key=lambda c: c.start)
    spaced: list[Cue] = []
    for c in picked:
        if spaced and c.start - spaced[-1].start < effective_gap:
            if c.score > spaced[-1].score:
                spaced[-1] = c  # keep the better of two neighbours
            continue
        spaced.append(c)
    return spaced[:max_cues]


def analyze_transcript_text(
    transcript: str,
    duration_sec: float = 0.0,
    max_cues: int = 8,
    min_gap: float = 6.0,
    hint_fn=None,
) -> dict:
    """Parse raw text (with optional [MM:SS] markers per line) and run detect_cues + select_cues.

    Returns both the Andaaz Se bucket-spread selection AND the naive "first N" selection so the
    UI can prove visually why spreading across the runtime matters.
    """
    words: list[dict] = []
    ts_rx = re.compile(r"^\s*\[?(\d{1,2}):(\d{2})\]?\s*[-:]?\s*")
    raw_lines = [ln.strip() for ln in transcript.splitlines() if ln.strip()]
    cursor = 0.0
    max_seen_ts = 0.0
    has_explicit_ts = False

    for line in raw_lines:
        m = ts_rx.match(line)
        if m:
            has_explicit_ts = True
            cursor = int(m.group(1)) * 60 + int(m.group(2))
            line = line[m.end() :].strip()
        if not line:
            continue
        tokens = line.split()
        if tokens and not tokens[-1].endswith((".", "।", "?", "!")):
            tokens[-1] += "."
        for tok in tokens:
            step = 0.42  # ~140 wpm natural Hinglish narration pace
            words.append({"word": tok, "start": round(cursor, 2), "end": round(cursor + step * 0.85, 2)})
            cursor += step
        max_seen_ts = max(max_seen_ts, cursor)
        cursor += 1.2

    est_duration = duration_sec if duration_sec > 0 else max(max_seen_ts, 30.0)
    all_cues = detect_cues(words)
    selected = select_cues(all_cues, est_duration, max_cues=max_cues, min_gap=min_gap)
    naive = all_cues[:max_cues]

    selected_ids = {id(c) for c in selected}
    naive_ids = {id(c) for c in naive}
    n_buckets = max(1, min(max_cues, len(all_cues))) if all_cues else max_cues

    def _bucket_of(t: float) -> int:
        return min(n_buckets - 1, int((t / est_duration) * n_buckets)) if est_duration > 0 else 0

    def _serialize(idx: int, c: Cue) -> dict:
        has_dev = any("\u0900" <= ch <= "\u097F" for ch in c.sentence)
        hints = hint_fn(c.phrase) if hint_fn else []
        if not hints and hint_fn:
            hints = hint_fn(c.sentence)
        return {
            "index": idx,
            "phrase": c.phrase,
            "matched_phrases": c.matched_phrases,
            "sentence": c.sentence,
            "timestamp_sec": round(c.start, 1),
            "timestamp_label": f"{int(c.start) // 60:02d}:{int(c.start) % 60:02d}",
            "kinds": c.kinds,
            "pattern_score": c.pattern_score,
            "ingredient_bonus": c.ingredient_bonus,
            "length_bonus": c.length_bonus,
            "score": c.score,
            "bucket": _bucket_of(c.start),
            "selected": id(c) in selected_ids,
            "selected_by_naive": id(c) in naive_ids,
            "script": "Devanagari" if has_dev else "Roman / Hinglish",
            "hints": hints[:2],
        }

    serialized = [_serialize(i, c) for i, c in enumerate(all_cues)]
    spread_buckets = {item["bucket"] for item in serialized if item["selected"]}
    naive_buckets = {item["bucket"] for item in serialized if item["selected_by_naive"]}

    return {
        "duration_sec": round(est_duration, 1),
        "has_explicit_timestamps": has_explicit_ts,
        "word_count": len(words),
        "max_cues": max_cues,
        "bucket_count": n_buckets,
        "cues_detected": len(all_cues),
        "cues_selected": len(selected),
        "coverage_spread_pct": round((len(spread_buckets) / n_buckets) * 100) if n_buckets else 0,
        "coverage_naive_pct": round((len(naive_buckets) / n_buckets) * 100) if n_buckets else 0,
        "cues": serialized,
    }


def extract_instruction_cues(words: list[dict], duration: float, max_cues: int = 8) -> tuple[list[Cue], int]:
    """Extract step cues from ANY spoken language/style.

    Returns (selected_cues, total_vague_cues_detected).
    1. Prefers Andaaz Se vague-cue matches.
    2. Also promotes cooking-action / measurement sentences when fewer than 3
       vague cues were spoken (so short/English/multilingual clips don't drop
       real steps), and falls back to spoken sentences if needed.
    """
    vague_cues = [c for c in detect_cues(words) if not is_gibberish(c.sentence)]
    sentences = split_sentences(words)
    if len(vague_cues) >= 3 or (len(vague_cues) >= 2 and len(sentences) <= len(vague_cues)):
        return select_cues(vague_cues, duration, max_cues=max_cues), len(vague_cues)

    if not sentences:
        return [], 0

    by_start = {round(c.start, 2): c for c in vague_cues}
    candidates: list[Cue] = list(vague_cues)

    for seg in sentences:
        key = round(seg["start"], 2)
        if key in by_start:
            continue
        text = clean_sentence(seg["text"]).strip()
        # This is the fallback path that produced steps like "Why paar paar".
        # A step we cannot read is worse than one fewer step.
        if not text or is_gibberish(text):
            continue
        score = 1
        kinds: list[str] = []
        phrase = ""

        m_meas = EXPLICIT_MEASURE_RX.search(text)
        m_act = COOKING_ACTION_RX.search(text)
        m_ing = INGREDIENT_HINT.search(text)

        if m_meas:
            score += 3
            kinds.append("quantity")
            phrase = m_meas.group(0)
        if m_act:
            score += 2
            kinds.append("technique")
            if not phrase:
                phrase = m_act.group(0)
        if m_ing:
            score += 2
            if not phrase:
                phrase = m_ing.group(0)
        if 4 <= len(text.split()) <= 45:
            score += 1
        if not kinds:
            kinds.append("instruction")
        if not phrase:
            # Take a concise 2-3 word anchor from the spoken line itself (any language)
            toks = [t.strip(",.?!।") for t in text.split() if len(t.strip(",.?!।")) > 1]
            phrase = " ".join(toks[:3]) or text[:24]

        candidates.append(
            Cue(
                phrase=phrase.strip(),
                start=seg["start"],
                end=seg["end"],
                sentence=text,
                score=score,
                kinds=kinds,
                ingredient_bonus=2 if m_ing else 0,
                length_bonus=1 if 4 <= len(text.split()) <= 45 else 0,
                pattern_score=score - (2 if m_ing else 0),
                matched_phrases=[phrase.strip()],
            )
        )

    return select_cues(candidates, duration, max_cues=max_cues, min_gap=3.0), len(vague_cues)


def extract_ingredients_from_sentences(sentences: list[dict], hint_fn=None) -> list[dict]:
    """Parse real ingredients + nearby quantities directly from the spoken transcript."""
    found: dict[str, dict] = {}
    usable = [x for x in sentences if not is_gibberish(x["text"])] or sentences
    for seg in usable:
        text = seg["text"]
        for m in INGREDIENT_HINT.finditer(text):
            raw_name = m.group(0).strip()
            norm = _CANONICAL.get(raw_name.lower(), raw_name.lower())
            if norm in found:
                continue
            # "namak dal leenge" = "we'll ADD salt" -- the verb, not lentils.
            if norm in ("dal", "daal") and _DAL_AS_VERB_RX.search(text[max(0, m.start() - 2):m.end() + 24]):
                continue
            # Look before and right after the ingredient (bounded by clause separators)
            raw_left = text[max(0, m.start() - 36) : m.start()]
            left_ctx = re.split(r"[,;.]|\band\b|\baur\b", raw_left, flags=re.IGNORECASE)[-1]
            right_ctx = re.split(r"[,;.]|\band\b|\baur\b", text[m.end() : m.end() + 24], flags=re.IGNORECASE)[0]
            qty, note_extra = "", ""
            m_hing = None
            for ctx in (left_ctx, right_ctx):
                for mh in HINGLISH_QTY_RX.finditer(ctx):
                    m_hing = mh
                if m_hing:
                    break
            m_exp = EXPLICIT_MEASURE_RX.findall(left_ctx)
            if m_hing:
                qty, note_extra = normalize_quantity(m_hing)
            elif m_exp:
                qty = m_exp[-1].strip()
            else:
                for ctx in (left_ctx, right_ctx):
                    for _, _, rx in _COMPILED:
                        mv = rx.search(ctx)
                        if mv:
                            qty = mv.group(0).strip()
                            break
                    if qty:
                        break
            note = note_extra
            if qty and not note_extra and hint_fn:
                hints = hint_fn(qty)
                if hints:
                    note = f"'{qty}' — {hints[0]}"
            found[norm] = {
                "item": _CANONICAL.get(raw_name.lower(), raw_name.capitalize() if raw_name.isascii() else raw_name),
                "quantity": qty or "quantity not stated",
                "note": note,
            }
    return list(found.values())


def infer_recipe_title(sentences: list[dict], filename: str = "") -> str:
    """Derive an accurate recipe title by scoring specific dish names + intro weighting.

    Specific multi-word dishes (like 'butter chicken', 'kadai paneer', 'dal makhani')
    outrank generic single ingredients, and mentions in the first 2 spoken lines
    receive a 3x intro bonus because cooks announce what they're making at the start.
    """
    dishes: list[tuple[str, str, int]] = [
        (r"\bbutter\s+chicken\b", "Butter Chicken", 10),
        (r"\bkadai\s+paneer\b", "Kadai Paneer", 10),
        (r"\bpalak\s+paneer\b", "Palak Paneer", 10),
        (r"\bshahi\s+paneer\b", "Shahi Paneer", 10),
        (r"\bpaneer\s+butter\s+masala\b", "Paneer Butter Masala", 10),
        (r"\bpaneer\s+tikka\b", "Paneer Tikka", 10),
        (r"\bchicken\s+biryani\b", "Chicken Biryani", 10),
        (r"\bchicken\s+curry\b", "Chicken Curry", 9),
        (r"\bchicken\s+tikka\b", "Chicken Tikka", 9),
        (r"\bgajar\s+ka\s+halwa\b", "Gajar ka Halwa", 10),
        (r"\bmasala\s+chai\b", "Homemade Masala Chai", 10),
        (r"\bdal\s+makhani\b", "Dal Makhani", 10),
        (r"\bdal\s+tadka\b", "Tadka Dal", 10),
        (r"\bpav\s+bhaji\b", "Pav Bhaji", 10),
        (r"\bchole\s+bhature\b", "Chole Bhature", 10),
        (r"\baloo\s+gobi\b", "Aloo Gobi", 9),
        (r"\brajma\b", "Rajma Masala", 8),
        (r"\bbiryani\b", "Homemade Biryani", 8),
        (r"\bsamosa\b", "Crispy Samosa", 8),
        (r"\bomelette\b", "Masala Omelette", 8),
        (r"\bpasta\b", "Homemade Pasta", 7),
        (r"\bmaggi\b|\bnoodles\b", "Masala Noodles", 7),
        (r"\bhalwa\b|हलवा", "Homemade Halwa", 6),
        (r"\bchai\b|चाय", "Homemade Masala Chai", 6),
        (r"\bparatha\b", "Stuffed Paratha", 6),
        (r"\broti\b", "Fresh Phulka / Roti", 5),
        (r"\bpaneer\b|पनीर", "Home-Style Paneer Dish", 4),
        (r"\bchicken\b", "Home-Style Chicken Recipe", 4),
        (r"\begg\b|अंडा", "Egg Recipe", 4),
        (r"\bcoffee\b", "Homemade Coffee", 5),
        (r"\bdaal\b|\bdal\b|दाल", "Tadka Dal", 4),
        (r"\brice\b|\bchawal\b|चावल", "Steamed / Jeera Rice", 3),
        (r"\bsabzi\b", "Home-Style Sabzi", 3),
        (r"\bcurry\b", "Home-Style Curry", 3),
    ]

    # Gibberish lines are excluded so a garbled fragment ("paneer, dhagdhase")
    # cannot name the dish.
    clean = [s for s in sentences if not is_gibberish(s["text"])] or sentences

    # Two tiers. A SPECIFIC multi-word dish ("butter chicken", weight >= 8) always wins
    # over a GENERIC single ingredient ("chicken", weight 4), however often the generic
    # word is repeated -- counting hits alone made "butter chicken ki recipe" lose 72-30.
    def _best(pool):
        best_label, best_score = "", 0
        for pattern, label, base_weight in pool:
            rx = re.compile(pattern, re.IGNORECASE)
            score = 0
            for idx, s in enumerate(clean):
                hits = len(rx.findall(s["text"]))
                if hits:
                    score += hits * base_weight * (3 if idx < 2 else 1)
            # Rank by dish specificity first, then by evidence.
            if score and (base_weight, score) > (0, 0) and score > best_score:
                best_score, best_label = score, label
        return best_label, best_score

    specific = [d for d in dishes if d[2] >= 8]
    generic = [d for d in dishes if d[2] < 8]
    label, _ = _best(specific)
    if not label:
        label, _ = _best(generic)
    if label:
        return label

    if filename:
        stem = re.sub(r"[-_]+", " ", filename.rsplit(".", 1)[0]).strip()
        if stem and not stem.lower().startswith(("recording", "video", "audio", "screen recording", "vid_", "img_", "clip")):
            return f"{stem.title()} (Parsed Recipe)"

    ings = extract_ingredients_from_sentences(clean)
    if ings:
        top = ", ".join(g["item"] for g in ings[:2])
        return f"Kitchen Recipe with {top}"
    return "Your Recorded Cooking Recipe"
