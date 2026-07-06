# Automation envelopes — curves, port & idempotent replace (Feature 6)

How the F6 automation layer turns musical intent ("open the filter", "swell the
reverb") into clip automation, and the remote-script **port** it needs on the Mac.

> **Build here, run on the Mac** (as with F2–F5). The curve maths and plan
> building are pure Python, unit-tested on the build machine
> (`tests/unit/test_automation_*.py`). The envelope-handler port and the live
> write/read/clear round-trip are a **deferred Mac checkpoint**.

## Layers

| Layer | File | Runs where |
|---|---|---|
| Curve generators (linear/exp/s-curve/stepped/LFO) | `src/ableton_ai/automation/curves.py` | anywhere |
| Envelope schema + `automation` plan | `src/ableton_ai/automation/envelope.py` | anywhere |
| Named musical moves | `src/ableton_ai/automation/moves.py` | anywhere |
| Clear→write→verify orchestration | `src/ableton_ai/automation/apply.py` | **Mac** |
| CLI (offline plan + Mac apply) | `scripts/automate.py` | offline; `--apply` Mac |

## Step 0 — `manage_clip_automation` is skipped (Decision 2)

Extended ships `manage_clip_automation`, but it self-reports broken (extended
`README.md:54` "[This feature isn't working perfectly yet.]", `:257` "Fixing
Automation Point Placement Bugs"). Per spec Decision 2 we **do not use it**; a
one-line smoke test (call it once, observe misplacement) is optional and expected
to confirm the defect. We go straight to pro's envelope trio below.

## Step 1 — Port the envelope handlers into the remote script

Port these four from **`ableton-mcp-pro`** into the extended remote script (same
mechanical `elif`-branch + method port as F4; command string == MCP tool name):

| Command string | Params | Returns |
|---|---|---|
| `set_clip_envelope` | `track_index, clip_index, device_index, parameter_index, points:[{time,value}]` | `{parameter_name, points_set}` |
| `get_clip_envelope` | `track_index, clip_index, device_index, parameter_index` | `{parameter_name, has_envelope, points:[{time,value}]}` |
| `clear_clip_envelope` | `track_index, clip_index, device_index, parameter_index` | `{parameter_name, cleared}` |
| `set_send_level` | `track_index, send_index, value` | `{actual_value, ...}` |

Source methods (`ableton-mcp-pro/AbletonMCP_Remote_Script/__init__.py`):
`_set_clip_envelope` (1403), `_get_clip_envelope` (1460), `_clear_clip_envelope`
(1506), `_set_send_level` (1362). `value`/`points[].value` are **normalized 0..1**;
the handler denormalizes per the parameter's range and interpolates linearly
between the points we send (0.25-beat steps). Re-copy `__init__.py` into Live's
`User Remote Scripts/AbletonMCP/` and restart (see `connection.md`).

The Python client already speaks all four (`AbletonClient.set_clip_envelope`,
`get_clip_envelope`, `clear_clip_envelope`, `set_send_level`) and registers the
three writers in `MODIFYING_COMMANDS`.

## Step 2 — Curves and moves

Curve generators return `[{time, value}]` breakpoints; `points` controls density
(`points_for_smoothness(a,b,max_step)` sizes a ramp so no step exceeds a
threshold). Named **moves** bind a curve to a **writable target** — a contract
macro or whitelisted param, reusing the F5 safety surface
(`voice.macros.resolve_target`), so automation obeys the same "no blind VST
editing" rule:

| Move | Target | Curve |
|---|---|---|
| `filter_sweep` / `eq_sweep` | M1 Brightness | s-curve / linear |
| `reverb_send` / `delay_send` | M7 Space | exponential |
| `lfo_depth` | M5 Motion | s-curve |
| `volume_fade` | whitelisted `gain` | linear (→0) |

Sends and mixer volume are automated **through the macro contract / a whitelisted
gain param**, because pro's envelope handler addresses *device parameters* only.
(A dedicated mixer/send-envelope port is a possible follow-up.)

## Step 3 — Idempotent replace (clear → write → verify)

`apply_envelope` resolves the target name to its parameter index via
`get_device_parameters`, then for each envelope:

1. **`clear_clip_envelope`** — remove any existing automation (so re-applying a
   plan reproduces it rather than stacking points, spec §F6);
2. **`set_clip_envelope(points)`** — write the breakpoints;
3. **`get_clip_envelope`** — read back and diff each sample against the intended
   curve within tolerance; drift raises `EnvelopeVerificationError`.

## Step 4 — Try it

```bash
# offline plan (no Live)
python scripts/automate.py --clip-beats 32 --move filter_sweep --move reverb_send \
    --out plans/automation_plan.json

# apply to a live clip (Mac only)
python scripts/automate.py --apply-plan plans/automation_plan.json \
    --track 0 --clip 0 --device 0 --host <mac-or-live-host>
```

The live write/read/clear round-trip is the **F6 live checkpoint** — capture it
under `docs/evidence/automation-envelopes/`. Requires a template whose macros are
named per `docs/macro-map.md`.
