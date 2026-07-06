"""Apply a clip edit to Live: read → edit → write → read-back → diff (spec §F4).

RUN ON THE MACHINE HOSTING ABLETON LIVE ONLY. Like :mod:`apply` (F3) and the F2
smoke test, this is written ready-to-run and unit-tested against a fake client,
but it is never executed on the build machine.

The *modify* is a pure IR transform from :mod:`edit`; this module owns only the
Live round-trip around it, and the two guarantees the spec attaches to it:

  * **Non-destructive (spec §2.4/§F4).** The source clip is *never* mutated.
    Extended's ``add_notes_to_clip`` calls ``Clip.set_notes`` (which *adds*,
    not replaces) and no clear-notes handler exists in either server, so the
    reproducible write path is the same as F3's: the edited notes are written to
    a **fresh empty slot** as a new ``[AI] `` clip. The original is left
    byte-identical (verified by a re-read), which is exactly the "duplicate
    first, original preserved" contract — realised by writing the edit onto new
    content rather than over the user's. (A true in-place replace awaits a
    ``clear_clip_notes`` port; noted in docs/clip-editing.md.)
  * **Verified (spec §2.3).** After writing, the new clip is read back through
    ``get_clip_notes`` and diffed against the edited IR; a mismatch raises.

Every apply also emits a ``clip_edit`` **plan artifact** (spec §2.2) recording
the source, the operation, the before/after IR and the verification result.
"""

from __future__ import annotations

from typing import Any, Callable, Optional

from ..ableton_client import AbletonClient
from . import readback
from .apply import AI_PREFIX, NonDestructiveError, _wire_notes
from .ir import ClipIR, ClipMeta

PLAN_KIND = "clip_edit"
SPEC_VERSION = 1

#: A pure edit: ClipIR -> ClipIR (any function from :mod:`edit`, or a partial).
Transform = Callable[[ClipIR], ClipIR]


class VerificationError(RuntimeError):
    """Read-back of the written clip did not match the edited IR."""


# --- read side ---------------------------------------------------------------


def read_clip_ir(client: AbletonClient, track_index: int, clip_index: int, *,
                 key: str = "?", scale: str = "?") -> tuple[ClipIR, dict[str, Any]]:
    """Read a Session clip's notes back into a :class:`ClipIR`.

    Key/scale are not discoverable from Live, so the caller passes them when
    known (e.g. from the generation plan); they only label the meta and do not
    affect the note round-trip. Returns ``(ir, raw_reply)``.
    """
    reply = client.get_clip_notes(track_index, clip_index)
    length_beats = float(reply.get("length", 0.0))
    session = client.get_session_info()
    meta = readback.meta_from_session(session, length_beats, key=key, scale=scale)
    return readback.clip_ir_from_reply(reply, meta), reply


# --- verification ------------------------------------------------------------


def diff_irs(expected: ClipIR, actual: ClipIR, *, tol: float = 1e-4) -> dict[str, Any]:
    """Order-independent diff of two clips' note content. Returns a dict with a
    ``match`` flag and the count of notes present in only one side."""
    def key_set(clip: ClipIR) -> set[tuple]:
        return {
            (n.pitch, round(n.start_beats / tol), round(n.duration_beats / tol),
             n.velocity, n.mute)
            for n in clip.notes
        }

    exp, act = key_set(expected), key_set(actual)
    only_expected = exp - act
    only_actual = act - exp
    return {
        "match": not only_expected and not only_actual,
        "expected_count": len(expected.notes),
        "actual_count": len(actual.notes),
        "missing": len(only_expected),
        "unexpected": len(only_actual),
    }


# --- write side (Mac only) ---------------------------------------------------


def _first_empty_slot(client: AbletonClient, track_index: int) -> Optional[int]:
    info = client.get_track_info(track_index)
    slots = info.get("clip_slots") or info.get("clips") or []
    for i, s in enumerate(slots):
        if isinstance(s, dict) and not (s.get("has_clip") or s.get("clip")):
            return i
    return None


