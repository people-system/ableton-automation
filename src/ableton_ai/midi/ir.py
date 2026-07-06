"""MIDI Intermediate Representation (spec §4.1).

All generation and editing operates on the IR; only the apply step (:mod:`apply`)
translates it to Live's wire format. Beats are quarter-note beats (floats).
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any

from . import theory


@dataclass(frozen=True)
class Note:
    pitch: int              # MIDI note 0–127
    start_beats: float
    duration_beats: float
    velocity: int = 100     # 1–127
    mute: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "pitch": self.pitch,
            "start_beats": round(self.start_beats, 6),
            "duration_beats": round(self.duration_beats, 6),
            "velocity": self.velocity,
            "mute": self.mute,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Note":
        return cls(
            pitch=int(d["pitch"]),
            start_beats=float(d["start_beats"]),
            duration_beats=float(d["duration_beats"]),
            velocity=int(d.get("velocity", 100)),
            mute=bool(d.get("mute", False)),
        )


@dataclass
class ClipMeta:
    key: str
    scale: str
    bpm: float
    length_bars: int
    time_sig: tuple[int, int] = (4, 4)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["time_sig"] = list(self.time_sig)
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "ClipMeta":
        return cls(
            key=d["key"], scale=d["scale"], bpm=float(d["bpm"]),
            length_bars=int(d["length_bars"]),
            time_sig=tuple(d.get("time_sig", (4, 4))),  # type: ignore[arg-type]
        )

    @property
    def length_beats(self) -> float:
        return theory.bars_to_beats(self.length_bars, self.time_sig)


@dataclass
class ClipIR:
    meta: ClipMeta
    notes: list[Note] = field(default_factory=list)

    # -- serialization --
    def to_dict(self) -> dict[str, Any]:
        return {"meta": self.meta.to_dict(),
                "notes": [n.to_dict() for n in self.notes]}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "ClipIR":
        return cls(meta=ClipMeta.from_dict(d["meta"]),
                   notes=[Note.from_dict(n) for n in d.get("notes", [])])

    # -- queries --
    @property
    def length_beats(self) -> float:
        return self.meta.length_beats

    @property
    def onset_count(self) -> int:
        return sum(1 for n in self.notes if not n.mute)

    def pitches(self) -> list[int]:
        return [n.pitch for n in self.notes]

    def note_signature(self) -> tuple:
        """Order-independent identity of the note content — used to check that
        two variations are not note-identical (spec §F3)."""
        return tuple(sorted(
            (n.pitch, round(n.start_beats, 6), round(n.duration_beats, 6),
             n.velocity, n.mute)
            for n in self.notes
        ))


class IRValidationError(ValueError):
    pass


def validate_clip(clip: ClipIR) -> None:
    """Structural sanity: notes fit the clip, values in range. Raises on failure."""
    length = clip.length_beats
    for i, n in enumerate(clip.notes):
        if not (0 <= n.pitch <= 127):
            raise IRValidationError(f"note {i}: pitch {n.pitch} out of 0–127")
        if not (1 <= n.velocity <= 127):
            raise IRValidationError(f"note {i}: velocity {n.velocity} out of 1–127")
        if n.start_beats < 0:
            raise IRValidationError(f"note {i}: negative start {n.start_beats}")
        if n.duration_beats <= 0:
            raise IRValidationError(f"note {i}: non-positive duration {n.duration_beats}")
        if n.start_beats + n.duration_beats > length + 1e-6:
            raise IRValidationError(
                f"note {i}: extends past clip end "
                f"({n.start_beats}+{n.duration_beats} > {length})"
            )
