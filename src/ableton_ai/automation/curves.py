"""Pure automation curve generators (spec §F6).

Each generator returns a list of :class:`Breakpoint` (``time_beats``, normalized
``value`` 0..1). They are pure and deterministic, so the musical acceptance
properties — a sweep is monotonic, a fade is smooth (no step over a threshold),
an LFO has the right period — are unit-testable without Ableton.

Breakpoint *density* is configurable via ``points``: more breakpoints ⇒ smaller
value steps between them. :func:`points_for_smoothness` picks a density that
keeps every step under a given threshold (the "no step > smoothness threshold"
requirement). The remote-script handler interpolates linearly between the
breakpoints we send, so a smooth curve just needs enough points.

Seeded by LivePilot ``automation-as-music.md`` (which shapes are musical). MIT.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Callable


@dataclass(frozen=True)
class Breakpoint:
    time_beats: float
    value: float          # normalized 0..1

    def to_wire(self) -> dict[str, float]:
        """The remote-script envelope point shape: ``{time, value}``."""
        return {"time": round(self.time_beats, 6), "value": round(self.value, 6)}

    def to_dict(self) -> dict[str, float]:
        return {"time_beats": round(self.time_beats, 6), "value": round(self.value, 6)}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Breakpoint":
        t = d["time_beats"] if "time_beats" in d else d["time"]
        return cls(time_beats=float(t), value=float(d["value"]))


class CurveError(ValueError):
    pass


def _clamp01(v: float) -> float:
    return 0.0 if v < 0.0 else 1.0 if v > 1.0 else v


def _check_span(start_beats: float, end_beats: float, points: int) -> None:
    if end_beats <= start_beats:
        raise CurveError(f"end_beats ({end_beats}) must be > start_beats ({start_beats})")
    if points < 2:
        raise CurveError(f"points must be >= 2, got {points}")


def _sample(start_beats: float, end_beats: float, points: int,
            f: Callable[[float], float]) -> list[Breakpoint]:
    """Sample ``f`` (a function of frac in [0,1] → value) at ``points`` evenly
    spaced times across the span, clamping values to 0..1."""
    span = end_beats - start_beats
    out: list[Breakpoint] = []
    for i in range(points):
        frac = i / (points - 1)
        out.append(Breakpoint(start_beats + frac * span, _clamp01(f(frac))))
    return out


def points_for_smoothness(start: float, end: float, max_step: float) -> int:
    """Fewest breakpoints so no consecutive value delta exceeds ``max_step``
    (for a monotonic ramp). Always >= 2."""
    if max_step <= 0:
        raise CurveError("max_step must be positive")
    return max(2, math.ceil(abs(end - start) / max_step) + 1)


# --- monotonic ramps ---------------------------------------------------------

def linear(start_beats: float, end_beats: float, start: float, end: float,
           *, points: int = 8) -> list[Breakpoint]:
    """Straight ramp A→B. Mechanical but exact — build-ups, simple fades."""
    _check_span(start_beats, end_beats, points)
    return _sample(start_beats, end_beats, points, lambda f: start + f * (end - start))


def exponential(start_beats: float, end_beats: float, start: float, end: float,
                *, curve: float = 2.0, points: int = 16) -> list[Breakpoint]:
    """Slow-start, accelerating ramp (``curve`` > 1). Perceived as "building" —
    dramatic filter sweeps, swelling reverb sends."""
    _check_span(start_beats, end_beats, points)
    if curve <= 0:
        raise CurveError("curve must be positive")
    return _sample(start_beats, end_beats, points,
                   lambda f: start + (f ** curve) * (end - start))


def s_curve(start_beats: float, end_beats: float, start: float, end: float,
            *, points: int = 16) -> list[Breakpoint]:
    """Smoothstep A→B: slow start, fast middle, slow settle. The natural
    transition shape — crossfades, sweeps that arrive gently."""
    _check_span(start_beats, end_beats, points)
    return _sample(start_beats, end_beats, points,
                   lambda f: start + (3 * f * f - 2 * f * f * f) * (end - start))


# --- stepped / static --------------------------------------------------------

def stepped(start_beats: float, end_beats: float, start: float, end: float,
            *, steps: int = 4) -> list[Breakpoint]:
    """Staircase from ``start`` to ``end`` in ``steps`` discrete holds — sample-
    and-hold / rhythmic gate feel. Emits a flat pair per step (never ramps)."""
    _check_span(start_beats, end_beats, steps + 1)
    if steps < 1:
        raise CurveError("steps must be >= 1")
    span = end_beats - start_beats
    out: list[Breakpoint] = []
    for i in range(steps):
        level = _clamp01(start + (end - start) * (i / max(1, steps - 1))) if steps > 1 else start
        t0 = start_beats + span * (i / steps)
        t1 = start_beats + span * ((i + 1) / steps)
        out.append(Breakpoint(t0, level))
        out.append(Breakpoint(t1 - 1e-6, level))   # hold flat to the step edge
    return out


def constant(start_beats: float, end_beats: float, value: float) -> list[Breakpoint]:
    """A flat line at ``value`` — a deliberate static hold / override."""
    _check_span(start_beats, end_beats, 2)
    v = _clamp01(value)
    return [Breakpoint(start_beats, v), Breakpoint(end_beats, v)]


# --- periodic (non-monotonic) ------------------------------------------------

_SHAPES = ("sine", "triangle", "saw")


def lfo(start_beats: float, end_beats: float, *, center: float = 0.5,
        depth: float = 0.5, cycles: float = 4.0, shape: str = "sine",
        points_per_cycle: int = 16) -> list[Breakpoint]:
    """Periodic modulation around ``center`` by ±``depth`` for ``cycles`` cycles
    across the span — LFO-depth moves, rhythmic filter/pan wobble. Non-monotonic
    by design; values clamp to 0..1."""
    if shape not in _SHAPES:
        raise CurveError(f"shape must be one of {_SHAPES}, got {shape!r}")
    if cycles <= 0:
        raise CurveError("cycles must be positive")
    points = max(2, int(round(points_per_cycle * cycles)) + 1)
    _check_span(start_beats, end_beats, points)

    def wave(f: float) -> float:
        phase = f * cycles
        if shape == "sine":
            osc = math.sin(2 * math.pi * phase)
        elif shape == "triangle":
            osc = 2 * abs(2 * (phase % 1.0) - 1) - 1
        else:  # saw
            osc = 2 * (phase % 1.0) - 1
        return center + depth * osc

    return _sample(start_beats, end_beats, points, wave)


# --- analysis helpers (used by tests + smoothness checks) --------------------

def max_step(bps: list[Breakpoint]) -> float:
    """Largest absolute value change between consecutive breakpoints."""
    return max((abs(bps[i + 1].value - bps[i].value) for i in range(len(bps) - 1)),
               default=0.0)


def is_monotonic(bps: list[Breakpoint]) -> bool:
    """True if the values are non-decreasing or non-increasing throughout."""
    vals = [b.value for b in bps]
    up = all(vals[i] <= vals[i + 1] + 1e-9 for i in range(len(vals) - 1))
    down = all(vals[i] >= vals[i + 1] - 1e-9 for i in range(len(vals) - 1))
    return up or down
