"""Voice JSON: the inspectable voice plan (spec §4.3).

A voice is a list of **moves** (each a writable target + normalized value +
rationale), optional **hardware** fields (declared now, implemented in F8), and
**unmapped** requests that were understood as descriptors but had no mapping and
are therefore *not applied*. Building a voice changes nothing in Live — it just
produces this artifact (plan/apply separation, spec §2.2). Voices are saved to
``voices/`` and reload to a matching state within tolerance (spec §F5 AC).

Every move is validated against the writable whitelist (:mod:`macros`) at
construction, so an invalid voice cannot be built, saved, or applied.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import macros

SPEC_VERSION = 1


@dataclass(frozen=True)
class Move:
    target: str          # macros.MACRO | macros.DEVICE_PARAM
    id: str              # macro id ("M2") or param name
    name: str            # display/Live name to address it by
    value: float         # normalized 0..1
    rationale: str = ""

    def __post_init__(self) -> None:
        macros.resolve_target(self.target, self.id if self.target == macros.MACRO else self.name)
        if not (0.0 <= self.value <= 1.0):
            raise ValueError(f"move value {self.value!r} out of 0..1 for {self.id}")

    def to_dict(self) -> dict[str, Any]:
        return {"target": self.target, "id": self.id, "name": self.name,
                "value": round(self.value, 6), "rationale": self.rationale}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Move":
        return cls(target=d["target"], id=d["id"], name=d.get("name", d["id"]),
                   value=float(d["value"]), rationale=d.get("rationale", ""))


@dataclass(frozen=True)
class Unmapped:
    request: str         # the descriptor word / phrase that had no mapping
    suggestion: str = "" # nearest known descriptor(s), for the human

    def to_dict(self) -> dict[str, Any]:
        return {"request": self.request, "suggestion": self.suggestion}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Unmapped":
        return cls(request=d["request"], suggestion=d.get("suggestion", ""))


@dataclass
class Hardware:
    """Optional hardware fields — declared here, implemented in F8 (spec §4.3)."""
    program_change: int | None = None
    cc: list[dict[str, int]] = field(default_factory=list)
    latency_offset_ms: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return {"program_change": self.program_change, "cc": list(self.cc),
                "latency_offset_ms": self.latency_offset_ms}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Hardware":
        return cls(program_change=d.get("program_change"),
                   cc=list(d.get("cc", [])),
                   latency_offset_ms=d.get("latency_offset_ms"))


@dataclass
class Voice:
    voice_name: str
    moves: list[Move] = field(default_factory=list)
    unmapped: list[Unmapped] = field(default_factory=list)
    hardware: Hardware | None = None
    description: str = ""
    spec_version: int = SPEC_VERSION

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {
            "voice_name": self.voice_name,
            "spec_version": self.spec_version,
            "description": self.description,
            "moves": [m.to_dict() for m in self.moves],
            "unmapped": [u.to_dict() for u in self.unmapped],
        }
        if self.hardware is not None:
            d["hardware"] = self.hardware.to_dict()
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Voice":
        return cls(
            voice_name=d["voice_name"],
            moves=[Move.from_dict(m) for m in d.get("moves", [])],
            unmapped=[Unmapped.from_dict(u) for u in d.get("unmapped", [])],
            hardware=Hardware.from_dict(d["hardware"]) if d.get("hardware") else None,
            description=d.get("description", ""),
            spec_version=int(d.get("spec_version", SPEC_VERSION)),
        )

    def matches(self, other: "Voice", *, tol: float = 1e-6) -> bool:
        """True if two voices command the same targets to the same values within
        ``tol`` — the reload-within-tolerance check (spec §F5 AC)."""
        a = {(m.target, m.id): m.value for m in self.moves}
        b = {(m.target, m.id): m.value for m in other.moves}
        if a.keys() != b.keys():
            return False
        return all(abs(a[k] - b[k]) <= tol for k in a)


def save_voice(voice: Voice, out_dir: str | Path = "voices") -> Path:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{voice.voice_name}.json"
    path.write_text(json.dumps(voice.to_dict(), indent=2) + "\n", encoding="utf-8")
    return path


def load_voice(path: str | Path) -> Voice:
    return Voice.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))
