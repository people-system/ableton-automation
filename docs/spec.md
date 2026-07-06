# ableton-automation — v1 Specification

- **Status:** approved (2026-07-06) — reviewer decisions folded in, see §12
- **Date:** 2026-07-06
- **Branch:** `feature/spec` (stacked on `feature/repo-audit`)
- **Source of truth:** `docs/repo-audit.md` (capabilities, ports, gaps, decisions).
  This spec must not contradict the audit; where it did, the audit wins and this
  doc was corrected.

> **Approved.** Reviewer decisions are recorded in §12. Feature 2 may proceed,
> gated on one condition: **confirm the Ableton MCP connection + read-back works
> without modifying any user content** before building past that point.

---

## 1. Purpose & scope

Turn a natural-language production request into finished, exported audio through
a deterministic, auditable pipeline driven by Claude Code + one Ableton MCP
server.

**v1 pipeline (scope lock):**
`text prompt → structured MIDI → Ableton clip(s) → software/hardware synth voice
→ automation → arrangement → recorded/exported track`

**Out of scope for v1:** mastering, vocal processing, multi-song project
management, real-time performance control, training custom models.

**Non-goals that shape design:** we do not let free-form model output write
directly to Live; we do not use Live features that the Live Object Model (LOM)
cannot script (notably the Export Audio dialog — see §7 F9); we do not copy
GPL-licensed code (see §3).

---

## 2. Architecture

### 2.1 Single MCP server (ADR-0001)
- **Base:** `ableton-mcp-extended` — sole Control Surface, sole MCP server, one
  TCP socket on **port 9877**. 46 tools confirmed (audit §3).
- **Ports:** the missing handlers are ported from `ableton-mcp-pro` into
  extended's remote-script dispatch. Both remote scripts use the identical
  `if/elif command_type` chain inside `_handle_client`, so each port is
  "append one `elif` branch + one method", not a rewrite.
- **Porter rule:** the remote-script *command string* differs from the MCP *tool
  name* (e.g. tool `create_arrangement_midi_clip` ↔ command
  `create_arrangement_clip`). Match the command string when porting.
- **Not** running two servers side by side. **Not** using the UDP hybrid server
  in v1 (TCP is sufficient; UDP noted as a future latency option).

### 2.2 Plan → Apply separation (mandatory, every feature)
Every write to Live is preceded by a **plan JSON** saved under `plans/`. A
separate **apply** step reads the plan and performs the writes. This makes every
feature testable without Live (unit tier operates on plans/IR) and auditable with
Live (integration tier applies + reads back).

```
prompt ──▶ [generate] ──▶ plan.json (on disk) ──▶ [apply] ──▶ Live ──▶ [read-back] ──▶ diff vs plan
```

### 2.3 Verification pattern (mandatory)
After any write, **read the same object back through the MCP and diff against the
plan.** If a thing cannot be read back, the read capability is built *before* the
write feature is considered done. (This is why F4 ports `get_clip_notes` first,
F6 ports the envelope trio, F7 ports arrangement read-back.)

### 2.4 Non-destructive guarantees
- AI-created tracks/clips are prefixed **`[AI] `**.
- User content is never deleted or overwritten without explicit confirmation.
- Variations of user clips **duplicate first**; in-place edits happen only on
  `[AI] ` clips or with explicit confirmation.
- `undo`/`redo` (ported) available as a safety net.

### 2.5 Test tiers
- `tests/unit/` — pure Python, no Ableton. Validators, curve/IR functions,
  bar/beat math, naming regex, schema validation.
- `tests/integration/` — requires a running Live set. Apply + read-back diffs.
- `docs/evidence/<feature>/` — per-feature demo proof (screenshots, exported
  audio, session/arrangement state dumps).

---

## 3. Licensing constraints

Seven reference repos are MIT (safe to adapt with attribution). **producer-pal is
GPL-3.0** — used for install-doc *style* only; **no code is copied or derived**
from it. This constraint is load-bearing and must survive into implementation.

---

## 4. Data contracts

