"""Key/scale conformity and bar/beat math (spec §4.1, §F3)."""

import pytest

from ableton_ai.midi import theory


def test_d_minor_pitch_classes():
    # D natural minor = D E F G A Bb C
    assert theory.scale_pitch_classes("D", "minor") == {0, 2, 4, 5, 7, 9, 10}


def test_scale_aliases_match():
    assert theory.scale_pitch_classes("A", "aeolian") == theory.scale_pitch_classes("A", "minor")
    assert theory.scale_pitch_classes("C", "ionian") == theory.scale_pitch_classes("C", "major")


def test_flat_and_sharp_keys():
    assert theory.key_pc("Bb") == theory.key_pc("A#") == 10
    assert theory.key_pc("F#") == theory.key_pc("Gb") == 6


def test_in_scale_and_nonconforming():
    assert theory.in_scale(62, "D", "minor")           # D
    assert not theory.in_scale(63, "D", "minor")       # D# not in D minor
    bad = theory.nonconforming([62, 63, 65], "D", "minor")
    assert bad == [63]


def test_conformity_fraction():
    assert theory.conformity([62, 65, 67], "D", "minor") == 1.0
    assert theory.conformity([62, 63], "D", "minor") == 0.5
    assert theory.conformity([], "D", "minor") == 1.0


def test_scale_pitches_in_range_all_conform():
    pitches = theory.scale_pitches_in_range("D", "minor", 48, 72)
    assert pitches == sorted(pitches)
    assert all(theory.in_scale(p, "D", "minor") for p in pitches)
    assert 48 <= min(pitches) and max(pitches) <= 72


@pytest.mark.parametrize("sig,expected", [
    ((4, 4), 4.0), ((3, 4), 3.0), ((6, 8), 3.0), ((7, 8), 3.5), ((2, 2), 4.0),
])
def test_beats_per_bar(sig, expected):
    assert theory.beats_per_bar(sig) == expected


def test_eight_bars_4_4_is_32_beats():
    assert theory.bars_to_beats(8, (4, 4)) == 32.0
    assert theory.beats_to_bars(32.0, (4, 4)) == 8.0


def test_unknown_key_scale_raise():
    with pytest.raises(theory.TheoryError):
        theory.key_pc("H")
    with pytest.raises(theory.TheoryError):
        theory.normalize_scale("bogus")
