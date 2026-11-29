"""Sheet layout in FreeCAD: nest a Box's blank on a sheet as one Part.

``make_sheet_layout(source, width, height, ...)`` runs the pure-Python
``core.layout.nest`` on the source's pattern (a parametric Box, one of its
sketches, or a static ``make_box`` Part) and builds the result with the
same sketch builder as ``make_box``: one ``App::Part`` with the line class
sketches of every copy, plus a ``Sheet`` sketch (the sheet's edge, grey,
not a die line) and read-only properties with the count, the yield and
the knife length. The Part carries the layout pattern as ``PatternJSON``,
so the Export dieline command exports the whole sheet.

The layout is a snapshot: it does not follow later edits of the Box (run
the command again).
"""

from __future__ import annotations

import FreeCAD as App
import Part

from ..core.layout import nest, summary
from . import sketch as _sk
from .feature import QT_TRANSLATE_NOOP, pattern_of

GROUP = "Sheet layout"


def make_sheet_layout(source, width: float, height: float, *, gutter: float = 5.0,
                      margin: float = 10.0, common_line: bool = False,
                      head_to_tail: bool = True, rotations=None, doc=None):
    """Nest the source's blank on a ``width`` x ``height`` sheet; return the
    Part. Raises ValueError when no copy fits."""
    pattern = source if hasattr(source, "panels") else pattern_of(source)
    lay = nest(pattern, width, height, gutter=gutter, margin=margin,
               common_line=common_line, head_to_tail=head_to_tail, rotations=rotations)
    doc = doc or getattr(source, "Document", None) or App.ActiveDocument
    label = "Sheet_" + pattern.style.split()[-1].replace(".", "_")
    part = _sk.build(lay, doc=doc, name=label)
    d = lay.metadata["layout"]
    sheet = doc.addObject("Sketcher::SketchObject", f"{part.Name}_Sheet")
    sheet.Label = f"{label} Sheet"
    W, H = d["sheet"]
    pts = [App.Vector(0, 0, 0), App.Vector(W, 0, 0), App.Vector(W, H, 0), App.Vector(0, H, 0)]
    sheet.addGeometry([Part.LineSegment(pts[i], pts[(i + 1) % 4]) for i in range(4)], False)
    part.addObject(sheet)
    props = [
        ("SheetWidth", "App::PropertyLength",
         QT_TRANSLATE_NOOP("App::Property", "Sheet width"), W),
        ("SheetHeight", "App::PropertyLength",
         QT_TRANSLATE_NOOP("App::Property", "Sheet height"), H),
        ("Margin", "App::PropertyLength",
         QT_TRANSLATE_NOOP("App::Property", "Clear margin round the sheet edge"), d["margin"]),
        ("Gutter", "App::PropertyLength",
         QT_TRANSLATE_NOOP("App::Property", "Gap between blanks (0 with common line)"),
         d["gutter"]),
        ("CommonLine", "App::PropertyBool",
         QT_TRANSLATE_NOOP("App::Property", "Coinciding cut lines merged"), d["common_line"]),
        ("HeadToTail", "App::PropertyBool",
         QT_TRANSLATE_NOOP("App::Property", "Copies laid in pairs, one turned 180 degrees"),
         d["head_to_tail"]),
        ("Count", "App::PropertyInteger",
         QT_TRANSLATE_NOOP("App::Property", "Blanks on the sheet"), d["count"]),
        ("YieldPercent", "App::PropertyFloat",
         QT_TRANSLATE_NOOP("App::Property", "Board in the blanks as a share of the sheet, %"),
         100 * d["yield"]),
        ("YieldUsedPercent", "App::PropertyFloat",
         QT_TRANSLATE_NOOP("App::Property",
                           "Board in the blanks as a share of the area the layout uses, %"),
         100 * d["yield_used"]),
        ("KnifeLength", "App::PropertyLength",
         QT_TRANSLATE_NOOP("App::Property", "Total cut length on the sheet"),
         d["knife_length"]),
        ("Summary", "App::PropertyString",
         QT_TRANSLATE_NOOP("App::Property", "One line summary"), summary(lay)),
    ]
    for name, typ, doc_, value in props:
        part.addProperty(typ, name, GROUP, doc_)
        setattr(part, name, value)
        part.setEditorMode(name, 1)
    doc.recompute()
    if App.GuiUp:
        vo = getattr(sheet, "ViewObject", None)
        if vo is not None:
            vo.LineColor = (0.6, 0.6, 0.6)
            vo.LineWidth = 1.0
    return part


def is_layout(obj) -> bool:
    return "Count" in getattr(obj, "PropertiesList", ()) and \
        "SheetWidth" in getattr(obj, "PropertiesList", ())
