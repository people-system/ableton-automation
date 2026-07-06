# Feature 5 evidence — voice builder (Live-free)

Produced on the build machine, no Ableton involved. Applying a voice to a
template rack is a deferred Mac checkpoint (see below).

## What's here

Three voices built from descriptions, saved, and confirmed to reload to a
matching state (spec §F5 AC: "≥3 voices built, saved, reloaded"):

| File | Description | Moves | Unmapped |
|---|---|---|---|
| `warm_breathy_flute.json` | warm breathy flute, soft and lush, evolving | 7 | flute |
| `gritty_acid_bass.json` | gritty aggressive acid bass, dark and plucky, dry | 6 | acid, bass |
| `ambient_glass_pad.json` | bright metallic glass pad, spacious and animated, vintage, + "splorpy shimmer" | 7 | glass, splorpy, shimmer |

## How they were produced

```bash
EV=docs/evidence/voice-builder
python scripts/build_voice.py --name warm_breathy_flute \
    --desc "warm breathy flute, soft and lush, evolving" --out-dir $EV
python scripts/build_voice.py --name gritty_acid_bass \
    --desc "gritty aggressive acid bass, dark and plucky, dry" --out-dir $EV
python scripts/build_voice.py --name ambient_glass_pad \
    --desc "bright metallic glass pad, spacious and animated, vintage, with some splorpy shimmer" \
    --out-dir $EV
```

## What they demonstrate (spec §F5 acceptance)

| Property | Result |
|---|---|
| Description → inspectable plan (target/value/rationale) | ✅ every `move` has id/name/value/rationale |
| Nothing changed in plan mode | ✅ build touches no Live; only writes JSON |
| Only macros / whitelisted params targeted | ✅ all moves target contract macros M1–M8 |
| Unmapped flagged, **not** applied | ✅ `unmapped` lists e.g. `splorpy` with suggestions |
| Values normalized 0..1 | ✅ every `value` in range |
| Lexicon is a versioned data file | ✅ `src/ableton_ai/voice/descriptors.json` (v1) |
| Saved + reloaded to matching state | ✅ `Voice.matches` true on reload (checked at build) |

Note the boundary: **tone descriptors** (warm, breathy, gritty, spacious…) map
to macros; **instrument/genre nouns** (flute, bass, glass) are intentionally
flagged `unmapped` — the lexicon governs timbre, not instrument choice — each
with nearest-word suggestions.

## Deferred to the Mac (like F2/F3/F4 checkpoints)

Applying a voice — `apply_voice` writing the macros onto a template rack and
verifying by display-value + read-back — runs only where Live is:

```bash
python scripts/build_voice.py --name warm_breathy_flute \
    --desc "warm breathy flute, soft and lush, evolving" \
    --apply --track 0 --device 0 --host <mac-or-live-host>
```

Requires a template instrument rack whose macros are renamed to the contract
names (see `docs/macro-map.md`). Capture the resulting device-parameter
read-back here to close the F5 live checkpoint.
