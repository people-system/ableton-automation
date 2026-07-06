"""Stem grouping (spec §F9).

Export makes **no new musical judgment** — the stem groups come from the tracks
the arrangement already uses. Each track maps to one of five canonical groups by
matching keywords in its name/role; unmatched tracks fall to ``fx`` so nothing is
silently dropped.
"""

from __future__ import annotations

#: Canonical stem groups, in a stable render/order.
STEM_GROUPS: tuple[str, ...] = ("drums", "bass", "harmony", "melody", "fx")

#: Keyword → group. First match in STEM_GROUPS order wins.
_KEYWORDS: dict[str, tuple[str, ...]] = {
    "drums": ("drum", "kick", "snare", "hat", "perc", "clap", "beat", "rhythm"),
    "bass": ("bass", "sub", "808"),
    "harmony": ("chord", "harmony", "pad", "key", "rhodes", "organ", "stab", "string"),
    "melody": ("lead", "melody", "arp", "pluck", "vox", "vocal", "top"),
    "fx": ("fx", "riser", "sweep", "impact", "noise", "atmos", "texture", "ambient"),
}


def group_for(name: str) -> str:
    """The stem group for a track name/role (case-insensitive). Defaults to
    ``fx`` when nothing matches, so every track lands somewhere."""
    low = name.strip().lower()
    for group in STEM_GROUPS:
        if any(kw in low for kw in _KEYWORDS[group]):
            return group
    return "fx"


def group_tracks(tracks: list[dict]) -> dict[str, list[int]]:
    """Map ``[{track_index, name}]`` to ``{group: [track_index, ...]}`` for the
    groups that actually have tracks (preserving STEM_GROUPS order)."""
    grouped: dict[str, list[int]] = {}
    for t in tracks:
        g = group_for(str(t.get("name", "")))
        grouped.setdefault(g, []).append(int(t["track_index"]))
    return {g: grouped[g] for g in STEM_GROUPS if g in grouped}
