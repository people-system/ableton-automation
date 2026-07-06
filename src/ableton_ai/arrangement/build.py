"""Arrangement planner (spec §F7).

Deterministic and **Live-free**: turns a structure + a set of source clips + a
requested length into a validated section plan. Density drives *how many* tracks
play in each section (intro = the foundational few, dense = all), so the density
change is visible in the plan (and later verifiable from arrangement read-back).
Each section gets a named cue point; every clip placement lands on its section's
bar line.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from ..midi import theory
from . import sections as sect
from .plan import Placement, Section, build_arrangement_plan


@dataclass(frozen=True)
class TrackClip:
    """A source Session clip to arrange, in priority order (foundational first)."""
    track_index: int
    clip_index: int
    name: str = ""


def bars_from_duration(duration_seconds: float, tempo: float,
                       time_sig: tuple[int, int] = (4, 4)) -> int:
    """Whole bars closest to ``duration_seconds`` at ``tempo``."""
    if duration_seconds <= 0 or tempo <= 0:
        raise ValueError("duration and tempo must be positive")
    beats = duration_seconds * tempo / 60.0
    bars = round(beats / theory.beats_per_bar(time_sig))
    return max(1, bars)


def _active_count(density: str, n: int) -> int:
    frac = {"low": 0.34, "med": 0.67, "high": 1.0}.get(density, 0.67)
    return max(1, min(n, math.ceil(n * frac)))


def build_arrangement(
    tracks: list[TrackClip],
    *,
    total_bars: int | None = None,
    duration_seconds: float | None = None,
    structure: str = sect.DEFAULT_STRUCTURE,
    tempo: float = 120.0,
    time_sig: tuple[int, int] = (4, 4),
    created_for: str = "",
) -> dict[str, Any]:
    """Build + validate an ``arrangement`` plan.

    Provide either ``total_bars`` or ``duration_seconds`` (+ ``tempo``). Tracks
    are used in priority order: lower-density sections use the leading tracks,
    dense sections use all of them.
    """
    if not tracks:
        raise ValueError("need at least one source track/clip to arrange")
    if total_bars is None:
        if duration_seconds is None:
            raise ValueError("provide total_bars or duration_seconds")
        total_bars = bars_from_duration(duration_seconds, tempo, time_sig)

    slots = sect.structure(structure)
    lengths = sect.allocate_bars(slots, total_bars)
    bpb = theory.beats_per_bar(time_sig)

    out_sections: list[Section] = []
    start_bar = 0
    for i, (slot, length_bars) in enumerate(zip(slots, lengths)):
        density = sect.SECTION_DENSITY[slot.kind]
        active = tracks[: _active_count(density, len(tracks))]
        start_beats = start_bar * bpb
        length_beats = length_bars * bpb
        placements = [
            Placement(track_index=t.track_index, clip_index=t.clip_index,
                      start_beats=start_beats, length_beats=length_beats,
                      name=f"[AI] {slot.label}:{t.name or f'trk{t.track_index}'}")
            for t in active
        ]
        cue_name = f"{i + 1:02d} {slot.label}"
        out_sections.append(Section(
            name=slot.label, kind=slot.kind, density=density,
            start_bar=start_bar, length_bars=length_bars, cue_name=cue_name,
            placements=placements))
        start_bar += length_bars

    return build_arrangement_plan(
        out_sections, tempo=tempo, time_sig=time_sig,
        created_for=created_for or f"{structure} arrangement, {total_bars} bars")