These are the versioned interfaces every feature shares. All generation/editing
operates on these; only the apply step touches Live.

### 4.1 MIDI Intermediate Representation (IR)
```jsonc
{
  "meta": { "key": "D", "scale": "minor", "bpm": 126,
            "length_bars": 8, "time_sig": [4, 4] },
  "notes": [
    { "pitch": 62, "start_beats": 0.0, "duration_beats": 0.5,
      "velocity": 100, "mute": false }
    // ...
  ]
}
```
- `start_beats`/`duration_beats` are in beats (float). Bar↔beat conversion uses
  extended's `bar_to_beat`/`beat_to_bar` (unit-tested; mirror
  `test_bar_beat_conversion.py`).
- Optional human-readable rendering for logs/plans via AbletonBridge's grid
  notation (`parse_drum_grid`/`parse_melodic_grid`, `steps_per_beat`) — adapt,
  don't hard-depend.

### 4.2 Plan JSON (all plan kinds share this envelope)
```jsonc
{
  "plan_kind": "generation | clip_edit | voice | automation | arrangement | export",
  "spec_version": 1,
  "created_for": "human-readable request text",
  "targets": [ /* ordered moves; shape depends on plan_kind */ ],
  "naming": { /* fields feeding the naming convention, §4.5 */ }
}
```
- Plans are **idempotent**: re-applying the same plan reproduces the same result
  (clips reproduced, envelopes cleared+rewritten not stacked).
- Plans are the unit of reproducibility for the F10 demo (replay from `plans/`).
- The `clip_edit` kind (F4) carries `source`/`dest`/`op`/`source_ir`/`edited_ir`
  + a `verification` diff in place of `targets`/`naming` — it edits an existing
  clip rather than composing new targets.

### 4.3 Voice JSON (F5, with F8 hardware fields declared now)
```jsonc
{
  "voice_name": "warm_breathy_flute",
  "spec_version": 1,
  "moves": [
    { "target": "macro", "id": "M2", "name": "Texture",
      "value": 0.72, "rationale": "breathy → texture up" }
    // target ∈ { macro, device_param } for software
  ],
  "hardware": {                    // optional; implemented in F8
    "program_change": 12,
    "cc": [ { "num": 74, "value": 40 } ],
    "latency_offset_ms": null      // measured & filled in F8
  },
  "unmapped": [ /* items flagged "needs mapping" + suggestion; not applied */ ]
}
```
- Software writes use **normalized values** with **display-value verification**
  (the write's `display_value` must match the plan's intent).
- Only **macros** and **whitelisted device parameters** are writable — never
  blind VST editing. Whitelist enforcement is unit-tested.

### 4.4 Descriptor lexicon (versioned data file, not prompt-buried)
`word → technique → target(macro/param/value)`. Seeded from LivePilot
`device-knowledge/*`. Same lookup-table pattern used by F3 mood/style mapping.

### 4.5 Naming convention (from Feature 3 onward)
`{project}_{yyyymmdd}_{bpm}bpm_{key}_{descriptor}_v{n}`
- **`{project}` = `ableton_ai`** (fixed v1 token). Example:
  `ableton_ai_20260706_126bpm_Dmin_bassline_v1`.
- Applied to clips, tracks (where sensible), and export files.
- Regex-checkable; unit-tested. Enforced at export prep (F9) with a logged diff.

### 4.6 Macro contract (F5, `docs/macro-map.md`)
Template instrument racks expose 8 macros with fixed meaning:
`M1 Brightness/Cutoff · M2 Texture · M3 Attack · M4 Release · M5 Motion/LFO depth
· M6 Drive · M7 Space send · M8 Character`. Automation (F6) targets these by name.

---

## 5. MCP tool inventory

