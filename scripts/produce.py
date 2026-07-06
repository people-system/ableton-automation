#!/usr/bin/env python3
"""Feature 10 CLI: one request → the whole plan chain (→ optional Mac apply).

Live-free by default: reads a produce request JSON (F3 core + optional stage
sub-objects), chains F3→F9 via their plan builders, and writes every plan + a run
log under plans/runs/{run_id}/. Pass ``--apply`` on the Mac to apply the run.

Examples:
    python scripts/produce.py --request request.json --run-id demo_001
    python scripts/produce.py --request request.json --run-id demo_001 --replay
    python scripts/produce.py --apply-run plans/runs/demo_001 --host <ip>   # Mac
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ableton_ai.workflow import produce                       # noqa: E402
from ableton_ai.workflow.request import ProduceRequest        # noqa: E402


def _print_log(log: dict) -> None:
    print(f"run {log['run_id']}: {log['status']}  "
          f"(stages: {', '.join(log['stages_requested']) or 'core only'})")
    for s in log["steps"]:
        mark = "✓" if s["status"] == "ok" else "✗"
        extra = f"  {s.get('error','')}" if s["status"] != "ok" else ""
        print(f"  {mark} {s['feature']:3} {s['name']:12} {s.get('ms','?'):>7}ms{extra}")
    print(f"  artifacts: {log['artifacts_dir']}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="F10 produce workflow.")
    ap.add_argument("--request", help="produce request JSON")
    ap.add_argument("--run-id", default="run")
    ap.add_argument("--out-root", default=produce.RUN_ROOT)
    ap.add_argument("--replay", action="store_true", help="rebuild + check reproducibility")
    ap.add_argument("--apply-run", help="apply a produced run dir (Mac only)")
    ap.add_argument("--host", default="localhost")
    ap.add_argument("--port", type=int, default=9877)
    args = ap.parse_args(argv)

    if args.apply_run:
        from ableton_ai.ableton_client import AbletonClient, AbletonClientError
        try:
            with AbletonClient(host=args.host, port=args.port) as client:
                report = produce.apply_run(client, args.apply_run)
        except AbletonClientError as exc:
            print(f"✗ {exc}", file=sys.stderr)
            return 2
        print(json.dumps(report, indent=2))
        return 0

    if not args.request:
        ap.error("need --request (or --apply-run on the Mac)")
    request = ProduceRequest.from_dict(json.loads(Path(args.request).read_text()))
    log = produce.produce_plans(request, run_id=args.run_id, out_root=args.out_root)
    _print_log(log)

    if args.replay:
        rep = produce.replay(Path(args.out_root) / args.run_id, out_root=args.out_root)
        print(f"replay: plans match = {rep['matches']}")
        return 0 if rep["matches"] else 3
    return 0 if log["status"] == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
