"""Generation plan: idempotency, round-trip, naming (spec §4.2, §F3)."""

import json

from ableton_ai import naming
from ableton_ai.midi import plan as planmod
from ableton_ai.midi.spec import GenerationSpec


def _spec(**kw):
    base = dict(key="D", scale="minor", tempo=126.0, mood="moody",
                style="minimal techno", density="med", length_bars=8,
                structure="loop", variation_count=3, descriptor="bassline",
                date="20260706")
    base.update(kw)
    return GenerationSpec(**base)


def test_plan_is_idempotent():
    a = planmod.build_generation_plan(_spec())
    b = planmod.build_generation_plan(_spec())
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def test_plan_shape_and_counts():
    plan = planmod.build_generation_plan(_spec(variation_count=3),
                                         created_for="moody minimal techno bassline")
    assert plan["plan_kind"] == "generation"
    assert plan["clip_count"] == 4
    assert plan["primary_index"] == 0
    assert plan["created_for"] == "moody minimal techno bassline"
    assert len(plan["variations"]) == 4
    assert plan["variations"][0]["label"] == "primary"


def test_every_clip_name_is_convention_valid():
    plan = planmod.build_generation_plan(_spec())
    names = [v["clip_name"] for v in plan["variations"]]
    assert names[0] == "ableton_ai_20260706_126bpm_Dmin_bassline_v1"
    for n in names:
        assert naming.is_valid(n)
    assert len(set(names)) == len(names)  # unique
    assert plan["naming"]["track_name"].startswith("[AI] ")


def test_save_and_load_roundtrip(tmp_path):
    plan = planmod.build_generation_plan(_spec())
    path = planmod.save_plan(plan, out_dir=tmp_path)
    assert path.exists()
    loaded = planmod.load_plan(path)
    assert loaded == plan
    # reconstructed IR matches the generated content
    clips = planmod.plan_clips(loaded)
    assert len(clips) == plan["clip_count"]
    assert clips[0].meta.length_beats == 32.0


def test_plan_clips_reconstructs_distinct_variations():
    plan = planmod.build_generation_plan(_spec(variation_count=3))
    clips = planmod.plan_clips(plan)
    sigs = [c.note_signature() for c in clips]
    assert len(set(sigs)) == len(sigs)
