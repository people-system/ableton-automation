#!/usr/bin/env python3
"""Feature 5 CLI: sound description → voice plan (→ optionally apply to Live).

Live-free by default: builds + saves a voice JSON under voices/. Pass ``--apply``
only on the machine hosting Ableton Live (deferred Mac checkpoint) to write the
macros onto a template instrument rack, verified by read-back.

Examples:
    # build + save a voice (no Live needed)
    python scripts/build_voice.py --name warm_flute \
        --desc "warm breathy flute, soft and lush"

    # apply a saved/just-built voice to track 0, device 0 (Mac only)
    python scripts/build_voice.py --name warm_flute \
        --desc "warm breathy flute" --apply --track 0 --device 0 --host <ip>
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ableton_ai.voice import build as voicebuild            # noqa: E402
from ableton_ai.voice.voice import load_voice, save_voice   # noqa: E402


def _apply(voice, args) -> int:
    from ableton_ai.ableton_client import AbletonClient, AbletonClientError
    from ableton_ai.voice.apply import apply_voice, VoiceVerificationError
    try:
        with AbletonClient(host=args.host, port=args.port) as client:
            report = apply_voice(client, voice, track_index=args.track,
                                 device_index=args.device)
    except (AbletonClientError, VoiceVerificationError) as exc:
        print(f"✗ {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="F5 voice builder (build → optional apply).")
    ap.add_argument("--name", required=True, help="voice_name / output filename stem")
    ap.add_argument("--desc", help="sound description (omit with --from-voice)")
    ap.add_argument("--from-voice", help="load an existing voice JSON instead of building")
    ap.add_argument("--out-dir", default="voices")
    ap.add_argument("--apply", action="store_true", help="apply to Live (Mac only)")
    ap.add_argument("--track", type=int, default=0)
    ap.add_argument("--device", type=int, default=0)
    ap.add_argument("--host", default="localhost")
    ap.add_argument("--port", type=int, default=9877)
    args = ap.parse_args(argv)

    if args.from_voice:
        voice = load_voice(args.from_voice)
    else:
        if not args.desc:
            ap.error("--desc is required when building (or use --from-voice)")
        voice = voicebuild.build_voice(args.name, args.desc)
        path = save_voice(voice, out_dir=args.out_dir)
        print(f"voice: {path}  ({len(voice.moves)} moves, "
              f"{len(voice.unmapped)} unmapped)")
        if voice.unmapped:
            print("  unmapped: " + ", ".join(
                f"{u.request} (try: {u.suggestion})" for u in voice.unmapped),
                file=sys.stderr)

    if args.apply:
        return _apply(voice, args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
