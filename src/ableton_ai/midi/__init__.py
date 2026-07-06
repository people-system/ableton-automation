"""MIDI generation (Feature 3).

Pure-Python pipeline: text spec → validated MIDI IR → generation plan (on disk)
→ apply to Live. Everything here is Live-independent except :mod:`apply`, which
talks to Ableton through :class:`ableton_ai.ableton_client.AbletonClient` and is
run only on the machine hosting Live (deferred Mac checkpoint, spec §F3).
"""
