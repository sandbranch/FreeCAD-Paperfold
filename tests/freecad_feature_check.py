"""Check the parametric Box feature and DXF export inside FreeCAD, headless.

    flatpak run --command=FreeCADCmd org.freecad.FreeCAD tests/freecad_feature_check.py

Prints PAPERFOLD-FEATURE-OK at the end (FreeCADCmd exits 0 even after an
exception, so callers must grep for it). Writes renders/feature_check.FCStd
and renders/feature_*.dxf / .svg.
"""

import math
import os
import sys
import traceback

repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
out = os.path.join(repo, "renders")
os.makedirs(out, exist_ok=True)

import freecad  # noqa: E402

pkg = os.path.join(repo, "freecad")
if pkg not in freecad.__path__:
    freecad.__path__.append(pkg)

import FreeCAD as App  # noqa: E402

from freecad.paperfold.core import LineType, get_style  # noqa: E402
from freecad.paperfold.core.export import export  # noqa: E402
from freecad.paperfold.fc import make_parametric_box, pattern_of  # noqa: E402
from freecad.paperfold.fc.feature import line_sketches, option_properties, set_style  # noqa: E402
from freecad.paperfold.fc.sketch import class_groups  # noqa: E402


def counts(box):
    return {sk.LineClass: len(sk.Geometry) for sk in line_sketches(box)}


def check_matches(box, code, dims, kw):
    pat = get_style(code)(*dims, **kw)
    want = {k: len(v) for k, v in class_groups(pat).items()}
    assert counts(box) == want, (counts(box), want)
    for sk in line_sketches(box):
        assert "Invalid" not in sk.State and "Error" not in sk.State, (sk.Label, sk.State)
        if sk.Geometry:
            assert sk.Shape.isValid()
            assert abs(sk.Shape.Length - sum(pat.edges[i].length for i in sk.EdgeIndex)) < 1e-6
    area = abs(pat.outline_area())
    assert abs(box.Shape.Area - area) < 1e-6 * area, (box.Shape.Area, area)
    assert abs(box.BlankWidth.Value - pat.blank_size[0]) < 1e-9
    return pat


def untouched(doc):
    bad = [(o.Label, o.State) for o in doc.Objects if "Touched" in o.State or "Invalid" in o.State]
    assert not bad, bad


