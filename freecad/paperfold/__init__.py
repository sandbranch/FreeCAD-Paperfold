"""PaperFold: parametric FEFCO/ECMA packaging dielines for FreeCAD.

``freecad`` itself is a namespace package (no ``__init__.py``), following
FreeCAD's current addon template. This package must stay importable
without FreeCAD: the geometry lives in :mod:`freecad.paperfold.core`, and
the GUI layer (later milestones) will only be imported by FreeCAD.
"""

__version__ = "0.1.0.dev0"
