"""X32 mixer section model used by the blank-session editor.

This module deliberately models only channel-strip sections. It does not
pretend to synthesize a complete firmware-specific X32 scene by itself.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Section:
    key: str
    label: str
    prefix: str
    count: int
    eq_bands: int


INPUTS = Section("inputs", "Input Channels", "/ch", 32, 4)
BUSES = Section("buses", "Mix Buses", "/bus", 16, 6)
MATRICES = Section("matrices", "Matrices", "/mtx", 6, 6)
MAIN_LR = Section("main_lr", "Main L/R", "/main/st", 1, 6)

SECTIONS = (INPUTS, BUSES, MATRICES, MAIN_LR)


def channel_address(section: Section, number: int) -> str:
    if not 1 <= number <= section.count:
        raise ValueError(f"{section.label}: channel number out of range")
    if section is MAIN_LR:
        return section.prefix
    return f"{section.prefix}/{number:02d}"


def inventory() -> list[dict[str, object]]:
    """Stable, UI-ready inventory without inventing SCN parameter values."""
    result = []
    for section in SECTIONS:
        for number in range(1, section.count + 1):
            result.append({
                "section": section.key,
                "label": section.label,
                "number": number,
                "address": channel_address(section, number),
                "eq_bands": section.eq_bands,
            })
    return result


def neutral_geq31() -> tuple[float, ...]:
    """31-band graphic EQ gains, all at 0 dB."""
    return (0.0,) * 31
