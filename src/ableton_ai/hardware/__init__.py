"""Feature 8 — Hardware MIDI.

The build-machine side of hardware integration: encode patch-select (program
change + CC) from a voice's ``hardware`` block into MIDI messages, and the pure
latency math (audio-onset vs MIDI-onset → track delay, re-test within
tolerance). Routing is baked into the committed template (`[AI] HW` MIDI track +
`[AI] HW Rec` audio track, spec Decision 3); the actual sound-making, patch
change, HW record, and latency *measurement* are manual/Mac checkpoints. See
docs/spec.md §F8 and docs/hardware-midi.md.
"""
