"""Hardware patch-select MIDI encoding (spec §F8, §4.3).

Pure functions that turn a voice's ``hardware`` block (program change + CCs) into
concrete MIDI messages. This is the deterministic, testable core of "patch select
via program-change + CC from voice JSON". *Delivery* to the synth is a separate,
Mac/hardware concern (a thin M4L bridge — Decision 6 — since the remote script
has no raw-MIDI-send command); this module produces exactly what that bridge
sends.

MIDI channels are 1–16 in the voice/UI and 0–15 on the wire (status byte).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ..voice.voice import Hardware

PROGRAM_CHANGE = 0xC0
CONTROL_CHANGE = 0xB0


class HardwareError(ValueError):
    pass


def _check_7bit(name: str, v: int) -> int:
    if not isinstance(v, int) or not (0 <= v <= 127):
        raise HardwareError(f"{name} must be an int 0..127, got {v!r}")
    return v


def _check_channel(ch: int) -> int:
    if not (1 <= ch <= 16):
        raise HardwareError(f"MIDI channel must be 1..16, got {ch!r}")
    return ch


@dataclass(frozen=True)
class MidiMessage:
    kind: str                 # "program_change" | "control_change"
    channel: int              # 1..16
    data: tuple[int, ...]     # PC: (program,)  ·  CC: (num, value)

    def status_byte(self) -> int:
        base = PROGRAM_CHANGE if self.kind == "program_change" else CONTROL_CHANGE
        return base | (self.channel - 1)

    def bytes(self) -> tuple[int, ...]:
        return (self.status_byte(), *self.data)

    def to_dict(self) -> dict[str, Any]:
        return {"kind": self.kind, "channel": self.channel,
                "data": list(self.data), "bytes": list(self.bytes())}


def program_change(program: int, *, channel: int = 1) -> MidiMessage:
    return MidiMessage("program_change", _check_channel(channel),
                       (_check_7bit("program", program),))


def control_change(num: int, value: int, *, channel: int = 1) -> MidiMessage:
    return MidiMessage("control_change", _check_channel(channel),
                       (_check_7bit("cc num", num), _check_7bit("cc value", value)))


def validate_hardware(hw: Hardware) -> None:
    """Range-check a voice's hardware block. Raises :class:`HardwareError`."""
    if hw.program_change is not None:
        _check_7bit("program_change", hw.program_change)
    for entry in hw.cc:
        if "num" not in entry or "value" not in entry:
            raise HardwareError(f"cc entry needs 'num' and 'value': {entry!r}")
        _check_7bit("cc num", entry["num"])
        _check_7bit("cc value", entry["value"])


def patch_messages(hw: Hardware, *, channel: int = 1) -> list[MidiMessage]:
    """Ordered patch-select messages for a hardware block: the program change
    first (if any), then each CC in order. This is what the M4L bridge sends to
    select the sound before notes play."""
    validate_hardware(hw)
    msgs: list[MidiMessage] = []
    if hw.program_change is not None:
        msgs.append(program_change(hw.program_change, channel=channel))
    for entry in hw.cc:
        msgs.append(control_change(entry["num"], entry["value"], channel=channel))
    return msgs