try:
    assert not App.GuiUp
    doc = App.newDocument("FeatureCheck")

    # 1. create
    box = make_parametric_box("0201", 300, 200, 150, 4, doc=doc, joint_gap=5)
    assert len(line_sketches(box)) == 4
    check_matches(box, "0201", (300, 200, 150, 4), {"joint_gap": 5})
    untouched(doc)
    assert doc.recompute() == 0, "second recompute did work: something re-touches"
    print("create:", counts(box), "face area", round(box.Shape.Area, 3),
          "blank", box.BlankWidth, box.BlankHeight)

    # 2. auto option resolved and written back
    assert box.SlotWidthAuto and abs(box.SlotWidth.Value - 4) < 1e-9
    assert abs(box.HeightAllowance.Value - 8) < 1e-9
    box.BoardThickness = 5
    doc.recompute()
    assert abs(box.SlotWidth.Value - 5) < 1e-9, box.SlotWidth
    check_matches(box, "0201", (300, 200, 150, 5), {"joint_gap": 5})
    untouched(doc)
    box.SlotWidthAuto = False
    box.SlotWidth = 6
    doc.recompute()
    assert pattern_of(box).metadata["slot_width"] == 6
    check_matches(box, "0201", (300, 200, 150, 5), {"joint_gap": 5, "slot_width": 6})
    print("auto: slot width follows T until overridden; override 6 mm used")

    # 3. edit a main dimension
    before = box.Shape.Area
    box.Height = 180
    doc.recompute()
    check_matches(box, "0201", (300, 200, 180, 5), {"joint_gap": 5, "slot_width": 6})
    assert box.Shape.Area > before
    untouched(doc)
    print("height 150 -> 180: area", round(before, 1), "->", round(box.Shape.Area, 1))

    # 4. invalid input marks the Box, valid input recovers
    box.Length = 0.0
    doc.recompute()
    assert "Invalid" in box.State or "Error" in box.State, box.State
    print("invalid length: Box state", box.State)
    box.Length = 300
    doc.recompute()
    untouched(doc)

    # 5. switch style: option properties follow the schema
    box.JointGap = 7  # not ECMA's default; set_style must reset it
    set_style(box, "A20.20.03.01")
    assert box.JointGapAuto
    assert "TuckLength" in option_properties(box) and "JointPanel" not in option_properties(box)
    box.Length, box.Width, box.Height, box.BoardThickness = 60, 30, 120, 0.5
    box.Dimensions = "inside"
    doc.recompute()
    pat = check_matches(box, "ECMA A20.20.03.01", (60, 30, 120, 0.5), {"dimensions": "inside"})
    cut = next(sk for sk in line_sketches(box) if sk.LineClass == "Cut")
    arcs = [g for g in cut.Geometry if "ArcOfCircle" in g.TypeId]
    assert len(arcs) == 4 == sum(e.is_arc for e in pat.edges)
    assert box.ViewedFrom == "outside"
    assert len(cut.Shape.Wires) == 1 and cut.Shape.Wires[0].isClosed()
    untouched(doc)
    print("style -> ECMA:", counts(box), "arcs", len(arcs), "options",
          len(option_properties(box)))

    # 6. placement follows the Box
    x0 = cut.Shape.BoundBox.XMin
    box.Placement = App.Placement(App.Vector(100, 50, 0), App.Rotation())
    doc.recompute()
    assert abs(cut.Shape.BoundBox.XMin - (x0 + 100)) < 1e-6, (cut.Shape.BoundBox, x0)
    assert abs(box.Shape.BoundBox.XMin - (x0 + 100)) < 1e-6
    print("placement: sketches and face moved by (100, 50)")

    # 7. export from the document, read back with FreeCAD's own DXF importer
    pat = pattern_of(cut)
    dxf = export(pat, os.path.join(out, "feature_ecma.dxf"))
    export(pat, os.path.join(out, "feature_ecma.svg"))
    names_before = {o.Name for o in doc.Objects}
    import importDXF  # noqa: E402

    App.ParamGet("User parameter:BaseApp/Preferences/Mod/Draft").SetBool(
        "dxfUseLegacyImporter", False)
    imp = App.newDocument("DxfRead")
    importDXF.insert(dxf, imp.Name)
    imp.recompute()
    shapes = [o for o in imp.Objects if hasattr(o, "Shape") and not o.Shape.isNull()]
    edges = [e for o in shapes for e in o.Shape.Edges]
    circ = [e for e in edges if "Circle" in type(e.Curve).__name__]
    layers = sorted({o.Label for o in imp.Objects if o.TypeId.startswith("App::") or "Layer" in o.TypeId})
    total = sum(e.Length for e in edges)
    want = sum(e.length for e in pat.edges)
    print("importDXF read", len(edges), "edges,", len(circ), "arcs, length",
          round(total, 4), "vs", round(want, 4), "; groups/layers:", layers)
    assert len(edges) == len(pat.edges), (len(edges), len(pat.edges))
    assert len(circ) == 4
    assert abs(total - want) < 1e-4
    App.closeDocument(imp.Name)
    assert {o.Name for o in doc.Objects} == names_before

    # 8. undo: roll back a style switch and an edit
    doc.UndoMode = 1
    doc.openTransaction("to 0201")
    set_style(box, "0201", joint_gap=9)
    doc.recompute()
    doc.commitTransaction()
    assert box.Style == "FEFCO 0201" and abs(box.JointGap.Value - 9) < 1e-9
    doc.undo()
    doc.recompute()
    assert box.Style == "ECMA A20.20.03.01" and box.JointGapAuto and box.Dimensions == "inside", \
        (box.Style, box.JointGapAuto, box.Dimensions)
    assert "TuckLength" in option_properties(box)
    check_matches(box, "ECMA A20.20.03.01", (60, 30, 120, 0.5), {"dimensions": "inside"})
    doc.redo()
    doc.recompute()
    assert box.Style == "FEFCO 0201" and abs(box.JointGap.Value - 9) < 1e-9
    doc.undo()
    doc.recompute()
    print("undo/redo across a style switch restores every value")

    # 9. save, reopen, still parametric
    path = os.path.join(out, "feature_check.FCStd")
    doc.saveAs(path)
    App.closeDocument(doc.Name)
    doc = App.openDocument(path)
    box = next(o for o in doc.Objects if o.Name == "Box")
    assert box.Proxy.Type == "PaperFold::Box"
    assert box.Style == "ECMA A20.20.03.01" and box.Dimensions == "inside"
    box.Height = 100
    doc.recompute()
    check_matches(box, "ECMA A20.20.03.01", (60, 30, 100, 0.5), {"dimensions": "inside"})
    untouched(doc)
    print("reopened: proxies restored, height 100 regenerated", counts(box))

    print("FreeCAD", ".".join(App.Version()[:3]), "python", sys.version.split()[0])
    print("PAPERFOLD-FEATURE-OK")
except Exception:  # noqa: BLE001
    traceback.print_exc()
    print("PAPERFOLD-FEATURE-FAILED")
