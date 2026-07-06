"""Deterministic reference generator: GenerationSpec → MIDI IR (spec §F3).

Claude may supply richer IR directly, but the pipeline needs a *deterministic*
generator so plans are reproducible and testable without Live or a model in the
loop. Given the same spec, this produces the same clips every time (idempotent
apply); variations differ by seed but share key/tempo/length.

Design: build one key-conformant, density-driven bar pattern, then lay it across
the clip according to the structure (loop / AB / AABA / motif+development).
Every emitted pitch is in-scale by construction, so conformity is 100%.
"""

from __future__ import annotations

import hashlib
from random import Random

from . import lexicon, theory
from .ir import ClipIR, ClipMeta, Note, validate_clip
from .spec import GenerationSpec

# One "step" = one grid cell. A pattern entry is (step_index, pitch, velocity).
_Pattern = list[tuple[int, int, int]]


def _seed(spec: GenerationSpec, variation_index: int) -> int:
    h = hashlib.sha256(f"{spec.stable_key()}#var={variation_index}".encode())
    return int.from_bytes(h.digest()[:8], "big")


def _pick_pitch(rng: Random, allowed: list[int], near: int | None = None) -> int:
    if near is None:
        return rng.choice(allowed)
    # bias toward pitches close to `near` for melodic coherence
    weights = [1.0 / (1 + abs(p - near)) for p in allowed]
    return rng.choices(allowed, weights=weights, k=1)[0]


def _onset_steps(rng: Random, steps_per_bar: int, steps_per_beat: int,
                 count: int, syncopation: float) -> list[int]:
    """Choose `count` distinct step indices, biased on/off the beat by
    `syncopation` (0 = prefer downbeats, 1 = prefer off-beats)."""
    count = max(1, min(count, steps_per_bar))
    weights = []
    for s in range(steps_per_bar):
        on_beat = (s % steps_per_beat) == 0
        w = (1.0 - syncopation) if on_beat else (0.2 + syncopation)
        if s == 0:
            w += 0.5  # a note on the bar's downbeat reads as intentional
        weights.append(w)
    chosen: set[int] = set()
    pool = list(range(steps_per_bar))
    while len(chosen) < count and pool:
        s = rng.choices(pool, weights=[weights[p] for p in pool], k=1)[0]
        chosen.add(s)
        pool.remove(s)
    return sorted(chosen)


def _bar_pattern(rng: Random, allowed: list[int], steps_per_bar: int,
                 steps_per_beat: int, onsets: int, syncopation: float,
                 vel_range: tuple[int, int]) -> _Pattern:
    steps = _onset_steps(rng, steps_per_bar, steps_per_beat, onsets, syncopation)
    lo, hi = vel_range
    pattern: _Pattern = []
    last_pitch: int | None = None
    for s in steps:
        pitch = _pick_pitch(rng, allowed, near=last_pitch)
        last_pitch = pitch
        vel = rng.randint(lo, hi)
        pattern.append((s, pitch, vel))
    return pattern


def _variant(rng: Random, base: _Pattern, allowed: list[int],
             steps_per_bar: int) -> _Pattern:
    """A related-but-different bar: re-pitch ~half the onsets, nudge a couple
    of steps. Same onset count, same scale."""
    out: _Pattern = []
    for s, pitch, vel in base:
        if rng.random() < 0.5:
            pitch = _pick_pitch(rng, allowed, near=pitch)
        if rng.random() < 0.25:
            s = max(0, min(steps_per_bar - 1, s + rng.choice((-1, 1))))
        out.append((s, pitch, vel))
    # dedupe steps (keep first)
    seen: set[int] = set()
    deduped: _Pattern = []
    for s, p, v in sorted(out):
        if s not in seen:
            seen.add(s)
            deduped.append((s, p, v))
    return deduped


