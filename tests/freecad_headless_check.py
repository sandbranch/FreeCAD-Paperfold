"""Check the FreeCAD layer inside FreeCAD, without the GUI.

Run from anywhere (the flatpak sees the home directory but not /tmp):

    flatpak run --command=FreeCADCmd org.freecad.FreeCAD tests/freecad_headless_check.py

Builds each style, checks the sketches against the FlatPattern (geometry
count per line class, solver happy, outline one closed wire whose face has
the pattern's area), saves renders/paperfold_check.FCStd and prints
PAPERFOLD-FC-OK. FreeCADCmd exits 0 even after an exception, so callers
must grep for that marker.
"""

import os
import sys
import traceback

repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

import freecad  # noqa: E402

pkg = os.path.join(repo, "freecad")
if pkg not in freecad.__path__:
    freecad.__path__.append(pkg)

import FreeCAD as App  # noqa: E402
import Part  # noqa: E402

from freecad.paperfold.core import get_style  # noqa: E402
from freecad.paperfold.fc import make_box  # noqa: E402
from freecad.paperfold.fc.sketch import edge_class  # noqa: E402

CASES = [
    ("0201", (300, 200, 150, 4), {}),
    ("0201", (300, 200, 150, 4), {"joint_side": "outside"}),
    ("A20.20.03.01", (60, 30, 120, 0.5), {}),
    ("A20.20.03.01", (120, 80, 25, 0.6), {"lid_crease_offset": 0}),
]


def check(doc, code, dims, kwargs):
    pattern = get_style(code)(*dims, **kwargs)
    part = make_box(code, *dims, doc=doc, **kwargs)
    vf = pattern.metadata["viewed_from"]
    want = {}
    for e in pattern.edges:
        want[edge_class(e, vf)] = want.get(edge_class(e, vf), 0) + 1
    got = {}
    for sk in part.Group:
        assert sk.TypeId == "Sketcher::SketchObject", sk.TypeId
        n = len(sk.Geometry)
        got[sk.LineClass] = n
        assert len(sk.EdgeIndex) == n
        assert sk.solve() == 0, f"{sk.Label} does not solve"
        assert sk.isValid(), f"{sk.Label} invalid: {sk.State}"
        shape = sk.Shape
        assert len(shape.Edges) == n, (sk.Label, len(shape.Edges), n)
        # geometry follows the pattern edge by edge
        for gi, ei in enumerate(sk.EdgeIndex):
            e = pattern.edges[ei]
            g = sk.Geometry[gi]
            assert abs(g.length() - e.length) < 1e-6, (sk.Label, gi)
    assert got == want, (got, want)

    cut = next(sk for sk in part.Group if sk.LineClass == "Cut")
    shape = cut.Shape
    wires = shape.Wires
    assert len(wires) == 1, f"cut sketch has {len(wires)} wires"
    assert wires[0].isClosed(), "outline not closed"
    face = Part.Face(wires[0])
    area = pattern.outline_area()
    assert abs(face.Area - abs(area)) < 1e-6 * abs(area), (face.Area, area)
    creases = sum(n for k, n in got.items() if k.startswith("Crease"))
    print(f"{code} {dims} {kwargs}: sketches {got}, cut constraints "
          f"{len(cut.Constraints)}, outline closed, face area {face.Area:.3f} "
          f"= pattern {area:.3f}, creases {creases}")
    return part


try:
    assert not App.GuiUp
    doc = App.newDocument("PaperFoldCheck")
    for code, dims, kwargs in CASES:
        check(doc, code, dims, kwargs)
    out = os.path.join(repo, "renders")
    os.makedirs(out, exist_ok=True)
    path = os.path.join(out, "paperfold_check.FCStd")
    doc.saveAs(path)
    App.closeDocument(doc.Name)
    doc = App.openDocument(path)
    parts = [o for o in doc.Objects if o.TypeId == "App::Part"]
    assert len(parts) == len(CASES), len(parts)
    assert all(p.PatternJSON for p in parts)
    print("saved and reopened", path)
    print("FreeCAD", ".".join(App.Version()[:3]), "python", sys.version.split()[0])
    print("PAPERFOLD-FC-OK")
except Exception:  # noqa: BLE001
    traceback.print_exc()
    print("PAPERFOLD-FC-FAILED")
    sys.exit(1)
