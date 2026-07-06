#!/usr/bin/env python3
"""Feature 6 CLI: named automation move(s) → automation plan (→ optional apply).

Live-free by default: builds + saves an ``automation`` plan (one or more named
moves over a clip). Pass ``--apply`` only on the Mac to clear+write the envelopes
onto a clip's device and verify by read-back.

Examples:
    # build a plan with two moves over a 32-beat clip
    python scripts/automate.py --clip-beats 32 \
        --move filter_sweep --move reverb_send --out plans/automation_plan.json

    # apply a saved plan (Mac only)
    python scripts/automate.py --apply-plan plans/automation_plan.json \
        --track 0 --clip 0 --device 0 --host <ip>
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ableton_ai.automation import envelope as envmod   # noqa: E402
from ableton_ai.automation import moves                # noqa: E402


def _build(args) -> dict:
    envs = [moves.build_move(name, args.clip_beats) for name in args.move]
    return envmod.build_automation_plan(
        args.clip_beats, envs,
        created_for=args.desc or ", ".join(args.move),
        clip_ref={"note": "offline plan; bind to a clip at apply time"})


def _apply(plan: dict, args) -> int:
    from ableton_ai.ableton_client import AbletonClient, AbletonClientError
    from ableton_ai.automation.apply import apply_automation_plan, EnvelopeVerificationError
    try:
        with AbletonClient(host=args.host, port=args.port) as client:
            report = apply_automation_plan(
                client, plan, track_index=args.track, clip_index=args.clip,
                device_index=args.device)
    except (AbletonClientError, EnvelopeVerificationError) as exc:
        print(f"✗ {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    return 0 if report["verified"] else 2


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="F6 automation (plan → optional apply).")
    ap.add_argument("--clip-beats", type=float, default=32.0, dest="clip_beats")
    ap.add_argument("--move", action="append", default=[],
                    help=f"named move (repeatable); known: {moves.move_names()}")
    ap.add_argument("--desc", default="")
    ap.add_argument("--out", default="plans/automation_plan.json")
    ap.add_argument("--apply-plan", help="apply an existing plan JSON (Mac only)")
    ap.add_argument("--track", type=int, default=0)
    ap.add_argument("--clip", type=int, default=0)
    ap.add_argument("--device", type=int, default=0)
    ap.add_argument("--host", default="localhost")
    ap.add_argument("--port", type=int, default=9877)
    args = ap.parse_args(argv)

    if args.apply_plan:
        return _apply(envmod.load_plan(args.apply_plan), args)

    if not args.move:
        ap.error(f"need at least one --move (known: {moves.move_names()})")
    plan = _build(args)
    out = Path(args.out)
    envmod.save_plan(plan, out_dir=out.parent, filename=out.name)
    print(f"plan: {out}  ({len(plan['envelopes'])} envelope(s): "
          f"{', '.join(e['target']['name'] for e in plan['envelopes'])})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
