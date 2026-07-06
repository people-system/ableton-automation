# Feature 10 evidence — demo workflow (Live-free)

Produced on the build machine, no Ableton involved. One request produced the
whole F3→F9 plan chain; applying to Live is the deferred Mac step.

## What's here

- `runs/demo/` — a complete run: `run.json` (the run log) + one plan per stage
  (`generation_plan.json`, `voice_warm_bass.json`, `automation_plan.json`,
  `arrangement_plan.json`, `hardware_patch.json`, `export_plan.json`).
- `manifest.json` — the export manifest built from rendered stems for this run's
  export plan (heavy `.wav`s not committed).

## The request

A moody D-minor minimal-techno bassline (8 bars, AB, 2 variations) with a voice,
a filter-sweep + reverb-send automation, a 32-bar `basic` arrangement over four
tracks, a hardware patch (PC 12 + CC 74), and stems+mix export.

## How it was produced

```bash
python scripts/produce.py --request request.json --run-id demo \
    --out-root docs/evidence/demo-workflow/runs --replay
```

## What it demonstrates (spec §F10 acceptance)

| Property | Result |
|---|---|
| One command chains F3→F9 via plan/apply | ✅ 6 steps, no step reimplemented |
| Produces generation, voice, automation, arrangement, export in order | ✅ see `run.json` steps |
| Run log records artifact + verification + timing per step | ✅ `run.json` |
| Hardware-inclusive run adds patch select | ✅ `hardware_patch.json` (PC + CC) |
| Failure halts cleanly (artifacts preserved, step named) | ✅ unit-tested (`test_workflow_produce`) |
| Reproducible replay matches the original | ✅ `plans match = True`; plans byte-identical |
| Only the agreed manual checkpoints | ✅ hardware sound confirm + F9 render (deferred) |

Run-log verification summary:

```
F3 generation   clips=3, min_pairwise_distance=1.0
F5 voice        count=1
F6 automation   envelopes=2
F7 arrangement  sections=5, total_bars=32
F8 hardware     messages=2
F9 export       stems=4, mix=true
```

## Deferred to the Mac

Applying the run to Live and rendering audio:

```bash
python scripts/produce.py --apply-run docs/evidence/demo-workflow/runs/demo --host <host>
```

Requires Live + the template + the ported handlers (per-feature docs). The
manual checkpoints (hardware sound confirmation, F9 render) are the only
non-automated steps. Capture the applied session + exported audio here to close
the F10 live checkpoint.
