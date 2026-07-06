"""Export manifest from real WAV files (spec §F9). Live-free, stdlib only."""

import math
import struct
import wave

import pytest

from ableton_ai.export import apply as export_apply
from ableton_ai.export import manifest, plan


def _write_wav(path, *, seconds=1.0, rate=44100, amp=0.5, freq=220.0, width=2):
    """Write a mono sine (amp 0..1) or silence (amp=0) WAV."""
    n = int(seconds * rate)
    full = (1 << (8 * width - 1)) - 1
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(width)
        w.setframerate(rate)
        frames = bytearray()
        for i in range(n):
            v = int(amp * full * math.sin(2 * math.pi * freq * i / rate))
            frames += struct.pack("<h" if width == 2 else "<i", v)
        w.writeframes(bytes(frames))
    return path


def test_wav_info_reads_properties_and_peak(tmp_path):
    f = _write_wav(tmp_path / "tone.wav", seconds=0.5, rate=48000, amp=0.5)
    info = manifest.wav_info(f)
    assert info["sample_rate"] == 48000
    assert info["bit_depth"] == 16
    assert info["channels"] == 1
    assert info["duration_seconds"] == pytest.approx(0.5, abs=1e-3)
    assert info["non_silent"] is True
    assert 0.45 < info["peak"] < 0.55                # ~0.5 full scale
    assert len(info["sha256"]) == 64


def test_silence_is_flagged(tmp_path):
    f = _write_wav(tmp_path / "silent.wav", amp=0.0)
    info = manifest.wav_info(f)
    assert info["peak"] == pytest.approx(0.0)
    assert info["non_silent"] is False


def test_build_manifest_aggregates_non_silence(tmp_path):
    a = _write_wav(tmp_path / "a.wav", amp=0.5)
    b = _write_wav(tmp_path / "b.wav", amp=0.3)
    man = manifest.build_manifest([a, b], project="ableton_ai", date="20260706")
    assert man["file_count"] == 2
    assert man["all_non_silent"] is True


def test_manifest_hash_is_content_addressed(tmp_path):
    a = _write_wav(tmp_path / "a.wav", amp=0.5, freq=220)
    b = _write_wav(tmp_path / "b.wav", amp=0.5, freq=440)   # different content
    ha = manifest.wav_info(a)["sha256"]
    hb = manifest.wav_info(b)["sha256"]
    assert ha != hb


def test_duration_within_one_bar():
    # 8 bars @ 126bpm 4/4 = 32 beats = ~15.238s; ±1 bar tolerance
    expected = 32 * (60.0 / 126)
    assert manifest.duration_within(expected + 1.5, expected, bars=1, bpm=126)
    assert not manifest.duration_within(expected + 5.0, expected, bars=1, bpm=126)


def test_bad_wav_raises(tmp_path):
    bad = tmp_path / "notwav.wav"
    bad.write_bytes(b"this is not a wav")
    with pytest.raises(manifest.ManifestError):
        manifest.wav_info(bad)


# --- finalize (build manifest from a plan's files) ---------------------------

def test_write_run_manifest_from_plan(tmp_path):
    tracks = [{"track_index": 0, "name": "drums"}, {"track_index": 1, "name": "bass"}]
    p = plan.build_export_plan(tracks, project="ableton_ai", date="20260706",
                               bpm=126, key_token="Dmin", root=str(tmp_path))
    export_apply.prepare_run(p)
    for f in plan.all_files(p):
        _write_wav(f, amp=0.4)
    man = export_apply.write_run_manifest(p)
    assert man["all_non_silent"] is True
    assert man["file_count"] == len(plan.all_files(p))
    from pathlib import Path
    assert Path(p["manifest_path"]).exists()


def test_prepare_run_blocks_overwrite(tmp_path):
    tracks = [{"track_index": 0, "name": "drums"}]
    p = plan.build_export_plan(tracks, project="ableton_ai", date="20260706",
                               bpm=126, key_token="Dmin", root=str(tmp_path))
    export_apply.prepare_run(p)
    _write_wav(plan.all_files(p)[0], amp=0.4)     # a file from a prior run
    with pytest.raises(FileExistsError):
        export_apply.prepare_run(p)               # same version now collides
