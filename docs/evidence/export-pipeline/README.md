# Feature 9 evidence — export pipeline (Live-free)

Produced on the build machine, no Ableton involved. Real WAV stems were rendered
locally (stdlib `wave`) to exercise the whole layout → manifest path; the heavy
`.wav` files are not committed (the plan + manifest are the evidence).

## What's here

- `export_plan.json` — the `export` plan derived from the F7 64-bar arrangement
  (`../arrangement-builder/arrangement_full_64bar_plan.json`): 4 stems + mix,
  versioned paths.
- `manifest.json` — the automatic manifest built from the rendered stems
  (duration / sample rate / bit depth / channels / peak / non-silence / sha256).

## How it was produced

An F7 arrangement plan → `tracks_from_arrangement` → `build_export_plan`; short
non-silent sine stems were rendered at the planned paths, then
`write_run_manifest` built the manifest. (Full commands in `docs/export.md`.)

## What it demonstrates (spec §F9 acceptance)

| Property | Result |
|---|---|
| Folder tree + names predictable from the plan | ✅ `stems/…_drums_v1.wav`, `mix/…_mix_v1.wav` (regex-checked) |
| Stem grouping from the arrangement (no new judgment) | ✅ drums/bass/chords→harmony/lead→melody |
| Stems + mix present, non-silent (peak > floor) | ✅ 5 files, `all_non_silent: true` |
| Manifest automatic: duration/SR/bit-depth/hash | ✅ every file has all five + sha256 |
| Names 100% convention-compliant | ✅ `ableton_ai.naming.is_valid` on each |
| Re-run bumps `v{n+1}`, never overwrites | ✅ `next_version` + `ensure_no_overwrite` (unit-tested) |

## Deferred to the Mac (Decision 4)

Live's Export Audio dialog isn't LOM-scriptable, so real audio is captured by
record/resample via `record_arrangement`, with the per-file render as the
documented manual checkpoint:

```bash
python scripts/export.py --capture plans/export_plan.json --scene 0:64 --host <host>
# render each stem/mix, then:
python scripts/export.py --manifest plans/export_plan.json
```

Capture the resulting `exports/…` tree + `manifest.json` here to close the F9
live checkpoint.
