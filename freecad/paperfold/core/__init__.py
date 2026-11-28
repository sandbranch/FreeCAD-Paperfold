"""Pure-Python geometry core. Never imports FreeCAD.

Coordinates are in millimetres on the flat blank, with x to the right and
y up (mathematical orientation). Exporters that need y down (SVG) flip it
themselves.
"""

from .pattern import (
    Edge,
    EdgeRole,
    FlatPattern,
    Fold,
    LineType,
    Panel,
    PanelKind,
)
from .styles import STYLES, get_style

__all__ = [
    "Edge",
    "EdgeRole",
    "FlatPattern",
    "Fold",
    "LineType",
    "Panel",
    "PanelKind",
    "STYLES",
    "get_style",
]
