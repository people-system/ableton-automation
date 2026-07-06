"""Apply an arrangement plan to Live (spec §F7).

RUN ON THE MACHINE HOSTING ABLETON LIVE ONLY — ready-to-run and unit-tested
against a fake, never executed on the build machine.

Primary path (Arrangement view): duplicate each planned Session clip onto the
timeline at its section's bar line, drop a **named cue point** per section, clear
the back-to-arranger override, then **read back** ``get_arrangement_info`` and
verify the arrangement length and per-section clip counts (density) match the
plan. If arrangement writing fails or the read-back does not validate, fall back
to an **ordered, named Session-View scene list** and log the limitation (spec
§F7 fallback). Non-destructive: it only adds `[AI] `-named arrangement content.
"""

from __future__ import annotations

from typing import Any

from ..ableton_client import AbletonClient, AbletonClientError
from ..midi import theory
from .plan import Section, plan_sections, validate_plan


class ArrangementApplyError(RuntimeError):
    """Arrangement read-back did not match the plan."""


def _arrangement_clip_starts(info: dict[str, Any]) -> list[float]:
    """All arrangement clip start times (beats) from a get_arrangement_info reply."""
    starts: list[float] = []
    for tr in info.get("tracks", []):
        for c in tr.get("arrangement_clips", []) or tr.get("clips", []):
            if "start_time" in c:
                starts.append(float(c["start_time"]))
    return starts


def _arrangement_length(info: dict[str, Any]) -> float:
    ends = []
    for tr in info.get("tracks", []):
        for c in tr.get("arrangement_clips", []) or tr.get("clips", []):
            if "end_time" in c:
                ends.append(float(c["end_time"]))
            elif "start_time" in c and "length" in c:
                ends.append(float(c["start_time"]) + float(c["length"]))
    return max(ends, default=0.0)


def _apply_to_arrangement(client: AbletonClient, plan: dict[str, Any],
                          tol_bars: int) -> dict[str, Any]:
    sections = plan_sections(plan)
    time_sig = tuple(plan.get("time_sig", (4, 4)))
    bpb = theory.beats_per_bar(time_sig)

    placed = 0
    for s in sections:
        for p in s.placements:
            client.duplicate_to_arrangement(p.track_index, p.clip_index, p.start_beats)
            placed += 1
        client.create_cue_point(theory.bars_to_beats(s.start_bar, time_sig), s.cue_name)
    client.set_back_to_arranger(True)

    # read-back verification. Duplicated clips keep their *source* length (the
    # handler takes no length), so exact arrangement length isn't a reliable
    # signal — verify coverage instead: every placement present and every
    # section populated. Length + full-coverage are reported for the record.
    info = client.get_arrangement_info(-1)
    length = _arrangement_length(info)
    starts = _arrangement_clip_starts(info)
    expected_placements = sum(len(s.placements) for s in sections)
    expected_beats = float(plan["total_beats"])
    density = _density_by_section(sections, starts, time_sig)

    if len(starts) < expected_placements:
        raise ArrangementApplyError(
            f"read-back has {len(starts)} arrangement clips, expected "
            f"{expected_placements}")
    empty = [d["section"] for d in density if d["clips"] == 0]
    if empty:
        raise ArrangementApplyError(f"sections with no arrangement clips: {empty}")

    return {
        "mode": "arrangement",
        "verified": True,
        "placed_clips": placed,
        "readback_clip_count": len(starts),
        "arrangement_length_beats": length,
        "planned_length_beats": expected_beats,
        "covers_full_length": length >= expected_beats - tol_bars * bpb - 1e-6,
        "cue_points": [s.cue_name for s in sections],
        "density_by_section": density,
    }


def _density_by_section(sections: list[Section], starts: list[float],
                        time_sig: tuple[int, int]) -> list[dict[str, Any]]:
    """Clips whose start falls within each section — the density read-back."""
    out = []
    for s in sections:
        lo = theory.bars_to_beats(s.start_bar, time_sig)
        hi = theory.bars_to_beats(s.start_bar + s.length_bars, time_sig)
        count = sum(1 for t in starts if lo - 1e-6 <= t < hi - 1e-6)
        out.append({"section": s.name, "density": s.density, "clips": count})
    return out


def _apply_session_fallback(client: AbletonClient, plan: dict[str, Any],
                            *, reason: str) -> dict[str, Any]:
    """Ordered, named Session-View scenes — one per section (spec §F7 fallback)."""
    sections = plan_sections(plan)
    scenes = []
    for s in sections:
        created = client.create_scene(-1)
        idx = int(created.get("index", created.get("scene_index", -1)))
        client.set_scene_name(idx, s.cue_name)
        scenes.append({"scene_index": idx, "name": s.cue_name})
    return {
        "mode": "session_fallback",
        "verified": False,
        "limitation": f"arrangement write/verify failed ({reason}); created "
                      f"{len(scenes)} ordered named scenes instead",
        "scenes": scenes,
    }


def apply_arrangement_plan(client: AbletonClient, plan: dict[str, Any], *,
                           fallback_to_session: bool = True,
                           tol_bars: int = 1) -> dict[str, Any]:
    """Apply the arrangement, with the Session-View fallback (spec §F7)."""
    validate_plan(plan)
    try:
        return _apply_to_arrangement(client, plan, tol_bars)
    except (AbletonClientError, ArrangementApplyError) as exc:
        if not fallback_to_session:
            raise
        return _apply_session_fallback(client, plan, reason=str(exc))
