# Feature 3 evidence — MIDI generation (Live-free)

Produced on the build machine, no Ableton involved. The apply-to-Live step is a
deferred Mac checkpoint (see below).

## What's here

- `ableton_ai_20260706_126bpm_Dmin_bassline_plan.json` — a generation plan built
  from the spec's own scenario prompt:
  *"moody minimal techno bassline, D minor, 126 bpm, medium density, 8 bars,
  3 variations."*

## How it was produced

```bash
python scripts/generate_midi.py \
  --key D --scale minor --tempo 126 \
  --style "minimal techno" --mood moody --density med \
  --length-bars 8 --structure loop --variations 3 \
  --descriptor bassline --date 20260706 \
  --prompt "moody minimal techno bassline, D minor, 126 bpm, medium density, 8 bars, 3 variations" \
  --out-dir docs/evidence/midi-generation
```

## What it demonstrates (spec §F3 acceptance)

| Property | Result |
|---|---|
| Plan on disk before any clip | ✅ this JSON, no Live touched |
| primary + N variations | ✅ 4 clips (primary + 3) |
| Naming convention on every clip | ✅ `ableton_ai_20260706_126bpm_Dmin_bassline_v1..v4` |
| `[AI] ` track prefix (non-destructive) | ✅ `[AI] ableton_ai_20260706_126bpm_Dmin_bassline` |
| 100% key/scale conformity | ✅ all pitches in D natural minor |
| Density is measurable | ✅ 7 onsets/bar (med); 56 notes = 7 × 8 bars |
| Variations distinct but related | ✅ min pairwise distance 0.83; shared key/tempo/length |
| Clip length exact | ✅ 32 beats (8 bars × 4/4) |
| Idempotent | ✅ rebuilding from the same spec yields identical JSON |

## Deferred to the Mac (like F2's read-back)

Applying this plan to Live — `create_midi_track → create_clip →
add_notes_to_clip → set_clip_name` via `ableton_ai.midi.apply` — is written and
integration-tested but **not executed on the build machine**. On the Mac:

```bash
python scripts/generate_midi.py \
  --apply-plan docs/evidence/midi-generation/ableton_ai_20260706_126bpm_Dmin_bassline_plan.json \
  --host <mac-or-live-host>
```

Capture the resulting session state / screenshot here to close the F3 live
checkpoint. (Full per-clip overwrite idempotency arrives with the F4 clip-note
tools; until then, apply onto a fresh set is the reproducible path.)
