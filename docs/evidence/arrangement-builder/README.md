# Feature 7 evidence — arrangement builder (Live-free)

Produced on the build machine, no Ableton involved. Placing clips on the
Arrangement timeline is a deferred Mac checkpoint (see below).

## What's here

- `arrangement_full_64bar_plan.json` — a `full`-structure, 64-bar arrangement
  built from four source clips (drums / bass / chords / lead).

## How it was produced

```bash
python scripts/arrange.py --bars 64 --structure full --tempo 126 \
  --track 0:0:drums --track 1:0:bass --track 2:0:chords --track 3:0:lead \
  --out docs/evidence/arrangement-builder/arrangement_full_64bar_plan.json
```

## Section layout (state dump)

| # | Cue | Bars | Density | Clips |
|---|-----|------|---------|-------|
| 1 | 01 intro | 0 → 6 | low | 2 |
| 2 | 02 build | 6 → 17 | med | 3 |
| 3 | 03 dense | 17 → 28 | high | 4 |
| 4 | 04 breakdown | 28 → 37 | low | 2 |
| 5 | 05 build2 | 37 → 46 | med | 3 |
| 6 | 06 dense2 | 46 → 58 | high | 4 |
| 7 | 07 end | 58 → 64 | low | 2 |

## What it demonstrates (spec §F7 acceptance)

| Property | Result |
|---|---|
| Section plan before any write | ✅ this JSON, no Live touched |
| Sections sum to requested length, on bar lines | ✅ 6+11+11+9+9+12+6 = 64 bars, integer boundaries |
| Boundaries land on bar lines | ✅ every `start_bar` is an integer bar |
| Named cue point per section | ✅ unique ordered cue names (`01 intro`…`07 end`) |
| Density change is present & verifiable | ✅ clip count tracks density (low 2 → high 4) |
| Plan validates against schema | ✅ `validate_plan` (contiguity, bar-math, placements-in-section) |
| Deterministic | ✅ same inputs → identical JSON |

## Deferred to the Mac (like F2–F6 checkpoints)

The pro read-back port (`get_full_arrangement`/`get_arrangement_clips`/
`play_arrangement`, + `set_back_to_arranger`) and the live placement round-trip
run only where Live is:

```bash
python scripts/arrange.py --apply-plan \
  docs/evidence/arrangement-builder/arrangement_full_64bar_plan.json \
  --host <mac-or-live-host>
```

Apply duplicates each planned Session clip onto the timeline at its bar line,
drops the named cue points, and verifies coverage via `get_arrangement_info`;
if arrangement writing fails it falls back to ordered, named Session scenes and
logs the limitation (spec §F7). Capture the read-back / a screenshot here to
close the F7 live checkpoint.
