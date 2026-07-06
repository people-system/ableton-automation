"""Produce request schema (spec §F10). Live-independent."""

import pytest

from ableton_ai.workflow.request import ProduceRequest, RequestError


def test_core_only_request_is_valid():
    r = ProduceRequest.from_dict({"key": "D", "scale": "minor", "tempo": 126})
    assert r.stages == []                       # no optional stages
    assert r.spec().tempo == 126.0


def test_missing_required_core_rejected():
    with pytest.raises(RequestError):
        ProduceRequest.from_dict({"scale": "minor", "tempo": 126})   # no key


def test_bad_core_value_rejected_via_spec():
    with pytest.raises(Exception):
        ProduceRequest.from_dict({"key": "H", "tempo": 126})         # bad key


def test_optional_stages_detected():
    r = ProduceRequest.from_dict({
        "key": "D", "tempo": 126,
        "voice": {"name": "v", "description": "warm"},
        "export": {"mix": True},
    })
    assert set(r.stages) == {"voice", "export"}


def test_roundtrips_through_dict():
    d = {"key": "F", "scale": "minor", "tempo": 78, "mood": "warm",
         "style": "ambient", "density": "low", "length_bars": 64,
         "structure": "motif+development", "variation_count": 2,
         "date": "20260706", "automation": {"moves": ["filter_sweep"]}}
    r = ProduceRequest.from_dict(d)
    r2 = ProduceRequest.from_dict(r.to_dict())
    assert r2.stages == r.stages
    assert r2.spec().to_dict() == r.spec().to_dict()