### 5.1 Available now (extended base — REUSE)
Session/transport/track/device/browser/arrangement tools incl.:
`get_session_info`, `get_track_info`, `get_device_parameters`,
`create_midi_track`, `create_clip`, `add_notes_to_clip`, `set_clip_name`,
`set_track_name`, `set_tempo`, `fire_clip`, `start/stop_playback`,
`set_device_parameter`, `load_instrument_or_effect`, `get_browser_tree`,
`bar_to_beat`/`beat_to_bar`, `normalize_param`/`denormalize_param`, and the full
arrangement suite (`create_arrangement_midi_clip`, `duplicate_clip_to_arrangement`,
`set_arrangement_clip_property`, cue-point CRUD, `set_arrangement_loop`,
`get_arrangement_info`).

### 5.2 To port from pro (ADAPT/PORT) — by feature
| Handler(s) | Ported in |
|---|---|
| `get_clip_notes`, `get_arrangement_clip_notes`, `duplicate_clip`, `set_clip_loop` | F4 |
| `set_clip_envelope`, `get_clip_envelope`, `clear_clip_envelope`, `set_send_level` | F6 |
| `set_track_arm`, `set_record_mode`, `record_arrangement`, `set_arrangement_overdub` | F8 / F9 |
| `batch_set_device_parameters` | F5 |
| `get_full_arrangement`, `get_arrangement_clips`, `play_arrangement` | F7 |
| `undo`, `redo` | F4 (first port batch), used everywhere |

### 5.3 Known gaps with no port
- **Track input/output routing** — absent in both servers. v1: bake HW routing
  into the template `.als` (§10, Decision 3). LOM routing handlers deferred to v2.
- **`manage_clip_automation`** exists in extended but is **self-flagged broken**
  (`README.md:54`). Do not use; use pro's envelope trio (F6, Decision 2).
- **Export Audio dialog** — not LOM-scriptable. v1 uses record-based capture
  (F9, Decision 4).
- **No clear-/remove-notes handler** in either server (`add_notes_to_clip` uses
  `Clip.set_notes`, which *adds*). F4 therefore writes edits to a fresh `[AI] `
  slot (non-destructive by construction) rather than rewriting in place; a
  `clear_clip_notes` port is the follow-up for true in-place replace. See
  `docs/clip-editing.md`.

---

## 6. Directory & artifact layout
```
plans/            generation/voice/automation/arrangement/export plans
plans/runs/       F10 run logs (per-step plan ref + verification + timing)
voices/           reusable voice JSON
generated/        MIDI IR intermediates
exports/{project}/{yyyymmdd}/{stems,mix}/  + manifest.json
docs/             spec.md, repo-audit.md, macro-map.md, connection.md, decisions/, evidence/
src/              source · tests/unit · tests/integration
repos/            reference repos (git-ignored, pinned in audit)
```

---

## 7. Feature specifications (F2–F10)

Each feature = one branch `feature/<name>`, merged to `main` only after its
Acceptance Criteria (AC) pass. F1 (repo audit) is complete on `feature/repo-audit`.

### F2 — Ableton Connection · `feature/ableton-connection`
- **Goal:** reliably read the live session before any write is allowed.
- **Behavior:** `get_session_info` returns tempo/time-sig/track count matching
  Live; `get_track_info` enumerates tracks (name/type/clip slots/devices);
  `get_device_parameters` lists a device's params; transport start/stop reflects
  in playing state; **Live-closed / remote-script-not-loaded → clear actionable
  error within 5 s, no hang, no silent retry loop.**
- **Build:** thin client wrapper owning timeout + error-shape so all later
  features inherit it. Use extended unmodified.
- **Borrow:** extended (server + remote script + `INSTALLATION.md`);
  producer-pal install-doc *style* for `docs/connection.md`; AbletonBridge
  `tests/test_connections.py` patterns.
- **AC:** smoke test / `/connect-check` prints tempo, time-sig, track+device
  list, transport state · failure gives one-line diagnosis → fix ·
  `docs/connection.md` records install/port/troubleshooting as performed here.

### F3 — MIDI Generation · `feature/midi-generation`
- **Goal:** prompt → validated MIDI plan → clips. Claude is the generator; code
  owns schema + validator + IR + apply.
- **Prompt schema:** key, scale, tempo, mood, style, density(low/med/high),
  length_bars, structure, variation_count.
