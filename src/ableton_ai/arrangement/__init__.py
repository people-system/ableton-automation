"""Feature 7 — Arrangement Builder.

Plans a full arrangement as ordered **sections** (bar ranges, per-track clip
placements, a named cue per section) whose lengths sum to a requested duration,
then — on the Mac — places the clips on the Arrangement timeline, drops the cue
points, and verifies via read-back, with an ordered-named-scene Session-View
fallback if arrangement writing fails. See docs/spec.md §F7 and
docs/arrangement.md.
"""
