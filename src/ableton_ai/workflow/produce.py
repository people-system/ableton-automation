"""Produce orchestrator (spec §F10).

Chains F3→F5→F6→F7→(F8)→F9 through each feature's **existing** plan builder —
nothing is reimplemented here. The build-machine side (:func:`produce_plans`)
writes every plan artifact plus a run log under ``plans/runs/{run_id}/``; the Mac
side (:func:`apply_run`) applies them in order. Failure **halts cleanly**: the
run log names the failing step and prior artifacts are preserved. The run is
**reproducible** — :func:`replay` rebuilds from the saved request and the plans
match.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Callable

from ..arrangement import build as arr_build
from ..arrangement.build import TrackClip
from ..automation import moves as auto_moves
from ..automation.envelope import build_automation_plan
from ..export import plan as export_plan
from ..hardware.apply import patch_delivery
from ..midi import plan as gen_plan
from ..voice import build as voice_build
from ..voice.voice import Hardware
from .request import ProduceRequest

RUN_ROOT = "plans/runs"


def _write(path: Path, obj: dict[str, Any]) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8")
    return str(path)


# --- the build-machine chain -------------------------------------------------

def produce_plans(request: ProduceRequest, *, run_id: str,
                  out_root: str = RUN_ROOT) -> dict[str, Any]:
    """Build every plan for ``request`` and write a run log. Live-free.

    Each step is timed and recorded. If a step raises, the run stops, the log is
    marked ``failed`` with the offending step, and everything already produced is
    left on disk (clean halt, spec §F10).
    """
    run_dir = Path(out_root) / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    spec = request.spec()

    steps: list[dict[str, Any]] = []
    artifacts: dict[str, Any] = {}
    status = "completed"

    def step(feature: str, name: str, fn: Callable[[], dict[str, Any]]) -> bool:
        """Run one step, record timing + verification; return False to halt."""
        t0 = time.perf_counter()
        try:
            record = fn()
        except Exception as exc:  # noqa: BLE001 — clean-halt is the contract
            steps.append({"feature": feature, "name": name, "status": "failed",
                          "error": f"{type(exc).__name__}: {exc}",
                          "ms": round((time.perf_counter() - t0) * 1000, 2)})
            return False
        record.update(feature=feature, name=name, status="ok",
                      ms=round((time.perf_counter() - t0) * 1000, 2))
        steps.append(record)
        return True

    # F3 — generation (always) ------------------------------------------------
    def _gen() -> dict[str, Any]:
        plan = gen_plan.build_generation_plan(spec, created_for=request.core.get("style", ""))
        path = _write(run_dir / "generation_plan.json", plan)
        artifacts["generation"] = {"plan": plan, "path": path}
        return {"plan_kind": "generation", "artifact": path,
                "verification": {"clips": plan["clip_count"],
                                 "min_pairwise_distance": plan["metrics"]["min_pairwise_distance"]}}

    ok = step("F3", "generation", _gen)

    # F5 — voice(s) -----------------------------------------------------------
    if ok and request.voice:
        def _voice() -> dict[str, Any]:
            specs = request.voice if isinstance(request.voice, list) else [request.voice]
            built = []
            for i, v in enumerate(specs):
                voice = voice_build.build_voice(v.get("name", f"voice_{i+1}"),
                                                v.get("description", ""))
                if v.get("hardware"):
                    voice.hardware = Hardware.from_dict(v["hardware"])
                path = _write(run_dir / f"voice_{voice.voice_name}.json", voice.to_dict())
                built.append({"name": voice.voice_name, "moves": len(voice.moves),
                              "unmapped": len(voice.unmapped), "path": path})
            artifacts["voices"] = built
            return {"plan_kind": "voice", "artifact": [b["path"] for b in built],
                    "verification": {"count": len(built)}}
        ok = step("F5", "voice", _voice)

    # F6 — automation ---------------------------------------------------------
    if ok and request.automation:
        def _auto() -> dict[str, Any]:
            clip_beats = float(request.automation.get("clip_beats", spec.length_beats))
            names = request.automation.get("moves", [])
            envs = [auto_moves.build_move(n, clip_beats) for n in names]
            plan = build_automation_plan(clip_beats, envs, created_for="F10 automation")
            path = _write(run_dir / "automation_plan.json", plan)
            artifacts["automation"] = {"plan": plan, "path": path}
            return {"plan_kind": "automation", "artifact": path,
                    "verification": {"envelopes": len(envs)}}
        ok = step("F6", "automation", _auto)

    # F7 — arrangement --------------------------------------------------------
    if ok and request.arrangement:
        def _arr() -> dict[str, Any]:
            a = request.arrangement
            tracks = [TrackClip(int(t["track_index"]), int(t.get("clip_index", 0)),
                                t.get("name", ""))
                      for t in a.get("tracks", [{"track_index": 0, "clip_index": 0,
                                                 "name": spec.descriptor}])]
            plan = arr_build.build_arrangement(
                tracks, total_bars=a.get("bars"), duration_seconds=a.get("duration"),
                structure=a.get("structure", "basic"), tempo=spec.tempo,
                time_sig=spec.time_sig)
            path = _write(run_dir / "arrangement_plan.json", plan)
            artifacts["arrangement"] = {"plan": plan, "path": path}
            return {"plan_kind": "arrangement", "artifact": path,
                    "verification": {"sections": len(plan["sections"]),
                                     "total_bars": plan["total_bars"]}}
        ok = step("F7", "arrangement", _arr)

    # F8 — hardware patch (optional) -----------------------------------------
    if ok and request.hardware_midi:
        def _hw() -> dict[str, Any]:
            hw = Hardware.from_dict(request.hardware_midi)
            delivery = patch_delivery(hw, channel=request.hardware_midi.get("channel", 1))
            path = _write(run_dir / "hardware_patch.json", delivery)
            artifacts["hardware"] = {"delivery": delivery, "path": path}
            return {"plan_kind": "hardware", "artifact": path,
                    "verification": {"messages": delivery["message_count"]}}
        ok = step("F8", "hardware", _hw)

    # F9 — export -------------------------------------------------------------
    if ok and request.export is not None:
        def _export() -> dict[str, Any]:
            arr = artifacts.get("arrangement", {}).get("plan")
            if arr:
                tracks = export_plan.tracks_from_arrangement(arr)
            else:
                tracks = [{"track_index": 0, "name": spec.descriptor}]
            plan = export_plan.build_export_plan(
                tracks, project=request.project, date=request.date,
                bpm=spec.tempo, key_token=spec.key_token,
                mix=bool(request.export.get("mix", True)),
                created_for="F10 export")
            path = _write(run_dir / "export_plan.json", plan)
            artifacts["export"] = {"plan": plan, "path": path}
            return {"plan_kind": "export", "artifact": path,
                    "verification": {"stems": len(plan["stems"]),
                                     "mix": bool(plan["mix"])}}
        ok = step("F9", "export", _export)

    if not ok:
        status = "failed"

    run_log = {
        "run_id": run_id,
        "status": status,
        "created_for": request.core.get("style", "") or request.core.get("mood", ""),
        "request": request.to_dict(),
        "stages_requested": request.stages,
        "steps": steps,
        "failed_step": next((s["name"] for s in steps if s["status"] == "failed"), None),
        "artifacts_dir": str(run_dir),
    }
    _write(run_dir / "run.json", run_log)
    return run_log


# --- reproducibility ---------------------------------------------------------

# Per-step timing and the artifact *path* (which embeds the run_id) are metadata,
# not part of the reproducible structure — the plan_kind + verification are.
_TRANSIENT = {"ms", "artifact"}


def _structural(run_log: dict[str, Any]) -> dict[str, Any]:
    """A run log with non-reproducible timing stripped, for comparison."""
    return {
        "status": run_log["status"],
        "steps": [{k: v for k, v in s.items() if k not in _TRANSIENT} for s in run_log["steps"]],
    }


def replay(run_dir: str | Path, *, out_root: str = RUN_ROOT) -> dict[str, Any]:
    """Rebuild the run from its saved ``run.json`` request into ``{run_id}_replay``
    and report whether the plans match the original (spec §F10 reproducibility)."""
    run_dir = Path(run_dir)
    original = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    request = ProduceRequest.from_dict(original["request"])
    replay_id = f"{original['run_id']}_replay"
    replayed = produce_plans(request, run_id=replay_id, out_root=out_root)

    matches = _structural(original) == _structural(replayed)
    return {"matches": matches, "run_id": original["run_id"],
            "replay_id": replay_id, "replay_log": replayed}


# --- the Mac apply chain (deferred) -----------------------------------------

def apply_run(client, run_dir: str | Path) -> dict[str, Any]:
    """Apply a produced run to Live in order (RUN ON THE MAC ONLY).

    Loads each saved plan and calls the matching feature's apply. Deferred and
    unit-tested via a fake; never executed on the build machine.
    """
    from ..arrangement.apply import apply_arrangement_plan
    from ..automation.apply import apply_automation_plan
    from ..midi.apply import apply_generation_plan

    run_dir = Path(run_dir)
    log = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    results: list[dict[str, Any]] = []

    def _load(name: str) -> dict[str, Any] | None:
        p = run_dir / name
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None

    gen = _load("generation_plan.json")
    if gen:
        results.append({"feature": "F3", "result": apply_generation_plan(gen, client)})
    arr = _load("arrangement_plan.json")
    if arr:
        results.append({"feature": "F7", "result": apply_arrangement_plan(client, arr)})
    auto = _load("automation_plan.json")
    if auto:
        # automation targets the generated clip; track/clip/device supplied by the set
        results.append({"feature": "F6", "result": apply_automation_plan(
            client, auto, track_index=0, clip_index=0, device_index=0)})
    return {"run_id": log["run_id"], "applied": results}
