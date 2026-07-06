# Status

_Single source of truth for what is being worked on right now._
_Keep this short. Move finished items to the Done section, then to
`docs/archive/` when this gets long._

## Now (in progress)

- [ ] **Feature 2 — Ableton Connection** (`feature/ableton-connection`).
      Live-independent parts built & unit-tested on this machine. Remaining =
      the **live read-back checkpoint on the Mac** (run
      `tests/integration/smoke_connection.py`; capture under
      `docs/evidence/ableton-connection/`). Deferred until the Mac is set up.

## Next (queued)

- [ ] Run the Mac live checkpoint → then F2 fully done.
- [ ] Feature 3 — MIDI Generation (`feature/midi-generation`).
- [ ] Merge chain when approved (held per user; do not merge yet):
      `feature/repo-audit` → `feature/spec` → `feature/ableton-connection` → `main`.

## Blocked / deferred

- **F2 live read-back** — needs Ableton on the Mac; deferred to Mac setup.
- **Template-set ownership** (Open Decision 5) — deferred to template subsystem
  (F5). Not a blocker.

## Done (recent)

- **Feature 2 (build-machine parts)**: `ableton_ai.ableton_client` (portable
  stdlib socket wrapper — bounded connect, error taxonomy, no retry loop,
  non-destructive read helpers + `confirm()`); 17 unit tests (fake sockets,
  all F2 error paths + non-destructive assertion) passing; Mac smoke test;
  `docs/connection.md`; `pyproject.toml`. Smoke test fails fast (0.04s) with a
  one-line diagnosis when Live is down.
- **`docs/spec.md`** approved (reviewer decisions folded in).
- **Feature 1 — Repo Audit** complete: `docs/repo-audit.md` + ADR `0001`.
- Git init; scaffold on `main`; artifact dirs; `repos/` gitignored.

---

_Last updated: 2026-07-06 — F2 build parts done; live checkpoint deferred to Mac_
