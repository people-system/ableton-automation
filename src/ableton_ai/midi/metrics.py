"""Measurable checks over the IR (spec §F3): density and variation distance.

Pure functions so the acceptance properties — "density is a real control",
"variations are distinct but related" — are unit-testable without Ableton.
"""

from __future__ import annotations

from .ir import ClipIR


def onsets_per_bar(clip: ClipIR) -> float:
    """Mean note onsets per bar — the measurable meaning of `density`."""
    return clip.onset_count / clip.meta.length_bars


def _event_set(clip: ClipIR) -> set[tuple[int, float]]:
    return {(n.pitch, round(n.start_beats, 4)) for n in clip.notes if not n.mute}


def variation_distance(a: ClipIR, b: ClipIR) -> float:
    """Jaccard distance over (pitch, start) events. 0.0 = note-identical,
    1.0 = no shared onsets."""
    sa, sb = _event_set(a), _event_set(b)
    union = sa | sb
    if not union:
        return 0.0
    return len(sa ^ sb) / len(union)


def shares_musical_frame(a: ClipIR, b: ClipIR) -> bool:
    """True if two clips share key, scale, tempo, length, and time signature
    (variations must stay related, spec §F3)."""
    return (
        a.meta.key == b.meta.key
        and a.meta.scale == b.meta.scale
        and a.meta.bpm == b.meta.bpm
        and a.meta.length_bars == b.meta.length_bars
        and tuple(a.meta.time_sig) == tuple(b.meta.time_sig)
    )


def min_pairwise_distance(clips: list[ClipIR]) -> float:
    """Smallest distance between any two clips (0 would mean a duplicate)."""
    if len(clips) < 2:
        return 1.0
    return min(
        variation_distance(clips[i], clips[j])
        for i in range(len(clips))
        for j in range(i + 1, len(clips))
    )
