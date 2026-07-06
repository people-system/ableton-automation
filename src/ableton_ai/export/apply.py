"""Export capture + finalize (spec §F9).

Two parts, split by what can run where:

  * :func:`prepare_run` and :func:`write_run_manifest` are **runnable anywhere**
    (given the audio files exist) — they create the folder tree with the
    overwrite guard and build the automatic manifest. These are what make the
    tree + names + manifest 100% predictable from the plan.
  * :func:`capture_via_record` is the **Mac** step: because Live's Export Audio
    dialog is not LOM-scriptable (Decision 4), audio is captured by
    record/resample via the ported ``record_arrangement``. The final render to
    the planned stem/mix files is the documented manual/record checkpoint
    (spec §8) — this function triggers the record pass and returns the exact
    per-file checklist to complete.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ..ableton_client import AbletonClient
from . import layout, manifest
from .plan import all_files


class ExportError(RuntimeError):
    pass


def prepare_run(plan: dict[str, Any]) -> dict[str, Any]:
    """Create the run's ``stems/`` and ``mix/`` dirs and assert none of the
    planned files already exist (overwrites are impossible, spec §F9)."""
    root, project, date = plan["root"], plan["project"], plan["date"]
    sdir = layout.stems_dir(root, project, date)
    mdir = layout.mix_dir(root, project, date)
    sdir.mkdir(parents=True, exist_ok=True)
    mdir.mkdir(parents=True, exist_ok=True)
    for f in all_files(plan):
        layout.ensure_no_overwrite(f)          # raises if a prior run collided
    return {"stems_dir": str(sdir), "mix_dir": str(mdir)}


def write_run_manifest(plan: dict[str, Any], *, require_non_silent: bool = True) -> dict[str, Any]:
    """Build + write ``manifest.json`` from the plan's audio files. Raises if a
    file is missing or (optionally) silent."""
    files = all_files(plan)
    missing = [f for f in files if not Path(f).exists()]
    if missing:
        raise ExportError(f"missing export files (capture first): {missing}")
    man = manifest.build_manifest(files, project=plan["project"], date=plan["date"])
    if require_non_silent and not man["all_non_silent"]:
        silent = [e["file"] for e in man["files"] if not e["non_silent"]]
        raise ExportError(f"silent export(s): {silent}")
    manifest.write_manifest(man, plan["manifest_path"])
    return man


def capture_via_record(client: AbletonClient, plan: dict[str, Any],
                       sections: list[dict], *, start_time: float = 0.0) -> dict[str, Any]:
    """Trigger the record-based capture pass on the Mac and return the manual
    render checklist.

    ``sections`` is the ``record_arrangement`` schedule. Rendering each planned
    stem/mix to its file (solo group → resample/export) is the documented
    checkpoint — solo + Export Audio are not scriptable in v1.
    """
    prepare_run(plan)
    record = client.record_arrangement(sections, start_time)
    return {
        "recorded": record,
        "checkpoint": "render each file below via resample/Export Audio "
                      "(Decision 4 / spec §8), then run write_run_manifest()",
        "targets": all_files(plan),
    }
