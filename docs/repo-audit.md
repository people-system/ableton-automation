# Repository Audit & Reuse Map — Feature 1

**Branch:** `feature/repo-audit` · **Date:** 2026-07-06 · **Status:** complete

This is the source-of-truth appendix for `spec.md`. It records the eight local
reference repos (presence, pinned commit, license), a per-feature reuse map with
named source files, the confirmed capability gaps, and resolutions for the six
Open Decisions from the project outline.

**Method:** read-only inspection of `repos/` via `grep`/`ls`/file reads. No code
was copied or modified in this branch. Reference repos live under `repos/`, are
git-ignored, and are pinned by commit hash below for reproducibility.

> ⚠ **Correction to outline premise:** the project directory was **not** a Git
> repo when Feature 1 began (contradicts the Global Background). Git was
> initialized here and the scaffold committed on `main`; no prior history
> existed to destroy, so "Git is never reinitialized" is honored going forward.

---

## 1. Repos — presence, pinned commit, license, role

| Repo | Present | Commit (pinned) | License | Size | Role in this project |
|------|:------:|-----------------|---------|-----:|----------------------|
| **ableton-mcp-extended** | ✅ | `11164498a31e782ca3d3f4ac67cbb526df0166e7` | MIT | 952K | **Base** MCP server + remote script (46 tools) |
| **ableton-mcp-pro** | ✅ | `7dbfc65bc2f529d5cf67bd8f77179fa1606c332c` | MIT | 1.0M | **Port source** — supplies the missing handlers |
| **ableton-skills** | ✅ | `c46ef14594e85205adb625a7ada947350083c37e` | MIT | 572K | 12 skills + 4 commands (musical knowledge) |
| **producer-plugin** | ✅ | `7c01e65684c8f6267f23d411139af4eb8f0e0aaa` | MIT | 784K | Plugin/command/agent packaging pattern; M4L write path |
| **LivePilot** | ✅ | `06382321ff9591c428fed7cb1a25b2918b1ece2c` | MIT | 60M | Device-knowledge lexicon; Elektron HW bridge |
| **AbletonBridge** | ✅ | `01c31c4ea4644588b62b1157b99cc885e27ec91f` | MIT | 28M | Grid notation, validation, state, test patterns |
| **producer-pal** | ✅ | `21effbd931499bfc6a7f9d2cf25132164032481c` | **GPL-3.0** | 79M | Install-UX reference **only** — no code copy |
| **ChatM4L** | ✅ | `76b4d9647f41f58452d073e7c5db391bf7d78f67` | MIT | 676K | Deferred (in-Live chat UX = v2 idea) |

> 🚫 **License hazard — producer-pal is GPL-3.0.** Do **not** copy or derive code
> from it into this (permissively-licensed) project. It is used for the *style*
> of its musician-facing install docs only (`docs/installation.md`). All other
> seven repos are MIT — safe to adapt with attribution.

---

## 2. Capability matrix — repo × feature

Legend: **REUSE** = use as-is · **ADAPT** = port/modify · **PORT** = copy handler
into the base remote script · **·** = not used · **DEFER** = v2.

| Repo \ Feature | F2 Conn | F3 MIDI | F4 Clip | F5 Voice | F6 Auto | F7 Arr | F8 HW | F9 Export | F10 Demo |
|---|:--:|:--:|:--:|:--:|:--:|:--:|:--:|:--:|:--:|
| ableton-mcp-extended | REUSE | REUSE | REUSE | REUSE | ADAPT | REUSE | · | REUSE | ADAPT |
| ableton-mcp-pro | · | · | PORT | PORT | PORT | PORT | PORT | PORT | · |
| ableton-skills | · | ADAPT | ADAPT | ADAPT | · | ADAPT | · | REUSE | ADAPT |
| producer-plugin | · | ADAPT | · | ADAPT | · | ADAPT | · | ADAPT | REUSE |
| LivePilot | · | · | · | ADAPT | ADAPT | · | ADAPT | · | · |
| AbletonBridge | ADAPT | ADAPT | ADAPT | ADAPT | ADAPT | · | ADAPT | · | · |
| producer-pal | ADAPT | · | · | · | · | · | · | · | · |
| ChatM4L | · | · | · | · | · | · | · | · | DEFER |

