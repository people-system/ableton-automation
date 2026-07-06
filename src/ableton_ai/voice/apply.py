"""Apply a voice plan to a template instrument rack (spec §F5).

RUN ON THE MACHINE HOSTING ABLETON LIVE ONLY — written ready-to-run and
unit-tested against a fake device, but never executed on the build machine
(same model as F2/F3/F4).

Guarantees enforced here:

  * **Only macros + whitelisted params are written** (spec §4.3). Each move is
    re-checked through :func:`macros.resolve_target`; nothing else can reach a
    ``set_device_parameter`` call.
  * **Normalized writes with display-value verification** (spec §4.3). Values are
    normalized 0..1; after writing, the device is read back and each write is
    diffed (normalized value within tolerance) and its ``display_value``
    recorded, so the applied state is confirmed, not assumed.
  * **``unmapped`` is never applied** — it is not in ``voice.moves`` and this
    module only writes moves.

Non-destructive: it writes only the named macros/whitelisted params on one
device; it never creates, renames, or deletes anything.
"""

from __future__ import annotations

from typing import Any, Optional

from ..ableton_client import AbletonClient
from . import macros
from .voice import Voice


class VoiceVerificationError(RuntimeError):
    """A written parameter did not read back within tolerance."""


def _param_index_by_name(params: list[dict], name: str) -> Optional[dict]:
    lname = name.strip().lower()
    for p in params:
        if str(p.get("name", "")).strip().lower() == lname:
            return p
    return None


def _read_params(client: AbletonClient, track_index: int, device_index: int) -> list[dict]:
    reply = client.get_device_parameters(track_index, device_index)
    return reply.get("parameters", reply) if isinstance(reply, dict) else reply


def apply_voice(client: AbletonClient, voice: Voice, *, track_index: int,
                device_index: int, tol: float = 0.02) -> dict[str, Any]:
    """Write ``voice``'s moves to the device and verify by read-back.

    Returns a report with ``applied`` (each move + display_value + read-back
    value), ``unresolved`` (moves whose target name is not present on the device
    — e.g. a template whose macros are not renamed to the contract), and a
    ``verified`` flag. Raises :class:`VoiceVerificationError` if a written value
    does not read back within ``tol``.
    """
    before = _read_params(client, track_index, device_index)

    applied: list[dict[str, Any]] = []
    unresolved: list[dict[str, Any]] = []

    for move in voice.moves:
        # re-enforce the whitelist at the write boundary (defense in depth)
        target = macros.resolve_target(
            move.target, move.id if move.target == macros.MACRO else move.name)
        param = _param_index_by_name(before, target.name)
        if param is None:
            unresolved.append({"target": target.name, "id": move.id,
                               "reason": "parameter not found on device "
                                         "(is the template macro named per the contract?)"})
            continue
        resp = client.set_device_parameter(
            track_index, device_index,
            parameter_name=target.name, value=move.value)
        applied.append({
            "target": target.name, "id": move.id, "value": move.value,
            "display_value": resp.get("display_value"),
            "clamped": resp.get("clamped", False),
            "rationale": move.rationale,
        })

    # verify by read-back: normalized value within tolerance
    after = _read_params(client, track_index, device_index)
    mismatches = []
    for a in applied:
        p = _param_index_by_name(after, a["target"])
        read_val = float(p["value"]) if p else None
        a["readback_value"] = read_val
        if read_val is None or abs(read_val - a["value"]) > tol:
            mismatches.append({"target": a["target"], "wanted": a["value"],
                               "got": read_val})

    if mismatches:
        raise VoiceVerificationError(
            f"voice {voice.voice_name!r}: {len(mismatches)} parameter(s) did not "
            f"read back within {tol}: {mismatches}")

    return {
        "voice_name": voice.voice_name,
        "track_index": track_index,
        "device_index": device_index,
        "applied": applied,
        "unresolved": unresolved,
        "unmapped": [u.to_dict() for u in voice.unmapped],
        "verified": True,
    }
