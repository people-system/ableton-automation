"""Produce orchestrator (spec §F10). Live-independent.

Pins: the full chain produces every stage's plan + a run log, reuses the feature
builders (plans validate), failure halts cleanly naming the failing step, and the
run is reproducible (replay rebuilds identical plans).
"""

import json

import pytest

from ableton_ai.workflow import produce
from ableton_ai.workflow.request import ProduceRequest

FULL = {
    "key": "D", "scale": "minor", "tempo": 126, "mood": "moody",
    "style": "minimal techno", "density": "med", "length_bars": 8,
    "structure": "AB", "variation_count": 2, "descriptor": "bassline",
    "date": "20260706",
    "voice": [{"name": "warm_bass", "description": "warm gritty analog bass"}],
    "automation": {"moves": ["filter_sweep", "reverb_send"], "clip_beats": 32},
    "arrangement": {"structure": "basic", "bars": 32, "tracks": [
        {"track_index": 0, "clip_index": 0, "name": "drums"},
        {"track_index": 1, "clip_index": 0, "name": "bass"},
        {"track_index": 2, "clip_index": 0, "name": "chords"}]},
    "hardware_midi": {"program_change": 12, "cc": [{"num": 74, "value": 40}]},
    "export": {"mix": True},
}


def test_full_run_produces_every_stage(tmp_path):
    req = ProduceRequest.from_dict(FULL)
    log = produce.produce_plans(req, run_id="t", out_root=str(tmp_path))
    assert log["status"] == "completed"
    features = [s["feature"] for s in log["steps"]]
    assert features == ["F3", "F5", "F6", "F7", "F8", "F9"]
    assert all(s["status"] == "ok" for s in log["steps"])
    # each stage wrote its artifact + verification
    run_dir = tmp_path / "t"
    for f in ["generation_plan.json", "voice_warm_bass.json", "automation_plan.json",
              "arrangement_plan.json", "hardware_patch.json", "export_plan.json",
              "run.json"]:
        assert (run_dir / f).exists()


def test_core_only_run_skips_optional_stages(tmp_path):
    req = ProduceRequest.from_dict({"key": "D", "tempo": 126, "date": "20260706"})
    log = produce.produce_plans(req, run_id="core", out_root=str(tmp_path))
    assert [s["feature"] for s in log["steps"]] == ["F3"]
    assert log["status"] == "completed"


def test_failure_halts_cleanly_and_names_step(tmp_path):
    # an unknown automation move makes F6 raise; F3 must already be on disk
    bad = {**FULL, "automation": {"moves": ["not_a_move"]}}
    req = ProduceRequest.from_dict(bad)
    log = produce.produce_plans(req, run_id="fail", out_root=str(tmp_path))
    assert log["status"] == "failed"
    assert log["failed_step"] == "automation"
    # halted: generation ran, arrangement/export did not
    names = [s["name"] for s in log["steps"]]
    assert "generation" in names and "arrangement" not in names
    # prior artifact preserved
    assert (tmp_path / "fail" / "generation_plan.json").exists()


def test_run_is_reproducible(tmp_path):
    req = ProduceRequest.from_dict(FULL)
    produce.produce_plans(req, run_id="rep", out_root=str(tmp_path))
    result = produce.replay(tmp_path / "rep", out_root=str(tmp_path))
    assert result["matches"] is True
    # and the generation plan is byte-identical
    a = (tmp_path / "rep" / "generation_plan.json").read_text()
    b = (tmp_path / "rep_replay" / "generation_plan.json").read_text()
    assert a == b


def test_apply_run_calls_feature_applies(tmp_path):
    """apply_run loads the saved plans and dispatches to each feature's apply."""
    req = ProduceRequest.from_dict(FULL)
    produce.produce_plans(req, run_id="ap", out_root=str(tmp_path))

    calls = []

    class FakeClient:
        # generation apply path
        def get_session_info(self):
            return {"track_count": 0}
        def send_command(self, cmd, params=None, **kw):
            calls.append(cmd)
            if cmd == "create_midi_track":
                return {"index": 0}
            return {}
        # arrangement apply path
        def duplicate_to_arrangement(self, *a, **k): calls.append("dup"); return {}
        def create_cue_point(self, *a, **k): calls.append("cue"); return {}
        def set_back_to_arranger(self, *a, **k): return {}
        def get_arrangement_info(self, *a, **k):
            # report enough clips so verification passes
            return {"tracks": [{"index": 0, "arrangement_clips": [
                {"start_time": b * 16.0, "end_time": b * 16.0 + 4, "length": 4}
                for b in range(6)]}]}
        def create_scene(self, *a, **k): return {"index": 0}
        def set_scene_name(self, *a, **k): return {}
        # automation apply path
        _env = {}
        def get_device_parameters(self, *a, **k):
            return {"parameters": [{"index": 0, "name": "Brightness"},
                                   {"index": 1, "name": "Space"}]}
        def clear_clip_envelope(self, ti, ci, di, pi):
            calls.append("clear"); self._env.pop(pi, None); return {}
        def set_clip_envelope(self, ti, ci, di, pi, points):
            calls.append("setenv"); self._env[pi] = list(points); return {}
        def get_clip_envelope(self, ti, ci, di, pi):
            # echo exactly what was written (as the real handler round-trips)
            return {"has_envelope": pi in self._env, "points": self._env.get(pi, [])}

    report = produce.apply_run(FakeClient(), tmp_path / "ap")
    applied = [r["feature"] for r in report["applied"]]
    assert applied == ["F3", "F7", "F6"]      # generation, arrangement, automation
    assert "create_midi_track" in calls and "dup" in calls and "clear" in calls
