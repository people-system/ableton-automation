"""Apply an automation plan to a clip (spec §F6).

RUN ON THE MACHINE HOSTING ABLETON LIVE ONLY — ready-to-run and unit-tested
against a fake, never executed on the build machine (as with F2–F5).

The remote-script envelope handler addresses a **device parameter by index**, so
apply resolves the target macro/param name to its parameter index via
``get_device_parameters`` (same by-name resolution as F5). For each envelope it
performs the spec's **idempotent replace**:

    clear_clip_envelope  →  set_clip_envelope(points)  →  get_clip_envelope (verify)

Clearing first means re-applying the same plan reproduces the same envelope
rather than stacking points. Verification samples the read-back envelope and
diffs each sample against the intended curve within tolerance.
"""

from __future__ import annotations

from typing import Any, Optional

from ..ableton_client import AbletonClient
from .curves import Breakpoint
from .envelope import Envelope, plan_envelopes


class EnvelopeVerificationError(RuntimeError):
    """A read-back envelope did not match the intended curve within tolerance."""


def _param_index_by_name(params: list[dict], name: str) -> Optional[int]:
    lname = name.strip().lower()
    for p in params:
        if str(p.get("name", "")).strip().lower() == lname:
            return int(p["index"])
    return None


def _interp(bps: list[Breakpoint], t: float) -> float:
    """Linear-interpolate the intended value at time ``t`` (the same way the
    remote script fills between the points we send)."""
    if t <= bps[0].time_beats:
        return bps[0].value
    if t >= bps[-1].time_beats:
        return bps[-1].value
    for i in range(len(bps) - 1):
        a, b = bps[i], bps[i + 1]
        if a.time_beats <= t <= b.time_beats:
            span = b.time_beats - a.time_beats
            if span <= 0:
                return b.value
            frac = (t - a.time_beats) / span
            return a.value + frac * (b.value - a.value)
    return bps[-1].value


def apply_envelope(client: AbletonClient, env: Envelope, *, track_index: int,
                   clip_index: int, device_index: int, tol: float = 0.05) -> dict[str, Any]:
    """Clear→write→verify one envelope. Raises
    :class:`EnvelopeVerificationError` if the read-back drifts beyond ``tol``."""
    params = client.get_device_parameters(track_index, device_index)
    plist = params.get("parameters", params) if isinstance(params, dict) else params
    p_index = _param_index_by_name(plist, env.target.name)
    if p_index is None:
        return {"target": env.target.name, "applied": False,
                "reason": "parameter not found on device (template macro named "
                          "per docs/macro-map.md?)"}

    # idempotent replace: clear then write
    client.clear_clip_envelope(track_index, clip_index, device_index, p_index)
    client.set_clip_envelope(track_index, clip_index, device_index, p_index,
                             env.wire_points())

    # verify by read-back: sample the returned envelope against the intended curve
    reply = client.get_clip_envelope(track_index, clip_index, device_index, p_index)
    read_points = reply.get("points", []) if isinstance(reply, dict) else []
    max_dev = 0.0
    checked = 0
    for pt in read_points:
        t, v = float(pt["time"]), float(pt["value"])
        if t < env.breakpoints[0].time_beats - 1e-6 or t > env.breakpoints[-1].time_beats + 1e-6:
            continue  # outside the automated span (handler may sample the whole clip)
        max_dev = max(max_dev, abs(v - _interp(env.breakpoints, t)))
        checked += 1
    if checked and max_dev > tol:
        raise EnvelopeVerificationError(
            f"envelope on {env.target.name!r} drifted {max_dev:.3f} > {tol} on read-back")

    return {"target": env.target.name, "parameter_index": p_index, "applied": True,
            "has_envelope": bool(reply.get("has_envelope", True)) if isinstance(reply, dict) else True,
            "max_readback_deviation": round(max_dev, 4), "samples_checked": checked}


def apply_automation_plan(client: AbletonClient, plan: dict[str, Any], *,
                          track_index: int, clip_index: int, device_index: int,
                          tol: float = 0.05) -> dict[str, Any]:
    """Apply every envelope in an ``automation`` plan to one clip."""
    if plan.get("plan_kind") != "automation":
        raise ValueError(f"not an automation plan: {plan.get('plan_kind')!r}")
    results = [
        apply_envelope(client, env, track_index=track_index, clip_index=clip_index,
                       device_index=device_index, tol=tol)
        for env in plan_envelopes(plan)
    ]
    return {
        "track_index": track_index, "clip_index": clip_index,
        "device_index": device_index,
        "applied": [r for r in results if r.get("applied")],
        "skipped": [r for r in results if not r.get("applied")],
        "verified": all(r.get("applied") for r in results),
    }
