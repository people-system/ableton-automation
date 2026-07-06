"""Clip read-back: remote-script note replies ↔ :class:`ClipIR` (spec §F4).

The apply direction (IR → wire) lives in :mod:`apply` (``_wire_notes``). This is
the *inverse*: turning a ``get_clip_notes`` reply from the ported remote-script
handler back into IR, so a write can be verified by reading the same object back
and diffing against the plan (spec §2.3 verification pattern).

The parser is deliberately **tolerant of field-name variants** — the same
defensive style as :meth:`AbletonClient.confirm`. Ableton's LOM exposes notes as
``get_notes_extended`` tuples (``pitch, start_time, duration, velocity, mute``,
plus newer per-note fields); different remote-script versions name these slightly
differently. The *canonical* shape the ported handler should return is documented
in ``docs/clip-editing.md``; the aliases here keep us robust to minor drift.

Pure Python, no Ableton import — unit-tested against synthetic replies.
"""

from __future__ import annotations

from typing import Any, Iterable, Mapping, Sequence

from .ir import ClipIR, ClipMeta, Note

# Accepted spellings for each note field, in priority order.
_PITCH_KEYS = ("pitch", "note", "note_number", "key")
_START_KEYS = ("start_time", "start_beats", "start", "time")
_DUR_KEYS = ("duration", "duration_beats", "length", "dur")
_VEL_KEYS = ("velocity", "vel")
_MUTE_KEYS = ("mute", "muted", "is_muted")


def _first(d: Mapping[str, Any], keys: Sequence[str], default: Any = None) -> Any:
    for k in keys:
        if k in d and d[k] is not None:
            return d[k]
    return default


def note_from_wire(d: Mapping[str, Any]) -> Note:
    """One remote-script note dict → :class:`Note`. Raises ``KeyError`` if the
    pitch/start/duration cannot be found under any accepted spelling."""
    pitch = _first(d, _PITCH_KEYS)
    start = _first(d, _START_KEYS)
    dur = _first(d, _DUR_KEYS)
    if pitch is None or start is None or dur is None:
        raise KeyError(
            f"note reply missing pitch/start/duration under known keys: {dict(d)!r}"
        )
    return Note(
        pitch=int(round(float(pitch))),
        start_beats=float(start),
        duration_beats=float(dur),
        velocity=int(round(float(_first(d, _VEL_KEYS, 100)))),
        mute=bool(_first(d, _MUTE_KEYS, False)),
    )


def _extract_note_list(reply: Any) -> Iterable[Mapping[str, Any]]:
    """Pull the note list out of a ``get_clip_notes`` reply, tolerating either a
    bare list or a dict wrapping it under ``notes``/``result``."""
    if isinstance(reply, Mapping):
        for key in ("notes", "result", "clip_notes"):
            if isinstance(reply.get(key), list):
                return reply[key]
        raise KeyError(f"no note list in reply keys {sorted(reply)!r}")
    if isinstance(reply, list):
        return reply
    raise TypeError(f"unexpected get_clip_notes reply type: {type(reply).__name__}")


def clip_ir_from_reply(reply: Any, meta: ClipMeta) -> ClipIR:
    """Build a :class:`ClipIR` from a ``get_clip_notes`` reply plus known meta.

    ``meta`` (key/scale/bpm/length/time-sig) is not carried in a raw note reply,
    so the caller supplies it — from the plan being verified, or from
    :func:`meta_from_session` using session tempo + the clip's length. Notes are
    returned sorted for a stable, order-independent comparison.
    """
    notes = [note_from_wire(n) for n in _extract_note_list(reply)]
    notes.sort(key=lambda n: (n.start_beats, n.pitch))
    return ClipIR(meta=meta, notes=notes)


def meta_from_session(session: Mapping[str, Any], length_beats: float, *,
                      key: str = "?", scale: str = "?") -> ClipMeta:
    """Derive a :class:`ClipMeta` from a ``get_session_info`` reply and a known
    clip length. Key/scale are not discoverable from Live, so they default to
    ``"?"`` unless the caller knows them (e.g. from the generation plan)."""
    bpm = float(session.get("tempo") or 120.0)
    num = int(session.get("signature_numerator")
              or session.get("time_sig_numerator") or 4)
    den = int(session.get("signature_denominator")
              or session.get("time_sig_denominator") or 4)
    beats_per_bar = num * (4.0 / den)
    length_bars = max(1, int(round(length_beats / beats_per_bar)))
    return ClipMeta(key=key, scale=scale, bpm=bpm,
                    length_bars=length_bars, time_sig=(num, den))
