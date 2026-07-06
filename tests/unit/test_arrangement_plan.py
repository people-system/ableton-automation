"""Section allocation, plan schema + validation (spec §F7). Live-independent."""

import pytest

from ableton_ai.arrangement import build, sections
from ableton_ai.arrangement.build import TrackClip
from ableton_ai.arrangement.plan import (
    ArrangementError, Placement, Section, build_arrangement_plan, plan_sections, validate_plan,
)


# --- bar allocation ----------------------------------------------------------

@pytest.mark.parametrize("structure,total", [
    ("basic", 32), ("full", 64), ("AABA", 16), ("AB", 24), ("loop", 8),
])
def test_allocation_sums_exactly_and_on_bar_lines(structure, total):
    slots = sections.structure(structure)
    lengths = sections.allocate_bars(slots, total)
    assert sum(lengths) == total                 # exact
    assert all(isinstance(n, int) and n >= 1 for n in lengths)  # whole bars, >=1


def test_allocation_respects_ratios():
    slots = sections.structure("basic")          # build & dense have ratio 2
    lengths = sections.allocate_bars(slots, 35)
    # build (idx1) and dense (idx2) should each be >= intro (idx0)
    assert lengths[1] >= lengths[0] and lengths[2] >= lengths[0]


def test_allocation_rejects_too_few_bars():
    with pytest.raises(sections.SectionError):
        sections.allocate_bars(sections.structure("full"), 3)  # 7 sections, 3 bars


def test_unknown_structure_raises():
    with pytest.raises(sections.SectionError):
        sections.structure("nope")


# --- plan validation ---------------------------------------------------------

def _section(name, start, length, cue, placements=()):
    return Section(name=name, kind="dense", density="high", start_bar=start,
                   length_bars=length, cue_name=cue, placements=list(placements))


def test_valid_plan_passes():
    secs = [_section("A", 0, 4, "01 A"), _section("B", 4, 4, "02 B")]
    plan = build_arrangement_plan(secs, tempo=126.0)
    assert plan["total_bars"] == 8
    validate_plan(plan)                          # no raise


def test_non_contiguous_sections_rejected():
    secs = [_section("A", 0, 4, "01 A"), _section("B", 5, 4, "02 B")]  # gap
    with pytest.raises(ArrangementError):
        build_arrangement_plan(secs, tempo=120.0)


def test_duplicate_cue_names_rejected():
    secs = [_section("A", 0, 4, "same"), _section("B", 4, 4, "same")]
    with pytest.raises(ArrangementError):
        build_arrangement_plan(secs, tempo=120.0)


def test_placement_outside_section_rejected():
    bad = Placement(track_index=0, clip_index=0, start_beats=100.0, length_beats=4.0)
    secs = [_section("A", 0, 4, "01 A", placements=[bad])]
    with pytest.raises(ArrangementError):
        build_arrangement_plan(secs, tempo=120.0)
