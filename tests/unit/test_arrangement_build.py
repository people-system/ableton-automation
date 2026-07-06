"""Arrangement planner (spec §F7). Live-independent.

Pins: sections cover the requested length on bar lines, density controls how many
tracks play (intro fewer, dense all), each section has a named cue, and the plan
is deterministic and JSON-round-trippable.
"""

import pytest

from ableton_ai.arrangement import build
from ableton_ai.arrangement.build import TrackClip
from ableton_ai.arrangement.plan import load_plan, plan_sections, save_plan, validate_plan

TRACKS = [
    TrackClip(0, 0, "drums"), TrackClip(1, 0, "bass"),
    TrackClip(2, 0, "chords"), TrackClip(3, 0, "lead"),
]


def test_build_covers_length_on_bar_lines():
    plan = build.build_arrangement(TRACKS, total_bars=32, structure="basic", tempo=126.0)
    secs = plan_sections(plan)
    assert sum(s.length_bars for s in secs) == 32
    assert secs[0].start_bar == 0
    # contiguous
    for a, b in zip(secs, secs[1:]):
        assert b.start_bar == a.start_bar + a.length_bars
    validate_plan(plan)


def test_density_controls_active_track_count():
    plan = build.build_arrangement(TRACKS, total_bars=32, structure="basic", tempo=120.0)
    secs = {s.kind: s for s in plan_sections(plan)}
    intro_tracks = len(secs["intro"].placements)     # low density
    dense_tracks = len(secs["dense"].placements)     # high density
    assert intro_tracks < dense_tracks
    assert dense_tracks == len(TRACKS)               # dense uses all


def test_every_section_has_named_cue():
    plan = build.build_arrangement(TRACKS, total_bars=48, structure="full", tempo=128.0)
    cues = [s.cue_name for s in plan_sections(plan)]
    assert len(cues) == len(set(cues))               # unique
    assert all(c[:2].isdigit() for c in cues)        # "01 intro" ordering prefix


def test_duration_to_bars():
    # 60s at 120bpm, 4/4 = 120 beats = 30 bars
    plan = build.build_arrangement(TRACKS, duration_seconds=60.0, tempo=120.0,
                                   structure="basic")
    assert plan["total_bars"] == 30


def test_deterministic_and_roundtrips(tmp_path):
    a = build.build_arrangement(TRACKS, total_bars=32, structure="basic", tempo=126.0)
    b = build.build_arrangement(TRACKS, total_bars=32, structure="basic", tempo=126.0)
    assert a == b
    path = save_plan(a, out_dir=tmp_path, filename="arr.json")
    assert load_plan(path) == a


def test_requires_tracks_and_length():
    with pytest.raises(ValueError):
        build.build_arrangement([], total_bars=16)
    with pytest.raises(ValueError):
        build.build_arrangement(TRACKS)              # neither total_bars nor duration
