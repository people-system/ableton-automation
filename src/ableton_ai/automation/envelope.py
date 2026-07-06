"""Automation envelope schema + plan artifact (spec §F6, §4.2).

An :class:`Envelope` binds a curve (a list of :class:`Breakpoint`) to a
**writable target** — a contract macro or a whitelisted device parameter, reusing
the F5 safety surface (:mod:`ableton_ai.voice.macros`) so automation obeys the
same "no blind VST editing" rule as voice writes. A group of envelopes over one
clip is an ``automation`` **plan** (written before any write; idempotent-replace
on apply).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..voice import macros
from .curves import Breakpoint

PLAN_KIND = "automation"
SPEC_VERSION = 1


class EnvelopeError(ValueError):
    pass


@dataclass
class AutomationTarget:
    """A writable automation destination (macro or whitelisted param)."""
    kind: str            # macros.MACRO | macros.DEVICE_PARAM
    id: str
    name: str

    @classmethod
    def resolve(cls, kind: str, ref: str) -> "AutomationTarget":
        t = macros.resolve_target(kind, ref)   # raises NotWritableError otherwise
        return cls(kind=t.kind, id=t.id, name=t.name)

    def to_dict(self) -> dict[str, Any]:
        return {"kind": self.kind, "id": self.id, "name": self.name}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "AutomationTarget":
        return cls.resolve(d["kind"], d["id"] if d["kind"] == macros.MACRO else d["name"])


@dataclass
class Envelope:
    target: AutomationTarget
    breakpoints: list[Breakpoint]
    clip_length_beats: float
    curve_name: str = ""
    rationale: str = ""

    def __post_init__(self) -> None:
        if not self.breakpoints:
            raise EnvelopeError("envelope has no breakpoints")
        last = -1.0
        for b in self.breakpoints:
            if not (0.0 <= b.value <= 1.0):
                raise EnvelopeError(f"breakpoint value {b.value} out of 0..1")
            if b.time_beats < -1e-6 or b.time_beats > self.clip_length_beats + 1e-6:
                raise EnvelopeError(
                    f"breakpoint time {b.time_beats} outside clip [0,{self.clip_length_beats}]")
            if b.time_beats < last - 1e-6:
                raise EnvelopeError("breakpoints must be sorted by time")
            last = b.time_beats

    def wire_points(self) -> list[dict[str, float]]:
        """The ``points`` payload for the set_clip_envelope handler."""
        return [b.to_wire() for b in self.breakpoints]

    def to_dict(self) -> dict[str, Any]:
        return {
            "target": self.target.to_dict(),
            "curve_name": self.curve_name,
            "rationale": self.rationale,
            "clip_length_beats": self.clip_length_beats,
            "breakpoints": [b.to_dict() for b in self.breakpoints],
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Envelope":
        return cls(
            target=AutomationTarget.from_dict(d["target"]),
            breakpoints=[Breakpoint.from_dict(b) for b in d["breakpoints"]],
            clip_length_beats=float(d["clip_length_beats"]),
            curve_name=d.get("curve_name", ""),
            rationale=d.get("rationale", ""),
        )


def build_automation_plan(clip_length_beats: float, envelopes: list[Envelope], *,
                          created_for: str = "",
                          clip_ref: dict[str, Any] | None = None) -> dict[str, Any]:
    """The ``automation`` plan artifact (spec §4.2). Deterministic from inputs."""
    return {
        "plan_kind": PLAN_KIND,
        "spec_version": SPEC_VERSION,
        "created_for": created_for,
        "clip_ref": clip_ref or {},
        "clip_length_beats": clip_length_beats,
        "idempotent": "replace (clear then rewrite; never stack)",
        "envelopes": [e.to_dict() for e in envelopes],
    }


def plan_envelopes(plan: dict[str, Any]) -> list[Envelope]:
    return [Envelope.from_dict(e) for e in plan["envelopes"]]


def save_plan(plan: dict[str, Any], out_dir: str | Path = "plans",
              filename: str | None = None) -> Path:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / (filename or "automation_plan.json")
    path.write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
    return path


def load_plan(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))
