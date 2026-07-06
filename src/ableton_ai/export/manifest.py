"""Export manifest (spec §F9).

Builds ``manifest.json`` from the actual audio files: every file with its
duration, sample rate, bit depth, channels, peak level (so "non-silent" is
checkable), and a content hash. Uses only the standard library (``wave``), so it
runs on the build machine against real WAVs — no Ableton, no third-party deps.
"""

from __future__ import annotations

import hashlib
import json
import struct
import wave
from pathlib import Path
from typing import Any

SILENCE_FLOOR = 1e-4          # peak below this ⇒ effectively silent


class ManifestError(ValueError):
    pass


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _peak_normalized(frames: bytes, sampwidth: int) -> float | None:
    """Peak absolute sample as a 0..1 fraction of full scale, for 8/16/24/32-bit
    PCM. Returns ``None`` for widths we don't decode."""
    if not frames:
        return 0.0
    if sampwidth == 1:                       # unsigned 8-bit, centered at 128
        peak = max(abs(b - 128) for b in frames)
        return peak / 128.0
    if sampwidth == 2:
        vals = struct.unpack(f"<{len(frames) // 2}h", frames)
        return max(abs(v) for v in vals) / 32768.0
    if sampwidth == 3:                       # packed 24-bit little-endian signed
        peak = 0
        for i in range(0, len(frames) - 2, 3):
            v = frames[i] | (frames[i + 1] << 8) | (frames[i + 2] << 16)
            if v & 0x800000:
                v -= 1 << 24
            peak = max(peak, abs(v))
        return peak / (1 << 23)
    if sampwidth == 4:
        vals = struct.unpack(f"<{len(frames) // 4}i", frames)
        return max(abs(v) for v in vals) / (1 << 31)
    return None


def wav_info(path: str | Path, *, silence_floor: float = SILENCE_FLOOR) -> dict[str, Any]:
    """Read one WAV's properties (duration/sample rate/bit depth/channels/peak)
    + hash. Raises :class:`ManifestError` if it isn't a readable WAV."""
    p = Path(path)
    try:
        with wave.open(str(p), "rb") as w:
            channels = w.getnchannels()
            sampwidth = w.getsampwidth()
            framerate = w.getframerate()
            n_frames = w.getnframes()
            frames = w.readframes(n_frames)
    except (wave.Error, EOFError, FileNotFoundError) as exc:
        raise ManifestError(f"cannot read WAV {p}: {exc}") from exc

    duration = n_frames / framerate if framerate else 0.0
    peak = _peak_normalized(frames, sampwidth)
    return {
        "file": p.name,
        "path": str(p),
        "duration_seconds": round(duration, 4),
        "sample_rate": framerate,
        "bit_depth": sampwidth * 8,
        "channels": channels,
        "peak": None if peak is None else round(peak, 6),
        "non_silent": None if peak is None else peak > silence_floor,
        "sha256": _sha256(p),
        "bytes": p.stat().st_size,
    }


def build_manifest(files: list[str | Path], *, project: str = "", date: str = "",
                   silence_floor: float = SILENCE_FLOOR) -> dict[str, Any]:
    """Build a manifest dict for a list of audio files."""
    entries = [wav_info(f, silence_floor=silence_floor) for f in files]
    return {
        "manifest_version": 1,
        "project": project,
        "date": date,
        "file_count": len(entries),
        "all_non_silent": all(e["non_silent"] for e in entries) if entries else False,
        "files": entries,
    }


def write_manifest(manifest: dict[str, Any], path: str | Path) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return p


def duration_within(actual_s: float, expected_s: float, *, bars: int = 1,
                    bpm: float = 120.0, beats_per_bar: float = 4.0) -> bool:
    """True if ``actual`` is within ``bars`` bars of ``expected`` (spec §F9:
    duration ±1 bar)."""
    tol_s = bars * beats_per_bar * (60.0 / bpm)
    return abs(actual_s - expected_s) <= tol_s + 1e-9
