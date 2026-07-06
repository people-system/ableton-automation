# Status

_Single source of truth for what is being worked on right now._
_Keep this short. Move finished items to the Done section, then to
`docs/archive/` when this gets long._

## Now (in progress)

- [ ] **Feature 3 — MIDI Generation** (`feature/midi-generation`).
      Live-independent parts built & unit-tested (schema, theory, deterministic
      generator, metrics, naming, plan). Remaining = the **apply-to-Live
      checkpoint on the Mac** (`scripts/generate_midi.py --apply-plan …`;
      capture under `docs/evidence/midi-generation/`).

## Next (queued)

- [ ] Mac checkpoints: F2 read-back + F3 apply → then both fully done.
- [ ] Feature 4 — Clip Editing (`feature/clip-editing`); first task = port
      `get_clip_notes` et al. from pro (ADR-0001).
- [ ] Push all branches + `main` to the git remote (need URL from user).
- [ ] Merge chain when approved (held; do not merge yet):
      repo-audit → spec → ableton-connection → midi-generation → `main`.

## Blocked / deferred

- **F2 live read-back** & **F3 apply-to-Live** — need Ableton on the Mac;
  deferred to Mac setup (build-here/run-Mac model).
- **Template-set ownership** (Open Decision 5) — deferred to template subsystem
  (F5). Not a blocker.

## Done (recent)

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

_Last updated: 2026-07-06 — F3 build parts done; apply checkpoint deferred to Mac_
