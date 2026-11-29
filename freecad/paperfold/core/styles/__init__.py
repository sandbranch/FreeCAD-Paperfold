"""Style generators, keyed by the standard's own code.

Every style module exposes
``generate(length, width, height, board_thickness, **kwargs) -> FlatPattern``
so adding a style is additive: write the module, register it here.
"""

from __future__ import annotations

from typing import Callable

from ..params import StyleSchema
from ..pattern import FlatPattern
from . import ecma_a01_01_00_00, ecma_a10_10_03_03, ecma_a20_20_01_01, ecma_a20_20_03_01, ecma_a20_21_03_03, ecma_a55_20_01_03, ecma_a60_20_00_03, ecma_b20_01_00_50, ecma_b40_20_00_00, ecma_b40_22_00_61, fefco_0200, fefco_0201, fefco_0203, fefco_0215, fefco_0216, fefco_0301, fefco_0320, fefco_0409, fefco_0410, fefco_0421, fefco_0426, fefco_0427, fefco_0427_1, fefco_0601, fefco_0711

Generator = Callable[..., FlatPattern]

STYLES: dict[str, Generator] = {
    "FEFCO 0200": fefco_0200.generate,
    "FEFCO 0201": fefco_0201.generate,
    "FEFCO 0203": fefco_0203.generate,
    "FEFCO 0215": fefco_0215.generate,
    "FEFCO 0216": fefco_0216.generate,
    "FEFCO 0301": fefco_0301.generate,
    "FEFCO 0320": fefco_0320.generate,
    "FEFCO 0409": fefco_0409.generate,
    "FEFCO 0410": fefco_0410.generate,
    "FEFCO 0421": fefco_0421.generate,
    "FEFCO 0426": fefco_0426.generate,
    "FEFCO 0427": fefco_0427.generate,
    "FEFCO 0427.1": fefco_0427_1.generate,
    "FEFCO 0601": fefco_0601.generate,
    "FEFCO 0711": fefco_0711.generate,
    "ECMA A01.01.00.00": ecma_a01_01_00_00.generate,
    "ECMA A10.10.03.03": ecma_a10_10_03_03.generate,
    "ECMA A20.20.01.01": ecma_a20_20_01_01.generate,
    "ECMA A20.20.03.01": ecma_a20_20_03_01.generate,
    "ECMA A20.21.03.03": ecma_a20_21_03_03.generate,
    "ECMA A55.20.01.03": ecma_a55_20_01_03.generate,
    "ECMA A60.20.00.03": ecma_a60_20_00_03.generate,
    "ECMA B20.01.00.50": ecma_b20_01_00_50.generate,
    "ECMA B40.20.00.00": ecma_b40_20_00_00.generate,
    "ECMA B40.22.00.61": ecma_b40_22_00_61.generate,
}

# Declared parameter schema per style, same keys as STYLES.
SCHEMAS: dict[str, StyleSchema] = {
    "FEFCO 0200": fefco_0200.SCHEMA,
    "FEFCO 0201": fefco_0201.SCHEMA,
    "FEFCO 0203": fefco_0203.SCHEMA,
    "FEFCO 0215": fefco_0215.SCHEMA,
    "FEFCO 0216": fefco_0216.SCHEMA,
    "FEFCO 0301": fefco_0301.SCHEMA,
    "FEFCO 0320": fefco_0320.SCHEMA,
    "FEFCO 0409": fefco_0409.SCHEMA,
    "FEFCO 0410": fefco_0410.SCHEMA,
    "FEFCO 0421": fefco_0421.SCHEMA,
    "FEFCO 0426": fefco_0426.SCHEMA,
    "FEFCO 0427": fefco_0427.SCHEMA,
    "FEFCO 0427.1": fefco_0427_1.SCHEMA,
    "FEFCO 0601": fefco_0601.SCHEMA,
    "FEFCO 0711": fefco_0711.SCHEMA,
    "ECMA A01.01.00.00": ecma_a01_01_00_00.SCHEMA,
    "ECMA A10.10.03.03": ecma_a10_10_03_03.SCHEMA,
    "ECMA A20.20.01.01": ecma_a20_20_01_01.SCHEMA,
    "ECMA A20.20.03.01": ecma_a20_20_03_01.SCHEMA,
    "ECMA A20.21.03.03": ecma_a20_21_03_03.SCHEMA,
    "ECMA A55.20.01.03": ecma_a55_20_01_03.SCHEMA,
    "ECMA A60.20.00.03": ecma_a60_20_00_03.SCHEMA,
    "ECMA B20.01.00.50": ecma_b20_01_00_50.SCHEMA,
    "ECMA B40.20.00.00": ecma_b40_20_00_00.SCHEMA,
    "ECMA B40.22.00.61": ecma_b40_22_00_61.SCHEMA,
}


def style_key(code: str) -> str:
    """Canonical registry key for a code, e.g. ``"0201"`` -> ``"FEFCO 0201"``."""
    key = code.strip().upper()
    for name in STYLES:
        if key == name.upper() or key == name.split()[-1].upper():
            return name
    raise KeyError(f"unknown style {code!r}; known: {', '.join(STYLES)}")


def get_style(code: str) -> Generator:
    """Look up a generator by code, e.g. ``"FEFCO 0201"``, ``"0201"`` or
    ``"A20.20.03.01"``."""
    return STYLES[style_key(code)]


def get_schema(code: str) -> StyleSchema:
    """The declared parameter schema for a style code."""
    return SCHEMAS[style_key(code)]
