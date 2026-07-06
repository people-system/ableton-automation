# Status

_Single source of truth for what is being worked on right now._
_Keep this short. Move finished items to the Done section, then to
`docs/archive/` when this gets long._

## Now (in progress)

- [ ] **Feature 8 — Hardware MIDI** (`feature/hardware-midi`).
      Build-machine side built & unit-tested (PC/CC MIDI encoding from the voice
      hardware block, latency math — measure/track-delay/within-tolerance,
      arm/record client ports incl. a `send_command` timeout for the 300 s
      `record_arrangement`, deferred record round-trip + patch delivery prep;
      20 F8 unit tests). `docs/hardware-midi.md`; HW voice + patch/latency report
      under `docs/evidence/hardware-midi/`. Remaining = **hardware + Mac + manual
      checkpoints**: sound/patch-change confirmation (via the M4L bridge), real
      HW record, latency measurement, and the routing template.

## Next (queued)

- [ ] Mac checkpoints (all deferred, build-here/run-Mac): F2 read-back,
      F3 apply, F4 clip round-trip, F5 voice apply, F6 envelope round-trip,
      F7 arrangement round-trip, F8 HW record/patch/latency (+ manual sound
      confirmation).
- [ ] Follow-up ports: `clear_clip_notes` (F4 in-place replace); mixer/send
      envelope handler (F6); M4L bridge for HW PC/CC delivery (F8, Decision 6).
- [ ] Feature 9 — Export Pipeline (`feature/export-pipeline`); naming/manifest/
      stem-grouping are Live-free; capture via `record_arrangement` is deferred.
- [ ] Feature 10 — Demo Workflow (`feature/demo-workflow`); chains F3→F9 via
      plan/apply; run log + package.
- [ ] Push all branches + `main` to the git remote (need URL from user).
- [ ] Merge chain when approved (held; do not merge yet):
      repo-audit → spec → … → arrangement-builder → hardware-midi → `main`.

## Blocked / deferred

- **Mac/Live checkpoints (F2–F7)** — read-back / apply / round-trips need Ableton
  on the Mac; deferred (build-here/run-Mac model).
- **F8 hardware** — needs a real synth + Mac + manual sound confirmation + the
  M4L bridge for PC/CC delivery + the routing template. The build-machine side
  (MIDI encoding, latency math, arm/record ports) is done; no unattended live
  pytest test (recording without a synth would create silent takes).
- **Template-set ownership** (Open Decision 5) — deferred to template subsystem.
  Produced/assumed by F5 (macros), F6 (automation), F8 (`[AI] HW`/`[AI] HW Rec`
  routing); the `.als` implementing them is what the F5/F6/F8 checkpoints need.

## Done (recent)

- **Feature 8 (build-machine parts)**: `ableton_ai.hardware` — `messages`
  (PC/CC MIDI encoding + `patch_messages` from a voice hardware block, 7-bit /
  channel validation), `latency` (measure ms, beats↔seconds, compensating
  track delay, within-tolerance re-test, `LatencyMeasurement`), `apply`
  (Mac-deferred: `record_hardware` arm→record→disarm→read-back, `patch_delivery`
  for the M4L bridge). Client arm/record ports + a `send_command(timeout=)`
  override for the 300 s `record_arrangement`. 20 F8 unit tests pass (173 total);
  `docs/hardware-midi.md`; HW voice + patch/latency evidence.
- **Feature 7 (build-machine parts)**: `ableton_ai.arrangement` — `sections`
  (intro/build/dense/breakdown/end types + structures; `allocate_bars` sums
  exactly on bar lines), `plan` (Section/Placement schema + validation:
  contiguity, bar-math, placement-in-section, unique cues), `build`
  (structure+clips→plan, density-driven track activation, named cue per
  section), `apply` (Mac-deferred: place→cue→read-back coverage verify, ordered
  named-scene Session-View fallback), client wrappers for the arrangement write
  suite (porter-rule command strings) + pro read-back ports. 22 F7 unit tests
  pass (153 total); `docs/arrangement.md`; 64-bar `full` arrangement under
  `docs/evidence/arrangement-builder/`.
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

_Last updated: 2026-07-06 — F8 build-machine side done; HW record/patch/latency deferred to Mac + hardware_
