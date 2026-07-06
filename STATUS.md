# Status

_Single source of truth for what is being worked on right now._
_Keep this short. Move finished items to the Done section, then to
`docs/archive/` when this gets long._

## Now (in progress)

- [ ] **Feature 5 — Voice Builder** (`feature/voice-builder`).
      Live-independent parts built & unit-tested (8-macro contract + write
      whitelist, versioned descriptor lexicon data file, Voice JSON schema +
      save/load, description→plan builder with unmapped flagging, voice-apply
      orchestration, client device-param wrappers, CLI, 23 F5 unit tests).
      Produced `docs/macro-map.md` (the macro contract) + 3 voices under
      `docs/evidence/voice-builder/`. Remaining = the **Mac checkpoint**: apply
      a voice onto a template rack, verified by display-value + read-back
      (`scripts/build_voice.py --apply …`) — needs a template whose macros are
      renamed to the contract (template ownership still deferred, Decision 5).

## Next (queued)

- [ ] Mac checkpoints (all deferred, build-here/run-Mac): F2 read-back,
      F3 apply, F4 remote-script port + clip round-trip, F5 voice apply.
- [ ] Follow-up port: `clear_clip_notes`/`remove_notes_extended` for true
      in-place clip replace (F4 currently writes edits to a fresh `[AI] ` slot).
- [ ] Feature 6 — Automation Envelopes (`feature/automation-envelopes`);
      smoke-test extended `manage_clip_automation`, then port pro's envelope
      trio + `set_send_level`; curve generators as pure functions.
- [ ] Push all branches + `main` to the git remote (need URL from user).
- [ ] Merge chain when approved (held; do not merge yet):
      repo-audit → spec → ableton-connection → midi-generation → clip-editing
      → voice-builder → `main`.

## Blocked / deferred

- **F2 read-back**, **F3 apply**, **F4 remote-script port + clip round-trip**,
  **F5 voice apply** — need Ableton on the Mac; deferred to Mac setup
  (build-here/run-Mac model).
- **Template-set ownership** (Open Decision 5) — deferred to template subsystem.
  The macro contract + `docs/macro-map.md` are produced (F5); the template that
  implements them is the only piece the F5 live checkpoint still needs.

## Done (recent)

- **Feature 5 (build-machine parts)**: `ableton_ai.voice` — `macros` (8-macro
  contract §4.6 + writable whitelist, "no blind VST editing" enforced),
  `descriptors.json` + `lexicon` (versioned descriptor→macro data, seeded from
  LivePilot device-knowledge), `voice` (Voice/Move/Unmapped/Hardware schema,
  save/load, reload-within-tolerance), `build` (description→inspectable plan,
  unmapped flagging), `apply` (Mac-deferred: normalized writes by macro name +
  display-value & read-back verify, unmapped never applied), client
  device-param wrappers (+ `batch_set_device_parameters` port), CLI. 23 F5 unit
  tests pass (105 total); `docs/macro-map.md`; 3 voices under
  `docs/evidence/voice-builder/`.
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

_Last updated: 2026-07-06 — F5 build parts done; voice apply deferred to Mac (needs template rack)_
