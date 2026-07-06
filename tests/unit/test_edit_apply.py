"""Edit apply orchestration (spec §F4), driven by an in-memory Live fake.

The apply step runs only on the Mac, but its read→edit→write→read-back→diff
logic is Live-independent given a client, so it is fully exercised here against
a fake that speaks the remote-script protocol with real clip-slot state. Pins:
the source clip is never touched, the edit lands on a fresh [AI] slot, and
read-back verification passes.
"""

import json

import pytest

from ableton_ai.ableton_client import AbletonClient
from ableton_ai.midi import edit, edit_apply
from ableton_ai.midi.apply import NonDestructiveError


class FakeLive:
    """Minimal in-memory Ableton: one track, stateful clip slots."""

    def __init__(self, source_notes, *, source_name="[AI] bass",
                 source_len=32.0, n_slots=4):
        self.tempo = 126.0
        self.slots = [None] * n_slots
        self.slots[0] = {"name": source_name, "length": source_len,
                         "notes": list(source_notes)}

    def responder(self, cmd):
        t, p = cmd["type"], cmd.get("params", {})
        if t == "get_session_info":
            return {"tempo": self.tempo, "signature_numerator": 4,
                    "signature_denominator": 4, "track_count": 1}
        if t == "get_track_info":
            return {"name": "T", "type": "midi",
                    "clip_slots": [{"has_clip": s is not None} for s in self.slots]}
        if t == "get_clip_notes":
            s = self.slots[p["clip_index"]]
            if s is None:
                raise AssertionError("get_clip_notes on empty slot")
            return {"clip_name": s["name"], "length": s["length"],
                    "note_count": len(s["notes"]), "notes": s["notes"]}
        if t == "create_clip":
            self.slots[p["clip_index"]] = {"name": "", "length": p["length"], "notes": []}
            return {"created": True}
        if t == "add_notes_to_clip":
            # Live's set_notes on a fresh clip == replace; fresh slot starts empty
            self.slots[p["clip_index"]]["notes"] = list(p["notes"])
            return {"note_count": len(p["notes"])}
        if t == "set_clip_name":
            self.slots[p["clip_index"]]["name"] = p["name"]
            return {"name": p["name"]}
        raise AssertionError(f"unexpected command: {t}")


class StatefulSocket:
    """Wraps a FakeLive responder into the success/JSON wire envelope."""

    def __init__(self, live):
        self.live = live
        self.commands = []
        self._pending = None
        self.closed = False

    def settimeout(self, _t):
        pass

    def connect(self, _addr):
        pass

    def sendall(self, data):
        cmd = json.loads(data.decode("utf-8"))
        self.commands.append(cmd)
        self._pending = json.dumps(
            {"status": "success", "result": self.live.responder(cmd)}
        ).encode("utf-8")

    def recv(self, _n):
        if self._pending is None:
            return b""
        data, self._pending = self._pending, None
        return data

    def close(self):
        self.closed = True


SOURCE = [
    {"pitch": 62, "start_time": 0.13, "duration": 0.5, "velocity": 100, "mute": False},
    {"pitch": 65, "start_time": 1.47, "duration": 0.5, "velocity": 90, "mute": False},
]


def _client(live):
    return AbletonClient(socket_factory=lambda: StatefulSocket(live))


def test_apply_edit_writes_to_fresh_slot_and_verifies():
    live = FakeLive(SOURCE)
    client = _client(live)
    plan = edit_apply.apply_edit(
        client, track_index=0, clip_index=0,
        transform=lambda c: edit.quantize(c, 0.25),
        op={"name": "quantize", "grid_beats": 0.25},
        key="D", scale="minor",
    )
    assert plan["plan_kind"] == "clip_edit"
    assert plan["verification"]["match"] is True
    assert plan["source_preserved"] is True
    # edit landed on a fresh slot (slot 1), source slot 0 intact
    assert plan["dest"]["clip_index"] == 1
    assert plan["dest"]["name"].startswith("[AI] ")
    assert live.slots[0]["notes"] == SOURCE          # original byte-identical


def test_apply_edit_refuses_non_ai_destination_name():
    live = FakeLive(SOURCE)
    with pytest.raises(NonDestructiveError):
        edit_apply.apply_edit(
            _client(live), track_index=0, clip_index=0,
            transform=lambda c: c, op={"name": "noop"},
            dest_name="user clip",
        )


def test_apply_edit_refuses_to_overwrite_source_slot():
    live = FakeLive(SOURCE)
    with pytest.raises(NonDestructiveError):
        edit_apply.apply_edit(
            _client(live), track_index=0, clip_index=0,
            transform=lambda c: c, op={"name": "noop"},
            dest_clip_index=0,
        )


def test_apply_edit_errors_when_no_empty_slot():
    live = FakeLive(SOURCE, n_slots=1)   # only the source slot exists
    with pytest.raises(NonDestructiveError):
        edit_apply.apply_edit(
            _client(live), track_index=0, clip_index=0,
            transform=lambda c: c, op={"name": "noop"},
        )


def test_diff_irs_flags_mismatch():
    from ableton_ai.midi.ir import ClipIR, ClipMeta, Note
    meta = ClipMeta(key="C", scale="major", bpm=120.0, length_bars=1)
    a = ClipIR(meta=meta, notes=[Note(60, 0.0, 0.5, 100)])
    b = ClipIR(meta=meta, notes=[Note(61, 0.0, 0.5, 100)])
    assert edit_apply.diff_irs(a, a)["match"] is True
    d = edit_apply.diff_irs(a, b)
    assert d["match"] is False and d["missing"] == 1 and d["unexpected"] == 1
