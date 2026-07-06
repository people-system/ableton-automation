# Feature 8 evidence — hardware MIDI (build-machine side)

Produced on the build machine, no Ableton or synth involved. F8 is mostly a
hardware/manual checkpoint; what's provable here is the MIDI encoding and the
latency math.

## What's here

- `hw_warm_lead.json` — a voice with a `hardware` block (program change 12 +
  two CCs), built from a description and extended with hardware fields.
- `hw_warm_lead_patch_report.json` — the exact patch-select MIDI the M4L bridge
  would send, plus a worked latency example.

## How it was produced

```bash
# voice with a hardware block
python - <<'PY'
from ableton_ai.voice import build
from ableton_ai.voice.voice import Hardware, save_voice
v = build.build_voice('hw_warm_lead', 'warm gritty analog lead, bright and moving')
v.hardware = Hardware(program_change=12, cc=[{'num':74,'value':40},{'num':71,'value':90}])
save_voice(v, out_dir='docs/evidence/hardware-midi')
PY

# patch-select messages + latency from measured onsets
python scripts/hardware_patch.py --from-voice docs/evidence/hardware-midi/hw_warm_lead.json \
    --channel 1 --midi-onset 1.000 --audio-onset 1.012 --tempo 126 \
    --out docs/evidence/hardware-midi/hw_warm_lead_patch_report.json
```

## What it demonstrates (spec §F8 acceptance)

| Property | Result |
|---|---|
| PC + CC from voice JSON | ✅ 3 messages: `PC 12`, `CC 74=40`, `CC 71=90` (ch 1) |
| Correct MIDI encoding | ✅ bytes `C0 0C`, `B0 4A 28`, `B0 47 5A` |
| Latency measured → track delay | ✅ +12.0 ms → track delay −12.0 ms |
| Re-test within tolerance | ✅ `within_tolerance` (unit-tested, ±5 ms) |
| Arm/record/disarm scriptable + read-back | ✅ `record_hardware` (unit-tested via fake) |

## Deferred to the Mac + hardware (manual checkpoints, spec §8)

- **Sound / patch-change confirmation** — a human confirms the synth responded
  to the PC/CC above (delivered via the M4L bridge, Decision 6).
- **Real HW record + latency measurement** — arm the `[AI] HW Rec` track, record
  the `[AI] HW` part, read the audio onset off the take:

```bash
python scripts/hardware_patch.py --record --audio-track 2 --scene 0:16 --host <host>
```

Routing (`[AI] HW` MIDI → synth, synth audio → `[AI] HW Rec`) is baked into the
template (Decision 3; template ownership still deferred). Capture the confirmed
sound + recorded take here to close the F8 live checkpoint.
