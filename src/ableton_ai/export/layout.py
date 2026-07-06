"""Export folder layout, naming, and versioning (spec §F9).

The tree and every filename are a **pure function of the plan**, so they are
regex-checkable and unit-testable without touching audio:

    exports/{project}/{yyyymmdd}/stems/{name}.wav
    exports/{project}/{yyyymmdd}/mix/{name}.wav
    exports/{project}/{yyyymmdd}/manifest.json

Names follow the project convention (``ableton_ai.naming``); the ``descriptor``
field is the stem group (``drums``…) or ``mix``. Re-running bumps ``v{n}`` and
**never overwrites** an existing file.
"""

from __future__ import annotations

import re
from pathlib import Path

from .. import naming

AUDIO_EXT = ".wav"


def run_dir(root: str | Path, project: str, date: str) -> Path:
    """The per-run directory ``{root}/{project}/{date}``."""
    if not re.fullmatch(r"\d{8}", str(date)):
        raise ValueError(f"date must be yyyymmdd, got {date!r}")
    return Path(root) / project / date


def stems_dir(root: str | Path, project: str, date: str) -> Path:
    return run_dir(root, project, date) / "stems"


def mix_dir(root: str | Path, project: str, date: str) -> Path:
    return run_dir(root, project, date) / "mix"


def manifest_path(root: str | Path, project: str, date: str) -> Path:
    return run_dir(root, project, date) / "manifest.json"


def export_name(*, project: str, date: str, bpm: float, key_token: str,
                descriptor: str, version: int) -> str:
    """A convention-compliant export **filename** (with ``.wav``)."""
    base = naming.build_name(project=project, date=date, bpm=bpm,
                             key_token=key_token, descriptor=descriptor,
                             version=version)
    return base + AUDIO_EXT


def _version_of(filename: str) -> int | None:
    parsed = naming.parse(Path(filename).stem)
    return parsed["version"] if parsed else None


def next_version(directory: str | Path, *, project: str, date: str, bpm: float,
                 key_token: str, descriptor: str) -> int:
    """The next free ``v{n}`` for this descriptor in ``directory`` (max existing
    + 1, or 1 if none). This is how a re-run yields ``v{n+1}`` without ever
    overwriting."""
    d = Path(directory)
    if not d.exists():
        return 1
    highest = 0
    for f in d.glob(f"*{AUDIO_EXT}"):
        parsed = naming.parse(f.stem)
        if (parsed and parsed["project"] == project and str(parsed["date"]) == str(date)
                and parsed["descriptor"] == naming._slug(descriptor)):
            highest = max(highest, parsed["version"])
    return highest + 1


def ensure_no_overwrite(path: str | Path) -> Path:
    """Return ``path`` as a :class:`Path`, raising if it already exists — the
    hard "overwrites are impossible" guard (spec §F9 AC)."""
    p = Path(path)
    if p.exists():
        raise FileExistsError(f"refusing to overwrite existing export {p}")
    return p
