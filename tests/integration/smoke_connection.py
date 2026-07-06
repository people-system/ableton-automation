#!/usr/bin/env python3
"""Feature 2 connection smoke test — RUN ON THE MACHINE HOSTING ABLETON LIVE.

This is the deferred live-confirmation checkpoint (spec §F2). It is *not* run on
the build machine (there is no Live there); it runs on the Mac once Live + the
AbletonMCP Control Surface are set up (see docs/connection.md).

It reads and prints a full, **non-destructive** session snapshot:
tempo, time signature, track list with devices/clips, and transport state. If
Live is unreachable it prints a single actionable line and exits non-zero — it
never hangs and never silently retries.

Usage:
    python tests/integration/smoke_connection.py [--host H] [--port P] [--with-transport]

    --with-transport   also exercise start/stop playback and confirm the
                       reported playing state changes (toggles transport only;
                       creates/renames/deletes nothing). Restores stop state.

Exit codes: 0 = confirmed · 2 = could not reach / confirm Live.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Allow `python tests/integration/smoke_connection.py` without an install.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from ableton_ai.ableton_client import (  # noqa: E402
    AbletonClient,
    AbletonClientError,
    DEFAULT_HOST,
    DEFAULT_PORT,
)


def _print_report(report: dict) -> None:
    print(f"✔ Connected to Ableton at {report['endpoint']}")
    print(f"  tempo:          {report['tempo']}")
    print(f"  time signature: {report['time_signature']}")
    print(f"  transport:      {'playing' if report['is_playing'] else 'stopped'}")
    print(f"  tracks:         {report['track_count']}")
    for t in report["tracks"]:
        print(
            f"    [{t['index']}] {t['name']!r} ({t['type']}) — "
            f"{t['device_count']} device(s), "
            f"{t['clip_slots_with_clips']} clip(s)"
        )
    probe = report["device_param_probe"]
    if probe:
        print(
            f"  device params:  track {probe['track_index']} device "
            f"{probe['device_index']} → {probe['parameter_count']} parameter(s)"
        )
    else:
        print("  device params:  (no device found to probe)")


def _check_transport(client: AbletonClient) -> bool:
    """Start, verify playing, stop, verify stopped. Transport only — no content
    is created, renamed, or deleted. Returns True if the state tracked."""
    print("  transport check: starting playback…")
    client.send_command("start_playback")
    playing = bool(client.get_session_info().get("is_playing"))
    print("  transport check: stopping playback…")
    client.send_command("stop_playback")
    stopped = not bool(client.get_session_info().get("is_playing"))
    ok = playing and stopped
    print(f"  transport check: {'PASS' if ok else 'FAIL'} "
          f"(playing={playing}, stopped_after={stopped})")
    return ok


def run(host: str, port: int, with_transport: bool) -> int:
    try:
        with AbletonClient(host=host, port=port) as client:
            report = client.confirm()          # read-only
            _print_report(report)
            if with_transport and not _check_transport(client):
                print("✗ Transport state did not track start/stop.", file=sys.stderr)
                return 2
    except AbletonClientError as exc:
        # One-line, actionable, no traceback — the whole point of the wrapper.
        print(f"✗ {exc}", file=sys.stderr)
        return 2
    print("\nOK — connection and read-back confirmed (non-destructive).")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Ableton connection smoke test (F2).")
    ap.add_argument("--host", default=DEFAULT_HOST)
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--with-transport", action="store_true",
                    help="also test start/stop playback (transport only)")
    ap.add_argument("--json", action="store_true",
                    help="print the raw report as JSON")
    args = ap.parse_args(argv)

    if args.json:
        try:
            with AbletonClient(host=args.host, port=args.port) as client:
                print(json.dumps(client.confirm(), indent=2))
            return 0
        except AbletonClientError as exc:
            print(f"✗ {exc}", file=sys.stderr)
            return 2

    return run(args.host, args.port, args.with_transport)


if __name__ == "__main__":
    raise SystemExit(main())
