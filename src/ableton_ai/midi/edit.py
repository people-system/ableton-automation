"""Pure IR edit operations (spec §F4).

Read-modify-write on a clip is split so that the *modify* is pure Python — no
Ableton, no wall-clock — exactly like generation is. Each function takes a
:class:`ClipIR` and returns a **new** ``ClipIR``; the input is never mutated
(:class:`Note` is frozen and the note list is rebuilt), which is what lets the
"original preserved" guarantee (spec §F4) be unit-tested without Live.

Operations:

  * :func:`quantize`   — snap onsets to a grid (partial strength supported)
  * :func:`swing`      — delay off-grid subdivisions
  * :func:`humanize`   — deterministic, seeded timing/velocity jitter
  * :func:`transpose`  — chromatic pitch shift (out-of-range notes dropped)
  * :func:`transpose_diatonic` — move within the key/scale (stays conformant)
  * :func:`set_length` — change clip length, trimming/dropping overhang
  * :func:`set_loop` / :func:`loop_full` — loop region as plain data

Loop is a Live *clip property*, not note content, so it is modelled by the
small :class:`LoopSpec` beside the note transforms rather than being folded into
the F3 :class:`ClipIR` (whose serialization must stay byte-stable for F3).
"""

from __future__ import annotations

from dataclasses import dataclass
from random import Random
from typing import Any

from . import theory
from .ir import ClipIR, ClipMeta, Note, validate_clip

# --- helpers -----------------------------------------------------------------


def _sorted(notes: list[Note]) -> list[Note]:
    return sorted(notes, key=lambda n: (n.start_beats, n.pitch))


def _rebuild(clip: ClipIR, notes: list[Note], *, meta: ClipMeta | None = None,
             validate: bool = True) -> ClipIR:
    out = ClipIR(meta=meta or clip.meta, notes=_sorted(notes))
    if validate:
        validate_clip(out)
    return out


def _clip_to_length(start: float, dur: float, length: float) -> float | None:
    """Trim a note to fit [0, length]; return the (possibly shortened) duration,
    or ``None`` if the note no longer starts inside the clip."""
    if start >= length - 1e-9:
        return None
    return min(dur, length - start)


# --- onset transforms --------------------------------------------------------


def quantize(clip: ClipIR, grid_beats: float, *, strength: float = 1.0) -> ClipIR:
    """Snap note onsets toward the nearest multiple of ``grid_beats``.

    ``strength`` in [0, 1] moves each onset that fraction of the way to the grid
    (1.0 = hard-quantized, 0.5 = half-way). Durations are unchanged; a note is
    re-trimmed if the move would push it past the clip end.
    """
    if grid_beats <= 0:
        raise ValueError(f"grid_beats must be positive, got {grid_beats!r}")
    strength = max(0.0, min(1.0, strength))
    length = clip.length_beats
    out: list[Note] = []
    for n in clip.notes:
        target = round(n.start_beats / grid_beats) * grid_beats
        new_start = n.start_beats + strength * (target - n.start_beats)
        new_start = max(0.0, new_start)
        dur = _clip_to_length(new_start, n.duration_beats, length)
        if dur is None:
            continue
        out.append(Note(n.pitch, new_start, dur, n.velocity, n.mute))
    return _rebuild(clip, out)


def swing(clip: ClipIR, amount: float, *, subdivision_beats: float = 0.5) -> ClipIR:
    """Delay notes that fall on odd subdivisions (the "and" of the beat).

    ``amount`` in [0, 1) delays each off-subdivision onset by
    ``amount * subdivision_beats * 0.5`` — so even at the maximum it moves less
    than half-way to the next grid line and never crosses it. On-grid (even)
    subdivisions are untouched, so the pulse stays put while the offbeats lay
    back.
    """
    if subdivision_beats <= 0:
        raise ValueError("subdivision_beats must be positive")
    amount = max(0.0, min(1.0, amount))
    delay = amount * subdivision_beats * 0.5
    length = clip.length_beats
    out: list[Note] = []
    for n in clip.notes:
        idx = round(n.start_beats / subdivision_beats)
        on_grid = abs(n.start_beats - idx * subdivision_beats) < 1e-6
        new_start = n.start_beats + delay if (on_grid and idx % 2 == 1) else n.start_beats
        dur = _clip_to_length(new_start, n.duration_beats, length)
        if dur is None:
            continue
        out.append(Note(n.pitch, new_start, dur, n.velocity, n.mute))
    return _rebuild(clip, out)


def humanize(clip: ClipIR, *, timing_beats: float = 0.0, velocity: int = 0,
             seed: int = 0) -> ClipIR:
    """Add deterministic, seeded jitter to timing and velocity.

    ``timing_beats`` is the max +/- onset shift (beats); ``velocity`` the max
    +/- velocity change. Deterministic in ``seed`` so the result is reproducible
    and testable (same idea as the seeded generator, spec §F3). Onsets stay
    >= 0 and inside the clip; velocities stay in 1–127.
    """
    if timing_beats < 0 or velocity < 0:
        raise ValueError("timing_beats and velocity must be non-negative")
    rng = Random(seed)
    length = clip.length_beats
    out: list[Note] = []
    for n in clip.notes:
        dt = rng.uniform(-timing_beats, timing_beats) if timing_beats else 0.0
        dv = rng.randint(-velocity, velocity) if velocity else 0
        new_start = max(0.0, n.start_beats + dt)
        dur = _clip_to_length(new_start, n.duration_beats, length)
        if dur is None:
            new_start = n.start_beats
            dur = n.duration_beats
        new_vel = max(1, min(127, n.velocity + dv))
        out.append(Note(n.pitch, new_start, dur, new_vel, n.mute))
    return _rebuild(clip, out)


