"""F7 live arrangement: place clips + cues → read-back verify (spec §F7 AC).

RUN ON THE MAC ONLY, with Live up, the read-back handlers ported
(docs/arrangement.md), and at least one Session clip to arrange. Marked
``integration`` so the default build-machine run deselects it.

Non-destructive: it only adds `[AI] `-named arrangement clips / cue points.
Configure source clips via env: ABLETON_ARR_TRACKS="0:0:drums,1:0:bass"
(default "0:0:clip"); ABLETON_BARS (default 16), ABLETON_STRUCTURE (basic).
"""

import os

import pytest

from ableton_ai.ableton_client import AbletonClient, AbletonClientError
from ableton_ai.arrangement import build
from ableton_ai.arrangement.apply import apply_arrangement_plan
from ableton_ai.arrangement.build import TrackClip

pytestmark = pytest.mark.integration


def _env(n, d):
    return os.environ.get(n, d)


def _tracks():
    out = []
    for spec in _env("ABLETON_ARR_TRACKS", "0:0:clip").split(","):
        ti, ci, *rest = spec.split(":")
        out.append(TrackClip(int(ti), int(ci), rest[0] if rest else ""))
    return out


@pytest.fixture
def client():
    host, port = _env("ABLETON_HOST", "localhost"), int(_env("ABLETON_PORT", "9877"))
    try:
        with AbletonClient(host=host, port=port) as c:
            c.get_session_info()
            yield c
    except AbletonClientError as exc:
        pytest.skip(f"Ableton not reachable ({exc}); run on the Mac with Live up.")


def test_arrangement_places_and_verifies(client):
    plan = build.build_arrangement(
        _tracks(), total_bars=int(_env("ABLETON_BARS", "16")),
        structure=_env("ABLETON_STRUCTURE", "basic"), tempo=126.0)
    report = apply_arrangement_plan(client, plan)

    # either the arrangement verified, or the documented Session-View fallback ran
    assert report["mode"] in {"arrangement", "session_fallback"}
    if report["mode"] == "arrangement":
        assert report["verified"] is True
        assert len(report["cue_points"]) == len(plan["sections"])
    else:
        assert report["scenes"], "fallback produced no scenes"
