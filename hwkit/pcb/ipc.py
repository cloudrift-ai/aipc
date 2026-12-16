"""Copper sizing formulas shared by the generators (host Python) and the PCB scripts (KiCad's Python).

Pure Python on purpose: KiCad's Flatpak Python imports this file too, and it has no numpy.

- ``ipc2152_width``: track width for a current at a temperature rise, from the widely used curve fit to IPC-2152's
  baseline chart (a track in still air, no plane nearby). That baseline is conservative for a track with a pour or
  plane on the next layer, which only lowers the rise (docs/pcb.md, Electrical).
- ``ipc2221_width``: IPC-2221's older external-track curve, kept as a cross-check.
- ``via_amps``: what one plated via carries at a temperature rise, taken as an internal conductor of the barrel's
  cross-section on the IPC-2152 baseline (an estimate; vias in arrays with planes run cooler).
- ``rho``: copper resistivity at a temperature (IEC 60028: 1.72e-8 ohm m at 20 C, +0.393 %/C).
"""

from __future__ import annotations

import math

OZ_M = 35e-6  # copper thickness per oz, m
MIL2_PER_MM2 = 1550.0031


def rho(temp_c: float) -> float:
    """Copper resistivity (ohm m) at temp_c."""
    return 1.72e-8 * (1 + 0.00393 * (temp_c - 20.0))


def ipc2152_area_mil2(amps: float, rise_c: float) -> float:
    """Conductor cross-section (mil^2) for a current at a rise, IPC-2152 baseline curve fit."""
    return (117.555 * rise_c**-0.913 + 1.15) * amps ** (0.84 * rise_c**-0.018 + 1.159)


def ipc2152_width(amps: float, oz: float, rise_c: float = 10.0) -> float:
    """Least track width (mm) for a current in copper of the given weight at rise_c."""
    return ipc2152_area_mil2(amps, rise_c) / (1.378 * oz) * 0.0254


def ipc2152_amps(area_mm2: float, rise_c: float = 10.0) -> float:
    """Current (A) a conductor of the given cross-section carries at rise_c, inverting the IPC-2152 fit."""
    area_mil2 = area_mm2 * MIL2_PER_MM2
    k = 117.555 * rise_c**-0.913 + 1.15
    return (area_mil2 / k) ** (1 / (0.84 * rise_c**-0.018 + 1.159))


def ipc2221_width(amps: float, oz: float, rise_c: float = 10.0, internal: bool = False) -> float:
    """Least track width (mm), IPC-2221 (external k = 0.048, internal k = 0.024) at rise_c."""
    k = 0.024 if internal else 0.048
    area_mil2 = (amps / (k * rise_c**0.44)) ** (1 / 0.725)
    return area_mil2 / (1.378 * oz) * 0.0254


def via_area_mm2(drill_mm: float, plating_mm: float) -> float:
    """Copper cross-section of a plated via barrel (mm^2)."""
    r = drill_mm / 2
    return math.pi * ((r + plating_mm) ** 2 - r**2)


def via_amps(drill_mm: float, plating_mm: float, rise_c: float = 10.0) -> float:
    """Current one via carries at rise_c (estimate: the barrel as a conductor on the IPC-2152 baseline)."""
    return ipc2152_amps(via_area_mm2(drill_mm, plating_mm), rise_c)


def via_ohm(drill_mm: float, plating_mm: float, length_mm: float, temp_c: float) -> float:
    """Resistance of one via barrel over length_mm at temp_c."""
    return rho(temp_c) * (length_mm / 1000) / (via_area_mm2(drill_mm, plating_mm) * 1e-6)