- **Structure vocab:** `loop`, `AB`, `AABA`, `motif+development`; anything else
  parses to nearest and says so.
- **Behavior:** plan JSON (parsed spec + one IR per variation + primary) saved
  before any clip; N clips on an `[AI] ` MIDI track, names encode the convention;
  100% key/scale conformity or listed exceptions with reason; density is
  measurable (onsets/bar); variations distinct-but-related; clip+loop length
  exact (8 bars @4/4 = 32 beats).
- **Build:** key/scale validator, density metric, variation-distance — pure
  Python, unit-tested, no Ableton. Idempotent apply via `create_midi_track` +
  `create_clip` + `add_notes_to_clip` + `set_clip_name`. Mood/style → concrete
  decisions via versioned lookup table.
- **Borrow:** ableton-skills `groove-builder`, `chord-pro`; extended
  `ableton-songwriter/references/song-recipes.md` + `intake-mcq.md`;
  producer-plugin `midi-lab` (+ `max-for-live/write_midi.js` as alt write path);
  AbletonBridge `grid_notation.py`.
- **AC:** validators unit-tested without Ableton · plan on disk before clips ·
  idempotent apply · bar/beat math tested.

### F4 — Clip Editing · `feature/clip-editing`
- **First deliverable:** port `get_clip_notes` (+ `get_arrangement_clip_notes`,
  `duplicate_clip`, `set_clip_loop`, `undo`/`redo`) from pro into extended's
  dispatch. Without clip-note reading the round-trip cannot be verified.
- **Behavior:** read clip → IR (notes/timings/velocities/length/loop) matches;
  humanize + swing + quantize + transpose + length/loop as **pure IR functions**;
  write-back verified by re-read; user-clip variations duplicate first, original
  byte-identical in IR terms afterward.
- **Borrow:** pro handlers above; ableton-skills `midi-cleanup`; AbletonBridge
  `grid_notation.py`, `validation.py`.
- **AC:** read→edit→write→read round-trip passes on a live set · IR ops
  unit-tested · original-preservation check on user clips.

### F5 — Voice Builder · `feature/voice-builder`
- **Depends on:** `docs/macro-map.md` + a template set implementing the macro
  contract (§4.6). Template ownership is **deferred** (Decision 5) but the macro
  contract + macro-map doc are produced here.
- **Behavior:** description → inspectable plan (target/value/rationale per move),
  nothing changed in plan mode; apply writes **only** macros + whitelisted params,
  verified by `get_device_parameters` diff + display-value match; unmapped
  requests flagged "needs mapping" and not applied; voices saved to `voices/` and
  reloadable to matching state within tolerance.
- **Build:** whitelist enforcement unit-tested; batch writes via ported
  `batch_set_device_parameters`; extend extended's `plugin_aliases.py` (don't
  duplicate); descriptor lexicon (§4.4) as versioned data.
- **Borrow:** LivePilot `device-knowledge/*` + device-load URI grammar;
  ableton-skills `sound-designer`; producer-plugin `sound-design`; pro
  `batch_set_device_parameters`; AbletonBridge chain-inspection/snapshot ideas.
- **AC:** macro-map defines the contract · normalized writes w/ display-value
  verify · whitelist unit-tested · lexicon is a data file · ≥3 voices built,
  saved, reloaded as evidence.

### F6 — Automation Envelopes · `feature/automation-envelopes`
- **First task:** smoke-test extended's `manage_clip_automation`; expected
  outcome is porting pro's `set/get/clear_clip_envelope` (+ `set_send_level`).
- **Behavior:** curve generators (linear, exponential, s-curve, stepped,
  LFO-shaped) as **pure functions**, unit-tested, configurable breakpoint
  density; write filter sweep / send swell / volume fade / LFO-depth / reverb
  send; monotonic where intended, no step > smoothness threshold; read-back
  matches within tolerance; **idempotent replace** (clear+rewrite, never stack).
- **Borrow:** pro envelope trio + `set_send_level`; LivePilot
  `automation-as-music.md`; extended `test_parameter_normalization.py` patterns.
