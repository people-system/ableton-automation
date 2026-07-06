"""Feature 9 — Export Pipeline.

Turns a finished arrangement into named stem + mix files under a predictable
folder tree with an automatic manifest, never overwriting a previous run. The
folder/name computation, stem grouping, versioning, and manifest are Live-free
and unit-tested; the actual audio *capture* is record/resample-based (Decision 4,
Export Audio is not LOM-scriptable) and deferred to the Mac. See docs/spec.md §F9
and docs/export.md.
"""
