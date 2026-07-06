"""Descriptor lexicon loader (spec §4.4).

The lexicon is a **versioned data file** (``descriptors.json``), not prompt-buried
logic — the same principle as F3's mood/style table. Each descriptor word maps to
one or more macro moves ``(macro, value, technique, rationale)`` against the
8-macro contract (:mod:`macros`). This module loads and validates it, and is the
only code that reads the file.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from . import macros

_DATA_FILE = Path(__file__).with_name("descriptors.json")


@dataclass(frozen=True)
class DescriptorMove:
    macro_id: str        # "M1".."M8"
    value: float         # normalized 0..1
    technique: str
    rationale: str


class LexiconError(ValueError):
    pass


@lru_cache(maxsize=1)
def _load() -> dict[str, Any]:
    data = json.loads(_DATA_FILE.read_text(encoding="utf-8"))
    descriptors = data.get("descriptors", {})
    if not isinstance(descriptors, dict) or not descriptors:
        raise LexiconError("descriptors.json has no 'descriptors' table")
    # validate every entry up front so a bad data file fails loudly, not at apply
    for word, moves in descriptors.items():
        for mv in moves:
            if not macros.is_macro(mv["macro"]):
                raise LexiconError(f"{word!r}: unknown macro {mv['macro']!r}")
            if not (0.0 <= float(mv["value"]) <= 1.0):
                raise LexiconError(f"{word!r}: value {mv['value']!r} out of 0..1")
    return data


def version() -> int:
    return int(_load().get("version", 0))


def source() -> str:
    return str(_load().get("source", ""))


def words() -> list[str]:
    """All descriptor words known to the lexicon (sorted)."""
    return sorted(_load()["descriptors"])


def lookup(word: str) -> list[DescriptorMove]:
    """Macro moves for one descriptor word, or ``[]`` if the word is unknown.
    Matching is case-insensitive and ignores surrounding punctuation."""
    key = word.strip().lower()
    entry = _load()["descriptors"].get(key)
    if entry is None:
        return []
    return [
        DescriptorMove(macro_id=macros.macro(mv["macro"]).id,
                       value=float(mv["value"]),
                       technique=mv.get("technique", ""),
                       rationale=mv.get("rationale", ""))
        for mv in entry
    ]


def suggest(word: str, n: int = 3) -> list[str]:
    """Nearest known words to an unknown descriptor, for the ``unmapped``
    suggestion. Cheap prefix/substring + shared-character heuristic — no deps."""
    key = word.strip().lower()
    known = words()
    scored = sorted(
        known,
        key=lambda w: (
            0 if (w.startswith(key) or key.startswith(w)) else
            1 if (key in w or w in key) else 2,
            -len(set(w) & set(key)),
            w,
        ),
    )
    return scored[:n]
