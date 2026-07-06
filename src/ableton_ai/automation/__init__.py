"""Feature 6 — Automation Envelopes.

Pure curve generators (linear/exponential/s-curve/stepped/LFO) produce
breakpoint lists; an envelope binds a curve to a writable target (a contract
macro or whitelisted device param) over a clip. On the Mac, apply clears then
rewrites the clip envelope (idempotent replace) and verifies by read-back.
See docs/spec.md §F6 and docs/automation.md.
"""
