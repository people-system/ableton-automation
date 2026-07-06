"""Hardware round-trip latency math (spec §F8).

When MIDI drives an external synth and its audio is recorded back, the recorded
audio arrives *late* by the synth's trigger + converter latency. F8 measures
that offset (audio onset vs MIDI onset), stores it per hardware voice as a
**track delay**, and re-tests within tolerance. The measurement itself is a Mac
step; the arithmetic here is pure and testable.

Convention: a **positive latency** means the audio came *after* the MIDI. The
compensating track delay is the negative of the latency (pull the recording
earlier), which is what :func:`compensating_track_delay_ms` returns.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


class LatencyError(ValueError):
    pass


def seconds_per_beat(tempo_bpm: float) -> float:
    if tempo_bpm <= 0:
        raise LatencyError("tempo must be positive")
    return 60.0 / tempo_bpm


def beats_to_seconds(beats: float, tempo_bpm: float) -> float:
    return beats * seconds_per_beat(tempo_bpm)


def seconds_to_beats(seconds: float, tempo_bpm: float) -> float:
    return seconds / seconds_per_beat(tempo_bpm)


def measure_latency_ms(midi_onset_s: float, audio_onset_s: float) -> float:
    """Latency in milliseconds = how much later the audio onset is than the MIDI
    onset. Negative means the audio led (unusual; a warning-worthy measurement)."""
    return (audio_onset_s - midi_onset_s) * 1000.0


def compensating_track_delay_ms(latency_ms: float) -> float:
    """The track delay that cancels a measured latency (negative of it)."""
    return -latency_ms


def within_tolerance(measured_ms: float, stored_ms: float, *, tol_ms: float = 5.0) -> bool:
    """True if a re-measured latency matches the stored value within ``tol_ms``
    (spec §F8: "re-test within tolerance")."""
    if tol_ms < 0:
        raise LatencyError("tol_ms must be >= 0")
    return abs(measured_ms - stored_ms) <= tol_ms


@dataclass
class LatencyMeasurement:
    """A stored per-voice latency result (goes in the voice's hardware block)."""
    latency_ms: float
    tempo_bpm: float
    samples: int = 1

    @property
    def track_delay_ms(self) -> float:
        return compensating_track_delay_ms(self.latency_ms)

    def to_dict(self) -> dict[str, Any]:
        return {"latency_ms": round(self.latency_ms, 3),
                "track_delay_ms": round(self.track_delay_ms, 3),
                "tempo_bpm": self.tempo_bpm, "samples": self.samples}

    @classmethod
    def from_onsets(cls, midi_onset_s: float, audio_onset_s: float,
                    tempo_bpm: float) -> "LatencyMeasurement":
        return cls(latency_ms=measure_latency_ms(midi_onset_s, audio_onset_s),
                   tempo_bpm=tempo_bpm)
