---
description: Produce a track end-to-end — generation → voice → automation → arrangement → (hardware) → export — via plan/apply. Writes every plan + a run log.
argument-hint: "<path to a produce request JSON, or a natural-language brief>"
---

Run the deterministic production pipeline (spec §F10). The pipeline chains
Features 3→9 through their **plan/apply interfaces** — no step is reimplemented.

## What to do

1. **Build the request.** The public schema is the F3 prompt core (required:
   `key`, `scale`, `tempo`, `mood`, `style`, `density`, `length_bars`,
   `structure`, `variation_count`) plus optional `voice`, `automation`,
   `arrangement`, `hardware_midi`, `export` sub-objects. If the user gave a
   natural-language brief, elicit/derive the core fields first (see the
   `produce` skill), then write a request JSON.

2. **Produce the plans (Live-free).** Run:
   ```bash
   python scripts/produce.py --request <request.json> --run-id <id> --replay
   ```
   This writes `generation_plan.json`, and — for each requested stage —
   `voice_*.json`, `automation_plan.json`, `arrangement_plan.json`,
   `hardware_patch.json`, `export_plan.json`, plus `run.json` (the run log:
   per-step artifact, verification, timing) under `plans/runs/<id>/`.
   `--replay` confirms the run is reproducible (plans rebuild identically).

3. **Report** the run-log summary: which stages ran, each step's verification,
   and where the artifacts are. If a step failed, the run halts cleanly and
   `run.json` names the failing step — surface that, don't retry blindly.

4. **Apply on the Mac** (only when Live is up, with the template loaded):
   ```bash
   python scripts/produce.py --apply-run plans/runs/<id> --host <host>
   ```
   This applies the saved plans in order (generation → arrangement →
   automation …) and verifies by read-back. Manual checkpoints (hardware sound
   confirmation, F9 render) are the only non-automated steps (spec §8).

## Rules

- Never let free-form output write to Live — everything goes through the
  validated request → plan → apply path.
- AI-created tracks/clips are `[AI] `-prefixed; user content is never
  overwritten.
- One run = one `plans/runs/<id>/` directory. Don't hand-edit plan artifacts;
  change the request and re-produce.
