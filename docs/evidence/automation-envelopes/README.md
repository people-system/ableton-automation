# Feature 6 evidence — automation envelopes (Live-free)

Produced on the build machine, no Ableton involved. Writing/reading/clearing
envelopes on a live clip is a deferred Mac checkpoint (see below).

## What's here

- `automation_all_moves_plan.json` — one `automation` plan with **six**
  envelopes, one per required target type (spec §F6 evidence list): filter
  sweep, delay send, reverb send, EQ sweep, LFO depth, volume fade.

## How it was produced

```bash
python scripts/automate.py --clip-beats 32 \
  --move filter_sweep --move delay_send --move reverb_send \
  --move eq_sweep --move lfo_depth --move volume_fade \
  --out docs/evidence/automation-envelopes/automation_all_moves_plan.json
```

## What it demonstrates (spec §F6 acceptance)

| Envelope | Target | Curve | Shape | Monotonic |
|---|---|---|---|---|
| filter sweep | M1 Brightness | s-curve | 0.20 → 0.90 | ✅ |
| delay send | M7 Space | exponential | 0.00 → 0.60 | ✅ |
| reverb send | M7 Space | exponential | 0.05 → 0.80 | ✅ |
| EQ sweep | M1 Brightness | linear | 0.40 → 0.75 | ✅ |
| LFO depth | M5 Motion | s-curve | 0.10 → 0.70 | ✅ |
| volume fade | gain (whitelisted) | linear | 1.00 → 0.00 | ✅ |

| Property | Result |
|---|---|
| Curve generators are pure, unit-tested | ✅ `tests/unit/test_automation_curves.py` |
| Breakpoint density configurable (no step > threshold) | ✅ `points` / `points_for_smoothness` |
| Monotonic where intended (ramps) | ✅ all six above; LFO intentionally not |
| Only macros / whitelisted params targeted | ✅ M1/M5/M7 + whitelisted `gain` |
| Plan on disk before any write | ✅ this JSON, no Live touched |
| Idempotent replace (clear → rewrite) | ✅ enforced in `apply.py` (clear precedes set) |

## Deferred to the Mac (like F2–F5 checkpoints)

The envelope-handler port (four handlers from pro — see `docs/automation.md`) and
the live write/read/clear round-trip run only where Live is:

```bash
python scripts/automate.py --apply-plan \
  docs/evidence/automation-envelopes/automation_all_moves_plan.json \
  --track 0 --clip 0 --device 0 --host <mac-or-live-host>
```

Requires a template rack whose macros are renamed to the contract
(`docs/macro-map.md`). Capture the read-back here to close the F6 live checkpoint.
