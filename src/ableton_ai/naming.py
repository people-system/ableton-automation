"""Project naming convention (spec §4.5).

    {project}_{yyyymmdd}_{bpm}bpm_{key}_{descriptor}_v{n}

e.g. ``ableton_ai_20260706_126bpm_Dmin_bassline_v1``. Applied to clips, tracks
(where sensible), and export files. Regex-checkable and unit-tested; enforced at
export prep (F9).
"""

from __future__ import annotations

import re
from typing import Optional

PROJECT_TOKEN = "ableton_ai"

# project may contain underscores (ableton_ai); descriptor is a hyphen slug
# (no underscores) so the fields stay unambiguous under backtracking.
NAME_RE = re.compile(
    r"^(?P<project>[a-z0-9]+(?:_[a-z0-9]+)*)"
    r"_(?P<date>\d{8})"
    r"_(?P<bpm>\d+)bpm"
    r"_(?P<key>[A-Ga-g][#b]?[a-z]+)"
    r"_(?P<descriptor>[a-z0-9]+(?:-[a-z0-9]+)*)"
    r"_v(?P<version>\d+)$"
)


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.strip().lower()).strip("-")


def build_name(
    *,
    project: str,
    date: str,
    bpm: float,
    key_token: str,
    descriptor: str,
    version: int,
) -> str:
    """Assemble a convention-compliant name. `bpm` is rounded to an integer;
    `descriptor` is slugified. Raises if the result fails validation."""
    if not re.fullmatch(r"\d{8}", str(date)):
        raise ValueError(f"date must be yyyymmdd, got {date!r}")
    name = (
        f"{project}_{date}_{int(round(bpm))}bpm_{key_token}"
        f"_{_slug(descriptor)}_v{int(version)}"
    )
    if not is_valid(name):
        raise ValueError(f"assembled name is not convention-compliant: {name!r}")
    return name


def is_valid(name: str) -> bool:
    return NAME_RE.fullmatch(name) is not None


def parse(name: str) -> Optional[dict]:
    """Return the named fields, or None if `name` is non-compliant."""
    m = NAME_RE.fullmatch(name)
    if not m:
        return None
    d = m.groupdict()
    d["bpm"] = int(d["bpm"])
    d["version"] = int(d["version"])
    return d
