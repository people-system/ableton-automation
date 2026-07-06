"""Generation plan: the on-disk artifact written *before* any clip (spec §4.2).

A plan is a pure function of the spec (no wall-clock, no randomness beyond the
spec-seeded generator), so building it twice yields byte-identical JSON and
applying it twice reproduces the same clips (idempotent apply, spec §F3).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .. import naming
from . import generate, lexicon, metrics
from .ir import ClipIR
from .spec import GenerationSpec

PLAN_KIND = "generation"
SPEC_VERSION = 1


def build_generation_plan(spec: GenerationSpec, *, created_for: str = "") -> dict[str, Any]:
    """Build the generation plan for `spec`. Deterministic."""
    clips = generate.generate_all(spec)

    track_base = (
        f"{spec.project}_{spec.date}_{int(round(spec.tempo))}bpm"
        f"_{spec.key_token}_{spec.descriptor}"
    )
    track_name = f"[AI] {track_base}"

    variations = []
    for i, clip in enumerate(clips):
        clip_name = naming.build_name(
            project=spec.project, date=spec.date, bpm=spec.tempo,
            key_token=spec.key_token, descriptor=spec.descriptor,
            version=i + 1,               # primary = v1, variations v2..
        )
        variations.append({
            "label": "primary" if i == 0 else f"variation_{i}",
            "clip_index": i,
            "clip_name": clip_name,
            "onsets_per_bar": round(metrics.onsets_per_bar(clip), 3),
            "ir": clip.to_dict(),
        })

    return {
        "plan_kind": PLAN_KIND,
        "spec_version": SPEC_VERSION,
        "lexicon_version": lexicon.LEXICON_VERSION,
        "created_for": created_for,
        "spec": spec.to_dict(),
        "naming": {
            "project": spec.project,
            "date": spec.date,
            "bpm": int(round(spec.tempo)),
            "key_token": spec.key_token,
            "descriptor": spec.descriptor,
            "track_name": track_name,
        },
        "primary_index": 0,
        "clip_count": len(clips),
        "metrics": {
            "min_pairwise_distance": round(metrics.min_pairwise_distance(clips), 4),
            "length_beats": spec.length_beats,
        },
        "variations": variations,
    }


def plan_clips(plan: dict[str, Any]) -> list[ClipIR]:
    """Reconstruct the ClipIR objects from a plan (for apply / verification)."""
    return [ClipIR.from_dict(v["ir"]) for v in plan["variations"]]


def default_plan_filename(plan: dict[str, Any]) -> str:
    base = plan["naming"]["track_name"].replace("[AI] ", "").strip()
    return f"{base}_plan.json"


def save_plan(plan: dict[str, Any], out_dir: str | Path = "plans",
              filename: str | None = None) -> Path:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / (filename or default_plan_filename(plan))
    path.write_text(json.dumps(plan, indent=2, sort_keys=False) + "\n",
                    encoding="utf-8")
    return path


def load_plan(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))
