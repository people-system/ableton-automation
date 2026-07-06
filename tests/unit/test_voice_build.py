"""Voice schema + planner (spec §F5, §4.3). Live-independent.

Pins: build produces an inspectable plan and changes nothing; recognized
descriptors become macro moves; unrecognized descriptor words are flagged
`unmapped` (never applied); the plan round-trips through JSON and reloads to a
matching state within tolerance.
"""

import pytest

from ableton_ai.voice import build, macros
from ableton_ai.voice.voice import Move, Unmapped, Voice, load_voice, save_voice


def test_build_maps_descriptors_to_macro_moves():
    v = build.build_voice("warm_pad", "a warm, breathy pad, spacious and evolving")
    targets = {m.id for m in v.moves}
    # warm->M1+M8, breathy->M2, pad->M3+M4, spacious->M7, evolving->M5
    assert {"M1", "M2", "M3", "M4", "M5", "M7", "M8"} <= targets
    assert all(0.0 <= m.value <= 1.0 for m in v.moves)
    assert all(m.rationale for m in v.moves)          # every move explains itself


def test_conflicting_words_average_deterministically():
    # "bright" (M1=0.8) + "dark" (M1=0.22) -> mean 0.51 on M1
    v = build.build_voice("t", "bright dark")
    m1 = next(m for m in v.moves if m.id == "M1")
    assert m1.value == pytest.approx(0.51)
    # deterministic: same text -> identical plan
    assert build.build_voice("t", "bright dark").to_dict() == v.to_dict()


def test_unknown_descriptor_is_flagged_unmapped_not_applied():
    v = build.build_voice("t", "make it splorpy and bright")
    words = {u.request for u in v.unmapped}
    assert "splorpy" in words
    assert "bright" not in words                      # bright is mapped
    assert all(u.suggestion for u in v.unmapped)      # each has a suggestion
    # unmapped never becomes a move
    assert "splorpy" not in {m.rationale for m in v.moves}


def test_stopwords_are_not_flagged():
    v = build.build_voice("t", "a very bright sound")
    assert v.unmapped == []                            # 'a','very','sound' dropped


def test_voice_rejects_out_of_range_and_non_writable():
    with pytest.raises(ValueError):
        Move(target=macros.MACRO, id="M1", name="Brightness", value=1.5)
    with pytest.raises(macros.NotWritableError):
        Move(target=macros.DEVICE_PARAM, id="x", name="Osc A WT Pos", value=0.5)


def test_save_load_roundtrip_and_reload_within_tolerance(tmp_path):
    v = build.build_voice("warm_flute", "warm breathy flute, soft and lush")
    path = save_voice(v, out_dir=tmp_path)
    reloaded = load_voice(path)
    assert reloaded.to_dict() == v.to_dict()
    assert v.matches(reloaded)                         # reload -> matching state


def test_matches_detects_value_drift():
    a = build.build_voice("x", "bright")
    b = Voice(voice_name="x", moves=[Move(macros.MACRO, "M1", "Brightness", 0.3)])
    assert not a.matches(b)
