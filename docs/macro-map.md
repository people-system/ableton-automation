# Macro map — the 8-macro contract (Feature 5)

The voice builder writes sound-design intent to instruments *by macro name*, not
by poking raw VST parameters. For that to work across different instruments, the
template instrument racks all expose **eight macros with fixed meaning**. This
file is the human-readable contract; `src/ableton_ai/voice/macros.py` is its
executable form (spec §4.6, §4.3).

## The contract

| Macro | Name | Meaning | Descriptor aliases |
|------|------|---------|--------------------|
| **M1** | Brightness | Filter cutoff / overall tone | cutoff, brightness, tone, filter |
| **M2** | Texture | Noise / air / inharmonic content | texture, air, noise, grit |
| **M3** | Attack | Amp/filter envelope attack | attack, transient, pluck |
| **M4** | Release | Amp/filter envelope release / tail | release, tail, decay |
| **M5** | Motion | LFO / modulation depth | motion, lfo, movement, modulation |
| **M6** | Drive | Saturation / distortion amount | drive, saturation, distortion, dirt |
| **M7** | Space | Reverb / ambience send | space, reverb, send, ambience |
| **M8** | Character | Analog/vintage vs clean/digital color | character, color, vintage, analog |

- **Addressing.** A voice move targets a macro by id (`M2`), canonical name
  (`Texture`), or alias (`air`). Automation (F6) will target the same macros by
  name — this contract is shared.
- **Values are normalized 0..1** everywhere in the plan; the apply step
  denormalizes per the parameter's real range and verifies by display value.
- **Direction is baked into the lexicon, not the macro.** e.g. "dark" sets M1
  *low* and "bright" sets it *high*; the macro itself is just "Brightness".

## Why a contract (and the write whitelist)

The F5 safety rule (spec §4.3) is **only macros and whitelisted device
parameters are writable — never blind VST editing.** `macros.resolve_target()`
enforces it: a macro id/name/alias resolves; a whitelisted param
(`DEVICE_PARAM_WHITELIST`, currently `volume`, `chain volume`, `dry/wet`,
`gain`) resolves; anything else raises `NotWritableError`, and the planner turns
that into an `unmapped` entry instead of a write. Extend the whitelist
deliberately, in that file, with review — not ad hoc at call sites.

## Template requirement (deferred ownership)

Applying a voice requires a template rack whose **macros are renamed to the
canonical names above** (Brightness, Texture, …). If they are left as the
default "Macro 1".."Macro 8", `apply_voice` reports each move as `unresolved`
(named parameter not found) rather than writing to the wrong control — verified
in `tests/unit/test_voice_apply.py::test_macro_missing_from_device_is_unresolved_not_crash`.

**Template-set ownership is deferred** (spec Decision 5 / §10): whether the
template is a committed `.als` or a scripted build is decided when the template
subsystem lands. This contract and doc are produced now regardless, per §F5, so
F5's build/plan layer is complete and testable without the template.

## Hardware (F8, declared now)

The voice JSON has an optional `hardware` block (`program_change`, `cc[]`,
`latency_offset_ms`) declared in the schema now and implemented in F8 (spec
§4.3). F5 does not write hardware.