---

## 3. Named source files per decision

### ableton-mcp-extended — the base (46 `@mcp.tool` confirmed)
- `MCP_Server/server.py` (2179 lines, 46 tools). Confirmed present:
  `get_session_info`, `get_track_info`, `get_device_parameters`,
  `create_midi_track`, `create_clip`, `add_notes_to_clip`, `set_clip_name`,
  `set_track_name`, `set_tempo`, `fire_clip`, `stop_clip`, `start_playback`,
  `stop_playback`, `set_song_time`, `set_track_volume/panning`,
  `get_track_volume`, `load_instrument_or_effect`, `load_drum_kit`,
  `load_external_plugin`, `list_external_plugins`, `get_browser_tree`,
  `get_browser_items_at_path`, `get_chain_info`, `get_drum_pad_info`,
  `set_device_parameter`, `enable_device`/`disable_device`/`delete_device`,
  `navigate_device_preset`, `bar_to_beat`/`beat_to_bar`,
  `normalize_param`/`denormalize_param`.
  - **Arrangement suite (F7, REUSE):** `create_arrangement_midi_clip`,
    `create_arrangement_audio_clip`, `duplicate_clip_to_arrangement`,
    `set_arrangement_clip_property`, `delete_arrangement_clip`,
    `create_cue_point`/`delete_cue_point`/`get_cue_points`/`jump_to_cue_point`,
    `set_arrangement_loop`, `get_arrangement_info`, `control_arrangement_view`.
  - `manage_clip_automation` **exists but is self-flagged unreliable** — see
    Open Decision 2.
- `AbletonMCP_Remote_Script/__init__.py` (2152 lines). **Dispatch = `if/elif`
  chain** on `command.get("type", "")` inside `_handle_client`. Adding a handler
  = append one `elif command_type == "…"` branch + one method. This is the
  extension point for all ports below.
- `MCP_Server/plugin_aliases.py` — plugin-name normalization (extend, don't
  duplicate, for F5).
- `tests/unit/` — `test_bar_beat_conversion.py`, `test_parameter_normalization.py`,
  `test_arrangement_commands.py` (+ 7 more) — pattern templates for our tests.
- `skills/…/ableton-songwriter/references/song-recipes.md` + `intake-mcq.md`
  (F3 prompt→spec elicitation); `.claude/commands/ableton-songwriter.md`
  (F10 command-doc template).
- `INSTALLATION.md` — install steps; default socket **port 9877**.
- `Ableton-MCP_hybrid-server/` — UDP variant, **not used in v1** (TCP is enough;
  note as a later latency option).

### ableton-mcp-pro — port source (all 16 target handlers confirmed present)
Same `if/elif command_type` dispatch as extended → **ports are mechanical**
(copy the elif-branch + handler method). Confirmed in
`MCP_Server/server.py` (1587 lines) + `AbletonMCP_Remote_Script/__init__.py`
(2441 lines):