- **AC:** curve generators unit-tested · write/read/clear on live set ·
  read-back verification is part of the integration test · evidence covers
  filter, delay send, reverb send, EQ, LFO depth, volume.

### F7 — Arrangement Builder · `feature/arrangement-builder`
- **Behavior:** section plan first (bar ranges, per-track clip assignments,
  automation refs; section lengths sum to requested duration at tempo); apply
  places clips on the Arrangement timeline via extended's arrangement tools;
  named cue point per section; `get_arrangement_info` reflects planned length;
  density change verifiable from read-back; **Session-View fallback** (ordered
  named scenes) if arrangement writing fails validation, limitation logged.
- **Build:** port `get_full_arrangement`/`get_arrangement_clips`/`play_arrangement`
  from pro for read-back. Section templates (intro/build/dense/breakdown/end) in a
  data file with default bar-ratios. Handle `set_back_to_arranger` after any
  session-clip firing.
- **Borrow:** extended arrangement suite + `test_arrangement_commands.py`; pro
  read-back tools; ableton-skills `arrangement-coach`; producer-plugin
  `arrangement`.
- **AC:** plan validates against schema (sections/bar-math/existing clip refs) ·
  boundaries on bar lines · cue points named · evidence = one arrangement +
  screenshot + state dump.

### F8 — Hardware MIDI · `feature/hardware-midi`
- **Routing (Decision 3):** baked into the committed template `.als`
  (`[AI] HW` MIDI track + `[AI] HW Rec` audio track) + one-time setup doc — no
  undocumented manual state. LOM routing handlers deferred to v2.
- **Behavior:** MIDI reaches hardware (manual sound-confirmation checkpoint,
  recorded in evidence); patch select via program-change + CC from voice JSON
  (§4.3) (manual checkpoint); armed audio track records HW audio back into Live;
  **latency measured** (audio onset vs MIDI onset), stored per hardware voice as
  track delay, re-test within tolerance.
- **Build:** port `set_track_arm`/`set_record_mode`/`record_arrangement`/
  `set_arrangement_overdub` from pro. PC/CC may go through a thin M4L bridge if
  remote-script proves awkward (Decision 6) — LivePilot `m4l_device/*` is prior
  art; AbletonBridge `m4l_bridge.js` fallback.
- **AC:** routing scripted or fully captured in template + doc · PC + CC from
  voice JSON, ≥1 real patch change in evidence · arm/record/disarm scriptable,
  recorded clip verified via read-back · latency offset measured/stored/applied.

### F9 — Export Pipeline · `feature/export-pipeline`
- **Hard constraint (Decision 4):** Export Audio dialog not LOM-scriptable. v1 =
  **record/resample-based capture** via ported `record_arrangement`; any
  remaining manual export step documented honestly as a checkpoint.
- **Behavior:** export prep enforces naming convention (rename w/ logged diff);
  stems → `exports/{project}/{yyyymmdd}/stems/`, mix → `.../mix/`, names per
  convention; `manifest.json` lists every file with duration/sample-rate/
  bit-depth/hash; re-run produces `v{n+1}`, never overwrites.
- **Build:** stem grouping (drums/bass/harmony/melody/FX) comes from the F7
  arrangement plan — export makes no new musical judgment.
- **Borrow:** ableton-skills `commands/ableton-export.md`, `mastering-prep`
  (level/headroom checks only); producer-plugin `stem-prep`, `release-prep`; pro
  `record_arrangement`.
- **AC:** folder tree + names 100% predictable from plan (regex, unit-tested) ·
  stems+mix present, non-silent (peak > floor), duration ±1 bar · manifest
  automatic; overwrites impossible.

### F10 — Demo Workflow · `feature/demo-workflow`
- **Goal:** one high-level command chains F3→F5→F6→F7→(F8)→F9 through their
  plan/apply interfaces — no step reimplemented inline.
