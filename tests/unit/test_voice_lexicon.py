"""Descriptor lexicon data file + loader (spec §4.4). Live-independent."""

import pytest

from ableton_ai.voice import lexicon, macros


def test_lexicon_is_a_versioned_data_file():
    assert lexicon.version() >= 1
    assert "LivePilot" in lexicon.source()          # attribution retained
    assert lexicon.words()                          # non-empty


def test_every_descriptor_maps_to_valid_macros_in_range():
    for word in lexicon.words():
        for mv in lexicon.lookup(word):
            assert macros.is_macro(mv.macro_id)
            assert 0.0 <= mv.value <= 1.0
            assert mv.rationale                      # each move explains itself


def test_lookup_known_and_unknown():
    breathy = lexicon.lookup("breathy")
    assert breathy and breathy[0].macro_id == "M2"  # breathy -> Texture
    assert lexicon.lookup("wobbulon") == []         # unknown -> empty


def test_multi_macro_descriptor():
    # "warm" softens the tone AND adds analog character
    ids = {mv.macro_id for mv in lexicon.lookup("warm")}
    assert ids == {"M1", "M8"}


def test_suggest_returns_near_words():
    sugg = lexicon.suggest("brightt")               # typo of "bright"
    assert "bright" in sugg