| Handler | For feature |
|---|---|
| `get_clip_notes`, `get_arrangement_clip_notes` | F4 (clip read-back — the #1 gap) |
| `duplicate_clip`, `set_clip_loop` | F4 |
| `set_clip_envelope`, `get_clip_envelope`, `clear_clip_envelope` | F6 |
| `set_send_level` | F6 |
| `set_track_arm`, `set_record_mode`, `record_arrangement`, `set_arrangement_overdub` | F8, F9 |
| `batch_set_device_parameters` | F5 |
| `undo`, `redo` | all (safety) |
| `get_full_arrangement`, `get_arrangement_clips`, `play_arrangement` | F7 (read-back verify) |

### ableton-skills (12 skills / 4 commands — counts match outline)
- Skills: `groove-builder`, `chord-pro` (F3 humanization/voice-leading),
  `midi-cleanup` (F4 quantize/velocity hygiene), `sound-designer` (F5),
  `arrangement-coach` (F7), `mastering-prep` (F9 level/headroom checks only),
  `producer-mode` (F10 co-producer behavior). Also present: `mixer-doctor`,
  `reference-match`, `sidechain-setup`, `tempo-coach`, `vocal-chain`.
- Commands: `ableton-export.md` (F9 starting point), `ableton-init.md`
  (F5/template build — Open Decision 5), `ableton-debug.md`, `ableton-snapshot.md`.

### producer-plugin (F10 packaging pattern)
- `plugins/producer/.claude-plugin/plugin.json` — plugin manifest.
- `plugins/producer/agents/ableton-engineer.md` — agent definition.
- `plugins/producer/commands/` — **12 commands** incl. `midi.md`, `sound.md`,
  `arrange.md`, `stems.md`, `release.md`, `mix.md`, `review.md`, `session.md`,
  `brainstorm.md`, `reference.md`, `library.md`, `docs.md`.
- Skills (**12**): `midi-lab`, `sound-design`, `arrangement`, `stem-prep`,
  `release-prep` (all named targets present) + 7 more.
- `max-for-live/write_midi.js` — alternate MIDI write path (M4L) for F3 if socket
  note-writing shows limits. **Path correction:** repo-root `max-for-live/`, not
  `plugins/producer/max-for-live/`.

### LivePilot (F5 lexicon, F8 hardware)
- `livepilot/skills/livepilot-core/references/device-knowledge/` — **8 files**:
  `00-index.md`, `instruments-synths.md`, `effects-space.md`,
  `effects-distortion.md`, `effects-spectral.md`, `chains-genre.md`,
  `creative-thinking.md`, `automation-as-music.md` (F6 — which moves are musical
  per style). Seed material for the F5 descriptor lexicon.
- `docs/manual/device-atlas.md` — device browser reference.
- `m4l_device/` — `livepilot_elektron_bridge.js` + `LivePilot_Elektron.amxd`
  (+ `.maxpat`): hardware CC/PC bridge prior art for F8.

### AbletonBridge (patterns)
- `MCP_Server/grid_notation.py` — ASCII grid → MIDI (`parse_drum_grid`,
  `parse_melodic_grid`, `steps_per_beat`). Human-readable note addressing for
  plans/logs (F3/F4).
- `MCP_Server/validation.py`, `state.py` — param/note validation + state modeling.
- `tests/` — full suite incl. `test_connections.py` (F2 test patterns),
  `test_grid_notation.py`, `test_validation.py`, `test_state.py`.
- `M4L_Device/m4l_bridge.js` — M4L fallback for LOM-awkward ops (F8).

### producer-pal (GPL — reference only)
- `docs/installation.md` (+ `docs/`, 17M) — install-UX **style** reference for
  `docs/connection.md`. No code reuse.

### ChatM4L (deferred)
- In-Live chat assistant (Max for Live). v2 UX idea. Note and move on.

---

## 4. Confirmed capability gaps

Verified by absence (`hits=0`) in the extended server + remote script:

1. **No clip-note reading** — no `get_clip_notes` / `get_arrangement_clip_notes`.
   Blocks F4 read→edit→write round-trip. → **port from pro (first F4 task).**
2. **No session-view `duplicate_clip` / `set_clip_loop`** (only
   `duplicate_clip_to_arrangement` exists). → port from pro.
3. **No clip-envelope trio** (`set/get/clear_clip_envelope`) and
   `manage_clip_automation` is self-flagged broken. → port from pro for F6.
4. **No send-level control** (`set_send_level`). → port from pro.
5. **No arm/record tools** (`set_track_arm`, `set_record_mode`,
   `record_arrangement`, `set_arrangement_overdub`). → port from pro for F8/F9.
6. **No `batch_set_device_parameters`.** → port from pro for F5.
7. **No `undo`/`redo`.** → port from pro (safety net).
8. **No track input/output routing tools** (confirmed absent in both servers).
   → F8: bake routing into template `.als` (Open Decision 3).

**Command-name mismatch (porter beware):** extended's *remote-script* command
strings differ from its *MCP tool* names — e.g. tool `create_arrangement_midi_clip`
↔ command `create_arrangement_clip`; `duplicate_clip_to_arrangement` ↔
`duplicate_to_arrangement`; `jump_to_cue_point` ↔ `jump_to_cue`. Match the
remote-script string when porting.

---

## 5. Open Decisions — resolutions (encode in spec.md)

1. **Single-server strategy → RESOLVED.** Run **ableton-mcp-extended** as the
   sole base (one Control Surface, one server, socket **9877**) and **port** the
   handlers in §3 from ableton-mcp-pro. Both share the identical
   `if/elif command_type` dispatch, so every port is add-a-handler, not a
   rewrite. *Not* running two servers side by side.
2. **Automation reliability → RESOLVED.** Extended's `manage_clip_automation`
   self-reports broken (`README.md:54` "[This feature isn't working perfectly
   yet.]", `:257` "Fixing Automation Point Placement Bugs"). Skip it; go
   straight to pro's `set/get/clear_clip_envelope`. Optionally smoke-test the
   extended tool once to confirm, but plan to replace.
3. **Routing → RESOLVED (v1-pragmatic).** Neither server exposes routing tools
   (confirmed). For v1, **bake hardware MIDI/audio routing into the committed
   template `.als`** and document the one-time setup; script only arm/record.
   Defer LOM routing handlers (`available_input/output_routing_types`) to v2.
4. **Export → RESOLVED.** Live's Export Audio dialog is not LOM-scriptable. v1
   uses **record/resample-based capture** via ported `record_arrangement`; any
   unavoidable manual export is a documented checkpoint. OS-UI scripting is a
   marked-experimental fallback only.
5. **Template-set ownership → RECOMMEND (needs user confirm).** Commit the
   template as a versioned `.als` asset **and** document its build steps, using
   `ableton-skills/commands/ableton-init.md` as the scripted starting point.
   Committed `.als` wins for reproducibility; init script keeps it rebuildable.
6. **M4L bridge → RESOLVED (conditional).** v1 stays remote-script-only for
   F2–F7 and F9. Adopt a thin Max for Live bridge **only for F8** hardware CC/PC
   if remote-script PC/CC proves awkward — `LivePilot/m4l_device/*` is direct
   prior art, with `producer-plugin/max-for-live/write_midi.js` and
   `AbletonBridge/M4L_Device/m4l_bridge.js` as fallback MIDI-write paths.

---

## 6. Outline corrections (found during audit)

- **pro `tools/midi.md` / `tools/stems.md` do not exist.** `ableton-mcp-pro/tools/`
  contains only `README.md` + `midigenai_bridge.py`. Command framing lives in
  the repo `README.md`.
- **`write_midi.js` path:** `producer-plugin/max-for-live/write_midi.js`
  (repo root), not under `plugins/producer/`.
- **Extended remote-script command names ≠ MCP tool names** (see §4).
- ableton-skills = 12 skills / 4 commands (matches). producer-plugin ships 12
  commands + 12 skills (richer than the outline's `/midi /sound /arrange`).

---

## 7. Compliance

- ✅ All 8 repos covered with per-feature decisions and named source files.
- ✅ Commit hashes pinned for reproducibility.
- ✅ Capability gaps listed explicitly; Open Decisions resolved.
- ✅ **Zero code copied. Read-only branch.**
