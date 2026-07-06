#!/usr/bin/env python3
"""Feature 4 CLI: apply a pure IR edit → clip_edit plan (→ optionally apply to Live).

Two modes, mirroring generate_midi.py:

  * **Offline (no Live).** Take a source clip from an F3 generation plan, apply
    an edit, and write a ``clip_edit`` plan whose verification proves the write
    path is lossless. Runs anywhere.

        python scripts/edit_clip.py --from-plan plans/<f3>_plan.json --variation 0 \
            --op quantize --grid 0.25 --out-dir plans

  * **Apply to Live (Mac only).** Read a live clip, edit it, and write the result
    to a fresh [AI] slot with read-back verification (deferred Mac checkpoint).

        python scripts/edit_clip.py --apply --host <ip> --track 0 --clip 0 \
            --op swing --amount 0.5 --key D --scale minor
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ableton_ai.midi import edit, edit_apply, plan as planmod  # noqa: E402
from ableton_ai.midi.ir import ClipIR                          # noqa: E402


def _transform_and_op(args):
    """Return (transform: ClipIR->ClipIR, op_record: dict) for the chosen --op."""
    op = args.op
    if op == "quantize":
        return (lambda c: edit.quantize(c, args.grid, strength=args.strength),
                {"name": "quantize", "grid_beats": args.grid, "strength": args.strength})
    if op == "swing":
        return (lambda c: edit.swing(c, args.amount, subdivision_beats=args.subdivision),
                {"name": "swing", "amount": args.amount, "subdivision_beats": args.subdivision})
    if op == "humanize":
        return (lambda c: edit.humanize(c, timing_beats=args.timing,
                                        velocity=args.velocity, seed=args.seed),
                {"name": "humanize", "timing_beats": args.timing,
                 "velocity": args.velocity, "seed": args.seed})
    if op == "transpose":
        return (lambda c: edit.transpose(c, args.semitones),
                {"name": "transpose", "semitones": args.semitones})
    if op == "transpose-diatonic":
        return (lambda c: edit.transpose_diatonic(c, args.degrees),
                {"name": "transpose_diatonic", "degrees": args.degrees})
    if op == "set-length":
        return (lambda c: edit.set_length(c, args.length_bars),
                {"name": "set_length", "length_bars": args.length_bars})
    raise SystemExit(f"unknown op {op!r}")


def _source_from_plan(path: str, variation: int) -> tuple[ClipIR, dict]:
    plan = planmod.load_plan(path)
    clips = planmod.plan_clips(plan)
    if not (0 <= variation < len(clips)):
        raise SystemExit(f"--variation {variation} out of range (0..{len(clips)-1})")
    var = plan["variations"][variation]
    ref = {"origin": "f3_plan", "plan": Path(path).name,
           "variation": variation, "clip_name": var["clip_name"]}
    return clips[variation], ref


def _run_offline(args) -> int:
    transform, op = _transform_and_op(args)
    source_ir, ref = _source_from_plan(args.from_plan, args.variation)
    plan = edit_apply.build_offline_edit_plan(source_ir, transform, op, source_ref=ref)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = f"{Path(args.from_plan).stem.replace('_plan', '')}_{op['name']}_edit_plan.json"
    path = out_dir / stem
    path.write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
    v = plan["verification"]
    print(f"edit plan: {path}  (op={op['name']}, "
          f"{len(source_ir.notes)}→{len(plan['edited_ir']['notes'])} notes, "
          f"write-path verified={v['match']})")
    return 0 if v["match"] else 2


def _run_apply(args) -> int:
    from ableton_ai.ableton_client import AbletonClient, AbletonClientError
    transform, op = _transform_and_op(args)
    try:
        with AbletonClient(host=args.host, port=args.port) as client:
            plan = edit_apply.apply_edit(
                client, track_index=args.track, clip_index=args.clip,
                transform=transform, op=op, key=args.key, scale=args.scale)
    except AbletonClientError as exc:
        print(f"✗ {exc}", file=sys.stderr)
        return 2
    print(json.dumps({"dest": plan["dest"], "verification": plan["verification"],
                      "source_preserved": plan["source_preserved"]}, indent=2))
    return 0 if plan["verification"]["match"] else 2


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="F4 clip editing (edit → plan → optional apply).")
    ap.add_argument("--op", required=True,
                    choices=["quantize", "swing", "humanize", "transpose",
                             "transpose-diatonic", "set-length"])
    # op params
    ap.add_argument("--grid", type=float, default=0.25)
    ap.add_argument("--strength", type=float, default=1.0)
    ap.add_argument("--amount", type=float, default=0.5)
    ap.add_argument("--subdivision", type=float, default=0.5)
    ap.add_argument("--timing", type=float, default=0.02)
    ap.add_argument("--velocity", type=int, default=8)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--semitones", type=int, default=0)
    ap.add_argument("--degrees", type=int, default=0)
    ap.add_argument("--length-bars", type=int, default=8, dest="length_bars")
    # offline source
    ap.add_argument("--from-plan", help="F3 generation plan JSON to edit a clip from")
    ap.add_argument("--variation", type=int, default=0)
    ap.add_argument("--out-dir", default="plans")
    # live apply (Mac only)
    ap.add_argument("--apply", action="store_true", help="apply to a live clip (Mac only)")
    ap.add_argument("--track", type=int, default=0)
    ap.add_argument("--clip", type=int, default=0)
    ap.add_argument("--key", default="?"); ap.add_argument("--scale", default="?")
    ap.add_argument("--host", default="localhost"); ap.add_argument("--port", type=int, default=9877)
    args = ap.parse_args(argv)

    if args.apply:
        return _run_apply(args)
    if not args.from_plan:
        ap.error("offline mode needs --from-plan (or use --apply for a live clip)")
    return _run_offline(args)


if __name__ == "__main__":
    raise SystemExit(main())
