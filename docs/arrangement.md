# Arrangement builder — sections, port & fallback (Feature 7)

How the F7 layer plans a full arrangement and, on the Mac, writes it to the
Arrangement timeline with a Session-View fallback.

> **Build here, run on the Mac** (as with F2–F6). Section planning + validation
> are pure Python, unit-tested on the build machine
> (`tests/unit/test_arrangement_*.py`). The read-back port and the live
> placement round-trip are a **deferred Mac checkpoint**.

## Layers

| Layer | File | Runs where |
|---|---|---|
| Section templates + bar allocation | `src/ableton_ai/arrangement/sections.py` | anywhere |
| Section plan schema + validation | `src/ableton_ai/arrangement/plan.py` | anywhere |
| Planner (structure + clips → plan) | `src/ableton_ai/arrangement/build.py` | anywhere |
| Place-clips→verify orchestration + fallback | `src/ableton_ai/arrangement/apply.py` | **Mac** |
| CLI (offline plan + Mac apply) | `scripts/arrange.py` | offline; `--apply-plan` Mac |

## Write suite (extended, REUSE) — mind the porter rule

Placement uses the extended arrangement suite. The **remote-script command
string differs from the MCP tool name** (spec §2.1); the client speaks the
command strings:

| Client method | Command string | MCP tool name |
|---|---|---|
| `create_arrangement_clip` | `create_arrangement_clip` | `create_arrangement_midi_clip` |
| `duplicate_to_arrangement` | `duplicate_to_arrangement` | `duplicate_clip_to_arrangement` |
| `create_cue_point` | `create_cue_point` | `create_cue_point` |
| `get_arrangement_info` | `get_arrangement_info` | `get_arrangement_info` |

Params: `create_arrangement_clip{track_index, position, length}`;
`duplicate_to_arrangement{track_index, clip_index, destination_time}`;
`create_cue_point{time, name}` (all times in beats).

## Read-back port (from pro)

Port these for verification (mechanical `elif`-branch + method, as F4/F6):

| Command | Params | Source method (pro `__init__.py`) |
|---|---|---|
| `get_full_arrangement` | — | `_get_full_arrangement` (932) |
| `get_arrangement_clips` | `track_index` | `_get_arrangement_clips` (903) |
| `play_arrangement` | `time?` | `_play_arrangement` (1968) |
| `set_back_to_arranger` | `value` | pro dispatch (~272) |

`get_arrangement_info` (extended, native) returns `{transport, tracks:[{index,
name, arrangement_clips:[{start_time, end_time, length, ...}]}]}` — enough to
verify coverage and read section density.

## Planning

Section types (each with an intended density): **intro** (low), **build** (med),
**dense** (high), **breakdown** (low), **end** (low). Structures compose them
with bar-ratios (`loop`, `AB`, `AABA`, `basic`, `full`). `allocate_bars` splits
the requested length into whole bars that **sum exactly** and land on bar lines.
Density drives how many source tracks play in a section (intro = the leading
foundational tracks, dense = all), so the density change is visible in the plan
and later in read-back.

## Apply: place → cue → verify → (fallback)

`apply_arrangement_plan`:

1. `duplicate_to_arrangement` each planned Session clip at its section's bar line;
2. `create_cue_point` per section (named, on the bar line);
3. `set_back_to_arranger(True)` so the arrangement plays as written (needed after
   any Session-clip firing);
4. read back `get_arrangement_info` and verify **coverage** — every planned
   placement present and every section populated (exact length isn't checked
   because duplicated clips keep their *source* length; length is reported);
5. on any failure, **Session-View fallback**: create ordered, named scenes (one
   per section) and log the limitation (spec §F7).

## Try it

```bash
# offline plan (no Live)
python scripts/arrange.py --bars 32 --structure basic --tempo 126 \
    --track 0:0:drums --track 1:0:bass --track 2:0:chords --track 3:0:lead

# apply to the live set (Mac only)
python scripts/arrange.py --apply-plan plans/arrangement_plan.json --host <host>
```

The live placement round-trip is the **F7 live checkpoint** — capture the
read-back / a screenshot under `docs/evidence/arrangement-builder/`.
