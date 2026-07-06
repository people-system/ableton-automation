# Agent operating rules

Read this before doing any work. It exists so the workspace stays clean and
navigable. A human should always be able to open this repo and immediately
tell what is current, what is history, and what matters. All of this structure
is allowed to be overridden as long as the new project structure stays a
coherent organizational structure with its own clear logic (e.g. creating a
React app, a Python package, etc.) — keep the same *spirit*: an obvious home for
everything, current things separated from history, and docs that stay true.

## Where things go

- **Source code** → `src/`.
- **Tests** → `tests/`.
- **Helper / one-off scripts** → `scripts/`. Not at the repo root.
- **Active specs & design docs** → `docs/specs/`.
- **Decisions** (why we chose X over Y) → `docs/decisions/` — one file per
  decision, named `NNNN-short-title.md`.
- **Anything stale, superseded, or historical** → `docs/archive/`.
  Old specs, scratch notes, prior plans, dumped agent memory. Never delete
  history — move it here.
- **Logs & run output** → `logs/`. **Scratch / throwaway files** → `tmp/`.
  Both are git-ignored. Never write scratch or log files to the repo root, and
  never paste large command output into the repo — redirect it to `logs/`.

## Keep it clean

- Do **not** create files in the repo root unless they belong there
  (config, README, license, top-level manifests).
- Do **not** leave `output.txt`, `test2.py`, `notes.md`, `untitled/` etc.
  lying around. Use `tmp/` and clean up after yourself.
- One concern per file. Prefer editing an existing file over adding a near-
  duplicate.
- When a doc becomes outdated, move it to `docs/archive/` instead of leaving
  it to rot next to current docs.

## Document lifecycle — never let docs go stale

Docs must always describe the project as it *is now*, not as it once was.
Whenever you change the system, update the docs that describe it in the **same
unit of work** — a change is not finished until its docs match reality.

When any of these happens, do the matching action *before* you call the task done:

| When this happens                                  | Do this                                                                 |
| -------------------------------------------------- | ----------------------------------------------------------------------- |
| You write a **new spec** that replaces an old one  | Move the old spec to `docs/archive/` (date-prefixed), then add the new. |
| You **change behavior** code/specs describe        | Update every doc that mentions it. Grep for the old name/term first.    |
| A spec/plan becomes **superseded or abandoned**    | Move it to `docs/archive/`. Do not leave it beside current docs.        |
| You **start or finish** a unit of work             | Update `STATUS.md` (move finished items to Done, then prune).           |
| You make a **significant decision**                | Add an ADR in `docs/decisions/`. Supersede old ADRs, don't edit them.   |
| You **rename/move/delete** something docs point to | Fix or archive the referencing docs so no link dangles.                 |

Rules:

- **Edit-in-place vs archive:** if a doc is still about a *current* thing,
  update it in place. If the thing itself is gone or replaced, archive the doc.
- **Never silently delete history.** Retire by moving to `docs/archive/` with a
  date prefix (e.g. `2026-06-22-old-auth-spec.md`).
- **No stale survivors.** After a change, the only docs outside `docs/archive/`
  should be ones that are still true. If you are unsure a doc is current, it
  isn't — verify or archive it.
- **`STATUS.md` is always current.** It is the single source of truth for what
  is happening now; it should never lag behind the actual state of the work.

## Before you finish

- Re-read this file's rules and confirm nothing landed in the wrong place.
- Leave the tree the way you would want to find it.
