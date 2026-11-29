"""Every registered style inside FreeCAD, headless.

    tests/run_freecad.sh tests/freecad_styles_check.py

For each style in the registry: a parametric Box regenerates, its face
area equals the pattern's ``blank_area()`` (slots taken off, several
blanks counted), the four line sketches carry every edge, a fold preview
gives one valid solid per panel at 0, 0.5 and 1, OCCT's interference
volumes at 1 agree with the pure-Python check pair by pair, CheckOK
matches, and a style switch on one Box goes through every style. Prints
PAPERFOLD-STYLES-OK (FreeCADCmd exits 0 even after an exception).
"""

import os
import traceback

repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

import freecad  # noqa: E402

pkg = os.path.join(repo, "freecad")
if pkg not in freecad.__path__:
    freecad.__path__.append(pkg)

import FreeCAD as App  # noqa: E402

from freecad.paperfold.core import STYLES  # noqa: E402
from freecad.paperfold.core import fold as kin  # noqa: E402
from freecad.paperfold.fc import make_fold_preview, make_parametric_box, pattern_of  # noqa: E402
from freecad.paperfold.fc.feature import line_sketches, set_style  # noqa: E402


def dims(code):
    if code.startswith("ECMA B"):  # trays
        return (200, 150, 50, 0.5)
    return (60, 30, 120, 0.5) if code.startswith("ECMA") else (300, 200, 150, 4)


def check_style(doc, code):
    d = dims(code)
    box = make_parametric_box(code, *d, doc=doc)
    doc.recompute()
    pat = pattern_of(box)
    area = pat.blank_area()
    assert abs(box.Shape.Area - area) < 1e-6 * area, (code, box.Shape.Area, area)
    nedges = sum(len(s.Geometry) for s in line_sketches(box))
    assert nedges == len(pat.edges), (code, nedges, len(pat.edges))
    pv = make_fold_preview(box, 1.0)
    n = len(pat.panels)
    for f in (0.0, 0.5, 1.0):
        pv.Fraction = f
        doc.recompute()
        s = pv.Shape
        assert s.isValid() and len(s.Solids) == n, (code, f, len(s.Solids), n)
        assert all(so.isValid() and so.Volume > 0 for so in s.Solids), (code, f)
    rep = kin.check(pat)
    py = {frozenset((a, b)): v for a, b, v in rep["interferences"]}
    occ = {}
    for item in pv.Interferences:
        names, vol = item.split(": ")
        a, b = names.split(" / ")
        occ[frozenset((a, b))] = float(vol.split()[0])
    assert set(py) == set(occ), (code, py, occ)
    for k in py:
        assert abs(py[k] - occ[k]) <= max(1e-3, 1e-3 * py[k]), (code, k, py[k], occ[k])
    assert pv.CheckOK == rep["ok"] and pv.CheckOK, (code, list(pv.Report))
    print(f"[{code}] box face {box.Shape.Area:.1f} mm^2 = blank_area, {nedges} edges in "
          f"sketches, {n} panel solids valid at 0/0.5/1, OCCT matches core on "
          f"{len(occ)} pair(s), unexpected {pv.InterferenceVolume:.4g} mm^3, "
          f"expected {pv.ExpectedVolume:.4g} mm^3, CheckOK {pv.CheckOK}")
    print(f"[{code}]   " + "\n[{code}]   ".join(pv.Report).replace("{code}", code))


try:
    assert not App.GuiUp
    doc = App.newDocument("StylesCheck")
    for code in STYLES:
        check_style(doc, code)
    # one Box through every style
    box = make_parametric_box("0201", 300, 200, 150, 4, doc=doc)
    for code in STYLES:
        set_style(box, code)
        box.BoardThickness = dims(code)[3]
        try:
            STYLES[code](box.Length.Value, box.Width.Value, box.Height.Value, dims(code)[3])
        except ValueError:  # B40.22.00.61 cannot be taller than half its depth
            box.Length, box.Width, box.Height = dims(code)[:3]
        doc.recompute()
        bad = [o.Label for o in doc.Objects if "Invalid" in o.State]
        assert not bad, (code, bad)
        assert abs(box.Shape.Area - pattern_of(box).blank_area()) < 1e-3 * box.Shape.Area
    print("style switch through", len(STYLES), "styles: all valid")
    # grain / flute direction sketch
    from freecad.paperfold.fc import make_box  # noqa: E402
    from freecad.paperfold.fc.feature import child_sketches, grain_sketch  # noqa: E402

    gbox = make_parametric_box("0201", 300, 200, 150, 4, doc=doc, flute_direction="vertical")
    doc.recompute()
    g = grain_sketch(gbox)
    assert g is not None and len(g.Geometry) == 5 and g.GrainKind == "FD", g
    assert g.GrainAxis == "y" and g.Shape.isValid()
    assert len(child_sketches(gbox)) == 5 and g not in line_sketches(gbox)
    gbox.FluteDirection = "unspecified"
    doc.recompute()
    assert len(g.Geometry) == 0 and g.GrainKind == ""
    set_style(gbox, "A20.20.03.01")
    gbox.Grain = "horizontal"
    gbox.BoardThickness = 0.5
    doc.recompute()
    assert len(g.Geometry) == 5 and g.GrainKind == "MD" and g.GrainAxis == "x"
    part = make_box("0410", 300, 200, 150, 4, doc=doc, flute_direction="horizontal")
    assert any(o.Label.endswith("Grain") and len(o.Geometry) == 5 for o in part.Group)
    print("grain sketch: FD vertical 5 lines, cleared when unspecified, MD after a "
          "style switch, static make_box too")
    # specification sheet from a Box and from a static Part, headless
    from freecad.paperfold.fc.spec import write_spec_sheet  # noqa: E402

    out_dir = os.path.join(os.getcwd(), "renders")
    for obj, name in ((gbox, "spec_box.pdf"), (part, "spec_part.svg")):
        path = write_spec_sheet(obj, os.path.join(out_dir, name), board="test board, kvalitet ÅÄÖ")
        head = open(path, "rb").read(64)
        assert head.startswith(b"%PDF-1.4") or b"<svg" in head, (path, head)
        print("spec sheet:", path, os.path.getsize(path))
    svg = open(os.path.join(out_dir, "spec_part.svg"), encoding="utf-8").read()
    assert "FEFCO 0410" in svg and "test board, kvalitet ÅÄÖ" in svg and "FD" in svg
    print("PAPERFOLD-STYLES-OK")
except Exception:  # noqa: BLE001
    traceback.print_exc()
    print("PAPERFOLD-STYLES-FAILED")
