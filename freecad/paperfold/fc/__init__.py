"""FreeCAD document layer: builds sketches from core FlatPatterns.

Imports FreeCAD, Part and Sketcher, so it only loads inside FreeCAD (the
geometry core stays importable without it). App level only, so it works in
FreeCADCmd; the later task panel UI lives in ``gui``.
"""

from .sketch import build, make_box

__all__ = ["build", "make_box"]
