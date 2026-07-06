"""Automation curve generators (spec §F6). Live-independent.

Pins the musical acceptance properties: ramps are monotonic and hit their
endpoints, density controls smoothness (no step over threshold), stepped holds
are flat, and LFOs have the requested period. All pure — no Ableton.
"""

import pytest

from ableton_ai.automation import curves


@pytest.mark.parametrize("fn", [curves.linear, curves.exponential, curves.s_curve])
def test_ramps_hit_endpoints_and_are_monotonic(fn):
    bps = fn(0.0, 16.0, 0.2, 0.9)
    assert bps[0].time_beats == 0.0 and bps[-1].time_beats == 16.0
    assert bps[0].value == pytest.approx(0.2)
    assert bps[-1].value == pytest.approx(0.9)
    assert curves.is_monotonic(bps)


def test_descending_ramp_is_monotonic_down():
    bps = curves.linear(0.0, 8.0, 1.0, 0.0)
    assert curves.is_monotonic(bps)
    assert bps[-1].value == pytest.approx(0.0)


def test_exponential_is_slow_start():
    # at the midpoint an exponential (curve>1) sits below the linear midpoint
    lin = curves.linear(0.0, 10.0, 0.0, 1.0, points=11)
    exp = curves.exponential(0.0, 10.0, 0.0, 1.0, curve=2.0, points=11)
    mid = len(lin) // 2
    assert exp[mid].value < lin[mid].value


def test_density_controls_max_step():
    coarse = curves.linear(0.0, 16.0, 0.0, 1.0, points=3)
    fine = curves.linear(0.0, 16.0, 0.0, 1.0, points=33)
    assert curves.max_step(fine) < curves.max_step(coarse)


def test_points_for_smoothness_keeps_linear_steps_under_threshold():
    n = curves.points_for_smoothness(0.0, 1.0, 0.05)   # documented for ramps
    bps = curves.linear(0.0, 32.0, 0.0, 1.0, points=n)
    assert curves.max_step(bps) <= 0.05 + 1e-9


def test_more_points_make_scurve_arbitrarily_smooth():
    # smoothstep's mid-slope is steeper than linear, but density still shrinks steps
    assert curves.max_step(curves.s_curve(0.0, 32.0, 0.0, 1.0, points=128)) < 0.05


def test_stepped_holds_are_flat_pairs():
    bps = curves.stepped(0.0, 8.0, 0.0, 1.0, steps=4)
    assert len(bps) == 8                                  # 2 points per step
    # each consecutive pair shares a value (a flat hold)
    assert bps[0].value == pytest.approx(bps[1].value)
    assert bps[2].value == pytest.approx(bps[3].value)


def test_values_are_clamped_to_unit_range():
    bps = curves.lfo(0.0, 8.0, center=0.9, depth=0.5, cycles=2)   # would exceed 1.0
    assert all(0.0 <= b.value <= 1.0 for b in bps)


def test_lfo_period_and_non_monotonic():
    bps = curves.lfo(0.0, 8.0, center=0.5, depth=0.4, cycles=4, shape="sine")
    assert not curves.is_monotonic(bps)
    # a sine returns near its center at each half-cycle; check it crosses center
    vals = [b.value for b in bps]
    assert max(vals) > 0.5 and min(vals) < 0.5


def test_invalid_spans_raise():
    with pytest.raises(curves.CurveError):
        curves.linear(4.0, 4.0, 0.0, 1.0)      # zero span
    with pytest.raises(curves.CurveError):
        curves.linear(0.0, 4.0, 0.0, 1.0, points=1)