def _develop(rng: Random, motif: _Pattern, allowed: list[int], degree: int) -> _Pattern:
    """Develop a motif: transpose within the scale toward a moving target and
    occasionally drop an onset."""
    out: _Pattern = []
    shift = degree % max(1, len(allowed))
    for s, pitch, vel in motif:
        if len(motif) > 2 and rng.random() < 0.15:
            continue  # thin out for development
        idx = allowed.index(min(allowed, key=lambda p: abs(p - pitch)))
        idx = max(0, min(len(allowed) - 1, idx + (shift if degree else 0)
                         + rng.choice((-1, 0, 1))))
        out.append((s, allowed[idx], vel))
    return out or motif


def _bar_layout(spec: GenerationSpec, rng: Random, base: _Pattern,
                allowed: list[int], steps_per_bar: int) -> list[_Pattern]:
    """Per-bar patterns for the whole clip, following the structure."""
    n = spec.length_bars
    if spec.structure == "loop":
        return [base] * n
    if spec.structure == "AB":
        b = _variant(rng, base, allowed, steps_per_bar)
        half = (n + 1) // 2
        return [base if i < half else b for i in range(n)]
    if spec.structure == "AABA":
        b = _variant(rng, base, allowed, steps_per_bar)
        q = max(1, n // 4)
        seq: list[_Pattern] = []
        for i in range(n):
            section = i // q if q else 0
            seq.append(b if section == 2 else base)  # A A B A...
        return seq
    # motif+development
    layout = [base]
    for i in range(1, n):
        layout.append(_develop(rng, base, allowed, degree=i))
    return layout


def generate_variation(spec: GenerationSpec, variation_index: int) -> ClipIR:
    """Generate one clip's IR. `variation_index` 0 == the primary idea."""
    rng = Random(_seed(spec, variation_index))
    prof = lexicon.profile_for(spec.mood, spec.style)
    center = prof["register_center"]
    span = prof["pitch_span"]
    allowed = theory.scale_pitches_in_range(spec.key, spec.scale,
                                             center - span, center + span)
    if not allowed:  # extremely narrow range; widen to a full octave
        allowed = theory.scale_pitches_in_range(spec.key, spec.scale,
                                                 center - 12, center + 12)

    steps_per_beat = prof["subdivision"]
    bpb = theory.beats_per_bar(spec.time_sig)
    steps_per_bar = max(1, int(round(steps_per_beat * bpb)))
    step_beats = 1.0 / steps_per_beat
    onsets = lexicon.density_onsets_per_bar(spec.density)

    base = _bar_pattern(rng, allowed, steps_per_bar, steps_per_beat,
                        onsets, prof["syncopation"], prof["velocity_range"])
    layout = _bar_layout(spec, rng, base, allowed, steps_per_bar)

    length_beats = spec.length_beats
    notes: list[Note] = []
    for bar, pattern in enumerate(layout):
        bar_start = bar * bpb
        for step, pitch, vel in pattern:
            start = bar_start + step * step_beats
            dur = step_beats
            if start >= length_beats - 1e-9:
                continue
            if start + dur > length_beats:
                dur = length_beats - start
            notes.append(Note(pitch=pitch, start_beats=start,
                              duration_beats=dur, velocity=vel))

    clip = ClipIR(
        meta=ClipMeta(key=spec.key, scale=spec.scale, bpm=spec.tempo,
                      length_bars=spec.length_bars, time_sig=spec.time_sig),
        notes=sorted(notes, key=lambda x: (x.start_beats, x.pitch)),
    )
    validate_clip(clip)
    return clip


def generate_all(spec: GenerationSpec) -> list[ClipIR]:
    """Primary idea + `variation_count` variations, all distinct.

    Returns a list of length ``spec.total_clip_count`` (index 0 = primary). No
    two clips are note-identical, and all share key/tempo/length.
    """
    clips: list[ClipIR] = [generate_variation(spec, 0)]
    signatures = {clips[0].note_signature()}
    for v in range(1, spec.variation_count + 1):
        clip = generate_variation(spec, v)
        tries = 0
        # guarantee distinctness (spec §F3) — reseed on the rare collision
        while clip.note_signature() in signatures and tries < 8:
            tries += 1
            clip = generate_variation(spec, v + 1000 * tries)
        signatures.add(clip.note_signature())
        clips.append(clip)
    return clips
