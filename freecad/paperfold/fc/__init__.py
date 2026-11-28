"""FreeCAD document layer: builds sketches from core FlatPatterns.

Imports FreeCAD, Part and Sketcher, so it only loads inside FreeCAD (the
geometry core stays importable without it). App level only, so it works in
FreeCADCmd; the task panel and commands live in ``gui``.

* :func:`make_box`: static sketches in an ``App::Part`` (milestone 2).
* :func:`make_parametric_box`: a parametric Box feature whose sketches
  regenerate when its properties change (milestone 4).
"""

from .feature import make_parametric_box, pattern_of, remove_box
from .sketch import build, make_box

__all__ = ["build", "make_box", "make_parametric_box", "pattern_of", "remove_box"]
