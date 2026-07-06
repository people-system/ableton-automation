"""Arrangement apply orchestration (spec §F7), via an in-memory Live fake.

Pins: clips are placed at section bar lines with a named cue per section, the
read-back verifies length + density, and a Session-View fallback (ordered named
scenes) is produced when arrangement writing fails.
"""

import json

import pytest

from ableton_ai.ableton_client import AbletonClient
from ableton_ai.arrangement import apply as arr_apply
from ableton_ai.arrangement import build
from ableton_ai.arrangement.build import TrackClip

TRACKS = [TrackClip(0, 0, "drums"), TrackClip(1, 0, "bass"),
          TrackClip(2, 0, "chords"), TrackClip(3, 0, "lead")]


class FakeArrangement:
    """Records arrangement clips (per track), cue points, and scenes."""

    def __init__(self, *, fail_writes=False):
        self.fail_writes = fail_writes
        self.clips: dict[int, list[dict]] = {}     # track_index -> [{start,end}]
        self.cues: list[dict] = []
        self.scenes: list[str] = []
        self.back_to_arranger = None

    def responder(self, cmd):
        t, p = cmd["type"], cmd.get("params", {})
        if t == "duplicate_to_arrangement":
            if self.fail_writes:
                return {"status": "error"}          # not used; see StatefulSocket
            start = float(p["destination_time"])
            self.clips.setdefault(p["track_index"], []).append(
                {"start_time": start, "end_time": start + 4.0, "length": 4.0})
            return {"duplicated": True}
        if t == "create_cue_point":
            self.cues.append({"time": p["time"], "name": p["name"]})
            return {"created": True}
        if t == "set_back_to_arranger":
            self.back_to_arranger = p["value"]
            return {"done": True}
        if t == "get_arrangement_info":
            return {"transport": {"is_playing": False},
                    "tracks": [{"index": ti, "arrangement_clips": cs}
                               for ti, cs in sorted(self.clips.items())]}
        if t == "create_scene":
            self.scenes.append("")
            return {"index": len(self.scenes) - 1}
        if t == "set_scene_name":
            self.scenes[p["scene_index"]] = p["name"]
            return {"name": p["name"]}
        raise AssertionError(f"unexpected command: {t}")


class StatefulSocket:
    def __init__(self, fake, *, error_on=None):
        self.fake, self.error_on = fake, error_on or set()
        self._pending, self.closed = None, False

    def settimeout(self, _t): pass
    def connect(self, _a): pass

    def sendall(self, data):
        cmd = json.loads(data.decode("utf-8"))
        if cmd["type"] in self.error_on:
            self._pending = json.dumps(
                {"status": "error", "message": f"{cmd['type']} refused"}).encode()
            return
        self._pending = json.dumps(
            {"status": "success", "result": self.fake.responder(cmd)}).encode()

    def recv(self, _n):
        if self._pending is None:
            return b""
        d, self._pending = self._pending, None
        return d

    def close(self): self.closed = True


def _client(fake, error_on=None):
    return AbletonClient(socket_factory=lambda: StatefulSocket(fake, error_on=error_on))


def _plan():
    return build.build_arrangement(TRACKS, total_bars=32, structure="basic", tempo=126.0)


def test_apply_places_clips_cues_and_verifies():
    fake = FakeArrangement()
    report = arr_apply.apply_arrangement_plan(_client(fake), _plan())
    assert report["mode"] == "arrangement"
    assert report["verified"] is True
    # one cue per section (basic = 5 sections)
    assert len(fake.cues) == 5
    assert report["cue_points"] == [c["name"] for c in fake.cues]
    assert fake.back_to_arranger is True
    # density read-back: intro section has fewer clips than a dense section
    by_density = {d["section"]: d["clips"] for d in report["density_by_section"]}
    assert by_density["intro"] < by_density["dense"]


def test_cue_points_land_on_section_bar_lines():
    fake = FakeArrangement()
    arr_apply.apply_arrangement_plan(_client(fake), _plan())
    # 4/4 @ 126: each cue time must be a whole number of bars (multiple of 4 beats)
    assert all(abs(c["time"] % 4.0) < 1e-6 for c in fake.cues)


def test_session_fallback_when_arrangement_write_fails():
    fake = FakeArrangement()
    # make the arrangement write path fail -> fallback to scenes
    client = _client(fake, error_on={"duplicate_to_arrangement"})
    report = arr_apply.apply_arrangement_plan(client, _plan())
    assert report["mode"] == "session_fallback"
    assert report["verified"] is False
    assert "limitation" in report
    assert fake.scenes == [s["name"] for s in report["scenes"]]
    assert len(fake.scenes) == 5                     # one named scene per section


def test_fallback_disabled_reraises():
    fake = FakeArrangement()
    client = _client(fake, error_on={"get_arrangement_info"})
    with pytest.raises(Exception):
        arr_apply.apply_arrangement_plan(client, _plan(), fallback_to_session=False)
