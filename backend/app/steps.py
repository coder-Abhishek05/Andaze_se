"""Turn a raw spoken sentence into a readable English step.

The old fallback emitted the cue phrase as the step title ("Step 3: Why paar paar")
and one hard-coded checkpoint for every step ("Inspect the 3 transition frames…").
Both are now derived from what was actually said: the cooking action drives the
title and the visual checkpoint, and the doneness cue overrides the checkpoint when
the cook stated one.
"""
from __future__ import annotations

import re

# (pattern, Title verb, default quantity when none was spoken, visual checkpoint)
ACTIONS: list[tuple[str, str, str, str]] = [
    (r"\bmarinate|marination|मैरिनेट", "Marinate", "Enough to coat every piece",
     "Every piece is evenly coated — no dry patches of spice left on the surface."),
    (r"\btadka|temper|छौंक|तड़का", "Temper the spices", "A spoon of hot oil or ghee",
     "The seeds crackle and pop within a few seconds — pull it off the heat straight after."),
    (r"\bknead|gundh|गूंध", "Knead the dough", "Add water a little at a time",
     "The dough springs back slowly when pressed and leaves the bowl clean."),
    (r"\bgrind|peeso|पीस", "Grind to a paste", "Add a splash of water to help it move",
     "A smooth paste with no visible whole pieces left."),
    (r"\bgrate|kaddukas|कद्दूकस", "Grate", "As much as the recipe needs",
     "Fine, even shreds that release a little liquid when pressed."),
    (r"\bchop|slice|kaat|काट", "Chop", "Cut to an even size",
     "Pieces are roughly the same size, so they cook at the same rate."),
    (r"\bboil|ubal|ubaal|उबाल", "Bring to a boil", "Enough liquid to cover",
     "Large bubbles break the surface continuously, not just around the edge."),
    (r"\bsimmer|dheemi\s*aanch|dhimi|low\s*flame|धीमी", "Simmer on low", "Keep the flame low",
     "Only small bubbles at the edge — the surface barely moves."),
    (r"\bdeep\s*fry|\bfry\b|talna|तल", "Fry", "Enough oil to half-submerge the pieces",
     "The edges turn golden and each piece floats and holds its shape."),
    (r"\bbhoono|bhuno|bhun\b|roast|saute|sauté|भून", "Roast until fragrant", "Keep it moving on medium flame",
     "The raw smell has gone and the colour has deepened a clear shade."),
    (r"\bmelt\b|pighla|पिघ", "Melt", "A spoon or two",
     "Fully liquid and just beginning to foam at the edges."),
    (r"\bheat\b|garam\s*kar|गरम", "Heat the pan", "Enough to coat the base of the pan",
     "The oil thins out and shimmers; a drop of water spits when it lands."),
    (r"\bcover\b|dhak|ढक", "Cover and cook", "No extra liquid needed",
     "Steam collects on the underside of the lid — resist lifting it too often."),
    (r"\bgarnish|sajao|सजा", "Garnish", "A small handful",
     "The garnish sits on top without sinking — add it off the heat."),
    (r"\bdrain\b|chhan|छान", "Drain", "—",
     "No standing liquid left; the pieces look dry at the edges."),
    (r"\bserve\b|paros|परोस", "Serve", "—",
     "Serve hot, straight from the pan."),
    (r"\bmix\b|\bstir\b|mila|chala|मिला|चला", "Mix well", "—",
     "The colour is uniform — no streaks of one ingredient left running through it."),
    (r"\bcook\b|pakao|pakne|पका", "Cook through", "Judge by the pan, not the clock",
     "The mixture pulls away from the sides of the pan when you drag a spoon through it."),
    (r"\badd\b|\bpour\b|daal|daalo|dalenge|डाल", "Add", "Judge by the checkpoint below",
     "Everything folds in with no dry pockets left sitting at the bottom."),
]
_ACTIONS = [(re.compile(p, re.I), t, q, c) for p, t, q, c in ACTIONS]

# A stated doneness test always beats the generic action checkpoint.
DONENESS = [
    (r"doob\s*jaaye|dub\s*jaaye|submerge", "Liquid sits about 1 cm above the solids — they just disappear, not swim."),
    (r"rang\s*(?:badal|badle|aa\s*jaaye)|colour\s*chang|color\s*chang",
     "The colour has shifted a clear shade darker than when you started."),
    (r"gaadha|gadha\s*ho|thick(?:en)?", "Thick enough to coat the back of a spoon and hold a line drawn through it."),
    (r"sookh\s*jaaye|sukh\s*jaaye|dries?\s*up|evaporat",
     "No free liquid left; the mass pulls cleanly away from the sides of the pan."),
    (r"mehek|khushboo|khushbu|aroma|fragrant", "The raw smell has gone and a warm, nutty aroma rises off the pan."),
    (r"gal\s*jaaye|galne|tender|soft", "A piece crushes easily when pressed against the side of the pan."),
    (r"sunhera|sunehra|golden", "An even golden-brown, with no pale patches left."),
    (r"kinare\s*chhod|chhod\s*ne?\s*lage|leaves?\s*the\s*side",
     "The mixture leaves a clear ring at the edge of the pan as it is stirred."),
]
_DONENESS = [(re.compile(p, re.I), c) for p, c in DONENESS]


def _object_of(sentence: str, after: int = 0) -> str:
    """Name the thing being acted on, so the title reads 'Add the yogurt', not 'Add'."""
    from .cues import _CANONICAL, INGREDIENT_HINT

    best = ""
    for m in INGREDIENT_HINT.finditer(sentence):
        if m.start() >= after:
            best = _CANONICAL.get(m.group(0).lower(), m.group(0))
            break
    if not best:
        for m in INGREDIENT_HINT.finditer(sentence):
            best = _CANONICAL.get(m.group(0).lower(), m.group(0))
            break
    return best.lower() if best else ""


def derive_step(sentence: str, phrase: str = "", index: int = 0, has_video: bool = True) -> tuple[str, str, str]:
    """-> (title, quantity_fallback, visual_checkpoint), all plain English."""
    text = (sentence or "").strip()

    title, qty, check, pos = "", "", "", 0
    for rx, t, q, c in _ACTIONS:
        m = rx.search(text)
        if m:
            title, qty, check, pos = t, q, c, m.end()
            break

    if title:
        obj = _object_of(text, after=pos)
        if obj and title in ("Add", "Chop", "Grate", "Mix well", "Fry", "Melt", "Marinate", "Grind to a paste"):
            title = f"{title} the {obj}"
    else:
        # No action verb recognised: name the step after the ingredient in play.
        obj = _object_of(text)
        title = f"Work with the {obj}" if obj else f"Step {index + 1}"
        qty = "Judge by the checkpoint below"
        check = (
            "Match the pan to the frames captured at this moment — compare colour, sheen and texture."
            if has_video
            else "Listen for the simmer or sizzle to change, and check the texture before moving on."
        )

    # A stated doneness test is more specific than the action default,
    # but keep the action's visual cue too so steps don't look identical.
    for rx, c in _DONENESS:
        if rx.search(text):
            if check and c != check and "Match the pan" not in check:
                check = f"{c} {check}"
            else:
                check = c
            break

    if not has_video:
        check = check.replace("frames captured at this moment", "sound and texture")
    return title, qty, check
