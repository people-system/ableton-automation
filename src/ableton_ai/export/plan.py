"""Export plan schema (spec §F9, §4.2).

The plan is a pure function of the finished arrangement + the naming fields: it
lists exactly which files will be written (stems per group, optional mix), where,
and at which version — before any audio is captured. Because it is deterministic,
the folder tree and names are regex-checkable and overwrites are impossible.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from . import grouping, layout

PLAN_KIND = "export"
SPEC_VERSION = 1


def tracks_from_arrangement(arr_plan: dict[str, Any]) -> list[dict[str, Any]]:
    """Distinct ``{track_index, name}`` used by an F7 arrangement plan.

    Placement names look like ``[AI] {section}:{role}`` — the role after the
    last ``:`` is the track's stem-relevant name. Falls back to ``trk{index}``.
    """
    seen: dict[int, str] = {}
    for s in arr_plan.get("sections", []):
        for p in s.get("placements", []):
            ti = int(p["track_index"])
            role = str(p.get("name", "")).rsplit(":", 1)[-1] or f"trk{ti}"
            seen.setdefault(ti, role)
    return [{"track_index": ti, "name": seen[ti]} for ti in sorted(seen)]


def build_export_plan(tracks: list[dict[str, Any]], *, project: str, date: str,
                      bpm: float, key_token: str, root: str = "exports",
                      mix: bool = True, version: int | None = None,
                      created_for: str = "") -> dict[str, Any]:
    """Build + validate an ``export`` plan for a run.

    ``version`` defaults to the next free version across the run's stems + mix
    dirs, so a re-run yields ``v{n+1}`` and never collides.
    """
    if not tracks:
        raise ValueError("no tracks to export")
    groups = grouping.group_tracks(tracks)

    sdir = layout.stems_dir(root, project, date)
    mdir = layout.mix_dir(root, project, date)
    if version is None:
        candidates = [
            layout.next_version(sdir, project=project, date=date, bpm=bpm,
                                key_token=key_token, descriptor=g)
            for g in groups
        ]
        candidates.append(layout.next_version(mdir, project=project, date=date,
                                              bpm=bpm, key_token=key_token,
                                              descriptor="mix"))
        version = max(candidates) if candidates else 1

    def _entry(descriptor: str, directory: Path, track_indices: list[int] | None):
        name = layout.export_name(project=project, date=date, bpm=bpm,
                                  key_token=key_token, descriptor=descriptor,
                                  version=version)
        return {"descriptor": descriptor, "filename": name,
                "path": str(directory / name),
                "track_indices": track_indices}

    stems = [_entry(g, sdir, groups[g]) for g in groups]
    mix_entry = _entry("mix", mdir, None) if mix else None

    return {
        "plan_kind": PLAN_KIND,
        "spec_version": SPEC_VERSION,
        "created_for": created_for,
        "project": project,
        "date": date,
        "bpm": int(round(bpm)),
        "key_token": key_token,
        "version": version,
        "root": root,
        "run_dir": str(layout.run_dir(root, project, date)),
        "manifest_path": str(layout.manifest_path(root, project, date)),
        "stems": stems,
        "mix": mix_entry,
    }


def all_files(plan: dict[str, Any]) -> list[str]:
    """Every target file path in the plan (stems + mix)."""
    paths = [s["path"] for s in plan["stems"]]
    if plan.get("mix"):
        paths.append(plan["mix"]["path"])
    return paths


def save_plan(plan: dict[str, Any], out_dir: str | Path = "plans",
              filename: str | None = None) -> Path:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / (filename or "export_plan.json")
    path.write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
    return path


def load_plan(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))
