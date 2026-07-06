"""Clip read-back parser (spec §F4). Live-independent.

Confirms a ``get_clip_notes`` reply — in the exact shape pro's ported handler
returns — round-trips into IR, and that the IR→wire→IR loop is lossless (the
basis of write-back verification, spec §2.3).
"""

import pytest

from ableton_ai.midi import readback
from ableton_ai.midi.apply import _wire_notes
from ableton_ai.midi.ir import ClipIR, ClipMeta, Note


def _meta():
    return ClipMeta(key="D", scale="minor", bpm=126.0, length_bars=8)


# --- parsing the pro reply shape ---------------------------------------------

def test_parses_pro_get_clip_notes_reply():
    # exact shape from ableton-mcp-pro _get_clip_notes
    reply = {
        "track_index": 0, "clip_index": 1, "clip_name": "[AI] bass",
        "length": 32.0, "note_count": 2,
        "notes": [
            {"pitch": 62, "start_time": 0.0, "duration": 0.5, "velocity": 100, "mute": False},
            {"pitch": 65, "start_time": 1.5, "duration": 0.25, "velocity": 80, "mute": True},
        ],
    }
    clip = readback.clip_ir_from_reply(reply, _meta())
    assert [n.pitch for n in clip.notes] == [62, 65]
    assert clip.notes[0].start_beats == 0.0
    assert clip.notes[1].mute is True


def test_tolerates_field_name_variants_and_bare_list():
    reply = [
        {"note_number": 60, "start": 2.0, "length": 1.0},   # alt spellings, no vel
        {"key": 67, "time": 0.0, "dur": 0.5, "vel": 40, "muted": True},
    ]
    clip = readback.clip_ir_from_reply(reply, _meta())
    by_pitch = {n.pitch: n for n in clip.notes}
    assert by_pitch[60].velocity == 100         # default when absent
    assert by_pitch[67].mute is True
    assert clip.notes[0].pitch == 67            # sorted by start (0.0 first)


def test_missing_required_field_raises():
    with pytest.raises(KeyError):
        readback.note_from_wire({"pitch": 60, "start_time": 0.0})  # no duration


# --- lossless round-trip (write → read verification) -------------------------

def test_ir_wire_ir_roundtrip_is_lossless():
    clip = ClipIR(meta=_meta(), notes=[
        Note(62, 0.0, 0.5, 100), Note(65, 1.5, 0.25, 80),
        Note(69, 4.0, 1.0, 55, mute=True),
    ])
    wire = _wire_notes(clip)                     # IR → what add_notes_to_clip gets
    back = readback.clip_ir_from_reply({"notes": wire}, clip.meta)  # → IR
    assert back.note_signature() == clip.note_signature()


# --- meta derivation ---------------------------------------------------------

def test_meta_from_session_infers_bars_from_length():
    session = {"tempo": 126.0, "signature_numerator": 4, "signature_denominator": 4}
    meta = readback.meta_from_session(session, 32.0, key="D", scale="minor")
    assert meta.bpm == 126.0
    assert meta.length_bars == 8            # 32 beats / 4 = 8 bars
    assert meta.time_sig == (4, 4)
