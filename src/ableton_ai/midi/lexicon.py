"""Versioned mood/style → musical-decision lexicon (spec §4.4 pattern).

Deliberately a data file, not knowledge buried in a prompt: it maps mood/style
words to concrete generation parameters (register, rhythmic subdivision,
syncopation, velocity range, pitch span). Bump ``LEXICON_VERSION`` on any change
so plans record which mapping produced them.
"""

from __future__ import annotations

from typing import Any

LEXICON_VERSION = 1

#: Onsets per bar for each density level (the core density control, spec §F3).
DENSITY_ONSETS_PER_BAR = {"low": 3, "med": 7, "medium": 7, "high": 13}

#: Baseline profile; mood/style terms override individual fields.
DEFAULT_PROFILE: dict[str, Any] = {
    "register_center": 60,   # MIDI note the melodic range centers on
    "pitch_span": 12,        # ± semitones around center to draw pitches from
    "subdivision": 4,        # grid steps per beat (4 = sixteenth notes)
    "syncopation": 0.25,     # 0 = on-beat, 1 = strongly off-beat
    "velocity_range": (72, 108),
}

#: Style words set the sonic/rhythmic frame (register, subdivision).
STYLE_TERMS: dict[str, dict[str, Any]] = {
    "techno":  {"register_center": 43, "subdivision": 4, "syncopation": 0.35,
                "pitch_span": 10, "velocity_range": (80, 115)},
    "minimal": {"subdivision": 4, "syncopation": 0.2, "pitch_span": 8},
    "house":   {"register_center": 48, "subdivision": 4, "syncopation": 0.3},
    "ambient": {"register_center": 64, "subdivision": 2, "syncopation": 0.1,
                "pitch_span": 16, "velocity_range": (55, 90)},
    "dub":     {"register_center": 45, "subdivision": 4, "syncopation": 0.4,
                "velocity_range": (65, 100)},
    "dnb":     {"register_center": 40, "subdivision": 4, "syncopation": 0.5},
    "hiphop":  {"register_center": 45, "subdivision": 4, "syncopation": 0.45},
    "pad":     {"register_center": 62, "subdivision": 1, "syncopation": 0.05,
                "pitch_span": 14, "velocity_range": (50, 85)},
    "lead":    {"register_center": 72, "subdivision": 4, "syncopation": 0.3},
    "bass":    {"register_center": 40, "subdivision": 4, "syncopation": 0.3,
                "pitch_span": 8},
}

#: Mood words refine feel (syncopation, velocity dynamics) on top of style.
MOOD_TERMS: dict[str, dict[str, Any]] = {
    "moody":     {"velocity_range": (60, 100)},
    "dark":      {"register_center_delta": -12, "velocity_range": (70, 105)},
    "warm":      {"velocity_range": (60, 95)},
    "bright":    {"register_center_delta": +7, "velocity_range": (80, 118)},
    "aggressive":{"syncopation": 0.55, "velocity_range": (95, 125)},
    "gentle":    {"syncopation": 0.12, "velocity_range": (48, 82)},
    "driving":   {"syncopation": 0.4, "velocity_range": (90, 118)},
    "sparse":    {},  # density comes from the density field; kept for matching
}


def _tokens(text: str) -> list[str]:
    return [t for t in text.lower().replace("-", " ").replace("/", " ").split() if t]


def density_onsets_per_bar(density: str) -> int:
    d = density.strip().lower()
    if d not in DENSITY_ONSETS_PER_BAR:
        raise ValueError(f"unknown density {density!r}; expected low/med/high")
    return DENSITY_ONSETS_PER_BAR[d]


def profile_for(mood: str, style: str) -> dict[str, Any]:
    """Resolve a full generation profile from free-text mood + style.

    Style terms apply first (frame), then mood terms (refinement). Unknown words
    are ignored; an all-unknown request still yields the default profile.
    """
    prof = dict(DEFAULT_PROFILE)
    for term in _tokens(style):
        prof.update(STYLE_TERMS.get(term, {}))
    for term in _tokens(mood):
        override = MOOD_TERMS.get(term, {})
        for k, v in override.items():
            if k == "register_center_delta":
                prof["register_center"] = int(prof["register_center"]) + int(v)
            else:
                prof[k] = v
    # clamp
    prof["register_center"] = max(12, min(115, int(prof["register_center"])))
    prof["subdivision"] = max(1, int(prof["subdivision"]))
    prof["pitch_span"] = max(2, int(prof["pitch_span"]))
    prof["syncopation"] = max(0.0, min(1.0, float(prof["syncopation"])))
    lo, hi = prof["velocity_range"]
    prof["velocity_range"] = (max(1, int(lo)), min(127, int(hi)))
    return prof
