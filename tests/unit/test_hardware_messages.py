"""Hardware patch-select MIDI encoding (spec §F8, §4.3). Live-independent."""

import pytest

from ableton_ai.hardware import messages
from ableton_ai.voice.voice import Hardware


def test_program_change_bytes():
    m = messages.program_change(12, channel=1)
    assert m.status_byte() == 0xC0            # channel 1 -> 0
    assert m.bytes() == (0xC0, 12)


def test_control_change_bytes_and_channel_offset():
    m = messages.control_change(74, 40, channel=3)
    assert m.status_byte() == 0xB0 | 2        # channel 3 -> status nibble 2
    assert m.bytes() == (0xB2, 74, 40)


def test_patch_messages_order_pc_then_cc():
    hw = Hardware(program_change=5, cc=[{"num": 74, "value": 40}, {"num": 71, "value": 90}])
    msgs = messages.patch_messages(hw, channel=1)
    assert [m.kind for m in msgs] == ["program_change", "control_change", "control_change"]
    assert msgs[0].data == (5,)
    assert msgs[1].data == (74, 40)


def test_patch_messages_without_program_change():
    hw = Hardware(program_change=None, cc=[{"num": 1, "value": 64}])
    msgs = messages.patch_messages(hw)
    assert len(msgs) == 1 and msgs[0].kind == "control_change"


@pytest.mark.parametrize("bad", [-1, 128, 200])
def test_out_of_range_values_raise(bad):
    with pytest.raises(messages.HardwareError):
        messages.program_change(bad)
    with pytest.raises(messages.HardwareError):
        messages.control_change(bad, 0)


@pytest.mark.parametrize("ch", [0, 17, -1])
def test_bad_channel_raises(ch):
    with pytest.raises(messages.HardwareError):
        messages.program_change(0, channel=ch)


def test_validate_hardware_catches_malformed_cc():
    with pytest.raises(messages.HardwareError):
        messages.validate_hardware(Hardware(cc=[{"num": 74}]))    # missing value
    with pytest.raises(messages.HardwareError):
        messages.validate_hardware(Hardware(program_change=999))
