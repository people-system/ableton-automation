"""Build a voice plan from a sound description (spec §F5).

Deterministic and **Live-free**: it reads the descriptor lexicon (§4.4) and
emits a :class:`Voice` plan — target/value/rationale per move — plus an
``unmapped`` list for descriptor-like words with no mapping (flagged, never
applied). Nothing is written to Live here; that is the apply step (:mod:`apply`).

Multiple words touching the same macro are combined deterministically (mean of
their values, rationales joined), so the plan is a pure function of the text.
"""

from __future__ import annotations

import re
from statistics import fmean

from . import lexicon, macros
from .voice import Move, Unmapped, Voice

# Words that are never descriptors — skipped rather than flagged unmapped.
_STOPWORDS = frozenset({
    "a", "an", "the", "and", "or", "with", "of", "to", "for", "very", "bit",
    "little", "more", "less", "make", "it", "sound", "sounds", "like", "kind",
    "sort", "that", "this", "some", "really", "quite", "slightly", "super",
    "voice", "patch", "tone", "please",
})
_TOKEN = re.compile(r"[a-z]+")


def _tokens(description: str) -> list[str]:
    return [t for t in _TOKEN.findall(description.lower()) if len(t) > 2 and t not in _STOPWORDS]


def build_voice(voice_name: str, description: str) -> Voice:
    """Turn ``description`` into an inspectable :class:`Voice` plan."""
    by_macro: dict[str, list] = {}
    unmapped: list[Unmapped] = []
    seen_unmapped: set[str] = set()

    for tok in _tokens(description):
        moves = lexicon.lookup(tok)
        if not moves:
            if tok not in seen_unmapped:
                seen_unmapped.add(tok)
                unmapped.append(Unmapped(request=tok,
                                         suggestion=", ".join(lexicon.suggest(tok))))
            continue
        for mv in moves:
            by_macro.setdefault(mv.macro_id, []).append(mv)

    moves: list[Move] = []
    for macro_id in sorted(by_macro):  # deterministic order
        group = by_macro[macro_id]
        value = fmean(mv.value for mv in group)
        # de-duplicate identical rationales while preserving order
        seen: set[str] = set()
        rationales = [mv.rationale for mv in group
                      if mv.rationale and not (mv.rationale in seen or seen.add(mv.rationale))]
        m = macros.macro(macro_id)
        moves.append(Move(target=macros.MACRO, id=m.id, name=m.name,
                          value=round(value, 6), rationale="; ".join(rationales)))

    return Voice(voice_name=voice_name, description=description,
                 moves=moves, unmapped=unmapped)
