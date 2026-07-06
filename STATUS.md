# Status

_Single source of truth for what is being worked on right now._
_Keep this short. Move finished items to the Done section, then to
`docs/archive/` when this gets long._

## Now (in progress)

- [ ] **`docs/spec.md` — awaiting review & approval** (`feature/spec`, stacked
      on `feature/repo-audit`). Derived from the audited design. Feature 2 does
      NOT start until this is approved. Open questions for reviewer in spec §12.

## Next (queued)

- [ ] Feature 2 — Ableton Connection (`feature/ableton-connection`) — blocked on
      spec approval.
- [ ] Merge `feature/repo-audit` then `feature/spec` to `main` when approved
      (held per user; do not merge yet).

## Blocked / deferred

- Template-set ownership (Open Decision 5): deferred to when the template
  subsystem is implemented (F5). Not a blocker for F2.

## Done (recent)

- **`docs/spec.md`** drafted from `docs/repo-audit.md` (source of truth):
  architecture, data contracts, tool inventory/ports, F2–F10 specs + AC,
  resolved decisions, manual checkpoints.
- **Feature 1 — Repo Audit** complete: `docs/repo-audit.md` + ADR `0001`
  (single-server + port strategy). Read-only, zero code copied.
- Initialized project Git repo; committed scaffold on `main`; scaffolded
  Feature 1 artifact dirs; gitignored `repos/`.

---

_Last updated: 2026-07-06 — spec.md awaiting approval_
