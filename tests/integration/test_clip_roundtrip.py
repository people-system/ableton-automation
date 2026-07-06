"""F4 live round-trip: read → edit → write → read-back → diff (spec §F4 AC).

RUN ON THE MAC ONLY, against a running Ableton Live with the ported remote
script loaded (see docs/clip-editing.md). Marked ``integration`` so the default
build-machine run deselects it (`pyproject.toml` addopts ``-m 'not integration'``).

It is **non-destructive**: it reads an existing clip and writes the edit to a
*fresh* ``[AI] `` slot; it never modifies the source clip or any user content.

Configure the target via environment variables (all optional):
    ABLETON_HOST   (default localhost)   ABLETON_PORT  (default 9877)
    ABLETON_TRACK  (default 0)           ABLETON_CLIP  (default 0)
    ABLETON_KEY / ABLETON_SCALE          (default "?" — labels only)

    python -m pytest tests/integration/test_clip_roundtrip.py -m integration -s
"""

import os

import pytest

from ableton_ai.ableton_client import AbletonClient, AbletonClientError
from ableton_ai.midi import edit, edit_apply

pytestmark = pytest.mark.integration


def _env(name, default):
    return os.environ.get(name, default)


@pytest.fixture
def client():
    host = _env("ABLETON_HOST", "localhost")
    port = int(_env("ABLETON_PORT", "9877"))
    try:
        with AbletonClient(host=host, port=port) as c:
            c.get_session_info()   # fail fast if Live/remote script is not up
            yield c
    except AbletonClientError as exc:
        pytest.skip(f"Ableton not reachable ({exc}); run on the Mac with Live up.")


def test_read_edit_write_readback_roundtrip(client):
    track = int(_env("ABLETON_TRACK", "0"))
    clip = int(_env("ABLETON_CLIP", "0"))
    key, scale = _env("ABLETON_KEY", "?"), _env("ABLETON_SCALE", "?")

    plan = edit_apply.apply_edit(
        client, track_index=track, clip_index=clip,
        transform=lambda c: edit.quantize(c, 0.25),
        op={"name": "quantize", "grid_beats": 0.25,
            "description": "F4 integration round-trip"},
        key=key, scale=scale,
    )

    # write-back verified by re-read, and the source clip left untouched
    assert plan["verification"]["match"] is True, plan["verification"]
    assert plan["source_preserved"] is True
    assert plan["dest"]["name"].startswith("[AI] ")
    assert plan["dest"]["clip_index"] != clip
