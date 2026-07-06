"""F5 live voice apply (spec §F5 AC), against a template instrument rack.

RUN ON THE MAC ONLY, with Live up and a template rack whose macros are renamed
to the contract (docs/macro-map.md). Marked ``integration`` so the default
build-machine run deselects it. Non-destructive: it only writes the contract
macros on the target device; it creates/deletes nothing.

Config via env (optional): ABLETON_HOST/PORT, ABLETON_TRACK (default 0),
ABLETON_DEVICE (default 0).

    python -m pytest tests/integration/test_voice_apply.py -m integration -s
"""

import os

import pytest

from ableton_ai.ableton_client import AbletonClient, AbletonClientError
from ableton_ai.voice import build, macros
from ableton_ai.voice import apply as voice_apply

pytestmark = pytest.mark.integration


def _env(name, default):
    return os.environ.get(name, default)


@pytest.fixture
def client():
    host, port = _env("ABLETON_HOST", "localhost"), int(_env("ABLETON_PORT", "9877"))
    try:
        with AbletonClient(host=host, port=port) as c:
            c.get_session_info()
            yield c
    except AbletonClientError as exc:
        pytest.skip(f"Ableton not reachable ({exc}); run on the Mac with Live up.")


def test_apply_voice_writes_and_verifies(client):
    track = int(_env("ABLETON_TRACK", "0"))
    device = int(_env("ABLETON_DEVICE", "0"))

    reply = client.get_device_parameters(track, device)
    names = {str(p.get("name", "")).lower()
             for p in (reply.get("parameters", []) if isinstance(reply, dict) else reply)}
    if not any(m.name.lower() in names for m in macros.MACROS):
        pytest.skip("device has no contract macros; rename template macros "
                    "per docs/macro-map.md first.")

    voice = build.build_voice("integration_probe", "warm bright spacious")
    report = voice_apply.apply_voice(client, voice, track_index=track, device_index=device)

    assert report["verified"] is True
    assert report["applied"], "no macro moves were applied"
    for a in report["applied"]:
        assert a["display_value"] is not None
        assert abs(a["readback_value"] - a["value"]) <= 0.02
