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
from .params import Param, StyleSchema
from .styles import SCHEMAS, STYLES, get_schema, get_style, style_key

__all__ = [
    "Edge",
    "EdgeRole",
    "FlatPattern",
    "Fold",
    "LineType",
    "Panel",
    "PanelKind",
    "Param",
    "SCHEMAS",
    "STYLES",
    "StyleSchema",
    "get_schema",
    "get_style",
    "style_key",
]
