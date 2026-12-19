"""Generate a neutral, partial X32 scene for the StageMix blank workspace.

The emitted file contains explicit parameter blocks for input channels, mix
buses, matrices, Main L/R and the Main L/R insert GEQ. It intentionally does
not claim to reset console-wide routing, output patching, DCA, FX sends/returns,
headamps, or other sections not represented by the editor.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re

from mixer_layout import INPUTS, BUSES, MATRICES


HEADER = '#4.0# "StageMix Blank" "Neutral channel workspace" %000000000 1'
INPUT_EQ = (
    ("PEQ", "100.0"),
    ("PEQ", "500.0"),
    ("PEQ", "2k00"),
    ("PEQ", "10k00"),
)
OUTPUT_EQ = (
    ("LShv", "79.6"),
    ("PEQ", "158.9"),
    ("PEQ", "496.6"),
    ("PEQ", "1k97"),
    ("PEQ", "5k02"),
    ("HShv", "10k02"),
)


def _eq_lines(prefix: str, bands: tuple[tuple[str, str], ...]) -> list[str]:
    return [f"{prefix}/eq/{i} {mode} {frequency} +0.00 2.0"
            for i, (mode, frequency) in enumerate(bands, 1)]


def _input_lines(number: int) -> list[str]:
    p = f"/ch/{number:02d}"
    lines = [
        f'{p}/config "" 1 YE {number}',
        f"{p}/delay OFF 0.3",
        f"{p}/preamp +0.0 OFF OFF 24 32",
        f"{p}/gate OFF GATE -60.0 60.0 10 50.0 258 0",
        f"{p}/gate/filter OFF 3.0 990.9",
        f"{p}/dyn OFF COMP RMS LOG 0.0 3.0 1 0.00 10 10.0 151 POST 0 100 OFF",
        f"{p}/dyn/filter OFF 3.0 990.9",
        f"{p}/insert OFF POST OFF",
        f"{p}/eq ON",
    ]
    lines.extend(_eq_lines(p, INPUT_EQ))
    lines.append(f"{p}/mix ON 0.0 ON +0 ON -oo")
    for bus in range(1, 17):
        if bus % 2:
            tap = "EQ->" if bus <= 8 else "POST"
            lines.append(f"{p}/mix/{bus:02d} OFF -oo +0 {tap} 0")
        else:
            lines.append(f"{p}/mix/{bus:02d} OFF -oo")
    lines.extend((f"{p}/grp %00000000 %000000", f"{p}/automix OFF +0.0"))
    return lines


def _bus_lines(number: int) -> list[str]:
    p = f"/bus/{number:02d}"
    lines = [
        f'{p}/config "" 71 CY',
        f"{p}/dyn OFF COMP RMS LOG 0.0 3.0 1 0.00 10 10.0 151 POST 0 100 OFF",
        f"{p}/dyn/filter OFF 3.0 990.9",
        f"{p}/insert OFF PRE OFF",
        f"{p}/eq ON",
    ]
    lines.extend(_eq_lines(p, OUTPUT_EQ))
    lines.append(f"{p}/mix ON 0.0 OFF +0 OFF -oo")
    for matrix in range(1, 7):
        if matrix % 2:
            lines.append(f"{p}/mix/{matrix:02d} OFF -oo +0 POST 0")
        else:
            lines.append(f"{p}/mix/{matrix:02d} OFF -oo")
    lines.append(f"{p}/grp %00000000 %000000")
    return lines


def _matrix_lines(number: int) -> list[str]:
    p = f"/mtx/{number:02d}"
    lines = [
        f'{p}/config "" 72 MG',
        f"{p}/preamp OFF",
        f"{p}/dyn OFF COMP RMS LOG 0.0 3.0 1 0.00 10 10.0 151 POST 100 OFF",
        f"{p}/dyn/filter OFF 3.0 990.9",
        f"{p}/insert OFF PRE OFF",
        f"{p}/eq OFF",
    ]
    lines.extend(_eq_lines(p, OUTPUT_EQ))
    lines.extend((f"{p}/mix ON 0.0", f"{p}/grp %00000000 %000000"))
    return lines


def _main_lr_lines() -> list[str]:
    p = "/main/st"
    lines = [
        f'{p}/config "" 66 WH',
        f"{p}/dyn OFF COMP RMS LOG 0.0 3.0 1 0.00 10 10.0 151 POST 100 OFF",
        f"{p}/dyn/filter OFF 3.0 990.9",
        f"{p}/insert ON PRE FX5L",
        f"{p}/eq ON",
    ]
    lines.extend(_eq_lines(p, OUTPUT_EQ))
    lines.extend((f"{p}/mix ON 0.0 +0", f"{p}/grp %00000000 %000000"))
    lines.append("/fx/5 GEQ")
    # GEQ uses 32 active values (31 bands + master); pad the scene row to 64.
    lines.append("/fx/5/par " + " ".join(["0.0"] * 64))
    return lines


@dataclass
class BlankSceneDocument:
    """A SCN payload with a deliberately bounded, documented reset scope."""

    text: str
    path: str = ""

    @classmethod
    def create(cls) -> "BlankSceneDocument":
        lines = [HEADER]
        for number in range(1, INPUTS.count + 1):
            lines.extend(_input_lines(number))
        for number in range(1, BUSES.count + 1):
            lines.extend(_bus_lines(number))
        for number in range(1, MATRICES.count + 1):
            lines.extend(_matrix_lines(number))
        lines.extend(_main_lr_lines())
        return cls("\n".join(lines) + "\n")

    @property
    def data(self) -> bytes:
        return self.text.encode("utf-8")

    @property
    def lines(self) -> list[str]:
        return self.text.splitlines()

    def set_main_geq_band(self, band: int, gain_db: float) -> None:
        if not 1 <= band <= 31:
            raise ValueError("GEQ band must be between 1 and 31")
        gain = float(gain_db)
        if not -15.0 <= gain <= 15.0:
            raise ValueError("GEQ gain must be between -15 and +15 dB")
        lines = self.text.splitlines()
        par_index = next((i for i, line in enumerate(lines)
                          if line.startswith("/fx/5/par ")), None)
        if par_index is None:
            raise ValueError("Main L/R GEQ parameter row missing")
        values = lines[par_index].split()[1:]
        if len(values) != 64:
            raise ValueError("Main L/R GEQ parameter row is malformed")
        values[band - 1] = f"{gain:+.1f}"
        lines[par_index] = "/fx/5/par " + " ".join(values)
        self.text = "\n".join(lines) + "\n"

    def validate(self) -> list[str]:
        issues: list[str] = []
        if not self.text.startswith("#4.0#"):
            issues.append("Beklenmeyen X32 SCN başlığı.")
        if not self.text.endswith("\n") or "\r" in self.text:
            issues.append("SCN satır sonları LF olmalı.")
        addresses = []
        for line in self.lines[1:]:
            if line.startswith("/"):
                addresses.append(line.split(None, 1)[0])
        duplicates = sorted({a for a in addresses if addresses.count(a) > 1})
        if duplicates:
            issues.append("Tekrarlanan adresler: " + ", ".join(duplicates[:8]))
        for name, expected in (("ch", 32), ("bus", 16), ("mtx", 6)):
            found = sum(1 for a in addresses if re.fullmatch(rf"/{name}/\d{{2}}/config", a))
            if found != expected:
                issues.append(f"{name} config adresleri: {found}/{expected}.")
        if "/main/st/config" not in addresses:
            issues.append("Main L/R config adresi eksik.")
        if "/main/st/insert" not in addresses:
            issues.append("Main L/R insert adresi eksik.")
        if "/fx/5" not in addresses:
            issues.append("Main L/R GEQ effect type satırı eksik.")
        fxpar = next((line for line in self.lines if line.startswith("/fx/5/par ")), "")
        if len(fxpar.split()) != 65:
            issues.append("Main L/R GEQ, 64 parametre alanı içermeli.")
        elif any(float(value) != 0.0 for value in fxpar.split()[1:]):
            issues.append("Main L/R GEQ parametreleri 0 dB olmalı.")
        matrix_inserts = [line for line in self.lines if line.startswith("/mtx/") and "/insert " in line]
        if len(matrix_inserts) != 6 or any("FX" in line for line in matrix_inserts):
            issues.append("Matrix insertleri GEQ içermemeli.")
        return issues

    def save_verified(self, path: str) -> int:
        issues = self.validate()
        if issues:
            raise ValueError("SCN doğrulaması başarısız: " + "; ".join(issues))
        target = Path(path)
        payload = self.data
        target.write_bytes(payload)
        if target.read_bytes() != payload:
            raise IOError("Kaydedilen SCN byte düzeyinde yeniden doğrulanamadı.")
        self.path = str(target)
        return len(payload)
