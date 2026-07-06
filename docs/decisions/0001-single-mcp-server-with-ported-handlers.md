# 0001 - Single MCP server (extended) with handlers ported from pro

- **Status:** accepted
- **Date:** 2026-07-06
- **Supersedes:** none
- **Source:** `docs/repo-audit.md` §5 (Open Decisions 1 & 2)

## Context

Two candidate MCP servers ship overlapping but non-identical toolsets:

- **ableton-mcp-extended** — 46 tools, full arrangement suite, install docs,
  unit tests. Its `manage_clip_automation` self-reports as broken
  (`README.md:54` "[This feature isn't working perfectly yet.]").
- **ableton-mcp-pro** — has the handlers extended lacks: clip-note reading,
  session `duplicate_clip`/`set_clip_loop`, the clip-envelope trio,
  `set_send_level`, arm/record tools, `batch_set_device_parameters`,
  `undo`/`redo`, arrangement read-back.

Both remote scripts use the **identical** `if/elif command_type` dispatch inside
`_handle_client`, so a handler in one can be moved into the other by appending
one `elif` branch plus one method — no rewrite.

The alternative was running both servers side by side (two Control Surfaces, two
sockets), which doubles the connection surface and the failure modes.

## Decision

Run **ableton-mcp-extended as the sole base** — one Control Surface, one server,
one socket (port **9877**). **Port** the missing handlers from ableton-mcp-pro
into extended's remote-script dispatch (list in `repo-audit.md` §3):
`get_clip_notes`, `get_arrangement_clip_notes`, `duplicate_clip`,
`set_clip_loop`, `set/get/clear_clip_envelope`, `set_send_level`,
`set_track_arm`, `set_record_mode`, `record_arrangement`,
`set_arrangement_overdub`, `batch_set_device_parameters`, `undo`, `redo`,
`get_full_arrangement`, `get_arrangement_clips`, `play_arrangement`.

For automation specifically: **skip** extended's `manage_clip_automation` and use
pro's `set/get/clear_clip_envelope` instead.

## Consequences

- One socket, one install, one place to add handlers.
- Each feature branch ports only the handlers it needs (F4 ports clip-notes
  first; F6 ports the envelope trio; F8/F9 port arm/record).
- Porters must match the **remote-script command string**, which differs from the
  MCP tool name (e.g. `create_arrangement_clip` vs `create_arrangement_midi_clip`).
- Both source repos are MIT — porting is license-clean with attribution.
- Related decisions (routing → template `.als`; export → record-based; M4L bridge
  for F8 only) are recorded in `repo-audit.md` §5. Template-set ownership
  (Decision 5) remains **open pending user confirmation** and gets its own ADR
  when settled.
