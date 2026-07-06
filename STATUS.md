# Status

_Single source of truth for what is being worked on right now._
_Keep this short. Move finished items to the Done section, then to
`docs/archive/` when this gets long._

## Now (in progress)

- [ ] **Feature 6 — Automation Envelopes** (`feature/automation-envelopes`).
      Live-independent parts built & unit-tested (pure curve generators —
      linear/exp/s-curve/stepped/LFO with density control; envelope schema +
      `automation` plan; named musical moves reusing the F5 writable surface;
      clear→write→verify apply orchestration; client wrappers for the four
      ported handlers; CLI; 26 F6 unit tests). `docs/automation.md`; evidence
      plan covering all six target types under
      `docs/evidence/automation-envelopes/`. Remaining = the **Mac checkpoint**:
      port the envelope handlers + live write/read/clear round-trip
      (`scripts/automate.py --apply-plan …`).

## Next (queued)

- [ ] Mac checkpoints (all deferred, build-here/run-Mac): F2 read-back,
      F3 apply, F4 remote-script port + clip round-trip, F5 voice apply,
      F6 envelope port + envelope round-trip.
- [ ] Follow-up ports: `clear_clip_notes` (F4 in-place replace); mixer/send
      envelope handler (F6 automates sends/volume via the macro contract for now).
- [ ] Feature 7 — Arrangement Builder (`feature/arrangement-builder`); section
      plan → arrangement placement; port `get_full_arrangement`/
      `get_arrangement_clips`/`play_arrangement` for read-back.
- [ ] Push all branches + `main` to the git remote (need URL from user).
- [ ] Merge chain when approved (held; do not merge yet):
      repo-audit → spec → ableton-connection → midi-generation → clip-editing
      → voice-builder → automation-envelopes → `main`.

## Blocked / deferred

- **F2 read-back**, **F3 apply**, **F4 remote-script port + clip round-trip**,
  **F5 voice apply**, **F6 envelope port + round-trip** — need Ableton on the
  Mac; deferred to Mac setup (build-here/run-Mac model).
- **Template-set ownership** (Open Decision 5) — deferred to template subsystem.
  The macro contract + `docs/macro-map.md` are produced (F5) and reused by F6;
  the template that implements them is what the F5/F6 live checkpoints still need.

## Done (recent)

- **Feature 6 (build-machine parts)**: `ableton_ai.automation` — `curves` (pure
  linear/exponential/s-curve/stepped/LFO generators, breakpoint-density control,
  monotonic-where-intended), `envelope` (target=macro/whitelisted-param,
  Envelope schema + `automation` plan), `moves` (named filter_sweep/eq_sweep/
  reverb_send/delay_send/lfo_depth/volume_fade, seeded from LivePilot
  automation-as-music), `apply` (Mac-deferred: idempotent clear→write→read-back
  verify), client wrappers for the four ported handlers (`set/get/clear_clip_
  envelope`, `set_send_level`). 26 F6 unit tests pass (131 total);
  `docs/automation.md` (incl. the `manage_clip_automation` skip, Decision 2);
  6-target evidence plan under `docs/evidence/automation-envelopes/`.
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

_Last updated: 2026-07-06 — F6 build parts done; envelope port + round-trip deferred to Mac_
