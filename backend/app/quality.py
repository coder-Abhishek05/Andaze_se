"""Transcript quality gate.

Local ASR on noisy Hinglish audio produces three failure modes that used to leak
straight into the recipe UI:

1. SCRIPT DRIFT  - Whisper mis-detects Hindi as Urdu/Arabic/Cyrillic and emits that
   script mid-sentence ("شahi dikne wali...", "ٹ کے لیےмен").
2. REPETITION LOOPS - decoder stutters ("Why paar paar paar saat priam saat ish").
3. PHONETIC MUSH - tokens that are not words in any language ("dhagdhase", "nemugar").

Anything that fails these checks must never become a recipe step. A missing step is
recoverable; a step titled "Why paar paar" destroys trust in the whole output.
"""
from __future__ import annotations

import re

# We ask Whisper for English, so Latin + digits + punctuation is the whole legal alphabet.
# Devanagari is allowed only when we deliberately keep the original script.
_LATIN_OK = re.compile(r"[A-Za-z0-9\s.,;:!?'\"()\[\]%&/+\-–—°]")
_DEVANAGARI = re.compile(r"[\u0900-\u097F]")
# Scripts that only ever appear here as mis-detection: Arabic/Urdu, Cyrillic, CJK,
# Thai, Hebrew, Greek, Korean, Tamil/Telugu/Bengali (when English was requested).
_FOREIGN_SCRIPT = re.compile(
    r"[\u0600-\u06FF\u0750-\u077F\u0400-\u04FF\u4E00-\u9FFF\u3040-\u30FF"
    r"\u0E00-\u0E7F\u0590-\u05FF\u0370-\u03FF\uAC00-\uD7AF\u0B80-\u0BFF"
    r"\u0C00-\u0C7F\u0980-\u09FF]"
)

# Small, high-frequency English set. Real translated cooking speech hits these constantly;
# phonetic mush does not.
_COMMON = {
    "a","about","add","after","all","also","always","an","and","any","are","as","at","back","be","because",
    "been","before","boil","both","bowl","bring","but","butter","by","can","chicken","chop","come","cook",
    "cooking","cool","cover","cup","cups","cut","do","does","don","done","dough","down","dry","each","easy",
    "eat","even","every","few","fire","first","five","flame","for","four","fresh","from","fry","garlic","get",
    "ginger","give","go","going","good","got","grind","half","has","have","heat","her","here","high","his",
    "hot","hour","how","if","in","into","is","it","its","just","keep","kilo","know","leave","let","like",
    "little","long","look","low","make","making","many","masala","may","medium","milk","minute","minutes",
    "mix","more","most","much","must","my","need","new","next","nice","no","not","now","of","oil","on","once",
    "one","onion","only","or","other","our","out","over","owner","pan","paste","people","piece","pieces",
    "place","powder","put","ready","really","recipe","remove","rice","roast","salt","same","saute","see",
    "serve","set","she","should","side","simmer","slow","small","so","some","spoon","start","stir","sugar",
    "take","tablespoon","teaspoon","tender","than","that","the","their","them","then","there","these","they",
    "thick","thin","this","three","through","time","to","together","too","top","turn","two","until","up",
    "use","very","want","was","water","we","well","what","when","where","which","while","who","will","with",
    "without","would","you","your","yogurt","yes","oven","plate","sauce","soft","golden","brown","colour",
    "color","smell","aroma","taste","flavour","flavor","again","around","inside","minute","seconds","second",
}

# Hinglish words that are legitimately kept even in an English transcript.
_HINGLISH_OK = {
    "ghee","masala","paneer","dahi","jeera","haldi","adrak","lehsun","namak","chini","doodh","paani","tel",
    "atta","maida","besan","mirch","dhania","elaichi","kaju","badaam","mawa","khoya","malai","makhan","aloo",
    "pyaz","pyaaz","tamatar","gajar","chawal","dal","daal","roti","paratha","sabzi","tadka","bhuna","chai",
    "biryani","halwa","tikka","kadai","kadhai","thoda","bhoono","andaaz",
}

_VOWELS = set("aeiouAEIOU")


def strip_foreign_script(text: str, keep_devanagari: bool = False) -> str:
    """Remove characters from scripts that only appear via ASR mis-detection."""
    if not text:
        return ""
    out = _FOREIGN_SCRIPT.sub(" ", text)
    if not keep_devanagari:
        out = _DEVANAGARI.sub(" ", out)
    return re.sub(r"\s{2,}", " ", out).strip()


def has_foreign_script(text: str) -> bool:
    return bool(_FOREIGN_SCRIPT.search(text or ""))


def collapse_repeats(text: str, limit: int = 2) -> str:
    """'paar paar paar paar saat' -> 'paar paar saat'. Whisper stutter, not speech."""
    out, run, prev = [], 0, None
    for tok in (text or "").split():
        key = tok.lower().strip(".,;:!?")
        if key == prev:
            run += 1
            if run >= limit:
                continue
        else:
            run, prev = 0, key
        out.append(tok)
    return " ".join(out)


def _looks_pronounceable(tok: str) -> bool:
    """Crude but effective: real words have vowels and don't run 4+ consonants."""
    t = re.sub(r"[^A-Za-z]", "", tok)
    if len(t) <= 2:
        return True
    if not any(c in _VOWELS for c in t):
        return False
    return not re.search(r"[^aeiouAEIOU]{4,}", t)


def englishness(text: str) -> float:
    """Fraction of tokens that are recognisable English/Hinglish words."""
    toks = [re.sub(r"[^A-Za-z]", "", t).lower() for t in (text or "").split()]
    toks = [t for t in toks if t]
    if not toks:
        return 0.0
    good = sum(1 for t in toks if t in _COMMON or t in _HINGLISH_OK or t.isdigit())
    return good / len(toks)


def is_gibberish(text: str, min_englishness: float = 0.30) -> bool:
    """True when a sentence is too corrupted to show a cook."""
    clean = (text or "").strip()
    if len(clean.split()) < 3:
        return True
    if has_foreign_script(clean):
        return True
    # A long stutter run is decoder failure regardless of word quality.
    toks = [t.lower().strip(".,;:!?") for t in clean.split()]
    for i in range(len(toks) - 2):
        if toks[i] and toks[i] == toks[i + 1] == toks[i + 2]:
            return True
    if englishness(clean) < min_englishness:
        return True
    words = [t for t in clean.split() if re.search(r"[A-Za-z]", t)]
    if words and sum(1 for w in words if not _looks_pronounceable(w)) / len(words) > 0.45:
        return True
    return False


def clean_sentence(text: str, keep_devanagari: bool = False) -> str:
    """Sanitise a sentence for display: drop foreign script, collapse stutters, tidy spaces."""
    out = collapse_repeats(strip_foreign_script(text, keep_devanagari))
    out = re.sub(r"\s+([.,;:!?])", r"\1", out)
    return re.sub(r"\s{2,}", " ", out).strip()