- **Behavior:** full software-only run produces, in order, generation plan+clips,
  ≥1 applied voice, automation envelopes, arrangement w/ cue points, exports +
  manifest; run log in `plans/runs/` records each step's plan artifact,
  verification, timing; hardware-inclusive run adds patch select + HW record +
  stem in manifest; **failure halts cleanly** (artifacts preserved, session
  valid, log names failing step + failed diff); **reproducible** replay from
  saved plans matches original session structure.
- **Package:** plugin-style layout (command docs + skill files + agent def)
  following `producer-plugin/plugins/producer/` (`plugin.json`, `commands/`,
  `agents/ableton-engineer.md`).
- **Public request schema (top-level API):** the **F3 prompt schema is the
  required core** (key, scale, tempo, mood, style, density, length_bars,
  structure, variation_count). Five **optional** sub-objects extend it; omitted
  ⇒ that stage runs with defaults or is skipped:
  ```jsonc
  {
    // --- core (required, = F3 prompt schema) ---
    "key": "F", "scale": "minor", "tempo": 78, "mood": "warm",
    "style": "ambient dub", "density": "low", "length_bars": 64,
    "structure": "motif+development", "variation_count": 2,

    // --- optional stage extensions ---
    "voice":         { /* F5 voice description(s) per track */ },
    "arrangement":   { /* F7 sections + duration, e.g. "2 min" */ },
    "hardware_midi": { /* F8 which part → HW, program_change/CC */ },
    "automation":    { /* F6 moves: sweeps/swells/fades */ },
    "export":        { /* F9 stems grouping + mix on/off */ }
  }
  ```
- **Borrow:** producer-plugin layout + command structure; extended
  `ableton-songwriter.md` command template; ableton-skills `producer-mode`;
  ChatM4L **deferred** (v2 in-Live chat UX).
- **AC:** implemented as a Claude Code command/skill (e.g. `/produce`) chaining
  features via plan/apply · only the agreed manual checkpoints · evidence = one
  committed run log + exported audio + manifest.

---

## 8. Manual checkpoints (v1 accepted)
1. **F8 hardware sound confirmation** — human confirms the synth made sound /
   changed patch; recorded in evidence.
2. **F9 export** — if a File→Export Audio step proves unavoidable, it is a
   documented checkpoint; everything else is unattended.

All other steps run unattended.

## 9. Resolved decisions (from ADR-0001 + audit §5)
| # | Decision |
|---|---|
| 1 | Single server = extended base + ported handlers (ADR-0001). |
| 2 | Skip extended `manage_clip_automation`; use pro envelope trio (F6). |
| 3 | HW routing baked into template `.als` for v1; LOM routing → v2 (F8). |
| 4 | Export = record/resample capture; manual export = documented checkpoint (F9). |
| 6 | Remote-script-only for F2–F7,F9; thin M4L bridge only for F8 if needed. |

## 10. Deferred
- **Decision 5 — template-set ownership** (committed `.als` vs scripted
  `ableton-init` build): **deferred until the template subsystem is implemented**
  (per user). Not a blocker for F2. The macro contract + `docs/macro-map.md` are
  still produced in F5 regardless of ownership mechanism.
- UDP hybrid server (latency); ChatM4L in-Live chat UX (v2).

## 11. Correctness/consistency notes carried from audit
- pro `tools/midi.md`/`tools/stems.md` do not exist — command framing is in pro
  `README.md`.
- `write_midi.js` is at `producer-plugin/max-for-live/` (repo root).
- Remote-script command strings ≠ MCP tool names (§2.1 porter rule).

## 12. Reviewer decisions (resolved 2026-07-06)
1. **Spec location:** `docs/spec.md` is the **master spec**; `docs/specs/` is for
   **per-feature specs later**. ✅
2. **Project token:** `{project}` = **`ableton_ai`** (§4.5). ✅
3. **F10 public API:** F3 prompt schema is the **required core**, plus optional
   `voice`, `arrangement`, `hardware_midi`, `automation`, `export` sub-objects
   (§F10). ✅
4. **Scope:** no changes before F2. ✅
5. **F2 gate:** proceed to Feature 2 only after confirming the Ableton
   connection + read-back works **without modifying user content**. ✅