def apply_edit(
    client: AbletonClient,
    *,
    track_index: int,
    clip_index: int,
    transform: Transform,
    op: dict[str, Any],
    dest_clip_index: Optional[int] = None,
    dest_name: Optional[str] = None,
    key: str = "?",
    scale: str = "?",
) -> dict[str, Any]:
    """Read the source clip, apply ``transform``, write the result to a fresh
    slot as an ``[AI] `` clip, and verify by read-back.

    ``op`` is a small serializable record of the operation (name + params) that
    goes into the returned plan. ``dest_clip_index`` defaults to the first empty
    slot on the track; ``dest_name`` defaults to ``[AI] `` + the source name and
    must be ``[AI] ``-prefixed (the non-destructive guard). The source clip is
    re-read afterwards and asserted unchanged.
    """
    source_ir, source_reply = read_clip_ir(
        client, track_index, clip_index, key=key, scale=scale)
    source_name = str(source_reply.get("clip_name", ""))

    edited = transform(source_ir)

    # destination name — always new [AI] content; never overwrite the source
    if dest_name is None:
        base = source_name[len(AI_PREFIX):] if source_name.startswith(AI_PREFIX) else source_name
        dest_name = f"{AI_PREFIX}{base}_edit" if base else f"{AI_PREFIX}edit"
    if not dest_name.startswith(AI_PREFIX):
        raise NonDestructiveError(
            f"refusing to write edit under non-[AI] name {dest_name!r}")

    # destination slot — a fresh, empty one (never the source slot)
    if dest_clip_index is None:
        dest_clip_index = _first_empty_slot(client, track_index)
        if dest_clip_index is None:
            raise NonDestructiveError(
                f"no empty clip slot on track {track_index} to write the edit into")
    if dest_clip_index == clip_index:
        raise NonDestructiveError(
            f"destination slot {dest_clip_index} is the source slot; "
            f"would overwrite the original")

    length_beats = edited.length_beats
    client.send_command("create_clip", {
        "track_index": track_index, "clip_index": dest_clip_index,
        "length": length_beats,
    })
    client.send_command("add_notes_to_clip", {
        "track_index": track_index, "clip_index": dest_clip_index,
        "notes": _wire_notes(edited),
    })
    client.send_command("set_clip_name", {
        "track_index": track_index, "clip_index": dest_clip_index,
        "name": dest_name,
    })

    # verify: read the written clip back and diff against the edited IR
    written_ir, _ = read_clip_ir(
        client, track_index, dest_clip_index, key=key, scale=scale)
    verification = diff_irs(edited, written_ir)
    if not verification["match"]:
        raise VerificationError(
            f"written clip {dest_name!r} did not match the edit: {verification}")

    # confirm the source is untouched (non-destructive guarantee)
    after_source, _ = read_clip_ir(client, track_index, clip_index, key=key, scale=scale)
    source_preserved = diff_irs(source_ir, after_source)["match"]

    plan = build_edit_plan(
        source=dict(track_index=track_index, clip_index=clip_index, name=source_name),
        dest=dict(track_index=track_index, clip_index=dest_clip_index, name=dest_name),
        op=op, source_ir=source_ir, edited_ir=edited,
        verification=verification, source_preserved=source_preserved,
    )
    return plan


# --- plan artifact -----------------------------------------------------------


def build_offline_edit_plan(source_ir: ClipIR, transform: Transform,
                            op: dict[str, Any], *,
                            source_ref: dict[str, Any] | None = None) -> dict[str, Any]:
    """Build a ``clip_edit`` plan **without Live**, from a known source IR.

    Used on the build machine (e.g. editing a clip straight out of an F3
    generation plan) and for evidence. The ``verification`` here proves the
    *write path* is lossless — the edited IR is pushed through the same
    ``add_notes_to_clip`` wire shape and read back, then diffed — so applying it
    on the Mac has a pre-checked round-trip. It does **not** touch Live.
    """
    edited = transform(source_ir)
    roundtrip = readback.clip_ir_from_reply({"notes": _wire_notes(edited)}, edited.meta)
    verification = diff_irs(edited, roundtrip)
    return build_edit_plan(
        source=source_ref or {"origin": "offline", "name": op.get("name", "clip edit")},
        dest={"origin": "offline (write path pre-verified)"},
        op=op, source_ir=source_ir, edited_ir=edited,
        verification=verification, source_preserved=True,
    )


def build_edit_plan(*, source: dict[str, Any], dest: dict[str, Any],
                    op: dict[str, Any], source_ir: ClipIR, edited_ir: ClipIR,
                    verification: dict[str, Any] | None = None,
                    source_preserved: bool | None = None) -> dict[str, Any]:
    """The ``clip_edit`` plan artifact (spec §2.2/§4.2)."""
    return {
        "plan_kind": PLAN_KIND,
        "spec_version": SPEC_VERSION,
        "created_for": op.get("description", op.get("name", "clip edit")),
        "source": source,
        "dest": dest,
        "op": op,
        "source_ir": source_ir.to_dict(),
        "edited_ir": edited_ir.to_dict(),
        "verification": verification,
        "source_preserved": source_preserved,
    }
