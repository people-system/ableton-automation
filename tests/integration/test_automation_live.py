"""F6 live automation: clear → write → read-back verify (spec §F6 AC).

RUN ON THE MAC ONLY, with Live up, the envelope handlers ported (docs/automation.md),
and a template rack whose macros are named per the contract. Marked
``integration`` so the default build-machine run deselects it. Writes only a
contract-macro envelope onto one clip; clears nothing else.

Config via env: ABLETON_HOST/PORT, ABLETON_TRACK (0), ABLETON_CLIP (0),
ABLETON_DEVICE (0).
"""

import os

import pytest

from ableton_ai.ableton_client import AbletonClient, AbletonClientError
from ableton_ai.automation import moves
from ableton_ai.automation.apply import apply_automation_plan
from ableton_ai.automation.envelope import build_automation_plan
from ableton_ai.voice import macros

pytestmark = pytest.mark.integration


def _env(n, d):
    return os.environ.get(n, d)


@pytest.fixture
def client():
    host, port = _env("ABLETON_HOST", "localhost"), int(_env("ABLETON_PORT", "9877"))
    try:
        with AbletonClient(host=host, port=port) as c:
            c.get_session_info()
            yield c
    except AbletonClientError as exc:
        pytest.skip(f"Ableton not reachable ({exc}); run on the Mac with Live up.")


def test_filter_sweep_writes_and_reads_back(client):
    track = int(_env("ABLETON_TRACK", "0"))
    clip = int(_env("ABLETON_CLIP", "0"))
    device = int(_env("ABLETON_DEVICE", "0"))

    reply = client.get_device_parameters(track, device)
    names = {str(p.get("name", "")).lower()
             for p in (reply.get("parameters", []) if isinstance(reply, dict) else reply)}
    if not any(m.name.lower() in names for m in macros.MACROS):
        pytest.skip("device has no contract macros; rename per docs/macro-map.md.")

    plan = build_automation_plan(32.0, [moves.build_move("filter_sweep", 32.0)],
                                 created_for="F6 integration")
    report = apply_automation_plan(client, plan, track_index=track,
                                   clip_index=clip, device_index=device)
    assert report["verified"] is True
    assert report["applied"] and report["applied"][0]["max_readback_deviation"] <= 0.05
