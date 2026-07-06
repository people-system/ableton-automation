"""Export grouping, layout, naming, versioning, plan (spec §F9). Live-free."""

import pytest

from ableton_ai import naming
from ableton_ai.export import grouping, layout, plan


# --- stem grouping -----------------------------------------------------------

@pytest.mark.parametrize("name,group", [
    ("drums", "drums"), ("Kick 808", "drums"), ("Sub Bass", "bass"),
    ("Rhodes chords", "harmony"), ("Lead synth", "melody"), ("riser fx", "fx"),
    ("mystery track", "fx"),        # unmatched -> fx (nothing dropped)
])
def test_group_for(name, group):
    assert grouping.group_for(name) == group


def test_group_tracks_orders_by_stem_groups():
    tracks = [{"track_index": 3, "name": "lead"}, {"track_index": 0, "name": "kick"},
              {"track_index": 1, "name": "bass"}]
    grouped = grouping.group_tracks(tracks)
    assert list(grouped) == ["drums", "bass", "melody"]     # STEM_GROUPS order
    assert grouped["drums"] == [0]


# --- layout + naming ---------------------------------------------------------

def test_paths_are_predictable(tmp_path):
    assert layout.stems_dir(tmp_path, "ableton_ai", "20260706").name == "stems"
    assert layout.mix_dir(tmp_path, "ableton_ai", "20260706").name == "mix"
    assert layout.manifest_path(tmp_path, "ableton_ai", "20260706").name == "manifest.json"


def test_export_name_is_convention_compliant():
    n = layout.export_name(project="ableton_ai", date="20260706", bpm=126,
                           key_token="Dmin", descriptor="drums", version=1)
    assert n == "ableton_ai_20260706_126bpm_Dmin_drums_v1.wav"
    assert naming.is_valid(n[:-4])              # stem (sans .wav) validates


def test_bad_date_rejected():
    with pytest.raises(ValueError):
        layout.run_dir("exports", "ableton_ai", "2026-07-06")


# --- versioning / no-overwrite ----------------------------------------------

def test_next_version_and_no_overwrite(tmp_path):
    d = tmp_path / "stems"
    d.mkdir()
    kw = dict(project="ableton_ai", date="20260706", bpm=126, key_token="Dmin",
              descriptor="drums")
    assert layout.next_version(d, **kw) == 1
    (d / (layout.export_name(version=1, **kw))).write_bytes(b"x")
    assert layout.next_version(d, **kw) == 2    # re-run bumps
    with pytest.raises(FileExistsError):
        layout.ensure_no_overwrite(d / layout.export_name(version=1, **kw))


# --- plan --------------------------------------------------------------------

def test_build_export_plan_lists_stems_and_mix(tmp_path):
    tracks = [{"track_index": 0, "name": "drums"}, {"track_index": 1, "name": "bass"},
              {"track_index": 2, "name": "lead"}]
    p = plan.build_export_plan(tracks, project="ableton_ai", date="20260706",
                               bpm=126, key_token="Dmin", root=str(tmp_path))
    assert p["plan_kind"] == "export"
    descriptors = {s["descriptor"] for s in p["stems"]}
    assert descriptors == {"drums", "bass", "melody"}
    assert p["mix"]["descriptor"] == "mix"
    assert all(f.endswith(".wav") for f in plan.all_files(p))


def test_plan_version_bumps_when_run_dir_populated(tmp_path):
    tracks = [{"track_index": 0, "name": "drums"}]
    kw = dict(project="ableton_ai", date="20260706", bpm=126, key_token="Dmin",
              root=str(tmp_path))
    p1 = plan.build_export_plan(tracks, **kw)
    # simulate a completed run
    for f in plan.all_files(p1):
        from pathlib import Path
        Path(f).parent.mkdir(parents=True, exist_ok=True)
        Path(f).write_bytes(b"x")
    p2 = plan.build_export_plan(tracks, **kw)
    assert p2["version"] == p1["version"] + 1


def test_tracks_from_arrangement():
    arr = {"sections": [
        {"placements": [{"track_index": 0, "name": "[AI] intro:drums"},
                        {"track_index": 1, "name": "[AI] intro:bass"}]},
        {"placements": [{"track_index": 0, "name": "[AI] dense:drums"}]},
    ]}
    tracks = plan.tracks_from_arrangement(arr)
    assert tracks == [{"track_index": 0, "name": "drums"},
                      {"track_index": 1, "name": "bass"}]
