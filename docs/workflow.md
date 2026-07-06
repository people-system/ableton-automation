# Demo workflow — one request, the whole chain (Feature 10)

How the F10 orchestrator turns a single request into the full F3→F9 plan chain,
and applies it on the Mac. It **reuses each feature's plan/apply interface** —
nothing is reimplemented.

> **Build here, run on the Mac.** Producing the plans + run log is pure Python,
> unit-tested on the build machine. Applying to Live is the deferred Mac step;
> the manual checkpoints (hardware sound confirmation, F9 render) are the only
> non-automated parts (spec §8).

## The public request (top-level API)

The **F3 prompt schema is the required core**; five optional sub-objects extend
it. Omit a sub-object and that stage is skipped.

```jsonc
{
  // core (required, = F3): key, scale, tempo, mood, style, density,
  //                        length_bars, structure, variation_count
  "key": "D", "scale": "minor", "tempo": 126, "style": "minimal techno",
  "density": "med", "length_bars": 8, "structure": "AB", "variation_count": 2,
  "date": "20260706",

  "voice":         { "name": "warm_bass", "description": "warm gritty analog bass" },
  "automation":    { "moves": ["filter_sweep", "reverb_send"], "clip_beats": 32 },
  "arrangement":   { "structure": "basic", "bars": 32, "tracks": [ /* {track_index, clip_index, name} */ ] },
  "hardware_midi": { "program_change": 12, "cc": [ { "num": 74, "value": 40 } ] },
  "export":        { "mix": true }
}
```

## The chain (`produce_plans`, Live-free)

| Step | Feature | Reused builder | Artifact |
|------|---------|----------------|----------|
| generation | F3 | `midi.plan.build_generation_plan` | `generation_plan.json` |
| voice | F5 | `voice.build.build_voice` | `voice_*.json` |
| automation | F6 | `automation.moves.build_move` + `build_automation_plan` | `automation_plan.json` |
| arrangement | F7 | `arrangement.build.build_arrangement` | `arrangement_plan.json` |
| hardware | F8 | `hardware.apply.patch_delivery` | `hardware_patch.json` |
| export | F9 | `export.plan.build_export_plan` | `export_plan.json` |

Everything lands under `plans/runs/{run_id}/` alongside `run.json` — the **run
log**: per-step artifact path, verification summary, and timing.

## Clean failure & reproducibility

- **Halt cleanly.** A failing step stops the run; `run.json` marks `status:
  failed` and `failed_step`, and every artifact already produced is preserved.
- **Reproducible.** `replay(run_dir)` rebuilds from the saved request; the plans
  are byte-identical (`--replay` reports `plans match = True`).

## Apply on the Mac

```bash
python scripts/produce.py --apply-run plans/runs/{run_id} --host <host>
```

`apply_run` loads each saved plan and calls the matching feature apply
(generation → arrangement → automation …), each verifying by read-back. Requires
Live + the template + the ported handlers (see the per-feature docs).

## Try it

```bash
python scripts/produce.py --request request.json --run-id demo --replay
```

## Package

A plugin-style package under `plugins/producer/` follows the producer-plugin
layout: `plugin.json`, `commands/produce.md`, `agents/ableton-engineer.md`, and
the `produce` skill — the Claude Code surface for `/produce`.
