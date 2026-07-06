"""Apply a generation plan to Live (spec §F3 apply step).

RUN ON THE MACHINE HOSTING ABLETON LIVE ONLY. This is the deferred Live
checkpoint, exactly like F2's read-back: it is written ready-to-run and is
covered by an integration test, but it is never executed on the build machine.

It is the *only* part of Feature 3 that touches Live. It reads a plan produced
by :mod:`plan` and issues, through :class:`ableton_ai.ableton_client.AbletonClient`,
the extended tool sequence:

    create_midi_track → set_track_name → (create_clip → add_notes_to_clip
    → set_clip_name) per variation

Non-destructive: the track it writes is `[AI] …`-prefixed; it refuses to write
onto any track whose name does not start with the `[AI] ` marker.
"""

from __future__ import annotations

from typing import Any, Optional

from ..ableton_client import AbletonClient
from .ir import ClipIR
from .plan import plan_clips

AI_PREFIX = "[AI] "


class NonDestructiveError(RuntimeError):
    """Refused an operation that would have touched user (non-`[AI]`) content."""


def _wire_notes(clip: ClipIR) -> list[dict[str, Any]]:
    """Translate IR notes to the extended remote script's note schema
    (`pitch, start_time, duration, velocity, mute`; times in beats)."""
    return [
        {
            "pitch": n.pitch,
            "start_time": round(n.start_beats, 6),
            "duration": round(n.duration_beats, 6),
            "velocity": n.velocity,
            "mute": n.mute,
        }
        for n in clip.notes
    ]


def _find_track_by_name(client: AbletonClient, name: str) -> Optional[int]:
    session = client.get_session_info()
    count = int(
        session.get("track_count")
        or session.get("num_tracks")
        or len(session.get("tracks", []))
        or 0
    )
    for i in range(count):
        if client.get_track_info(i).get("name") == name:
            return i
    return None


def apply_generation_plan(
    plan: dict[str, Any],
    client: AbletonClient,
    *,
    reuse_track: bool = True,
) -> dict[str, Any]:
    """Create the `[AI] ` MIDI track and its clips from `plan`.

    With ``reuse_track`` (default), an existing track with the plan's exact
    `[AI] ` name is reused instead of creating a duplicate — so re-applying the
    same plan reproduces the same clips rather than stacking tracks. Full
    per-clip overwrite idempotency arrives with the F4 clip-note tools; until
    then, apply onto a fresh set is the reproducible path.
    """
    if plan.get("plan_kind") != "generation":
        raise ValueError(f"not a generation plan: {plan.get('plan_kind')!r}")

    track_name = plan["naming"]["track_name"]
    if not track_name.startswith(AI_PREFIX):
        raise NonDestructiveError(
            f"refusing to write to non-[AI] track name {track_name!r}"
        )

    # locate or create the target track
    track_index: Optional[int] = None
    if reuse_track:
        track_index = _find_track_by_name(client, track_name)
    if track_index is None:
        created = client.send_command("create_midi_track", {"index": -1})
        track_index = int(created["index"])
    client.send_command("set_track_name",
                        {"track_index": track_index, "name": track_name})

    clips = plan_clips(plan)
    length_beats = float(plan["metrics"]["length_beats"])
    applied = []
    for var, clip in zip(plan["variations"], clips):
        clip_index = int(var["clip_index"])
        client.send_command("create_clip", {
            "track_index": track_index,
            "clip_index": clip_index,
            "length": length_beats,
        })
        client.send_command("add_notes_to_clip", {
            "track_index": track_index,
            "clip_index": clip_index,
            "notes": _wire_notes(clip),
        })
        client.send_command("set_clip_name", {
            "track_index": track_index,
            "clip_index": clip_index,
            "name": var["clip_name"],
        })
        applied.append({
            "clip_index": clip_index,
            "clip_name": var["clip_name"],
            "note_count": len(clip.notes),
        })

    return {
        "track_index": track_index,
        "track_name": track_name,
        "clips": applied,
        "length_beats": length_beats,
    }
