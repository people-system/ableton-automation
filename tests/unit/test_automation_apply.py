"""Automation apply orchestration (spec §F6), via an in-memory envelope fake.

Runs only on the Mac in reality, but the clear→write→verify logic is
Live-independent given a client. Pins: idempotent replace (clear precedes
write, points don't stack), read-back verification within tolerance, and a
clean failure when the envelope drifts.
"""

import json

import pytest

from ableton_ai.ableton_client import AbletonClient
from ableton_ai.automation import apply as auto_apply
from ableton_ai.automation import moves
from ableton_ai.voice import macros


class FakeAutomation:
    """Device with the 8 contract macros + per-parameter clip envelopes."""

    def __init__(self):
        self.names = [m.name for m in macros.MACROS]
        self.env: dict[int, list[dict]] = {}     # param_index -> points
        self.clear_calls: list[int] = []
        self.set_calls: list[int] = []

    def responder(self, cmd):
        t, p = cmd["type"], cmd.get("params", {})
        if t == "get_device_parameters":
            return {"parameters": [{"index": i, "name": n} for i, n in enumerate(self.names)]}
        if t == "clear_clip_envelope":
            self.clear_calls.append(p["parameter_index"])
            self.env.pop(p["parameter_index"], None)
            return {"cleared": True}
        if t == "set_clip_envelope":
            self.set_calls.append(p["parameter_index"])
            # replace (never append) — model insert-over-cleared-envelope
            self.env[p["parameter_index"]] = list(p["points"])
            return {"points_set": len(p["points"])}
        if t == "get_clip_envelope":
            pts = self.env.get(p["parameter_index"], [])
            return {"has_envelope": bool(pts), "points": pts}
        raise AssertionError(f"unexpected command: {t}")


class StatefulSocket:
    def __init__(self, fake):
        self.fake, self._pending, self.closed = fake, None, False

    def settimeout(self, _t): pass
    def connect(self, _a): pass

    def sendall(self, data):
        cmd = json.loads(data.decode("utf-8"))
        self._pending = json.dumps(
            {"status": "success", "result": self.fake.responder(cmd)}).encode("utf-8")

    def recv(self, _n):
        if self._pending is None:
            return b""
        d, self._pending = self._pending, None
        return d

    def close(self): self.closed = True


def _client(fake):
    return AbletonClient(socket_factory=lambda: StatefulSocket(fake))


def _plan(clip_len=16.0):
    from ableton_ai.automation.envelope import build_automation_plan
    envs = [moves.build_move("filter_sweep", clip_len),
            moves.build_move("reverb_send", clip_len)]
    return build_automation_plan(clip_len, envs, created_for="test")


def test_apply_plan_writes_and_verifies():
    fake = FakeAutomation()
    report = auto_apply.apply_automation_plan(
        _client(fake), _plan(), track_index=0, clip_index=0, device_index=0)
    assert report["verified"] is True
    assert len(report["applied"]) == 2
    assert report["skipped"] == []
    for r in report["applied"]:
        assert r["max_readback_deviation"] <= 0.05


def test_idempotent_replace_clears_before_writing_and_does_not_stack():
    fake = FakeAutomation()
    client = _client(fake)
    auto_apply.apply_automation_plan(client, _plan(), track_index=0, clip_index=0, device_index=0)
    counts_after_first = {k: len(v) for k, v in fake.env.items()}
    # re-apply the same plan
    auto_apply.apply_automation_plan(client, _plan(), track_index=0, clip_index=0, device_index=0)
    counts_after_second = {k: len(v) for k, v in fake.env.items()}
    assert counts_after_first == counts_after_second     # no stacking
    # a clear was issued for every set, on the same parameters (clear→write)
    assert fake.clear_calls == fake.set_calls
    assert len(fake.set_calls) == 4                       # 2 envelopes × 2 applies


def test_missing_macro_is_skipped_not_crash():
    fake = FakeAutomation()
    fake.names = [f"Macro {i}" for i in range(1, 9)]     # not renamed to contract
    report = auto_apply.apply_automation_plan(
        _client(fake), _plan(), track_index=0, clip_index=0, device_index=0)
    assert report["verified"] is False
    assert len(report["skipped"]) == 2
    assert all("not found" in s["reason"] for s in report["skipped"])


def test_readback_drift_raises():
    class Drift(FakeAutomation):
        def responder(self, cmd):
            if cmd["type"] == "get_clip_envelope":
                # return a flat wrong envelope regardless of what was written
                return {"has_envelope": True,
                        "points": [{"time": 0.0, "value": 0.0}, {"time": 16.0, "value": 0.0}]}
            return super().responder(cmd)

    fake = Drift()
    with pytest.raises(auto_apply.EnvelopeVerificationError):
        auto_apply.apply_automation_plan(
            _client(fake), _plan(), track_index=0, clip_index=0, device_index=0)
