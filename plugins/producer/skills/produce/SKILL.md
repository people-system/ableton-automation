---
name: produce
description: Turn a music brief into a validated produce request and run the F3→F9 plan chain. Use when the user wants an end-to-end Ableton build from a description.
---

# Produce skill

Maps a natural-language brief onto the produce request schema, then drives
`scripts/produce.py`. The pipeline is deterministic and auditable — your job is to
get the request right; the code owns the rest.

## Eliciting the request

Required core (the F3 prompt schema). Ask only for what's missing; infer sensible
defaults and state them:

| Field | Meaning | Default |
|-------|---------|---------|
| `key` / `scale` | e.g. `D` / `minor` | ask (no default for key) |
| `tempo` | bpm | ask |
| `mood` / `style` | e.g. `moody` / `minimal techno` | `""` |
| `density` | `low`/`med`/`high` | `med` |
| `length_bars` | clip length | `8` |
| `structure` | `loop`/`AB`/`AABA`/`motif+development` | `loop` |
| `variation_count` | extra variations | `0` |

Optional stages (include only if asked): `voice` (sound design), `automation`
(`{moves: [filter_sweep, reverb_send, ...]}`), `arrangement`
(`{structure, bars|duration, tracks}`), `hardware_midi`
(`{program_change, cc, channel}`), `export` (`{mix}`).

## Running

```bash
python scripts/produce.py --request <request.json> --run-id <id> --replay
```

Read back `plans/runs/<id>/run.json` and report: stages run, per-step
verification, and the artifacts dir. On the Mac, apply with
`--apply-run plans/runs/<id>`.

## Guardrails

- Everything flows request → plan → apply. Never write free-form output to Live.
- `[AI] `-prefixed content only; user clips are never overwritten.
- Manual checkpoints (hardware sound confirmation, F9 render) are the only
  non-automated steps — call them out explicitly.
