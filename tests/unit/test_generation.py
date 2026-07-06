"""Deterministic generator behavior (spec §F3 scenarios)."""

import pytest

from ableton_ai.midi import metrics, theory
from ableton_ai.midi.generate import generate_all, generate_variation
from ableton_ai.midi.spec import GenerationSpec, normalize_structure


def _spec(**kw):
    base = dict(key="D", scale="minor", tempo=126.0, mood="moody",
                style="minimal techno", density="med", length_bars=8,
                structure="loop", variation_count=3, descriptor="bassline",
                date="20260706")
    base.update(kw)
    return GenerationSpec(**base)


# --- scenario: full spec -> primary + variations -----------------------------

def test_generate_all_count_is_primary_plus_variations():
    clips = generate_all(_spec(variation_count=3))
    assert len(clips) == 4  # primary + 3 variations


# --- scenario: key/scale conformity is 100% ----------------------------------

def test_all_notes_conform_to_key_scale():
    for clip in generate_all(_spec()):
        assert theory.conformity(clip.pitches(), "D", "minor") == 1.0
        assert theory.nonconforming(clip.pitches(), "D", "minor") == []


# --- scenario: density is a real control -------------------------------------

def test_high_density_has_more_onsets_than_low():
    low = generate_variation(_spec(density="low", structure="loop"), 0)
    high = generate_variation(_spec(density="high", structure="loop"), 0)
    assert metrics.onsets_per_bar(high) > metrics.onsets_per_bar(low)


# --- scenario: variations distinct but related -------------------------------

def test_variations_distinct_but_related():
    clips = generate_all(_spec(variation_count=3))
    # distinct: no two note-identical
    sigs = [c.note_signature() for c in clips]
    assert len(set(sigs)) == len(sigs)
    assert metrics.min_pairwise_distance(clips) > 0.0
    # related: all share key/tempo/length/time-sig
    for c in clips[1:]:
        assert metrics.shares_musical_frame(clips[0], c)


# --- scenario: clip length is exact ------------------------------------------

def test_clip_length_exact_32_beats_for_8_bars():
    clip = generate_variation(_spec(length_bars=8), 0)
    assert clip.meta.length_beats == 32.0
    assert clip.notes, "expected some notes"
    assert max(n.start_beats + n.duration_beats for n in clip.notes) <= 32.0 + 1e-9
    assert all(n.start_beats < 32.0 for n in clip.notes)


# --- determinism / idempotency ------------------------------------------------

def test_generation_is_deterministic():
    a = [c.note_signature() for c in generate_all(_spec())]
    b = [c.note_signature() for c in generate_all(_spec())]
    assert a == b


# --- structure vocabulary -----------------------------------------------------

@pytest.mark.parametrize("struct", ["loop", "AB", "AABA", "motif+development"])
def test_supported_structures_generate_valid_clips(struct):
    clip = generate_variation(_spec(structure=struct), 0)
    assert clip.notes
    assert theory.conformity(clip.pitches(), "D", "minor") == 1.0


def test_unknown_structure_maps_to_nearest_with_note():
    canon, note = normalize_structure("ostinato")
    assert canon == "loop" and note is not None
    canon2, note2 = normalize_structure("loop")
    assert canon2 == "loop" and note2 is None
    spec = _spec(structure="through-composed")
    assert spec.structure == "motif+development"
    assert spec.structure_note is not None


# --- spec validation ----------------------------------------------------------

def test_bad_density_and_key_raise():
    with pytest.raises(ValueError):
        _spec(density="ludicrous")
    with pytest.raises(ValueError):
        _spec(key="H")
