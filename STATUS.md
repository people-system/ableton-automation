# Status

_Single source of truth for what is being worked on right now._
_Keep this short. Move finished items to the Done section, then to
`docs/archive/` when this gets long._

## Now (in progress)

- [x] **The entire build-machine side (F1–F10) is complete.** Every feature's
      Live-independent layer is built, unit-tested (**206 unit tests pass**), and
      documented, with committed evidence. What remains for each feature is its
      **Mac/Live checkpoint** (apply + read-back) and the manual/hardware
      checkpoints — all deferred to the build-here/run-Mac handoff.
- [ ] **Feature 10 — Demo Workflow** (`feature/demo-workflow`) closed out the
      build-machine side: `ableton_ai.workflow` (produce request schema +
      orchestrator chaining F3→F9 via each feature's plan/apply builder — no
      reimplementation — with run log, clean-halt on failure, byte-identical
      reproducible replay, Mac-deferred `apply_run`); plugin package under
      `plugins/producer/` (`plugin.json`, `/produce` command, `ableton-engineer`
      agent, `produce` skill); `scripts/produce.py`. `docs/workflow.md`; a full
      committed run under `docs/evidence/demo-workflow/`. 10 F10 unit tests.
      Remaining = the **Mac checkpoint**: `--apply-run` + audio render.

## Next (queued)

- [ ] **Mac/Live checkpoints** (all deferred, build-here/run-Mac): F2 read-back,
      F3 apply, F4 remote-script port + clip round-trip, F5 voice apply,
      F6 envelope port + round-trip, F7 read-back port + arrangement round-trip,
      F8 HW record/patch/latency (+ manual sound confirmation + routing template),
      F9 record-capture + render, F10 `--apply-run` end-to-end.
- [ ] Follow-up ports: `clear_clip_notes` (F4 in-place replace); mixer/send
      envelope handler (F6); M4L bridge for HW PC/CC delivery (F8, Decision 6).
- [ ] Push all branches + `main` to the git remote (need URL from user).
- [ ] Merge chain when approved (held; do not merge yet):
      repo-audit → spec → ableton-connection → midi-generation → clip-editing →
      voice-builder → automation-envelopes → arrangement-builder → hardware-midi
      → export-pipeline → demo-workflow → `main`.

## Blocked / deferred

- **Mac/Live checkpoints (F2–F7, F9)** — read-back / apply / round-trips / audio
  capture need Ableton on the Mac; deferred (build-here/run-Mac model).
- **F8 hardware** — needs a real synth + Mac + manual sound confirmation + the
  M4L bridge for PC/CC delivery + the routing template. Build-machine side done;
  no unattended live pytest test (recording without a synth would be silent).
- **F9 capture** — Export Audio isn't LOM-scriptable (Decision 4); capture is
  record/resample + a manual render checkpoint. Layout/manifest/versioning are
  done and fully tested against real WAVs; only the audio render is deferred.
- **Template-set ownership** (Open Decision 5) — deferred to template subsystem.
  Produced/assumed by F5 (macros), F6 (automation), F8 (`[AI] HW`/`[AI] HW Rec`
  routing); the `.als` implementing them is what the F5/F6/F8 checkpoints need.

## Done (recent)

- **Feature 10 (build-machine parts)**: `ableton_ai.workflow` — `request`
  (ProduceRequest: F3 core + optional voice/automation/arrangement/hardware_midi/
  export, validated), `produce` (orchestrator chaining each feature's plan
  builder → per-stage artifacts + run log under `plans/runs/`; clean-halt on
  failure with the failing step named; byte-identical reproducible `replay`;
  Mac-deferred `apply_run` dispatching to feature applies). Plugin package
  `plugins/producer/` (plugin.json + `/produce` command + `ableton-engineer`
  agent + `produce` skill); `scripts/produce.py`. 10 F10 unit tests (206 total);
  `docs/workflow.md`; a full committed run under `docs/evidence/demo-workflow/`.
- **Feature 9 (build-machine parts)**: `ableton_ai.export` — `grouping` (tracks→
  drums/bass/harmony/melody/fx, nothing dropped), `layout` (predictable tree +
  convention names + `next_version`/`ensure_no_overwrite`), `plan` (`export`
  plan from an arrangement, versioned), `manifest` (stdlib `wave`: duration/SR/
  bit-depth/channels/peak/non-silence/sha256; ±1-bar duration check), `apply`
  (Mac-deferred capture via `record_arrangement` + runnable prepare/finalize).
  23 F9 unit tests pass (196 total); `docs/export.md`; export plan + manifest
  (from real rendered WAVs) under `docs/evidence/export-pipeline/`. Audio
  binaries git-ignored.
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

_Last updated: 2026-07-06 — F1–F10 build-machine side COMPLETE (206 unit tests); all Live/Mac + manual checkpoints deferred to the run-on-Mac handoff_
