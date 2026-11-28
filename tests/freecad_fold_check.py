"""Check the fold preview inside FreeCAD, headless.

    tests/run_freecad.sh tests/freecad_fold_check.py

For both styles: valid panel solids at several fractions, OCCT interference
at fraction 1 agreeing with the pure-Python check, the gap/dimension report,
Fraction edits, a Box edit propagating to the preview, Placement following
the Box, save and reopen. Prints PAPERFOLD-FOLD-OK at the end (FreeCADCmd
exits 0 even after an exception, so callers must grep for it).
"""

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

from freecad.paperfold.core import fold as kin  # noqa: E402
from freecad.paperfold.fc import make_fold_preview, make_parametric_box, pattern_of  # noqa: E402
from freecad.paperfold.fc.preview import previews_of  # noqa: E402
from freecad.paperfold.fc.feature import remove_box  # noqa: E402


def untouched(doc):
    bad = [(o.Label, o.State) for o in doc.Objects if "Touched" in o.State or "Invalid" in o.State]
    assert not bad, bad


def solids_ok(pv, n):
    s = pv.Shape
    assert s.isValid(), pv.Label
    assert len(s.Solids) == n, (len(s.Solids), n)
    for so in s.Solids:
        assert so.isValid() and so.Volume > 0
    # placement baked: the compound itself carries none
    return s


def check_box(doc, style, dims, kw, label):
    box = make_parametric_box(style, *dims, doc=doc, **kw)
    pv = make_fold_preview(box, 1.0)
    untouched(doc)
    pat = pattern_of(box)
    n = len(pat.panels)
    T = dims[3]
    s = solids_ok(pv, n)
    # total volume = sum of panel areas x T (solids may overlap, so the
    # sum over solids, not the fused volume)
    want = sum(abs(p.area) for p in pat.panels) * T
    got = sum(so.Volume for so in s.Solids)
    assert abs(got - want) < 1e-6 * want, (got, want)
    print(f"[{label}] {n} panel solids, volume {got:.1f} mm^3")
    for line in pv.Report:
        print(f"[{label}]   {line}")
    # OCCT and the pure-Python clip agree
    py = {frozenset((a, b)): v for a, b, v in kin.check(pat)["interferences"]}
    occ = {}
    for item in pv.Interferences:
        names, vol = item.split(": ")
        a, b = names.split(" / ")
        occ[frozenset((a, b))] = float(vol.split()[0])
    assert set(py) == set(occ), (py, occ)
    for k in py:
        assert abs(py[k] - occ[k]) <= max(1e-3, 1e-3 * py[k]), (k, py[k], occ[k])
    print(f"[{label}] OCCT interference matches the core check: "
          f"{ {tuple(sorted(k)): round(v, 4) for k, v in occ.items()} }")
    # classification: the unexpected ones sum into InterferenceVolume
    rep = kin.check(pat)
    bad, ok = kin.split_interferences(rep)
    bad_v = sum(occ[frozenset(r[:2])] for r in bad)
    ok_v = sum(occ[frozenset(r[:2])] for r in ok)
    assert abs(pv.InterferenceVolume - bad_v) < 1e-2  # printed to 4 digits
    assert abs(pv.ExpectedVolume - ok_v) < 1e-2
    assert pv.CheckOK == rep["ok"], (pv.CheckOK, rep["ok"])
    print(f"[{label}] unexpected {pv.InterferenceVolume:.4g} mm^3, expected "
          f"{pv.ExpectedVolume:.4g} mm^3, CheckOK {pv.CheckOK}")

    # fractions: valid solids all along, flat at 0 matches the blank
    for f in (0.0, 0.25, 0.5, 0.75, 1.0):
        pv.Fraction = f
        doc.recompute()
        solids_ok(pv, n)
        untouched(doc)
        if f == 0.0:
            bb = pv.Shape.BoundBox
            assert abs(bb.ZLength - T) < 1e-6, bb
            assert abs(bb.XLength - box.Shape.BoundBox.XLength) < 1e-6
            assert pv.Report[0].startswith("Set Fraction to 1")
        print(f"[{label}] fraction {f}: bbox "
              f"{pv.Shape.BoundBox.XLength:.1f} x {pv.Shape.BoundBox.YLength:.1f} x "
              f"{pv.Shape.BoundBox.ZLength:.1f}")
    return box, pv


