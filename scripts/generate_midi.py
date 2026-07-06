#!/usr/bin/env python3
"""Feature 3 CLI: text spec → generation plan on disk (→ optionally apply to Live).

Live-free by default: builds + saves a generation plan under plans/. Pass
``--apply`` only on the machine hosting Ableton Live (deferred Mac checkpoint) to
create the clips.

Examples:
    # build + save a plan (no Live needed)
    python scripts/generate_midi.py --key D --scale minor --tempo 126 \
        --style "minimal techno" --mood moody --density med \
        --length-bars 8 --structure loop --variations 3 \
        --descriptor bassline --date 20260706

    # apply a saved plan on the Mac
    python scripts/generate_midi.py --apply-plan plans/<name>_plan.json --host <ip>
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ableton_ai.midi import plan as planmod          # noqa: E402
from ableton_ai.midi.spec import GenerationSpec        # noqa: E402


def _build(args) -> dict:
    spec = GenerationSpec(
        key=args.key, scale=args.scale, tempo=args.tempo,
        mood=args.mood, style=args.style, density=args.density,
        length_bars=args.length_bars, structure=args.structure,
        variation_count=args.variations, descriptor=args.descriptor,
        date=args.date, time_sig=tuple(args.time_sig),
    )
    if spec.structure_note:
        print(f"note: {spec.structure_note}", file=sys.stderr)
    return planmod.build_generation_plan(spec, created_for=args.prompt or "")


def _apply(plan: dict, host: str, port: int) -> int:
    from ableton_ai.ableton_client import AbletonClient, AbletonClientError
    from ableton_ai.midi.apply import apply_generation_plan
    try:
        with AbletonClient(host=host, port=port) as client:
            report = apply_generation_plan(plan, client)
    except AbletonClientError as exc:
        print(f"✗ {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="F3 MIDI generation (plan → optional apply).")
    ap.add_argument("--key"); ap.add_argument("--scale", default="minor")
    ap.add_argument("--tempo", type=float)
    ap.add_argument("--mood", default=""); ap.add_argument("--style", default="")
    ap.add_argument("--density", default="med")
    ap.add_argument("--length-bars", type=int, default=8, dest="length_bars")
    ap.add_argument("--structure", default="loop")
    ap.add_argument("--variations", type=int, default=0)
    ap.add_argument("--descriptor", default="idea")
    ap.add_argument("--date", default="00000000")
    ap.add_argument("--time-sig", type=int, nargs=2, default=[4, 4], dest="time_sig")
    ap.add_argument("--prompt", default="", help="original text prompt, recorded in the plan")
    ap.add_argument("--out-dir", default="plans")
    ap.add_argument("--apply", action="store_true",
                    help="apply the freshly built plan to Live (Mac only)")
    ap.add_argument("--apply-plan", help="apply an existing plan JSON (Mac only)")
    ap.add_argument("--host", default="localhost")
    ap.add_argument("--port", type=int, default=9877)
    args = ap.parse_args(argv)

    if args.apply_plan:
        return _apply(planmod.load_plan(args.apply_plan), args.host, args.port)

    if not args.key or not args.tempo:
        ap.error("--key and --tempo are required when building a plan")
    plan = _build(args)
    path = planmod.save_plan(plan, out_dir=args.out_dir)
    print(f"plan: {path}  ({plan['clip_count']} clips, "
          f"min_pairwise_distance={plan['metrics']['min_pairwise_distance']})")

    if args.apply:
        return _apply(plan, args.host, args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
