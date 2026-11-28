"""Sheet layout inside FreeCAD, headless.

    tests/run_freecad.sh tests/freecad_layout_check.py

Nests a parametric Box's blank on a sheet (separate cuts, then common
line), checks the Part's properties against the pure-Python layout, the
cut sketch's total length against KnifeLength, the Sheet sketch, that the
sketches solve, and that the Part's pattern exports. Prints
PAPERFOLD-LAYOUT-OK.
"""

import os
import traceback

repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

import freecad  # noqa: E402

pkg = os.path.join(repo, "freecad")
if pkg not in freecad.__path__:
    freecad.__path__.append(pkg)

import FreeCAD as App  # noqa: E402

from freecad.paperfold.core.export import to_cff2, to_dxf  # noqa: E402
from freecad.paperfold.core.layout import nest  # noqa: E402
from freecad.paperfold.fc import make_parametric_box, make_sheet_layout, pattern_of  # noqa: E402

try:
    doc = App.newDocument("LayoutCheck")
    box = make_parametric_box("A20.20.03.01", 60, 30, 120, 0.5, doc=doc)
    doc.recompute()
    for common in (False, True):
        part = make_sheet_layout(box, 700, 500, common_line=common, doc=doc)
        ref = nest(pattern_of(box), 700, 500, common_line=common)
        d = ref.metadata["layout"]
        assert part.Count == d["count"] >= 2, (part.Count, d["count"])
        assert abs(part.YieldPercent - 100 * d["yield"]) < 1e-9
        assert part.CommonLine == common
        sk = {getattr(o, "LineClass", "Sheet" if o.Name.endswith("_Sheet") else o.Name): o
              for o in part.Group}
        cut = sk["Cut"]
        total = sum(e.Length for e in cut.Shape.Edges)
        assert abs(total - part.KnifeLength.Value) < 1e-6 * total, (total, part.KnifeLength)
        assert all(o.Shape.isValid() for o in part.Group)
        sheet = sk["Sheet"]
        assert len(sheet.Geometry) == 4
        bb = sheet.Shape.BoundBox
        assert (bb.XLength, bb.YLength) == (700, 500)
        cbb = cut.Shape.BoundBox
        assert cbb.XMin >= 10 - 1e-6 and cbb.XMax <= 690 + 1e-6
        assert cbb.YMin >= 10 - 1e-6 and cbb.YMax <= 490 + 1e-6
        pat = pattern_of(part)
        assert pat.metadata["layout"]["count"] == part.Count
        assert "CUT" in to_dxf(pat) and to_cff2(pat).startswith("$BOF")
        print(f"common_line={common}: {part.Summary}; cut sketch {total:.1f} mm = KnifeLength")
    print("PAPERFOLD-LAYOUT-OK")
except Exception:  # noqa: BLE001
    traceback.print_exc()
    print("PAPERFOLD-LAYOUT-FAILED")
