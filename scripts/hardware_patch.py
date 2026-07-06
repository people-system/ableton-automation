#!/usr/bin/env python3
"""Feature 8 CLI: hardware patch-select messages + latency (→ optional record).

Live-free by default: encodes program-change + CC from a voice's hardware block
(or from flags) into the exact MIDI messages the M4L bridge sends, and can
compute a latency offset from measured onsets. Pass ``--record`` on the Mac to
run the arm→record→disarm→read-back round-trip.

Examples:
    # inspect the patch-select messages for a hardware voice
    python scripts/hardware_patch.py --pc 12 --cc 74:40 --cc 71:90 --channel 1

    # compute + show the track delay from measured onsets
    python scripts/hardware_patch.py --midi-onset 1.000 --audio-onset 1.012 --tempo 126

    # record the HW audio on the Mac (needs the synth wired up)
    python scripts/hardware_patch.py --record --audio-track 2 --scene 0:16 --host <ip>
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ableton_ai.hardware import apply as hw_apply, latency   # noqa: E402
from ableton_ai.voice.voice import Hardware, load_voice      # noqa: E402


def _hardware_from_args(args) -> Hardware:
    if args.from_voice:
        v = load_voice(args.from_voice)
        if v.hardware is None:
            raise SystemExit(f"{args.from_voice} has no hardware block")
        return v.hardware
    cc = []
    for spec in args.cc:
        num, value = spec.split(":")
        cc.append({"num": int(num), "value": int(value)})
    return Hardware(program_change=args.pc, cc=cc)


def _record(args) -> int:
    from ableton_ai.ableton_client import AbletonClient, AbletonClientError
    from ableton_ai.hardware.apply import HardwareRecordError
    sections = []
    for spec in args.scene:
        scene_index, bars = spec.split(":")
        sections.append({"scene_index": int(scene_index), "bars": int(bars)})
    try:
        with AbletonClient(host=args.host, port=args.port) as client:
            report = hw_apply.record_hardware(
                client, audio_track_index=args.audio_track, sections=sections)
    except (AbletonClientError, HardwareRecordError) as exc:
        print(f"✗ {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="F8 hardware patch/latency/record.")
    ap.add_argument("--from-voice", help="voice JSON with a hardware block")
    ap.add_argument("--pc", type=int, help="program change (0-127)")
    ap.add_argument("--cc", action="append", default=[], help="CC 'num:value' (repeatable)")
    ap.add_argument("--channel", type=int, default=1)
    ap.add_argument("--midi-onset", type=float, help="measured MIDI onset (s)")
    ap.add_argument("--audio-onset", type=float, help="measured audio onset (s)")
    ap.add_argument("--tempo", type=float, default=120.0)
    ap.add_argument("--record", action="store_true", help="record HW audio (Mac only)")
    ap.add_argument("--audio-track", type=int, default=0)
    ap.add_argument("--scene", action="append", default=[], help="'scene_index:bars' (repeatable)")
    ap.add_argument("--host", default="localhost")
    ap.add_argument("--port", type=int, default=9877)
    ap.add_argument("--out", help="write the patch/latency report to this JSON path")
    args = ap.parse_args(argv)

    if args.record:
        return _record(args)

    report: dict = {}
    if args.from_voice or args.pc is not None or args.cc:
        report["patch"] = hw_apply.patch_delivery(_hardware_from_args(args), channel=args.channel)
    if args.midi_onset is not None and args.audio_onset is not None:
        m = latency.LatencyMeasurement.from_onsets(args.midi_onset, args.audio_onset, args.tempo)
        report["latency"] = m.to_dict()
    if not report:
        ap.error("nothing to do: give --pc/--cc/--from-voice and/or --midi-onset/--audio-onset")

    text = json.dumps(report, indent=2)
    print(text)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
