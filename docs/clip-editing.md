# Clip editing — remote-script port & round-trip (Feature 4)

How the F4 clip-editing layer reads, edits, and writes MIDI clips, and the
one-time **remote-script port** it needs on the Mac.

> **Build here, run on the Mac** (same model as F2/F3). The edit *logic* is pure
> Python and fully unit-tested on the build machine (`tests/unit/test_edit.py`,
> `test_readback.py`, `test_edit_apply.py`). The parts that touch Ableton — the
> handler port and the live read→edit→write→read-back round-trip — are a
> **deferred Mac checkpoint**, exactly like F2's read-back and F3's apply.

## What F4 adds

| Layer | File | Runs where |
|---|---|---|
| Pure IR edits (quantize/swing/humanize/transpose/length/loop) | `src/ableton_ai/midi/edit.py` | anywhere |
| Clip read-back parser (`get_clip_notes` reply → IR) | `src/ableton_ai/midi/readback.py` | anywhere |
| Client command wrappers | `src/ableton_ai/ableton_client.py` | anywhere (talks to Live) |
| Read→edit→write→verify orchestration | `src/ableton_ai/midi/edit_apply.py` | **Mac** |
| CLI (offline plan + Mac apply) | `scripts/edit_clip.py` | offline anywhere; `--apply` Mac |

## Step 1 — Port the pro handlers into the remote script

The reading half of the round-trip does not exist in the extended base (audit
§4, gaps 1–2, 7). Port these six handlers from **`ableton-mcp-pro`** into
**`ableton-mcp-extended`**'s remote script. Both share the identical
`if/elif command_type` dispatch inside `_handle_client`, so each port is
*append one `elif` branch + one method* (ADR-0001) — no rewrite.

For these six, the **remote-script command string equals the MCP tool name**
(no porter-rule mismatch — verified in the pro source):

| Command string | Params | Returns | Kind |
|---|---|---|---|
| `get_clip_notes` | `track_index, clip_index` | `{clip_name, length, note_count, notes:[{pitch,start_time,duration,velocity,mute}]}` | read |
| `get_arrangement_clip_notes` | `track_index, arrangement_clip_index` | same + `start_time` | read |
| `duplicate_clip` | `track_index, clip_index, target_index=-1` | `{track_name, source_index, target_index, duplicated}` | write |
| `set_clip_loop` | `track_index, clip_index, loop_start?, loop_end?, looping?` | `{looping, loop_start, loop_end, length}` | write |
| `undo` | — | `{undone: true}` | write |
| `redo` | — | `{redone: true}` | write |

**How to port** (source line numbers are `ableton-mcp-pro/AbletonMCP_Remote_Script/__init__.py`):

1. Copy the six method bodies: `_get_clip_notes` (1247), `_get_arrangement_clip_notes`
   (1281), `_duplicate_clip` (812), `_set_clip_loop` (1223), `_undo` (1530),
   `_redo` (1539) into the extended remote script class.
2. Add the matching `elif command_type == "..."` branches that read the params
   above and call them (pro dispatch: 242–249 for the two reads; 411–478 for the
   thread-dispatched writes).
3. Re-copy the edited `AbletonMCP_Remote_Script/__init__.py` into the Live
   `User Remote Scripts/AbletonMCP/` folder (see `connection.md` Step 1) and
   restart Live.

The Python client already speaks these commands
(`AbletonClient.get_clip_notes` / `duplicate_clip` / `set_clip_loop` /
`undo` / `redo`) and registers the three state-changing ones in
`MODIFYING_COMMANDS`, so once the port is in place no client change is needed.

## Step 2 — Read → edit → write → read-back

`edit_apply.apply_edit()` performs the full round-trip and returns a
`clip_edit` **plan artifact** (spec §2.2):

1. **read** the source clip via `get_clip_notes` → IR (`readback`);
2. **edit** with a pure transform from `edit.py`;
3. **write** the edited IR to a **fresh empty slot** as a new `[AI] ` clip
   (`create_clip` + `add_notes_to_clip` + `set_clip_name`);
4. **read the new clip back** and diff against the edited IR — a mismatch
   raises `VerificationError` (spec §2.3);
5. **re-read the source** and confirm it is byte-identical in IR terms
   (`source_preserved`).

### Why write to a fresh slot instead of editing in place

Extended's `add_notes_to_clip` calls `Clip.set_notes`, which **adds** notes;
neither server exposes a clear-/remove-notes handler. So an in-place rewrite
would *stack* notes. Writing the edit to a new `[AI] ` clip is therefore the
reproducible, non-destructive path (spec §2.4) — and it *is* the "duplicate
first, original preserved" contract, realised by landing the edit on new content
rather than over the user's clip. A true in-place replace is a **follow-up port**
(`clear_clip_notes` / `remove_notes_extended`); until then edits create clips.
The `duplicate_clip` primitive is ported now for the cases that want a literal
copy (and as F6/F8 groundwork).

## Step 3 — Try it

**Offline (no Live)** — edit a clip straight out of an F3 generation plan and
prove the write path is lossless:

```bash
python scripts/edit_clip.py \
  --from-plan docs/evidence/midi-generation/ableton_ai_20260706_126bpm_Dmin_bassline_plan.json \
  --variation 0 --op quantize --grid 0.25 --out-dir plans
```

**Apply to a live clip (Mac only)** — the deferred checkpoint:

```bash
python scripts/edit_clip.py --apply --host <mac-or-live-host> \
  --track 0 --clip 0 --op swing --amount 0.5 --key D --scale minor
```

Available `--op`s: `quantize` (`--grid`, `--strength`), `swing` (`--amount`,
`--subdivision`), `humanize` (`--timing`, `--velocity`, `--seed`), `transpose`
(`--semitones`), `transpose-diatonic` (`--degrees`, stays in key), `set-length`
(`--length-bars`).

## Notes

- Key/scale are not discoverable from Live, so read-back labels meta key/scale
  `"?"` unless you pass `--key/--scale` (or they come from the generation plan).
  This only labels the IR; it does not affect the note round-trip.
- The live round-trip on a real set is the **F4 live checkpoint** — capture it
  under `docs/evidence/clip-editing/` when run on the Mac, next to the offline
  plans already there.
