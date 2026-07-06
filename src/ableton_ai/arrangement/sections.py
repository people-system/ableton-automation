"""Section templates and bar allocation (spec §F7).

The vocabulary of arrangement is a handful of **section types** — intro, build,
dense, breakdown, end — each with an intended density; a **structure** is an
ordered list of sections with default bar-ratios. This is a versioned data table
(same pattern as F3's lexicon and F6's moves), so "sections sum to the requested
duration on bar lines" is pure, testable arithmetic.
"""

from __future__ import annotations

from dataclasses import dataclass

TEMPLATE_VERSION = 1

#: Canonical section types and their intended density (spec §F7 build).
SECTION_DENSITY: dict[str, str] = {
    "intro": "low",
    "build": "med",
    "dense": "high",
    "breakdown": "low",
    "end": "low",
}


@dataclass(frozen=True)
class SectionSlot:
    kind: str        # a key of SECTION_DENSITY
    ratio: float     # relative weight for bar allocation
    label: str = ""  # disambiguates repeats, e.g. "dense", "dense2"


def _slot(kind: str, ratio: float, label: str = "") -> SectionSlot:
    return SectionSlot(kind=kind, ratio=ratio, label=label or kind)


#: Named structures → ordered section slots. Ratios are relative (normalized at
#: allocation time), so a structure works at any requested length.
STRUCTURES: dict[str, list[SectionSlot]] = {
    "loop": [_slot("dense", 1.0, "loop")],
    "AB": [_slot("build", 1.0, "A"), _slot("dense", 1.0, "B")],
    "AABA": [_slot("build", 1.0, "A1"), _slot("build", 1.0, "A2"),
             _slot("breakdown", 1.0, "B"), _slot("dense", 1.0, "A3")],
    "basic": [_slot("intro", 1.0), _slot("build", 2.0), _slot("dense", 2.0),
              _slot("breakdown", 1.0), _slot("end", 1.0)],
    "full": [_slot("intro", 1.0), _slot("build", 2.0), _slot("dense", 2.0, "dense"),
             _slot("breakdown", 1.5), _slot("build", 1.5, "build2"),
             _slot("dense", 2.0, "dense2"), _slot("end", 1.0)],
}

DEFAULT_STRUCTURE = "basic"


class SectionError(ValueError):
    pass


def structure(name: str) -> list[SectionSlot]:
    if name not in STRUCTURES:
        raise SectionError(f"unknown structure {name!r}; known: {sorted(STRUCTURES)}")
    return STRUCTURES[name]


def allocate_bars(slots: list[SectionSlot], total_bars: int,
                  *, min_bars: int = 1) -> list[int]:
    """Split ``total_bars`` whole bars across ``slots`` by ratio.

    Guarantees: every section gets >= ``min_bars``; all lengths are integers
    (boundaries land on bar lines); the lengths **sum exactly** to
    ``total_bars``. Rounding drift is absorbed by the largest section so the
    total is always exact.
    """
    n = len(slots)
    if total_bars < n * min_bars:
        raise SectionError(
            f"{total_bars} bars can't cover {n} sections at >= {min_bars} bar(s) each")

    weight = sum(s.ratio for s in slots)
    if weight <= 0:
        raise SectionError("section ratios must sum to > 0")

    # provisional allocation with the floor guarantee
    raw = [max(min_bars, round(s.ratio / weight * total_bars)) for s in slots]
    drift = total_bars - sum(raw)
    # apply drift one bar at a time to the largest sections (deterministic)
    order = sorted(range(n), key=lambda i: (-raw[i], i))
    i = 0
    while drift != 0 and order:
        idx = order[i % n]
        if drift > 0:
            raw[idx] += 1
            drift -= 1
        elif raw[idx] > min_bars:
            raw[idx] -= 1
            drift += 1
        i += 1
        if i > 10_000:  # safety; should never trigger
            raise SectionError("bar allocation failed to converge")
    assert sum(raw) == total_bars
    return raw
