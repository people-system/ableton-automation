"""Arrangement plan schema + validation (spec §F7, §4.2).

A section plan is written and validated *before* any arrangement write: bar
ranges land on bar lines, sections are contiguous and sum to the requested
length, every clip placement sits inside its section, and each section has a
named cue point. All pure — validated without Live.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..midi import theory

PLAN_KIND = "arrangement"
SPEC_VERSION = 1


class ArrangementError(ValueError):
    pass


@dataclass(frozen=True)
class Placement:
    """One clip placed on the timeline (times in beats)."""
    track_index: int
    clip_index: int          # source Session clip slot to duplicate
    start_beats: float
    length_beats: float
    name: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {"track_index": self.track_index, "clip_index": self.clip_index,
                "start_beats": round(self.start_beats, 6),
                "length_beats": round(self.length_beats, 6), "name": self.name}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Placement":
        return cls(track_index=int(d["track_index"]), clip_index=int(d["clip_index"]),
                   start_beats=float(d["start_beats"]), length_beats=float(d["length_beats"]),
                   name=d.get("name", ""))


@dataclass
class Section:
    name: str
    kind: str
    density: str
    start_bar: int
    length_bars: int
    cue_name: str
    placements: list[Placement] = field(default_factory=list)
    automation_refs: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "kind": self.kind, "density": self.density,
                "start_bar": self.start_bar, "length_bars": self.length_bars,
                "cue_name": self.cue_name,
                "placements": [p.to_dict() for p in self.placements],
                "automation_refs": list(self.automation_refs)}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Section":
        return cls(name=d["name"], kind=d["kind"], density=d["density"],
                   start_bar=int(d["start_bar"]), length_bars=int(d["length_bars"]),
                   cue_name=d["cue_name"],
                   placements=[Placement.from_dict(p) for p in d.get("placements", [])],
                   automation_refs=list(d.get("automation_refs", [])))


def build_arrangement_plan(sections: list[Section], *, tempo: float,
                           time_sig: tuple[int, int] = (4, 4),
                           created_for: str = "") -> dict[str, Any]:
    """Assemble + validate the ``arrangement`` plan artifact (spec §4.2)."""
    total_bars = sum(s.length_bars for s in sections)
    plan = {
        "plan_kind": PLAN_KIND,
        "spec_version": SPEC_VERSION,
        "created_for": created_for,
        "tempo": tempo,
        "time_sig": list(time_sig),
        "total_bars": total_bars,
        "total_beats": theory.bars_to_beats(total_bars, time_sig),
        "sections": [s.to_dict() for s in sections],
    }
    validate_plan(plan)
    return plan


def plan_sections(plan: dict[str, Any]) -> list[Section]:
    return [Section.from_dict(s) for s in plan["sections"]]


def validate_plan(plan: dict[str, Any]) -> None:
    """Raise :class:`ArrangementError` unless the plan is well-formed:
    contiguous sections on bar lines, lengths summing to ``total_bars``, unique
    cue names, and every placement inside its section."""
    if plan.get("plan_kind") != PLAN_KIND:
        raise ArrangementError(f"not an arrangement plan: {plan.get('plan_kind')!r}")
    time_sig = tuple(plan.get("time_sig", (4, 4)))
    sections = plan_sections(plan)
    if not sections:
        raise ArrangementError("arrangement has no sections")

    expected_bar = 0
    cue_names: set[str] = set()
    for s in sections:
        if s.length_bars < 1:
            raise ArrangementError(f"section {s.name!r}: length_bars must be >= 1")
        if s.start_bar != expected_bar:
            raise ArrangementError(
                f"section {s.name!r} starts at bar {s.start_bar}, expected "
                f"{expected_bar} (sections must be contiguous, on bar lines)")
        if s.cue_name in cue_names:
            raise ArrangementError(f"duplicate cue name {s.cue_name!r}")
        cue_names.add(s.cue_name)

        sect_start = theory.bars_to_beats(s.start_bar, time_sig)
        sect_end = theory.bars_to_beats(s.start_bar + s.length_bars, time_sig)
        for p in s.placements:
            if p.start_beats < sect_start - 1e-6 or p.start_beats > sect_end + 1e-6:
                raise ArrangementError(
                    f"placement in {s.name!r} starts at {p.start_beats}, outside "
                    f"section beats [{sect_start},{sect_end}]")
            if p.start_beats + p.length_beats > sect_end + 1e-6:
                raise ArrangementError(
                    f"placement in {s.name!r} overruns section end {sect_end}")
        expected_bar += s.length_bars

    if expected_bar != plan.get("total_bars"):
        raise ArrangementError(
            f"section bars sum to {expected_bar}, total_bars says {plan.get('total_bars')}")


def save_plan(plan: dict[str, Any], out_dir: str | Path = "plans",
              filename: str | None = None) -> Path:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / (filename or "arrangement_plan.json")
    path.write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
    return path


def load_plan(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))
