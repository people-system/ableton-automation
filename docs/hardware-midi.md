# Hardware MIDI — routing, patch, record & latency (Feature 8)

How the F8 layer drives an external synth: patch-select from the voice JSON,
recording its audio back, and measuring latency. F8 is **mostly a hardware/Mac
checkpoint**; the build-machine side is the MIDI encoding, the latency math, and
the arm/record ports.

> **Build here, run on the Mac (with the synth wired up).** The MIDI encoding and
> latency arithmetic are pure Python, unit-tested on the build machine
> (`tests/unit/test_hardware_*.py`). Routing, the actual sound / patch change,
> the HW record, and the latency *measurement* are Mac + hardware + manual
> checkpoints.

## Routing — baked into the template (Decision 3)

Neither server exposes track input/output routing (audit §4 gap 8), so for v1
routing lives in the **committed template `.als`**, not in script:

- **`[AI] HW`** — a MIDI track whose output goes to the synth's MIDI input
  (channel per the voice; default 1).
- **`[AI] HW Rec`** — an audio track whose input is the synth's audio return,
  monitor **Off**, armed only during capture.

One-time setup (external MIDI/audio interface, channel, monitoring) is documented
with the template; LOM routing handlers are deferred to v2. **Template ownership
is still deferred** (Decision 5), so the `.als` itself is not committed yet — the
track names + routing contract above are what F8 code assumes.

## Patch select — PC + CC from the voice JSON (§4.3)

A voice's `hardware` block carries `program_change`, `cc[]`, and
`latency_offset_ms`. `hardware.messages.patch_messages()` encodes it into ordered
MIDI messages — **program change first, then each CC** — that select the sound
before the part plays:

```
PC 12  on ch1 -> bytes C0 0C
CC 74=40      -> bytes B0 4A 28
CC 71=90      -> bytes B0 47 5A
```

**Delivery** is via a thin **M4L bridge** (Decision 6 — the remote script has no
raw-MIDI-send command). `hardware.apply.patch_delivery()` returns exactly what the
bridge sends. The synth actually changing patch/making sound is a **manual
confirmation checkpoint** (spec §8), recorded in evidence.

## Record the hardware — scriptable (ports from pro)

Port `set_track_arm`, `set_record_mode`, `set_arrangement_overdub`,
`record_arrangement` from pro (source methods in
`ableton-mcp-pro/AbletonMCP_Remote_Script/__init__.py`: 1344 / 717 / 728 / 993).
`record_arrangement` is long-running — the remote script bounds it at 300 s, so
the client waits `RECORD_TIMEOUT` (310 s).

`hardware.apply.record_hardware()` runs the scriptable round-trip:

```
set_track_arm([AI] HW Rec, True)  →  set_record_mode(True)
  →  record_arrangement([{scene_index, bars}])   # fires the [AI] HW part
  →  set_record_mode(False)  →  set_track_arm(..., False)   # always disarms
  →  get_arrangement_clips([AI] HW Rec)          # verify a take was captured
```

## Latency — measure, store, re-test (§F8)

With MIDI onset and recorded-audio onset (both from the Mac), `hardware.latency`
computes the offset:

- `measure_latency_ms(midi_s, audio_s)` — +ms means audio arrived late;
- `compensating_track_delay_ms()` — the negative, applied as the HW audio track's
  **track delay** so future takes line up;
- store it in the voice's `hardware.latency_offset_ms`;
- `within_tolerance(remeasured, stored, tol_ms=5)` — the re-test.

## Try it

```bash
# inspect the patch-select messages (offline)
python scripts/hardware_patch.py --pc 12 --cc 74:40 --cc 71:90 --channel 1

# compute the track delay from measured onsets (offline)
python scripts/hardware_patch.py --midi-onset 1.000 --audio-onset 1.012 --tempo 126

# record the HW audio (Mac only, synth wired up)
python scripts/hardware_patch.py --record --audio-track 2 --scene 0:16 --host <host>
```

## Manual checkpoints (spec §8)

1. **Sound confirmation** — a human confirms the synth made sound / changed patch.
2. **Latency measurement** — reading the two onsets off the recorded take.

Everything else (arm/record/disarm/read-back, message encoding, latency math) is
scripted. Capture the confirmations + a recorded take under
`docs/evidence/hardware-midi/` to close the F8 live checkpoint.
