"""Voice apply orchestration (spec §F5), driven by an in-memory device fake.

Runs only on the Mac in reality, but its write→read-back→verify logic is
Live-independent given a client. Pins: normalized writes are confirmed by
read-back, display_value is captured, only macro/whitelisted targets are
written, unmapped is never applied, and a macro missing from the device is
reported (not silently skipped or crashed).
"""

import json

import pytest

from ableton_ai.ableton_client import AbletonClient
from ableton_ai.voice import apply as voice_apply
from ableton_ai.voice import build, macros
from ableton_ai.voice.voice import Move, Voice


class FakeRack:
    """A device whose parameters are the 8 contract macros (0..127 range)."""

    def __init__(self, names=None):
        names = names or [m.name for m in macros.MACROS]
        # raw values on a 0..127 range so display_value != normalized value
        self.params = [{"index": i, "name": n, "min": 0.0, "max": 127.0, "raw": 0.0}
                       for i, n in enumerate(names)]

    def _entry(self, p):
        norm = p["raw"] / 127.0
        return {"index": p["index"], "name": p["name"], "min": 0.0, "max": 127.0,
                "value": round(norm, 4), "display_value": f"{p['raw']:.1f}",
                "is_enabled": True, "is_quantized": False, "value_items": []}

    def responder(self, cmd):
        t, p = cmd["type"], cmd.get("params", {})
        if t == "get_device_parameters":
            return {"device_name": "Rack", "device_class": "InstrumentGroupDevice",
                    "parameter_count": len(self.params),
                    "parameters": [self._entry(x) for x in self.params]}
        if t == "set_device_parameter":
            name = p["parameter_name"].strip().lower()
            match = next(x for x in self.params if x["name"].lower() == name)
            clamped = max(0.0, min(1.0, p["value"]))
            match["raw"] = clamped * 127.0
            return {"parameter_name": match["name"], "old_value": 0.0,
                    "new_value": round(clamped, 4), "display_value": f"{match['raw']:.1f}",
                    "clamped": clamped != p["value"]}
        raise AssertionError(f"unexpected command: {t}")


class StatefulSocket:
    def __init__(self, fake):
        self.fake = fake
        self.commands = []
        self._pending = None
        self.closed = False

    def settimeout(self, _t): pass
    def connect(self, _a): pass

    def sendall(self, data):
        cmd = json.loads(data.decode("utf-8"))
        self.commands.append(cmd)
        self._pending = json.dumps(
            {"status": "success", "result": self.fake.responder(cmd)}).encode("utf-8")

    def recv(self, _n):
        if self._pending is None:
            return b""
        data, self._pending = self._pending, None
        return data

    def close(self):
        self.closed = True


def _client(fake):
    return AbletonClient(socket_factory=lambda: StatefulSocket(fake))


def test_apply_writes_and_verifies_by_readback():
    fake = FakeRack()
    voice = build.build_voice("warm_pad", "warm breathy pad, lush")
    report = voice_apply.apply_voice(_client(fake), voice, track_index=0, device_index=0)
    assert report["verified"] is True
    assert report["unresolved"] == []
    # every applied move captured a display_value and read back within tolerance
    for a in report["applied"]:
        assert a["display_value"] is not None
        assert abs(a["readback_value"] - a["value"]) <= 0.02


def test_apply_only_touches_macro_params():
    fake = FakeRack()
    voice = build.build_voice("t", "bright aggressive")
    _client_ = _client(fake)
    voice_apply.apply_voice(_client_, voice, track_index=0, device_index=0)
    # (nothing to assert on the socket here beyond no crash; covered by whitelist
    # tests) — but confirm the device only saw known macro names written
    # by re-reading and checking non-written macros stayed at 0
    params = {p["name"]: p["raw"] for p in fake.params}
    assert params["Texture"] == 0.0            # 'bright aggressive' never sets M2


def test_unmapped_is_reported_and_never_written():
    fake = FakeRack()
    voice = build.build_voice("t", "bright splorpy")
    report = voice_apply.apply_voice(_client(fake), voice, track_index=0, device_index=0)
    assert any(u["request"] == "splorpy" for u in report["unmapped"])
    assert all(a["target"] != "splorpy" for a in report["applied"])


def test_macro_missing_from_device_is_unresolved_not_crash():
    # a template whose macros are NOT renamed to the contract (still "Macro 1"..)
    fake = FakeRack(names=[f"Macro {i}" for i in range(1, 9)])
    voice = build.build_voice("t", "bright warm")
    report = voice_apply.apply_voice(_client(fake), voice, track_index=0, device_index=0)
    assert report["applied"] == []
    assert {u["id"] for u in report["unresolved"]} >= {"M1", "M8"}


def test_verification_error_on_readback_drift():
    class DriftingRack(FakeRack):
        def responder(self, cmd):
            if cmd["type"] == "set_device_parameter":
                # accept the write but don't store it -> read-back stays at 0
                name = cmd["params"]["parameter_name"]
                return {"parameter_name": name, "new_value": cmd["params"]["value"],
                        "display_value": "0.0", "clamped": False}
            return super().responder(cmd)

    fake = DriftingRack()
    voice = Voice(voice_name="t", moves=[Move(macros.MACRO, "M1", "Brightness", 0.8)])
    with pytest.raises(voice_apply.VoiceVerificationError):
        voice_apply.apply_voice(_client(fake), voice, track_index=0, device_index=0)