# --- pitch transforms --------------------------------------------------------


def transpose(clip: ClipIR, semitones: int) -> ClipIR:
    """Chromatic transpose by ``semitones``. Notes that would leave the MIDI
    range (0–127) are **dropped** (never clamped, which would collapse pitches).

    The clip's ``meta.key`` label is left as-is — a chromatic shift changes the
    sounding key, so pass an updated :class:`ClipMeta` via :func:`with_meta` if
    the label must track the transposition. For key-preserving movement use
    :func:`transpose_diatonic`.
    """
    out: list[Note] = []
    for n in clip.notes:
        p = n.pitch + semitones
        if 0 <= p <= 127:
            out.append(Note(p, n.start_beats, n.duration_beats, n.velocity, n.mute))
    return _rebuild(clip, out)


def transpose_diatonic(clip: ClipIR, degrees: int, *, key: str | None = None,
                       scale: str | None = None) -> ClipIR:
    """Move every note ``degrees`` scale steps within ``key``/``scale``.

    Defaults to the clip's own key/scale. Every output pitch is in-scale, so
    conformity stays 100% (spec §F3/§F4). Notes leaving the MIDI range are
    dropped. ``degrees`` may be negative (move down).
    """
    key = key or clip.meta.key
    scale = scale or clip.meta.scale
    ladder = theory.scale_pitches_in_range(key, scale, 0, 127)
    if not ladder:
        raise ValueError(f"no in-scale pitches for {key} {scale}")
    index = {p: i for i, p in enumerate(ladder)}
    out: list[Note] = []
    for n in clip.notes:
        if n.pitch in index:
            i = index[n.pitch]
        else:  # snap a non-scale pitch to the nearest scale tone first
            i = min(range(len(ladder)), key=lambda j: abs(ladder[j] - n.pitch))
        j = i + degrees
        if 0 <= j < len(ladder):
            out.append(Note(ladder[j], n.start_beats, n.duration_beats,
                            n.velocity, n.mute))
    return _rebuild(clip, out)


# --- length -----------------------------------------------------------------


def set_length(clip: ClipIR, length_bars: int) -> ClipIR:
    """Change the clip length. Notes starting past the new end are dropped;
    notes overhanging the new end are trimmed to fit."""
    if length_bars < 1:
        raise ValueError("length_bars must be >= 1")
    new_meta = ClipMeta(key=clip.meta.key, scale=clip.meta.scale, bpm=clip.meta.bpm,
                        length_bars=length_bars, time_sig=clip.meta.time_sig)
    length = new_meta.length_beats
    out: list[Note] = []
    for n in clip.notes:
        dur = _clip_to_length(n.start_beats, n.duration_beats, length)
        if dur is None:
            continue
        out.append(Note(n.pitch, n.start_beats, dur, n.velocity, n.mute))
    return _rebuild(clip, out, meta=new_meta)


def with_meta(clip: ClipIR, *, key: str | None = None, scale: str | None = None,
              bpm: float | None = None) -> ClipIR:
    """Return a copy with selected meta fields replaced (notes untouched).
    Useful after :func:`transpose` to relabel the sounding key."""
    m = clip.meta
    new_meta = ClipMeta(
        key=key if key is not None else m.key,
        scale=theory.normalize_scale(scale) if scale is not None else m.scale,
        bpm=bpm if bpm is not None else m.bpm,
        length_bars=m.length_bars, time_sig=m.time_sig,
    )
    return _rebuild(clip, list(clip.notes), meta=new_meta, validate=False)


# --- loop (clip property, modelled as data) ----------------------------------


@dataclass(frozen=True)
class LoopSpec:
    """A clip's loop region, in beats. ``enabled`` mirrors Live's loop toggle."""
    start_beats: float
    end_beats: float
    enabled: bool = True

    def __post_init__(self) -> None:
        if self.end_beats <= self.start_beats:
            raise ValueError(
                f"loop end ({self.end_beats}) must be > start ({self.start_beats})"
            )
        if self.start_beats < 0:
            raise ValueError("loop start must be >= 0")

    @property
    def length_beats(self) -> float:
        return self.end_beats - self.start_beats

    def to_dict(self) -> dict[str, Any]:
        return {
            "start_beats": round(self.start_beats, 6),
            "end_beats": round(self.end_beats, 6),
            "enabled": self.enabled,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "LoopSpec":
        return cls(
            start_beats=float(d["start_beats"]),
            end_beats=float(d["end_beats"]),
            enabled=bool(d.get("enabled", True)),
        )


def loop_full(clip: ClipIR) -> LoopSpec:
    """Loop over the whole clip (0 .. clip length)."""
    return LoopSpec(0.0, clip.length_beats, True)


def set_loop(loop: LoopSpec, *, start_beats: float | None = None,
             end_beats: float | None = None, enabled: bool | None = None) -> LoopSpec:
    """Return a new :class:`LoopSpec` with selected fields replaced."""
    return LoopSpec(
        start_beats=loop.start_beats if start_beats is None else start_beats,
        end_beats=loop.end_beats if end_beats is None else end_beats,
        enabled=loop.enabled if enabled is None else enabled,
    )
