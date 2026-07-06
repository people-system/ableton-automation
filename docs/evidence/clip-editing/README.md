# Feature 4 evidence — clip editing (Live-free)

Produced on the build machine, no Ableton involved. The live
read→edit→write→read-back round-trip is a deferred Mac checkpoint (see below).

## What's here

Three `clip_edit` plans, each built by editing the **primary clip (v1)** of the
F3 sample generation plan
(`../midi-generation/ableton_ai_20260706_126bpm_Dmin_bassline_plan.json`):

- `..._quantize_edit_plan.json` — onsets snapped to a 1/16 grid (`--grid 0.25`)
- `..._swing_edit_plan.json` — 8th-note offbeats delayed (`--amount 0.6`)
- `..._transpose_diatonic_edit_plan.json` — moved up 2 scale steps, in-key

## How they were produced

```bash
F3=docs/evidence/midi-generation/ableton_ai_20260706_126bpm_Dmin_bassline_plan.json
python scripts/edit_clip.py --from-plan $F3 --variation 0 --op quantize --grid 0.25 \
    --out-dir docs/evidence/clip-editing
python scripts/edit_clip.py --from-plan $F3 --variation 0 --op swing --amount 0.6 \
    --out-dir docs/evidence/clip-editing
python scripts/edit_clip.py --from-plan $F3 --variation 0 --op transpose-diatonic --degrees 2 \
    --out-dir docs/evidence/clip-editing
```

## What each plan demonstrates (spec §F4 acceptance)

| Property | Result |
|---|---|
| Edit is a pure IR function (no Live) | ✅ each plan built offline |
| Source clip preserved | ✅ `source_ir` retained verbatim; `source_preserved: true` |
| Write path verified (IR → wire → IR diff) | ✅ `verification.match: true` in every plan |
| Note count stable under quantize/swing/transpose | ✅ 56 → 56 notes |
| Diatonic transpose keeps 100% key conformity | ✅ 0 notes nonconforming to D minor |
| Plan records the operation + before/after IR | ✅ `op`, `source_ir`, `edited_ir` |

The `verification` block in each plan is the offline proof that the edited notes
survive the exact `add_notes_to_clip` wire shape and read back identically — so
applying on the Mac has a pre-checked round-trip.

## Deferred to the Mac (like F2's read-back and F3's apply)

Two things run only on the machine hosting Ableton Live:

1. **The remote-script port** — six pro handlers (`get_clip_notes`,
   `get_arrangement_clip_notes`, `duplicate_clip`, `set_clip_loop`, `undo`,
   `redo`) into the extended remote script. Steps in `docs/clip-editing.md`.
2. **The live round-trip** — read a real clip, edit it, write the edit to a
   fresh `[AI] ` slot, read it back and diff:

```bash
python scripts/edit_clip.py --apply --host <mac-or-live-host> \
    --track 0 --clip 0 --op quantize --grid 0.25 --key D --scale minor
```

Capture the resulting session state / screenshot here to close the F4 live
checkpoint.
