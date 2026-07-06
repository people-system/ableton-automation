#!/usr/bin/env python3
"""Feature 7 CLI: structure + source clips → arrangement plan (→ optional apply).

Live-free by default: builds + saves an ``arrangement`` plan (sections, bar
ranges, per-track clip placements, a named cue per section). Pass ``--apply-plan``
only on the Mac to place the clips on the timeline and verify by read-back
(with a Session-View fallback).

Examples:
    # build a 32-bar 'basic' arrangement from four source clips
    python scripts/arrange.py --bars 32 --structure basic --tempo 126 \
        --track 0:0:drums --track 1:0:bass --track 2:0:chords --track 3:0:lead \
        --out plans/arrangement_plan.json

    # apply a saved plan (Mac only)
    python scripts/arrange.py --apply-plan plans/arrangement_plan.json --host <ip>
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ableton_ai.arrangement import build, sections            # noqa: E402
from ableton_ai.arrangement.build import TrackClip            # noqa: E402
from ableton_ai.arrangement import plan as planmod            # noqa: E402


def _parse_track(spec: str) -> TrackClip:
    parts = spec.split(":")
    if len(parts) < 2:
        raise SystemExit(f"--track must be 'track:clip[:name]', got {spec!r}")
    ti, ci = int(parts[0]), int(parts[1])
    name = parts[2] if len(parts) > 2 else ""
    return TrackClip(track_index=ti, clip_index=ci, name=name)


def _apply(plan: dict, args) -> int:
    from ableton_ai.ableton_client import AbletonClient, AbletonClientError
    from ableton_ai.arrangement.apply import apply_arrangement_plan
    try:
        with AbletonClient(host=args.host, port=args.port) as client:
            report = apply_arrangement_plan(client, plan)
    except AbletonClientError as exc:
        print(f"✗ {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    return 0 if report.get("verified") else 1   # fallback = 1 (worked, degraded)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="F7 arrangement (plan → optional apply).")
    ap.add_argument("--track", action="append", default=[],
                    help="source clip 'track:clip[:name]' (repeatable, priority order)")
    ap.add_argument("--bars", type=int)
    ap.add_argument("--duration", type=float, help="seconds (with --tempo)")
    ap.add_argument("--structure", default=sections.DEFAULT_STRUCTURE,
                    help=f"one of {sorted(sections.STRUCTURES)}")
    ap.add_argument("--tempo", type=float, default=120.0)
    ap.add_argument("--out", default="plans/arrangement_plan.json")
    ap.add_argument("--apply-plan", help="apply an existing plan JSON (Mac only)")
    ap.add_argument("--host", default="localhost")
    ap.add_argument("--port", type=int, default=9877)
    args = ap.parse_args(argv)

    if args.apply_plan:
        return _apply(planmod.load_plan(args.apply_plan), args)

    if not args.track:
        ap.error("need at least one --track 'track:clip[:name]'")
    if not args.bars and not args.duration:
        ap.error("need --bars or --duration")
    tracks = [_parse_track(t) for t in args.track]
    plan = build.build_arrangement(
        tracks, total_bars=args.bars, duration_seconds=args.duration,
        structure=args.structure, tempo=args.tempo)
    out = Path(args.out)
    planmod.save_plan(plan, out_dir=out.parent, filename=out.name)
    secs = planmod.plan_sections(plan)
    print(f"plan: {out}  ({len(secs)} sections, {plan['total_bars']} bars)")
    for s in secs:
        print(f"  bar {s.start_bar:3d} +{s.length_bars:<3d} {s.cue_name:12} "
              f"[{s.density:>4}] {len(s.placements)} clip(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
