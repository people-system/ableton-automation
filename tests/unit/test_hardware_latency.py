"""Hardware latency math (spec §F8). Live-independent."""

import pytest

from ableton_ai.hardware import latency


def test_measure_latency_positive_when_audio_late():
    # MIDI at 1.000s, audio onset at 1.012s -> +12 ms
    assert latency.measure_latency_ms(1.0, 1.012) == pytest.approx(12.0)


def test_compensating_delay_is_negative_of_latency():
    assert latency.compensating_track_delay_ms(12.0) == pytest.approx(-12.0)


def test_beats_seconds_roundtrip():
    assert latency.beats_to_seconds(2.0, 120.0) == pytest.approx(1.0)   # 2 beats @120 = 1s
    assert latency.seconds_to_beats(1.0, 120.0) == pytest.approx(2.0)


def test_within_tolerance():
    assert latency.within_tolerance(12.0, 13.5, tol_ms=5.0)
    assert not latency.within_tolerance(12.0, 20.0, tol_ms=5.0)


def test_measurement_stores_track_delay():
    m = latency.LatencyMeasurement.from_onsets(1.0, 1.012, tempo_bpm=126.0)
    assert m.latency_ms == pytest.approx(12.0)
    assert m.track_delay_ms == pytest.approx(-12.0)
    d = m.to_dict()
    assert d["latency_ms"] == 12.0 and d["track_delay_ms"] == -12.0


def test_bad_inputs_raise():
    with pytest.raises(latency.LatencyError):
        latency.seconds_per_beat(0)
    with pytest.raises(latency.LatencyError):
        latency.within_tolerance(1.0, 1.0, tol_ms=-1)
