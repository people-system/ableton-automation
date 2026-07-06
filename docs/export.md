# Export pipeline — layout, manifest & capture (Feature 9)

How the F9 layer turns a finished arrangement into named stem + mix files with an
automatic manifest, and the record-based capture it uses on the Mac.

> **Build here, run on the Mac** (as with F2–F8). Folder layout, naming,
> versioning, stem grouping, and the manifest are pure Python, unit-tested on the
> build machine against real WAVs (stdlib `wave`). Audio **capture** is
> record/resample-based and deferred to the Mac.

## Hard constraint (Decision 4)

Live's **Export Audio dialog is not LOM-scriptable**. v1 captures audio by
**record/resample** via the ported `record_arrangement`; any remaining
File→Export step is a documented **manual checkpoint** (spec §8), not silently
assumed.

## Layers

| Layer | File | Runs where |
|---|---|---|
| Stem grouping (from arrangement tracks) | `src/ableton_ai/export/grouping.py` | anywhere |
| Folder layout + naming + versioning | `src/ableton_ai/export/layout.py` | anywhere |
| Export plan schema | `src/ableton_ai/export/plan.py` | anywhere |
| Manifest from WAVs (stdlib `wave`) | `src/ableton_ai/export/manifest.py` | anywhere |
| Capture + finalize | `src/ableton_ai/export/apply.py` | prepare/manifest anywhere; capture **Mac** |
| CLI | `scripts/export.py` | offline; `--capture` Mac |

## Folder tree + names (100% predictable from the plan)

```
exports/{project}/{yyyymmdd}/
  stems/{project}_{yyyymmdd}_{bpm}bpm_{key}_{group}_v{n}.wav
  mix/{project}_{yyyymmdd}_{bpm}bpm_{key}_mix_v{n}.wav
  manifest.json
```

Names use the project convention (`ableton_ai.naming`, spec §4.5) with the stem
group (`drums`/`bass`/`harmony`/`melody`/`fx`) or `mix` as the descriptor.
Everything is regex-checkable and unit-tested.

## Stem grouping — no new musical judgment

Groups come from the tracks the **arrangement** already uses
(`tracks_from_arrangement` reads the F7 plan's placement roles). `group_for`
maps a track name to one of the five groups by keyword; anything unmatched falls
to `fx`, so no track is dropped.

## Versioning — overwrites are impossible

`next_version` returns max-existing + 1 for a descriptor in a directory, so a
re-run yields `v{n+1}`. `ensure_no_overwrite` / `prepare_run` raise `FileExists`
before writing over any prior file (spec §F9 AC).

## Manifest — automatic, content-addressed

`manifest.py` reads each WAV (stdlib `wave`) for **duration, sample rate, bit
depth, channels, peak** (so `non_silent = peak > floor` is checkable) and a
**sha256** of the bytes. `duration_within` checks a render is within ±1 bar of
the planned length. `write_run_manifest` fails loudly on a missing or silent
file.

## Capture on the Mac

`capture_via_record`:

1. `prepare_run` — create `stems/` + `mix/`, assert no collisions;
2. `record_arrangement(sections)` — the record pass over the arrangement;
3. render each planned stem/mix to its file (solo group → resample / Export
   Audio) — the **manual/record checkpoint** (Decision 4);
4. `write_run_manifest` — build `manifest.json` from the rendered files.

## Try it

```bash
# build an export plan from an arrangement plan (offline)
python scripts/export.py --from-arrangement plans/arrangement_plan.json \
    --key Dmin --bpm 126 --date 20260706 --out plans/export_plan.json

# after the files are rendered, build the manifest (offline)
python scripts/export.py --manifest plans/export_plan.json

# trigger the record pass on the Mac
python scripts/export.py --capture plans/export_plan.json --scene 0:64 --host <host>
```

The record pass + render is the **F9 live checkpoint** — capture the resulting
tree + manifest under `docs/evidence/export-pipeline/`.
