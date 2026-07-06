"""Named musical automation moves (spec §F6).

A small, data-driven catalogue mapping a **move name** (the words a producer
uses — "filter sweep", "reverb swell", "volume fade") to a curve + a contract
target. This is the automation analogue of F5's descriptor lexicon, seeded from
LivePilot ``automation-as-music.md`` (which shapes are musical for which moves).

Each move builds an :class:`Envelope` over a clip; callers may override the
curve span and endpoints. Targets are contract macros / whitelisted params, so
the writable-surface rule is inherited from :mod:`ableton_ai.voice.macros`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from ..voice import macros
from . import curves
from .envelope import AutomationTarget, Envelope


@dataclass(frozen=True)
class Move:
    name: str
    target_kind: str
    target_ref: str          # macro id/name or whitelisted param name
    curve: str               # curves function name
    defaults: dict[str, Any]
    rationale: str


#: The named moves. Filter/EQ ride Brightness (M1); sends ride Space (M7);
#: LFO depth rides Motion (M5); volume rides a whitelisted gain param.
MOVES: dict[str, Move] = {
    "filter_sweep": Move("filter_sweep", macros.MACRO, "M1", "s_curve",
                         {"start": 0.2, "end": 0.9},
                         "open the filter with a settling s-curve (build-up)"),
    "eq_sweep": Move("eq_sweep", macros.MACRO, "M1", "linear",
                     {"start": 0.4, "end": 0.75},
                     "linear tone lift via Brightness/EQ macro"),
    "reverb_send": Move("reverb_send", macros.MACRO, "M7", "exponential",
                        {"start": 0.05, "end": 0.8, "curve": 2.5},
                        "exponential reverb-send swell (swelling space)"),
    "delay_send": Move("delay_send", macros.MACRO, "M7", "exponential",
                       {"start": 0.0, "end": 0.6, "curve": 2.0},
                       "delay/space send throw via Space macro"),
    "lfo_depth": Move("lfo_depth", macros.MACRO, "M5", "s_curve",
                      {"start": 0.1, "end": 0.7},
                      "raise modulation/LFO depth over the section"),
    "volume_fade": Move("volume_fade", macros.DEVICE_PARAM, "gain", "linear",
                        {"start": 1.0, "end": 0.0},
                        "linear volume fade-out on a whitelisted gain param"),
}

_CURVE_FUNCS: dict[str, Callable[..., list]] = {
    "linear": curves.linear,
    "exponential": curves.exponential,
    "s_curve": curves.s_curve,
    "stepped": curves.stepped,
    "constant": curves.constant,
    "lfo": curves.lfo,
}


class UnknownMoveError(KeyError):
    pass


def move_names() -> list[str]:
    return sorted(MOVES)


def build_move(name: str, clip_length_beats: float, *,
               start_beats: float = 0.0, end_beats: float | None = None,
               **curve_overrides: Any) -> Envelope:
    """Build an :class:`Envelope` for a named move over ``[start_beats,
    end_beats]`` (defaults to the whole clip). ``curve_overrides`` tweak the
    curve (e.g. ``start=0.3, points=32``)."""
    if name not in MOVES:
        raise UnknownMoveError(f"unknown move {name!r}; known: {move_names()}")
    spec = MOVES[name]
    end_beats = clip_length_beats if end_beats is None else end_beats
    params = {**spec.defaults, **curve_overrides}
    bps = _CURVE_FUNCS[spec.curve](start_beats, end_beats, **params)
    return Envelope(
        target=AutomationTarget.resolve(spec.target_kind, spec.target_ref),
        breakpoints=bps, clip_length_beats=clip_length_beats,
        curve_name=spec.curve, rationale=spec.rationale,
    )
