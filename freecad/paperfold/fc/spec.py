"""Specification sheet of a PaperFold object (App level, works in
FreeCADCmd). The sheet itself is laid out and written by the pure-Python
``core.spec``; TechDraw is not used because its PDF export needs the GUI
(see ``core.spec``)."""

from __future__ import annotations

import FreeCAD as App

from ..core import spec as _spec
from .feature import pattern_of


def write_spec_sheet(obj, path: str, **kwargs) -> str:
    """Write the sheet of ``obj`` (a Box, one of its sketches, or a static
    make_box Part) to ``path`` (.pdf or .svg). Keyword arguments go to
    :func:`core.spec.layout` (sheet, scale, board, customer, job,
    drawing_no, drawn_by, date, title); the drawing number defaults to the
    object's label."""
    pattern = pattern_of(obj)
    kwargs.setdefault("drawing_no", obj.Label)
    doc = getattr(obj, "Document", None)
    if doc is not None and doc.FileName:
        kwargs.setdefault("job", doc.Label)
    out = _spec.write(pattern, path, **kwargs)
    App.Console.PrintLog(f"PaperFold: spec sheet {out}\n")
    return out
