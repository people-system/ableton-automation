"""The 8-macro contract and the writable whitelist (spec §4.6, §4.3).

Template instrument racks expose **eight macros with fixed meaning** so that a
voice plan can target them *by name* regardless of the underlying instrument,
and so automation (F6) can reference them by name too. This module is the single
source of truth for that contract and for the non-negotiable safety rule of F5:

  **Only macros and whitelisted device parameters are writable — never blind
  VST editing.** :func:`resolve_target` enforces it; anything else raises
  :class:`NotWritableError` (the planner turns that into an ``unmapped`` entry
  rather than a write).

Pure data + pure functions; no Ableton import.
"""

from __future__ import annotations

from dataclasses import dataclass, field

CONTRACT_VERSION = 1


@dataclass(frozen=True)
class Macro:
    id: str            # "M1".."M8" — stable address used in voice plans
    name: str          # canonical display name the template assigns the macro
    aliases: tuple[str, ...] = ()   # descriptor-facing synonyms for matching


#: The fixed macro map (spec §4.6). Order is the physical macro order 1..8.
MACROS: tuple[Macro, ...] = (
    Macro("M1", "Brightness", ("cutoff", "brightness", "tone", "filter")),
    Macro("M2", "Texture", ("texture", "air", "noise", "grit")),
    Macro("M3", "Attack", ("attack", "transient", "pluck")),
    Macro("M4", "Release", ("release", "tail", "decay")),
    Macro("M5", "Motion", ("motion", "lfo", "movement", "modulation")),
    Macro("M6", "Drive", ("drive", "saturation", "distortion", "dirt")),
    Macro("M7", "Space", ("space", "reverb", "send", "ambience")),
    Macro("M8", "Character", ("character", "color", "vintage", "analog")),
)

_BY_ID = {m.id: m for m in MACROS}
_BY_NAME = {m.name.lower(): m for m in MACROS}
_BY_ALIAS: dict[str, Macro] = {}
for _m in MACROS:
    for _a in _m.aliases:
        _BY_ALIAS.setdefault(_a.lower(), _m)

#: Device parameters that may be written directly (besides macros). Deliberately
#: conservative — a curated allowlist, never "any parameter". Matched
#: case-insensitively against the parameter's Live name. Extend intentionally.
DEVICE_PARAM_WHITELIST: frozenset[str] = frozenset({
    "volume", "chain volume", "dry/wet", "gain",
})

MACRO = "macro"
DEVICE_PARAM = "device_param"


class NotWritableError(ValueError):
    """A requested target is neither a contract macro nor a whitelisted param."""


class MacroError(ValueError):
    """Unknown macro id/name."""


@dataclass
class Target:
    """A resolved, writable destination for a voice move."""
    kind: str            # MACRO | DEVICE_PARAM
    id: str              # macro id ("M2") or the canonical param name
    name: str            # human/Live name to address it by (macro or param name)


def macro(id_or_name: str) -> Macro:
    """Look up a macro by id ("M2"), canonical name ("Texture"), or alias
    ("air"). Raises :class:`MacroError` if unknown."""
    key = id_or_name.strip()
    m = _BY_ID.get(key.upper()) or _BY_NAME.get(key.lower()) or _BY_ALIAS.get(key.lower())
    if m is None:
        raise MacroError(f"unknown macro {id_or_name!r}; valid: {[x.id for x in MACROS]}")
    return m


def is_macro(id_or_name: str) -> bool:
    try:
        macro(id_or_name)
        return True
    except MacroError:
        return False


def is_whitelisted_param(name: str) -> bool:
    return name.strip().lower() in DEVICE_PARAM_WHITELIST


def resolve_target(kind: str, ref: str) -> Target:
    """Resolve+authorize a target. Raises :class:`NotWritableError` if ``ref`` is
    not a contract macro (kind ``macro``) or a whitelisted param (kind
    ``device_param``). This is the enforcement point for "no blind VST editing"."""
    if kind == MACRO:
        try:
            m = macro(ref)
        except MacroError as exc:
            raise NotWritableError(str(exc)) from exc
        return Target(MACRO, m.id, m.name)
    if kind == DEVICE_PARAM:
        if not is_whitelisted_param(ref):
            raise NotWritableError(
                f"device parameter {ref!r} is not on the write whitelist "
                f"({sorted(DEVICE_PARAM_WHITELIST)}); refuse blind VST editing"
            )
        return Target(DEVICE_PARAM, ref.strip(), ref.strip())
    raise NotWritableError(f"unknown target kind {kind!r}")
