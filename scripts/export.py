#!/usr/bin/env python3
"""Feature 9 CLI: arrangement → export plan + manifest (→ optional Mac capture).

Live-free by default: derive an ``export`` plan (stems per group + mix, versioned
paths) from an F7 arrangement plan (or explicit tracks), and — once audio files
exist — build the manifest. Pass ``--capture`` on the Mac to trigger the
record-based capture pass (Decision 4).

Examples:
    # build an export plan from an arrangement plan
    python scripts/export.py --from-arrangement plans/arrangement_plan.json \
        --key Dmin --bpm 126 --date 20260706 --out plans/export_plan.json

    # after rendering the files, build the manifest
    python scripts/export.py --manifest plans/export_plan.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ableton_ai.arrangement.plan import load_plan as load_arr   # noqa: E402
from ableton_ai.export import plan as exportplan                # noqa: E402
from ableton_ai.export import apply as exportapply              # noqa: E402


def _tracks(args) -> list[dict]:
    if args.from_arrangement:
        return exportplan.tracks_from_arrangement(load_arr(args.from_arrangement))
    tracks = []
    for spec in args.track:
        ti, name = spec.split(":", 1)
        tracks.append({"track_index": int(ti), "name": name})
    return tracks


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="F9 export (plan/manifest → optional capture).")
    ap.add_argument("--from-arrangement", help="F7 arrangement plan JSON")
    ap.add_argument("--track", action="append", default=[], help="'index:name' (repeatable)")
    ap.add_argument("--project", default="ableton_ai")
    ap.add_argument("--date", default="00000000")
    ap.add_argument("--bpm", type=float, default=120.0)
    ap.add_argument("--key", default="Cmaj", dest="key_token")
    ap.add_argument("--root", default="exports")
    ap.add_argument("--no-mix", action="store_true")
    ap.add_argument("--out", default="plans/export_plan.json")
    ap.add_argument("--manifest", help="build manifest from an existing export plan JSON")
    ap.add_argument("--capture", help="capture via record from an export plan (Mac only)")
    ap.add_argument("--scene", action="append", default=[], help="'scene:bars' for --capture")
    ap.add_argument("--host", default="localhost")
    ap.add_argument("--port", type=int, default=9877)
    args = ap.parse_args(argv)

    if args.manifest:
        plan = exportplan.load_plan(args.manifest)
        man = exportapply.write_run_manifest(plan)
        print(f"manifest: {plan['manifest_path']}  "
              f"({man['file_count']} files, all_non_silent={man['all_non_silent']})")
        return 0

    if args.capture:
        from ableton_ai.ableton_client import AbletonClient, AbletonClientError
        plan = exportplan.load_plan(args.capture)
        sections = [{"scene_index": int(s.split(":")[0]), "bars": int(s.split(":")[1])}
                    for s in args.scene]
        try:
            with AbletonClient(host=args.host, port=args.port) as client:
                report = exportapply.capture_via_record(client, plan, sections)
        except AbletonClientError as exc:
            print(f"✗ {exc}", file=sys.stderr)
            return 2
        print(json.dumps(report, indent=2))
        return 0

    tracks = _tracks(args)
    if not tracks:
        ap.error("need --from-arrangement or --track 'index:name'")
    plan = exportplan.build_export_plan(
        tracks, project=args.project, date=args.date, bpm=args.bpm,
        key_token=args.key_token, root=args.root, mix=not args.no_mix)
    out = Path(args.out)
    exportplan.save_plan(plan, out_dir=out.parent, filename=out.name)
    print(f"export plan: {out}  (v{plan['version']}, {len(plan['stems'])} stems"
          f"{' + mix' if plan['mix'] else ''})")
    for s in plan["stems"]:
        print(f"  {s['descriptor']:8} tracks={s['track_indices']}  {s['filename']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
