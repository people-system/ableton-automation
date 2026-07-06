"""The public produce request — the top-level API (spec §F10).

The **F3 prompt schema is the required core**; five optional sub-objects extend
it. An omitted sub-object means that stage runs with defaults or is skipped. This
module only *validates and normalizes* the request; the orchestrator
(:mod:`produce`) maps it onto each feature's existing plan builder.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..midi.spec import GenerationSpec

#: Core fields (the F3 prompt schema, spec §F3 / §F10).
CORE_FIELDS = ("key", "scale", "tempo", "mood", "style", "density",
               "length_bars", "structure", "variation_count")
OPTIONAL_STAGES = ("voice", "arrangement", "automation", "hardware_midi", "export")


class RequestError(ValueError):
    pass


@dataclass
class ProduceRequest:
    core: dict[str, Any]
    voice: Any = None            # F5: dict or list[dict] of {name, description}
    arrangement: dict | None = None   # F7: {structure?, bars?/duration?, tracks?}
    automation: dict | None = None    # F6: {moves: [name, ...], clip_beats?}
    hardware_midi: dict | None = None # F8: {program_change?, cc?, channel?}
    export: dict | None = None        # F9: {mix?: bool}
    date: str = "00000000"
    project: str = "ableton_ai"

    def __post_init__(self) -> None:
        missing = [k for k in ("key", "tempo") if k not in self.core]
        if missing:
            raise RequestError(f"core is missing required field(s): {missing}")
        # validate the core by constructing the F3 spec (raises on bad values)
        self.spec()

    def spec(self) -> GenerationSpec:
        """The validated F3 :class:`GenerationSpec` from the core fields."""
        c = self.core
        return GenerationSpec(
            key=c["key"], scale=c.get("scale", "minor"), tempo=float(c["tempo"]),
            mood=c.get("mood", ""), style=c.get("style", ""),
            density=c.get("density", "med"), length_bars=int(c.get("length_bars", 8)),
            structure=c.get("structure", "loop"),
            variation_count=int(c.get("variation_count", 0)),
            descriptor=c.get("descriptor", "idea"), date=self.date,
            project=self.project,
        )

    @property
    def stages(self) -> list[str]:
        """The optional stages actually present in this request."""
        return [s for s in OPTIONAL_STAGES if getattr(self, s)]

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "ProduceRequest":
        core = {k: d[k] for k in CORE_FIELDS if k in d}
        # allow a nested {"core": {...}} form too
        if "core" in d and isinstance(d["core"], dict):
            core = {**d["core"], **core}
        return cls(
            core=core,
            voice=d.get("voice"),
            arrangement=d.get("arrangement"),
            automation=d.get("automation"),
            hardware_midi=d.get("hardware_midi"),
            export=d.get("export"),
            date=str(d.get("date", "00000000")),
            project=d.get("project", "ableton_ai"),
        )

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {**self.core, "date": self.date, "project": self.project}
        for s in OPTIONAL_STAGES:
            if getattr(self, s) is not None:
                out[s] = getattr(self, s)
        return out
