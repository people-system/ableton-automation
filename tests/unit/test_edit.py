"""Pure IR edit operations (spec §F4). Live-independent.

Pins the F4 acceptance properties for the *modify* half of read-edit-write:
edits are deterministic, stay in-scale where promised, never push a note past
the clip end, and — critically — never mutate the input clip (the basis of the
"original preserved" guarantee).
"""

import pytest

from ableton_ai.midi import edit, theory
from ableton_ai.midi.ir import ClipIR, ClipMeta, Note


def _clip(notes, *, key="C", scale="major", length_bars=1, bpm=120.0):
    return ClipIR(meta=ClipMeta(key=key, scale=scale, bpm=bpm,
                                length_bars=length_bars),
                  notes=[Note(*n) if isinstance(n, tuple) else n for n in notes])


# --- non-mutation (original-preserved) --------------------------------------

def test_edits_never_mutate_the_input():
    original = _clip([(60, 0.13, 0.5, 90), (64, 1.02, 0.5, 70)], length_bars=1)
    before = original.note_signature()
    edit.quantize(original, 0.25)
    edit.swing(original, 0.5)
    edit.humanize(original, timing_beats=0.05, velocity=10, seed=1)
    edit.transpose(original, 5)
    edit.transpose_diatonic(original, 2)
    edit.set_length(original, 2)
    assert original.note_signature() == before  # input untouched by any op


# --- quantize ----------------------------------------------------------------

def test_quantize_snaps_onsets_to_grid():
    clip = _clip([(60, 0.1, 0.25, 100), (62, 0.47, 0.25, 100),
                  (64, 0.9, 0.25, 100)])
    out = edit.quantize(clip, 0.25)
    starts = sorted(n.start_beats for n in out.notes)
    assert starts == pytest.approx([0.0, 0.5, 1.0])


def test_quantize_partial_strength_moves_halfway():
    clip = _clip([(60, 0.1, 0.25, 100)])
    out = edit.quantize(clip, 1.0, strength=0.5)  # nearest grid = 0.0
    assert out.notes[0].start_beats == pytest.approx(0.05)


def test_quantize_rejects_nonpositive_grid():
    with pytest.raises(ValueError):
        edit.quantize(_clip([(60, 0.0, 0.25, 100)]), 0.0)


# --- swing -------------------------------------------------------------------

def test_swing_delays_offbeats_only():
    # 8th-note grid (0.5): onbeats at 0.0/1.0, offbeats ("ands") at 0.5/1.5
    clip = _clip([(60, 0.0, 0.25, 100), (62, 0.5, 0.25, 100),
                  (64, 1.0, 0.25, 100), (65, 1.5, 0.25, 100)], length_bars=1)
    out = edit.swing(clip, 1.0, subdivision_beats=0.5)
    by_pitch = {n.pitch: n.start_beats for n in out.notes}
    assert by_pitch[60] == pytest.approx(0.0)   # onbeat unchanged
    assert by_pitch[64] == pytest.approx(1.0)   # onbeat unchanged
    assert by_pitch[62] > 0.5                    # offbeat pushed later
    assert by_pitch[62] < 1.0                    # but never reaches next grid


def test_swing_zero_is_identity():
    clip = _clip([(60, 0.5, 0.25, 100)])
    assert edit.swing(clip, 0.0).notes[0].start_beats == pytest.approx(0.5)


# --- humanize ----------------------------------------------------------------

def test_humanize_is_deterministic_in_seed():
    clip = _clip([(60, 0.0, 0.5, 100), (62, 1.0, 0.5, 100)] , length_bars=1)
    a = edit.humanize(clip, timing_beats=0.05, velocity=15, seed=42)
    b = edit.humanize(clip, timing_beats=0.05, velocity=15, seed=42)
    assert a.note_signature() == b.note_signature()
    c = edit.humanize(clip, timing_beats=0.05, velocity=15, seed=43)
    assert c.note_signature() != a.note_signature()


def test_humanize_keeps_velocity_in_range():
    clip = _clip([(60, 0.0, 0.5, 2), (62, 1.0, 0.5, 126)], length_bars=1)
    out = edit.humanize(clip, velocity=40, seed=7)
    assert all(1 <= n.velocity <= 127 for n in out.notes)


# --- transpose ---------------------------------------------------------------

def test_transpose_chromatic_shifts_all():
    clip = _clip([(60, 0.0, 0.5, 100), (64, 0.5, 0.5, 100)])
    out = edit.transpose(clip, 3)
    assert sorted(n.pitch for n in out.notes) == [63, 67]


def test_transpose_drops_out_of_range_notes():
    clip = _clip([(1, 0.0, 0.5, 100), (126, 0.5, 0.5, 100)])
    out = edit.transpose(clip, 5)  # 126+5 = 131 out of range → dropped
    assert [n.pitch for n in out.notes] == [6]


def test_transpose_diatonic_stays_in_scale():
    clip = _clip([(62, 0.0, 0.5, 100), (65, 0.5, 0.5, 100)], key="D", scale="minor")
    out = edit.transpose_diatonic(clip, 2)  # up two scale steps
    assert all(theory.in_scale(n.pitch, "D", "minor") for n in out.notes)
    # D(62) + 2 scale steps in D minor (D,E,F,G,A,Bb,C) = F(65)
    assert min(n.pitch for n in out.notes) == 65


# --- set_length --------------------------------------------------------------

def test_set_length_drops_and_trims_overhang():
    clip = _clip([(60, 0.0, 0.5, 100), (62, 3.5, 1.0, 100),
                  (64, 5.0, 0.5, 100)], length_bars=2)  # 8 beats
    out = edit.set_length(clip, 1)  # now 4 beats
    assert out.meta.length_bars == 1
    pitches = sorted(n.pitch for n in out.notes)
    assert pitches == [60, 62]                       # 64 @5.0 dropped
    overhang = next(n for n in out.notes if n.pitch == 62)
    assert overhang.start_beats + overhang.duration_beats <= 4.0 + 1e-6  # trimmed


# --- loop --------------------------------------------------------------------

def test_loop_full_covers_clip():
    clip = _clip([(60, 0.0, 0.5, 100)], length_bars=2)
    loop = edit.loop_full(clip)
    assert loop.start_beats == 0.0
    assert loop.end_beats == pytest.approx(8.0)
    assert loop.enabled is True


def test_set_loop_replaces_fields_and_roundtrips():
    loop = edit.set_loop(edit.LoopSpec(0.0, 8.0), start_beats=2.0, enabled=False)
    assert loop.start_beats == 2.0 and loop.end_beats == 8.0 and loop.enabled is False
    assert edit.LoopSpec.from_dict(loop.to_dict()) == loop


def test_loop_rejects_inverted_region():
    with pytest.raises(ValueError):
        edit.LoopSpec(4.0, 2.0)
