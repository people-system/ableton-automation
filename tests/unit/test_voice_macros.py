"""Macro contract + writable whitelist (spec §4.6, §4.3). Live-independent.

Pins the F5 safety rule: only the 8 contract macros and explicitly whitelisted
device parameters are writable — everything else is refused (no blind VST edit).
"""

import pytest

from ableton_ai.voice import macros


def test_eight_macros_with_stable_ids():
    ids = [m.id for m in macros.MACROS]
    assert ids == [f"M{i}" for i in range(1, 9)]
    assert macros.macro("M2").name == "Texture"


def test_macro_lookup_by_id_name_alias():
    assert macros.macro("M6").id == "M6"
    assert macros.macro("Drive").id == "M6"
    assert macros.macro("saturation").id == "M6"   # alias
    with pytest.raises(macros.MacroError):
        macros.macro("M9")


def test_resolve_macro_target():
    t = macros.resolve_target(macros.MACRO, "air")   # alias for Texture
    assert t.kind == macros.MACRO and t.id == "M2" and t.name == "Texture"


def test_whitelisted_device_param_allowed():
    t = macros.resolve_target(macros.DEVICE_PARAM, "Dry/Wet")
    assert t.kind == macros.DEVICE_PARAM and t.name == "Dry/Wet"


def test_non_whitelisted_device_param_refused():
    with pytest.raises(macros.NotWritableError):
        macros.resolve_target(macros.DEVICE_PARAM, "Osc A WT Pos")


def test_unknown_macro_target_refused_as_not_writable():
    with pytest.raises(macros.NotWritableError):
        macros.resolve_target(macros.MACRO, "M99")
