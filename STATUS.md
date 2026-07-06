# Status

_Single source of truth for what is being worked on right now._
_Keep this short. Move finished items to the Done section, then to
`docs/archive/` when this gets long._

## Now (in progress)

- [ ] **Feature 4 — Clip Editing** (`feature/clip-editing`).
      Live-independent parts built & unit-tested (pure IR edits, clip read-back
      parser, client command wrappers, edit-apply orchestration, CLI, 25 F4
      unit tests). Remaining = the **Mac checkpoints**: (a) port the six pro
      handlers into the extended remote script; (b) live read→edit→write→
      read-back round-trip (`scripts/edit_clip.py --apply …`; capture under
      `docs/evidence/clip-editing/`). Both documented in `docs/clip-editing.md`.

## Next (queued)

- [ ] Mac checkpoints (all deferred, build-here/run-Mac): F2 read-back,
      F3 apply, F4 remote-script port + clip round-trip.
- [ ] Follow-up port: `clear_clip_notes`/`remove_notes_extended` for true
      in-place clip replace (F4 currently writes edits to a fresh `[AI] ` slot).
- [ ] Feature 5 — Voice Builder (`feature/voice-builder`); produces the macro
      contract + `docs/macro-map.md`, port `batch_set_device_parameters`.
- [ ] Push all branches + `main` to the git remote (need URL from user).
- [ ] Merge chain when approved (held; do not merge yet):
      repo-audit → spec → ableton-connection → midi-generation → clip-editing
      → `main`.

## Blocked / deferred

- **F2 live read-back**, **F3 apply-to-Live**, **F4 remote-script port +
  clip round-trip** — need Ableton on the Mac; deferred to Mac setup
  (build-here/run-Mac model).
- **Template-set ownership** (Open Decision 5) — deferred to template subsystem
  (F5). Not a blocker.

## Done (recent)

- **Feature 4 (build-machine parts)**: `ableton_ai.midi.edit` (pure quantize/
  swing/humanize/transpose[chromatic+diatonic]/set-length/loop — non-mutating,
  in-scale-safe), `readback` (pro `get_clip_notes` reply → IR; lossless
  IR↔wire), `edit_apply` (read→edit→write-to-fresh-`[AI]`-slot→read-back→diff,
  source-preserved, `clip_edit` plan artifact + offline plan builder), client
  wrappers for the six F4 commands, `scripts/edit_clip.py`. 25 F4 unit tests
  pass (82 total); 3 sample edit plans under `docs/evidence/clip-editing/`;
  port guide `docs/clip-editing.md`.
- **Feature 3 (build-machine parts)**: `ableton_ai.midi` — theory/conformity +
  bar-beat, MIDI IR, GenerationSpec + structure-normalize, versioned mood/style
  lexicon, deterministic seeded generator (100% key-conformant, density-driven,
  distinct-but-related variations), density/variation-distance metrics, naming
  convention (`ableton_ai`), idempotent plan build/save/load, and a ready-to-run
  (not executed) apply step + `scripts/generate_midi.py`. 40 F3 unit tests pass;
  sample plan committed under `docs/evidence/midi-generation/`.
- **Feature 2 (build-machine parts)**: `ableton_ai.ableton_client` wrapper +
  17 unit tests; Mac smoke test; `docs/connection.md`. Fails fast (0.04s) when
  Live is down.
- **`docs/spec.md`** approved. **Feature 1 — Repo Audit** + ADR `0001`.
- Git init; scaffold on `main`; artifact dirs; `repos/` gitignored.

---

_Last updated: 2026-07-06 — F4 build parts done; remote-script port + clip round-trip deferred to Mac_
