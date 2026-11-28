"""Style generators, keyed by the standard's own code.

Every style module exposes
``generate(length, width, height, board_thickness, **kwargs) -> FlatPattern``
so adding a style is additive: write the module, register it here.
"""

from __future__ import annotations

from typing import Callable

from ..pattern import FlatPattern
from . import fefco_0201

Generator = Callable[..., FlatPattern]

STYLES: dict[str, Generator] = {
    "FEFCO 0201": fefco_0201.generate,
}


def get_style(code: str) -> Generator:
    """Look up a generator by code, e.g. ``"FEFCO 0201"`` or ``"0201"``."""
    key = code.strip().upper()
    for name, gen in STYLES.items():
        if key == name.upper() or key == name.split()[-1].upper():
            return gen
    raise KeyError(f"unknown style {code!r}; known: {', '.join(STYLES)}")
