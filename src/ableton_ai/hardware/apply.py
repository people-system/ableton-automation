"""Hardware record round-trip + patch delivery (spec §F8).

RUN ON THE MACHINE HOSTING ABLETON LIVE (with the synth wired up) ONLY.

Two parts, matching the two AC halves:

  * :func:`record_hardware` is the **scriptable** part — arm the `[AI] HW Rec`
    audio track, record the arrangement (firing the HW MIDI part), disarm, and
    read back the recorded clip to confirm audio landed. Uses the ported
    arm/record handlers.
  * :func:`patch_delivery` prepares the **program-change + CC** messages from the
    voice's hardware block. Delivery is via a thin M4L bridge (Decision 6 — the
    remote script has no raw-MIDI-send), and the actual sound / patch change is a
    manual confirmation checkpoint (spec §8). This function returns exactly what
    the bridge should send, so that step is unambiguous.

Routing (`[AI] HW` MIDI → synth, synth audio → `[AI] HW Rec`) is baked into the
committed template (Decision 3), not scripted here.
"""

from __future__ import annotations

from typing import Any

from ..ableton_client import AbletonClient
from ..voice.voice import Hardware
from . import messages


class HardwareRecordError(RuntimeError):
    """Recording finished but no clip was captured on the record track."""


def patch_delivery(hw: Hardware, *, channel: int = 1) -> dict[str, Any]:
    """The ordered patch-select messages (PC then CCs) for the M4L bridge to
    send before the part plays. Pure — safe to build off-Mac for evidence."""
    msgs = messages.patch_messages(hw, channel=channel)
    return {
        "channel": channel,
        "message_count": len(msgs),
        "messages": [m.to_dict() for m in msgs],
        "delivery": "via M4L bridge (Decision 6); sound/patch change is a manual "
                    "confirmation checkpoint (spec §8)",
    }


def record_hardware(client: AbletonClient, *, audio_track_index: int,
                    sections: list[dict], start_time: float = 0.0) -> dict[str, Any]:
    """Arm → record → disarm the HW audio track, then read back the take.

    ``sections`` is the ``record_arrangement`` schedule (``[{scene_index,
    bars}]``) that fires the Session clips (incl. the `[AI] HW` MIDI part) into
    the arrangement while the audio track captures the synth. Raises
    :class:`HardwareRecordError` if no clip is captured.
    """
    client.set_track_arm(audio_track_index, True)
    try:
        client.set_record_mode(True)
        client.record_arrangement(sections, start_time)
    finally:
        client.set_record_mode(False)
        client.set_track_arm(audio_track_index, False)

    # verify a clip was recorded on the audio track
    reply = client.get_arrangement_clips(audio_track_index)
    clips = reply.get("clips", []) if isinstance(reply, dict) else []
    if not clips:
        raise HardwareRecordError(
            f"no clip recorded on track {audio_track_index}; check routing/monitoring "
            f"(docs/hardware-midi.md)")
    return {
        "audio_track_index": audio_track_index,
        "recorded_clip_count": len(clips),
        "clips": [{"name": c.get("name"), "start_time": c.get("start_time"),
                   "length": c.get("length")} for c in clips],
        "verified": True,
    }
