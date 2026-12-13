"""Unit conversion utilities for VastuCAD.

Canonical internal geometry is stored strictly in millimetres (mm) and square millimetres (mm^2).
Supports: mm, m, ft, in, sq_m, sq_ft, cents, acres.
"""

from typing import Literal

LengthUnit = Literal["mm", "m", "ft", "in"]
AreaUnit = Literal["sq_mm", "sq_m", "sq_ft", "cents", "acres"]

MM_PER_METER = 1000.0
MM_PER_INCH = 25.4
MM_PER_FOOT = 304.8

SQ_MM_PER_SQ_M = 1_000_000.0
SQ_MM_PER_SQ_FT = 92_903.04
SQ_M_PER_CENT = 40.468564224  # 1/100th of an acre (435.6 sq.ft)
SQ_M_PER_ACRE = 4046.8564224


def to_mm(value: float, unit: LengthUnit) -> float:
    if unit == "mm":
        return float(value)
    if unit == "m":
        return float(value) * MM_PER_METER
    if unit == "ft":
        return float(value) * MM_PER_FOOT
    if unit == "in":
        return float(value) * MM_PER_INCH
    raise ValueError(f"Unsupported length unit: {unit}")


def from_mm(mm_value: float, unit: LengthUnit) -> float:
    if unit == "mm":
        return float(mm_value)
    if unit == "m":
        return float(mm_value) / MM_PER_METER
    if unit == "ft":
        return float(mm_value) / MM_PER_FOOT
    if unit == "in":
        return float(mm_value) / MM_PER_INCH
    raise ValueError(f"Unsupported length unit: {unit}")


def area_to_sq_m(value: float, unit: AreaUnit) -> float:
    if unit == "sq_mm":
        return float(value) / SQ_MM_PER_SQ_M
    if unit == "sq_m":
        return float(value)
    if unit == "sq_ft":
        return float(value) * 0.09290304
    if unit == "cents":
        return float(value) * SQ_M_PER_CENT
    if unit == "acres":
        return float(value) * SQ_M_PER_ACRE
    raise ValueError(f"Unsupported area unit: {unit}")


def sq_m_to_area(sq_m: float, unit: AreaUnit) -> float:
    if unit == "sq_mm":
        return float(sq_m) * SQ_MM_PER_SQ_M
    if unit == "sq_m":
        return float(sq_m)
    if unit == "sq_ft":
        return float(sq_m) / 0.09290304
    if unit == "cents":
        return float(sq_m) / SQ_M_PER_CENT
    if unit == "acres":
        return float(sq_m) / SQ_M_PER_ACRE
    raise ValueError(f"Unsupported area unit: {unit}")