try:
    assert not App.GuiUp
    doc = App.newDocument("FoldCheck")

    box1, pv1 = check_box(doc, "0201", (300, 200, 150, 4), {}, "0201")
    assert pv1.CheckOK and pv1.InterferenceVolume == 0.0 and pv1.ExpectedVolume > 100
    rep = pv1.Report
    assert any("inside (walls/closures) x 300.00 y 150.00 z 200.00" in s for s in rep), rep
    assert any("gap 3.00" in s for s in rep)

    box2, pv2 = check_box(doc, "A20.20.03.01", (60, 30, 120, 0.5),
                          {"dimensions": "inside"}, "ECMA")
    assert any("inside (walls/closures) x 60.00 y 120.00 z 30.00" in s for s in pv2.Report)
    assert any("tuck_top lands inside panel_3" in s for s in pv2.Report)
    assert pv2.CheckOK and pv2.InterferenceVolume == 0.0
    # the old T seam clearance: the tuck hits the glue flap, unexpected
    box2b, pv2b = check_box(doc, "A20.20.03.01", (60, 30, 120, 0.5),
                            {"dimensions": "inside", "tuck_seam_clearance": 0.5},
                            "ECMA old seam clearance")
    assert not pv2b.CheckOK and pv2b.InterferenceVolume > 1.0

    # outside joint: clean, no interference at all
    box3, pv3 = check_box(doc, "0201", (300, 200, 150, 4), {"joint_side": "outside"},
                          "0201 outside joint")
    assert pv3.InterferenceVolume == 0.0 and pv3.Interferences == [] and pv3.CheckOK

    # editing the Box refolds the preview
    box1.Height = 180
    doc.recompute()
    untouched(doc)
    assert any("y 180.00" in s for s in pv1.Report), pv1.Report
    print("box edit: preview refolded,", pv1.Report[1])

    # sequential vs simultaneous at half way
    pv1.Fraction = 0.5
    doc.recompute()
    seq = pv1.Shape.BoundBox
    pv1.Sequential = False
    doc.recompute()
    sim = pv1.Shape.BoundBox
    assert abs(seq.ZLength - sim.ZLength) > 1, (seq, sim)
    pv1.Sequential = True
    pv1.Fraction = 1.0
    doc.recompute()
    print(f"fraction 0.5: sequential depth {seq.ZLength:.1f}, simultaneous {sim.ZLength:.1f}")

    # placement follows the Box
    x0 = pv1.Shape.BoundBox.XMin
    box1.Placement = App.Placement(App.Vector(500, 0, 0), App.Rotation())
    doc.recompute()
    assert abs(pv1.Shape.BoundBox.XMin - (x0 + 500)) < 1e-6
    untouched(doc)
    print("placement: preview moved with the Box")

    # save, reopen, edit
    path = os.path.join(out, "fold_check.FCStd")
    name1, name2 = box1.Name, box2.Name
    doc.saveAs(path)
    App.closeDocument(doc.Name)
    doc = App.openDocument(path)
    pvs = [o for o in doc.Objects if getattr(getattr(o, "Proxy", None), "Type", "")
           == "PaperFold::FoldPreview"]
    assert len(pvs) == 4, pvs
    pv = next(o for o in pvs if o.Box.Name == name1)
    assert pv.Fraction == 1.0 and pv.Sequential
    pv.Fraction = 0.3
    doc.recompute()
    solids_ok(pv, len(pattern_of(pv.Box).panels))
    pv.Fraction = 1.0
    doc.recompute()
    assert pv.Report[0].startswith("FEFCO 0201")
    untouched(doc)
    print("reopened: 4 previews restored, Fraction edit works")

    # removing a Box removes its preview too
    b, pv_name = pv.Box, pv.Name
    remove_box(b)
    assert all(o.Name != pv_name for o in doc.Objects)
    print("remove_box removes the preview")
    assert len(previews_of(next(o for o in doc.Objects if o.Name == name2))) == 1

    print("FreeCAD", ".".join(App.Version()[:3]), "python", sys.version.split()[0])
    print("PAPERFOLD-FOLD-OK")
except Exception:  # noqa: BLE001
    traceback.print_exc()
    print("PAPERFOLD-FOLD-FAILED")
