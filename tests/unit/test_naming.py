"""Naming convention (spec §4.5)."""

import pytest

from ableton_ai import naming


def test_build_matches_spec_example():
    name = naming.build_name(
        project="ableton_ai", date="20260706", bpm=126.0,
        key_token="Dmin", descriptor="bassline", version=1,
    )
    assert name == "ableton_ai_20260706_126bpm_Dmin_bassline_v1"


def test_valid_and_parse_roundtrip():
    name = "ableton_ai_20260706_126bpm_Dmin_bassline_v1"
    assert naming.is_valid(name)
    parsed = naming.parse(name)
    assert parsed == {
        "project": "ableton_ai", "date": "20260706", "bpm": 126,
        "key": "Dmin", "descriptor": "bassline", "version": 1,
    }


def test_descriptor_is_slugified():
    name = naming.build_name(
        project="ableton_ai", date="20260706", bpm=78, key_token="Fmin",
        descriptor="Warm Pad Voice!!", version=2,
    )
    assert name == "ableton_ai_20260706_78bpm_Fmin_warm-pad-voice_v2"
    assert naming.is_valid(name)


def test_bpm_rounded_to_int():
    name = naming.build_name(project="p", date="20260706", bpm=125.6,
                             key_token="Amin", descriptor="x", version=1)
    assert "_126bpm_" in name


@pytest.mark.parametrize("bad", [
    "ableton_ai_2026_126bpm_Dmin_bassline_v1",       # short date
    "ableton_ai_20260706_126_Dmin_bassline_v1",      # missing 'bpm'
    "ableton_ai_20260706_126bpm_Dmin_bass_line_v1",  # underscore in descriptor
    "ableton_ai_20260706_126bpm_Dmin_bassline",      # no version
    "",
])
def test_invalid_names_rejected(bad):
    assert not naming.is_valid(bad)
    assert naming.parse(bad) is None


def test_bad_date_raises():
    with pytest.raises(ValueError):
        naming.build_name(project="p", date="2026", bpm=120, key_token="Cmaj",
                          descriptor="x", version=1)
