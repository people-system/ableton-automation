"""Hardware apply: record round-trip + patch delivery (spec §F8). Live-free.

The record round-trip runs only on the Mac, but arm→record→disarm→read-back is
Live-independent given a client. Pins: the track is armed and disarmed around the
record, the take is verified by read-back, and patch delivery encodes PC+CC.
"""

import json

import pytest

from ableton_ai.ableton_client import AbletonClient
from ableton_ai.hardware import apply as hw_apply
from ableton_ai.hardware.apply import HardwareRecordError
from ableton_ai.voice.voice import Hardware


class FakeHW:
    def __init__(self, *, record_a_clip=True):
        self.record_a_clip = record_a_clip
        self.arm_calls = []
        self.record_mode = []
        self.recorded = False

    def responder(self, cmd):
        t, p = cmd["type"], cmd.get("params", {})
        if t == "set_track_arm":
            self.arm_calls.append((p["track_index"], p["arm"]))
            return {"track_index": p["track_index"], "arm": p["arm"]}
        if t == "set_record_mode":
            self.record_mode.append(p["on"])
            return {"record_mode": 1 if p["on"] else 0}
        if t == "record_arrangement":
            self.recorded = True
            return {"recorded": True, "sections": p["sections"]}
        if t == "get_arrangement_clips":
            clips = ([{"name": "[AI] HW take", "start_time": 0.0, "length": 16.0}]
                     if self.record_a_clip else [])
            return {"track_index": p["track_index"], "clips": clips}
        raise AssertionError(f"unexpected command: {t}")


class StatefulSocket:
    def __init__(self, fake):
        self.fake, self._pending, self.closed = fake, None, False

    def settimeout(self, _t): pass
    def connect(self, _a): pass

    def sendall(self, data):
        cmd = json.loads(data.decode("utf-8"))
        self._pending = json.dumps(
            {"status": "success", "result": self.fake.responder(cmd)}).encode()

    def recv(self, _n):
        if self._pending is None:
            return b""
        d, self._pending = self._pending, None
        return d

    def close(self): self.closed = True


def _client(fake):
    return AbletonClient(socket_factory=lambda: StatefulSocket(fake))


SECTIONS = [{"scene_index": 0, "bars": 16}]


def test_record_round_trip_arms_records_disarms_and_verifies():
    fake = FakeHW()
    report = hw_apply.record_hardware(_client(fake), audio_track_index=2, sections=SECTIONS)
    assert report["verified"] is True
    assert report["recorded_clip_count"] == 1
    # armed then disarmed the same track
    assert fake.arm_calls == [(2, True), (2, False)]
    assert fake.record_mode == [True, False]
    assert fake.recorded is True


def test_record_disarms_even_if_no_clip_and_raises():
    fake = FakeHW(record_a_clip=False)
    with pytest.raises(HardwareRecordError):
        hw_apply.record_hardware(_client(fake), audio_track_index=2, sections=SECTIONS)
    # the finally-block still disarmed the track
    assert (2, False) in fake.arm_calls
    assert fake.record_mode[-1] is False


def test_patch_delivery_encodes_pc_and_cc():
    hw = Hardware(program_change=12, cc=[{"num": 74, "value": 40}])
    delivery = hw_apply.patch_delivery(hw, channel=2)
    assert delivery["message_count"] == 2
    assert delivery["messages"][0]["bytes"] == [0xC1, 12]      # PC on channel 2
    assert delivery["messages"][1]["bytes"] == [0xB1, 74, 40]  # CC on channel 2
