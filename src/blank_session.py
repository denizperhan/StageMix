"""Blank session state model for StageMix.

This is application state, not an X32 .scn serializer. A complete SCN writer
must be driven by a firmware-matched scene schema and validated separately.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from mixer_layout import SECTIONS, inventory, neutral_geq31


@dataclass
class BlankSession:
    """Neutral editable inventory presented before a user opens any SCN file."""

    selected_section: str = "inputs"
    selected_number: int = 1
    geq_main_lr: list[float] = field(default_factory=lambda: list(neutral_geq31()))

    @property
    def channels(self) -> list[dict[str, object]]:
        return inventory()

    def select(self, section_key: str, number: int) -> None:
        section = next((item for item in SECTIONS if item.key == section_key), None)
        if section is None:
            raise ValueError(f"Unknown mixer section: {section_key}")
        if not 1 <= number <= section.count:
            raise ValueError(f"{section.label}: channel number out of range")
        self.selected_section = section_key
        self.selected_number = number

    def set_main_geq_band(self, band: int, gain_db: float) -> None:
        if not 1 <= band <= 31:
            raise ValueError("GEQ band must be between 1 and 31")
        if not -15.0 <= float(gain_db) <= 15.0:
            raise ValueError("GEQ gain must be between -15 and +15 dB")
        self.geq_main_lr[band - 1] = round(float(gain_db), 1)

    def reset_main_geq(self) -> None:
        self.geq_main_lr = list(neutral_geq31())
