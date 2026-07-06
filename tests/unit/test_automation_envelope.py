"""Automation envelope schema, moves, and plan (spec §F6, §4.2). Live-free."""

import pytest

from ableton_ai.automation import curves, moves
from ableton_ai.automation.envelope import (
    AutomationTarget, Envelope, build_automation_plan, load_plan, plan_envelopes, save_plan,
)
from ableton_ai.voice import macros


def _env(target=("macro", "M1")):
    return Envelope(target=AutomationTarget.resolve(*target),
                    breakpoints=curves.s_curve(0.0, 8.0, 0.2, 0.9),
                    clip_length_beats=8.0, curve_name="s_curve")


def test_target_must_be_writable():
    with pytest.raises(macros.NotWritableError):
        AutomationTarget.resolve(macros.DEVICE_PARAM, "Osc A WT Pos")
    assert AutomationTarget.resolve(macros.MACRO, "filter").id == "M1"  # alias


def test_envelope_rejects_out_of_clip_and_unsorted():
    with pytest.raises(Exception):
        Envelope(target=AutomationTarget.resolve("macro", "M1"),
                 breakpoints=[curves.Breakpoint(0.0, 0.5), curves.Breakpoint(99.0, 0.5)],
                 clip_length_beats=8.0)
    with pytest.raises(Exception):
        Envelope(target=AutomationTarget.resolve("macro", "M1"),
                 breakpoints=[curves.Breakpoint(4.0, 0.5), curves.Breakpoint(1.0, 0.5)],
                 clip_length_beats=8.0)


def test_wire_points_shape_matches_handler():
    pts = _env().wire_points()
    assert pts and set(pts[0]) == {"time", "value"}
    assert all(0.0 <= p["value"] <= 1.0 for p in pts)


def test_plan_roundtrips_and_is_deterministic():
    envs = [_env(("macro", "M1")), _env(("macro", "M7"))]
    plan = build_automation_plan(8.0, envs, created_for="test")
    assert plan["plan_kind"] == "automation"
    again = plan_envelopes(plan)
    assert [e.target.id for e in again] == ["M1", "M7"]
    # rebuild from same envelopes -> identical plan dict
    assert build_automation_plan(8.0, envs, created_for="test") == plan


def test_plan_save_load(tmp_path):
    plan = build_automation_plan(8.0, [_env()], created_for="x")
    path = save_plan(plan, out_dir=tmp_path, filename="a.json")
    assert load_plan(path) == plan


# --- named moves -------------------------------------------------------------

def test_all_named_moves_build_valid_envelopes():
    for name in moves.move_names():
        env = moves.build_move(name, clip_length_beats=32.0)
        assert env.breakpoints
        assert env.clip_length_beats == 32.0
        assert all(0.0 <= b.value <= 1.0 for b in env.breakpoints)


def test_filter_sweep_rides_brightness_and_opens():
    env = moves.build_move("filter_sweep", 16.0)
    assert env.target.id == "M1"
    assert env.breakpoints[-1].value > env.breakpoints[0].value   # opens up


def test_volume_fade_targets_whitelisted_gain_and_descends():
    env = moves.build_move("volume_fade", 16.0)
    assert env.target.kind == macros.DEVICE_PARAM
    assert env.breakpoints[0].value > env.breakpoints[-1].value   # fades out


def test_move_overrides_apply():
    env = moves.build_move("filter_sweep", 16.0, start=0.5, end=1.0, points=40)
    assert env.breakpoints[0].value == pytest.approx(0.5)
    assert len(env.breakpoints) == 40


def test_unknown_move_raises():
    with pytest.raises(moves.UnknownMoveError):
        moves.build_move("wubwub", 8.0)
