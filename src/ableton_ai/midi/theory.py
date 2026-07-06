"""Music theory primitives: keys, scales, key/scale conformity, bar↔beat math.

Pure Python, no Ableton. Pitch classes are integers 0–11 (C=0). MIDI note
numbers are the usual 0–127 with note 60 = C (octave labeling is irrelevant to
generation; only pitch class matters for conformity).
"""

from __future__ import annotations

from typing import Iterable, Sequence

# Pitch class of each note name. Both sharp and flat spellings accepted.
_NOTE_PC = {
    "C": 0, "C#": 1, "DB": 1, "D": 2, "D#": 3, "EB": 3, "E": 4, "FB": 4,
    "E#": 5, "F": 5, "F#": 6, "GB": 6, "G": 7, "G#": 8, "AB": 8, "A": 9,
    "A#": 10, "BB": 10, "B": 11, "CB": 11,
}

# Scale intervals (semitones from the root). Aliases share a canonical set.
SCALES: dict[str, tuple[int, ...]] = {
    "major": (0, 2, 4, 5, 7, 9, 11),
    "ionian": (0, 2, 4, 5, 7, 9, 11),
    "minor": (0, 2, 3, 5, 7, 8, 10),          # natural minor
    "natural_minor": (0, 2, 3, 5, 7, 8, 10),
    "aeolian": (0, 2, 3, 5, 7, 8, 10),
    "harmonic_minor": (0, 2, 3, 5, 7, 8, 11),
    "melodic_minor": (0, 2, 3, 5, 7, 9, 11),
    "dorian": (0, 2, 3, 5, 7, 9, 10),
    "phrygian": (0, 1, 3, 5, 7, 8, 10),
    "lydian": (0, 2, 4, 6, 7, 9, 11),
    "mixolydian": (0, 2, 4, 5, 7, 9, 10),
    "locrian": (0, 1, 3, 5, 6, 8, 10),
    "major_pentatonic": (0, 2, 4, 7, 9),
    "minor_pentatonic": (0, 3, 5, 7, 10),
    "blues": (0, 3, 5, 6, 7, 10),
    "chromatic": tuple(range(12)),
}

#: Short tokens for the naming convention (spec §4.5), e.g. "Dmin".
SCALE_ABBREV = {
    "major": "maj", "ionian": "maj",
    "minor": "min", "natural_minor": "min", "aeolian": "min",
    "harmonic_minor": "hmin", "melodic_minor": "mmin",
    "dorian": "dor", "phrygian": "phr", "lydian": "lyd",
    "mixolydian": "mix", "locrian": "loc",
    "major_pentatonic": "majpent", "minor_pentatonic": "minpent",
    "blues": "blues", "chromatic": "chr",
}


class TheoryError(ValueError):
    """Unknown key or scale."""


def normalize_scale(scale: str) -> str:
    s = scale.strip().lower().replace("-", "_").replace(" ", "_")
    if s not in SCALES:
        raise TheoryError(f"unknown scale {scale!r}; known: {sorted(SCALES)}")
    return s


def key_pc(key: str) -> int:
    """Pitch class (0–11) of a key name like 'D', 'F#', 'Bb'."""
    k = key.strip().upper()
    if k not in _NOTE_PC:
        raise TheoryError(f"unknown key {key!r}")
    return _NOTE_PC[k]


def scale_pitch_classes(key: str, scale: str) -> set[int]:
    """The set of pitch classes in `key scale`, e.g. D minor → {2,4,5,7,9,10,0}."""
    root = key_pc(key)
    return {(root + iv) % 12 for iv in SCALES[normalize_scale(scale)]}


def in_scale(pitch: int, key: str, scale: str) -> bool:
    return (pitch % 12) in scale_pitch_classes(key, scale)


def nonconforming(pitches: Iterable[int], key: str, scale: str) -> list[int]:
    """Return the pitches whose pitch class is outside `key scale`."""
    pcs = scale_pitch_classes(key, scale)
    return [p for p in pitches if (p % 12) not in pcs]


def conformity(pitches: Sequence[int], key: str, scale: str) -> float:
    """Fraction (0–1) of pitches that conform to the key/scale."""
    pitches = list(pitches)
    if not pitches:
        return 1.0
    bad = len(nonconforming(pitches, key, scale))
    return (len(pitches) - bad) / len(pitches)


def scale_pitches_in_range(key: str, scale: str, lo: int, hi: int) -> list[int]:
    """All in-scale MIDI notes within [lo, hi] (inclusive), ascending."""
    pcs = scale_pitch_classes(key, scale)
    lo = max(0, lo)
    hi = min(127, hi)
    return [n for n in range(lo, hi + 1) if (n % 12) in pcs]


# --- bar / beat conversion ---------------------------------------------------

def beats_per_bar(time_sig: Sequence[int]) -> float:
    """Beats (quarter-note beats, as Live counts clip time) per bar.

    4/4 → 4.0, 3/4 → 3.0, 6/8 → 3.0, 7/8 → 3.5. A "beat" here is a quarter note,
    matching Ableton's clip time unit used by create_clip/add_notes_to_clip.
    """
    num, den = time_sig
    if num <= 0 or den <= 0:
        raise TheoryError(f"invalid time signature {time_sig!r}")
    return num * (4.0 / den)


def bars_to_beats(bars: float, time_sig: Sequence[int]) -> float:
    return bars * beats_per_bar(time_sig)


def beats_to_bars(beats: float, time_sig: Sequence[int]) -> float:
    return beats / beats_per_bar(time_sig)
