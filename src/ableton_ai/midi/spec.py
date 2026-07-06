"""Generation spec: the validated, structured form of a text prompt (spec §F3).

Claude parses free text into these fields; this module owns the schema, its
validation, and structure-vocabulary normalization. The code never lets
free-form model output reach Live — it must pass through here first.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from . import theory

PROJECT_TOKEN = "ableton_ai"  # spec §4.5

SUPPORTED_STRUCTURES = ("loop", "AB", "AABA", "motif+development")
_DENSITIES = {"low", "med", "medium", "high"}

# Nearest-match table for structure vocabulary (spec §F3: anything else parses
# to the nearest supported form and says so).
_STRUCTURE_ALIASES = {
    "loop": "loop", "repeat": "loop", "ostinato": "loop", "riff": "loop",
    "ab": "AB", "verse-chorus": "AB", "binary": "AB", "call-response": "AB",
    "aaba": "AABA", "32-bar": "AABA", "song": "AABA",
    "motif+development": "motif+development", "motif": "motif+development",
    "development": "motif+development", "through-composed": "motif+development",
    "evolving": "motif+development", "theme": "motif+development",
}


class SpecError(ValueError):
    pass


def normalize_structure(structure: str) -> tuple[str, str | None]:
    """Return (canonical_structure, note). `note` is None if it was already a
    supported form, else a message explaining the substitution."""
    raw = structure.strip()
    key = raw.lower().replace(" ", "").replace("_", "")
    if raw in SUPPORTED_STRUCTURES:
        return raw, None
    # direct canonical (case-insensitive)
    for s in SUPPORTED_STRUCTURES:
        if key == s.lower().replace("+", "").replace(" ", ""):
            return s, None
    canon = _STRUCTURE_ALIASES.get(raw.lower()) or _STRUCTURE_ALIASES.get(key)
    if canon:
        return canon, f"structure {raw!r} parsed to nearest supported form {canon!r}"
    return "loop", f"structure {raw!r} not recognized; defaulted to 'loop'"


@dataclass
class GenerationSpec:
    key: str
    scale: str
    tempo: float                 # bpm
    mood: str = ""
    style: str = ""
    density: str = "med"
    length_bars: int = 8
    structure: str = "loop"
    variation_count: int = 0     # number of variations *in addition to* primary
    time_sig: tuple[int, int] = (4, 4)
    descriptor: str = "idea"     # feeds the naming convention
    date: str = "00000000"       # yyyymmdd; supplied by caller (keeps plans idempotent)
    project: str = PROJECT_TOKEN
    structure_note: str | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        # key / scale
        theory.key_pc(self.key)                 # raises on bad key
        self.scale = theory.normalize_scale(self.scale)
        # tempo
        if not (self.tempo and self.tempo > 0):
            raise SpecError(f"tempo must be positive, got {self.tempo!r}")
        # density
        self.density = self.density.strip().lower()
        if self.density not in _DENSITIES:
            raise SpecError(f"density {self.density!r} must be one of low/med/high")
        # length
        self.length_bars = int(self.length_bars)
        if self.length_bars < 1:
            raise SpecError("length_bars must be >= 1")
        # variations
        self.variation_count = int(self.variation_count)
        if self.variation_count < 0:
            raise SpecError("variation_count must be >= 0")
        # time signature
        self.time_sig = tuple(self.time_sig)  # type: ignore[assignment]
        theory.beats_per_bar(self.time_sig)     # raises on bad sig
        # structure (normalize, remember any substitution)
        canon, note = normalize_structure(self.structure)
        self.structure = canon
        self.structure_note = note
        # descriptor -> naming-safe slug
        self.descriptor = _slug(self.descriptor) or "idea"

    # -- naming helpers (spec §4.5) --
    @property
    def key_token(self) -> str:
        # e.g. key='D', scale='minor' -> 'Dmin'; key='F#' -> 'F#min'
        letter = self.key.strip().capitalize()
        return f"{letter}{theory.SCALE_ABBREV.get(self.scale, self.scale)}"

    @property
    def length_beats(self) -> float:
        return theory.bars_to_beats(self.length_bars, self.time_sig)

    @property
    def total_clip_count(self) -> int:
        return self.variation_count + 1  # primary + variations

    # -- serialization --
    def to_dict(self) -> dict[str, Any]:
        return {
            "key": self.key, "scale": self.scale, "tempo": self.tempo,
            "mood": self.mood, "style": self.style, "density": self.density,
            "length_bars": self.length_bars, "structure": self.structure,
            "variation_count": self.variation_count,
            "time_sig": list(self.time_sig), "descriptor": self.descriptor,
            "date": self.date, "project": self.project,
            "structure_note": self.structure_note,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "GenerationSpec":
        return cls(
            key=d["key"], scale=d["scale"], tempo=float(d["tempo"]),
            mood=d.get("mood", ""), style=d.get("style", ""),
            density=d.get("density", "med"),
            length_bars=int(d.get("length_bars", 8)),
            structure=d.get("structure", "loop"),
            variation_count=int(d.get("variation_count", 0)),
            time_sig=tuple(d.get("time_sig", (4, 4))),  # type: ignore[arg-type]
            descriptor=d.get("descriptor", "idea"),
            date=d.get("date", "00000000"),
            project=d.get("project", PROJECT_TOKEN),
        )

    def stable_key(self) -> str:
        """Deterministic string identity used to seed generation."""
        d = self.to_dict()
        d.pop("structure_note", None)
        return "|".join(f"{k}={d[k]}" for k in sorted(d))


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.strip().lower()).strip("-")
