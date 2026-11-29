"""3D fold preview: a FeaturePython that folds a Box's pattern into solids.

Object::

    BoxFold        Part::FeaturePython, proxy FoldPreview
      Box          link to the PaperFold Box it folds
      Fraction     0 flat .. 1 erected and closed
      Sequential   fold in stages (walls, joint, minor, tuck, major flaps)
      BasePanel    panel that stays put (empty: the first wall)
      Check        run the structural check when Fraction is 1

Its Shape is a compound of one solid per panel: the panel polygon extruded
by the board thickness, offset by its layer and moved by the fold
kinematics of ``core.fold``. Shapes are built at the origin and every
transform is baked into the geometry (copy, then ``transformShape(m,
True)``): FreeCAD gives ``obj.Placement`` priority over a shape's own
placement when a shape is assigned in execute() (the FreeCAD-Mortise
gotcha), so nothing may rely on a shape's Placement here. The preview's
Placement is bound by expression to the Box's, so at Fraction 0 it lies on
the blank.

When Fraction is 1 and Check is on, execute() also runs the structural
check: OCCT common volumes between every pair of panel solids not joined
by a crease (crease-joined slabs always overlap a little at the hinge in
this model), plus the gaps, inside dimensions and tuck positions measured
by ``core.fold.check``. Overlaps inherent to the construction (an inside
glue tab under the flaps of the panel it is glued to) are classified as
expected (``core.fold.expected_pairs``). Results go to read-only
properties (Report, CheckOK, InterferenceVolume for the unexpected
overlaps, ExpectedVolume, Interferences) and the report view.

The preview is created by :func:`make_fold_preview` (a command, never a
recompute), and creates nothing itself.
"""

from __future__ import annotations

import json

import FreeCAD as App
import Part

from ..core import FlatPattern
from ..core import fold as kin
from ..core.messages import Msg, msg
from .feature import MAIN_GROUP, QT_TRANSLATE_NOOP, is_box

TYPE = "PaperFold::FoldPreview"
CHECK_GROUP = "Check"
MIN_VOLUME = 1e-3  # mm^3; touching faces give zero, this ignores round-off


def baked(shape):
    """A copy of ``shape`` with its Placement folded into the geometry."""
    s = shape.copy()
    m = s.Placement.toMatrix()
    s.Placement = App.Placement()
    s.transformShape(m, True)
    return s


def panel_solid(fp: kin.FoldedPanel):
    """One folded panel as a solid, transform baked in."""
    pts = [App.Vector(x, y, fp.z0) for x, y in fp.panel.polygon]
    wire = Part.makePolygon(pts + [pts[0]])
    solid = Part.Face(wire).extrude(App.Vector(0, 0, fp.z1 - fp.z0))
    solid.transformShape(App.Matrix(*fp.transform.matrix()), True)
    return baked(solid)


def occt_interferences(folded: kin.Folded, solids: dict, min_volume: float = MIN_VOLUME):
    """(a, b, volume) from OCCT ``common`` for pairs not joined by a crease."""
    adj = folded.tree.adjacent()
    names = list(solids)
    out = []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if frozenset((a, b)) in adj:
                continue
            if not solids[a].BoundBox.intersect(solids[b].BoundBox):
                continue
            v = solids[a].common(solids[b]).Volume
            if v > min_volume:
                out.append((a, b, v))
    return sorted(out, key=lambda r: -r[2])


class FoldPreview:
    TYPE = TYPE

    def __init__(self, obj, box):
        obj.Proxy = self
        self.Type = TYPE
        add = obj.addProperty
        add("App::PropertyLink", "Box", MAIN_GROUP,
            QT_TRANSLATE_NOOP("App::Property", "The PaperFold Box to fold"))
        obj.Box = box
        add("App::PropertyFloatConstraint", "Fraction", MAIN_GROUP,
            QT_TRANSLATE_NOOP("App::Property", "0 = flat blank, 1 = erected and closed"))
        obj.Fraction = (1.0, 0.0, 1.0, 0.05)
        add("App::PropertyBool", "Sequential", MAIN_GROUP,
            QT_TRANSLATE_NOOP("App::Property", "Fold in stages: walls, glued joint, minor flaps, "
                                               "tucks, major flaps"))
        obj.Sequential = True
        add("App::PropertyString", "BasePanel", MAIN_GROUP,
            QT_TRANSLATE_NOOP("App::Property", "Panel that stays where it lies on the blank "
                                               "(empty: the first wall)"))
        add("App::PropertyBool", "Check", CHECK_GROUP,
            QT_TRANSLATE_NOOP("App::Property", "Run the structural check (OCCT interference, "
                                               "gaps) at Fraction 1"))
        obj.Check = True
        add("App::PropertyStringList", "Report", CHECK_GROUP,
            QT_TRANSLATE_NOOP("App::Property", "Structural check of the closed box"))
        add("App::PropertyFloat", "InterferenceVolume", CHECK_GROUP,
            QT_TRANSLATE_NOOP("App::Property", "Total OCCT common volume, mm^3, of unexpected "
                                               "overlaps between panels not joined by a crease"))
        add("App::PropertyStringList", "Interferences", CHECK_GROUP,
            QT_TRANSLATE_NOOP("App::Property",
                              "Pairs of panels that interfere, with their common volume"))
        self._add_new_props(obj)

    def _add_new_props(self, obj):
        """Properties added after milestone 6; also run on restore."""
        add = obj.addProperty
        if not hasattr(obj, "ExpectedVolume"):
            add("App::PropertyFloat", "ExpectedVolume", CHECK_GROUP,
                QT_TRANSLATE_NOOP("App::Property", "OCCT common volume, mm^3, of overlaps "
                                                   "inherent to the construction (inside glue "
                                                   "tab under its target's flaps)"))
        if not hasattr(obj, "CheckOK"):
            add("App::PropertyBool", "CheckOK", CHECK_GROUP,
                QT_TRANSLATE_NOOP("App::Property", "True when the last check found no issue "
                                                   "and no unexpected interference"))
        if not hasattr(obj, "ReportData"):
            add("App::PropertyString", "ReportData", CHECK_GROUP,
                QT_TRANSLATE_NOOP("App::Property", "The report as message templates and "
                                                   "arguments (JSON), for translation"))
        for name in ("Report", "InterferenceVolume", "Interferences", "ExpectedVolume",
                     "CheckOK"):
            obj.setEditorMode(name, 1)
        obj.setEditorMode("ReportData", 2)  # hidden

    def onDocumentRestored(self, obj):
        self._add_new_props(obj)

    def execute(self, obj):
        box = obj.Box
        if box is None or not box.PatternJSON:
            obj.Shape = Part.Shape()
            return
        pattern = FlatPattern.from_dict(json.loads(box.PatternJSON))
        base = obj.BasePanel or None
        folded = kin.fold(pattern, obj.Fraction, base=base, sequential=obj.Sequential)
        solids = {name: panel_solid(fp) for name, fp in folded.panels.items()}
        obj.Shape = Part.makeCompound(list(solids.values()))
        if obj.Check and obj.Fraction >= 1.0 - 1e-9:
            self._check(obj, pattern, base, solids)
        else:
            self._set_report(obj, [msg("Set Fraction to 1 to run the structural check")])
            obj.InterferenceVolume = 0.0
            obj.ExpectedVolume = 0.0
            obj.CheckOK = False
            obj.Interferences = []

    @staticmethod
    def _set_report(obj, lines):
        """English lines in Report, templates and arguments in ReportData
        (the GUI shows them translated)."""
        obj.Report = [str(m) for m in lines]
        data = json.dumps([m.to_data() if isinstance(m, Msg) else m for m in lines])
        if hasattr(obj, "ReportData") and obj.ReportData != data:
            obj.ReportData = data

    def _check(self, obj, pattern, base, solids):
        rep = kin.check(pattern, base=base)
        folded = kin.fold(pattern, 1.0, base=base)
        occ = occt_interferences(folded, solids)
        rep["interferences"] = occ
        unexpected, expected = kin.split_interferences(rep)
        lines = kin.format_report(rep)
        bad = [n for n, s in solids.items() if not s.isValid() or s.Volume <= 0]
        if bad:
            lines.append(msg("invalid solids: {bad}", bad=bad))
        self._set_report(obj, lines)
        obj.InterferenceVolume = float(sum(v for _, _, v in unexpected))
        obj.ExpectedVolume = float(sum(r[2] for r in expected))
        obj.CheckOK = not bad and kin.is_ok(rep)
        obj.Interferences = (
            [f"{a} / {b}: {v:.4g} mm^3" for a, b, v in unexpected]
            + [f"{a} / {b}: {v:.4g} mm^3 (expected)" for a, b, v, _ in expected])
        App.Console.PrintMessage(
            "PaperFold fold check, " + obj.Label + ":\n  " + "\n  ".join(lines) + "\n")

    def panel_kinds(self, obj) -> list[str]:
        """Kind of each solid in the compound, in order (for colouring)."""
        box = obj.Box
        if box is None or not box.PatternJSON:
            return []
        return [p["kind"] for p in json.loads(box.PatternJSON)["panels"]]

    def dumps(self):
        return None

    def loads(self, state):
        self.Type = TYPE

    __getstate__ = dumps
    __setstate__ = loads


def is_preview(obj) -> bool:
    return getattr(getattr(obj, "Proxy", None), "Type", None) == TYPE


def previews_of(box) -> list:
    """Fold previews linked to a Box."""
    return list({o.Name: o for o in box.InList
                 if is_preview(o) and o.Box == box}.values())


def make_fold_preview(box, fraction: float = 1.0, doc=None, recompute: bool = True):
    """Create a fold preview of ``box`` (a PaperFold Box). Returns it.

        from freecad.paperfold.fc import make_parametric_box, make_fold_preview
        box = make_parametric_box("0201", 300, 200, 150, 4)
        fold = make_fold_preview(box, 1.0)
        print("\\n".join(fold.Report))
    """
    if not is_box(box):
        raise ValueError(f"{box.Label} is not a PaperFold Box")
    doc = doc or box.Document
    obj = doc.addObject("Part::FeaturePython", "BoxFold")
    FoldPreview(obj, box)
    obj.Label = f"{box.Label} fold"
    obj.Fraction = float(fraction)
    obj.setExpression("Placement", f"{box.Name}.Placement")
    if App.GuiUp:
        from ..gui import view_providers as vp

        vp.attach_preview(obj)
    if recompute:
        doc.recompute()
    return obj


__all__ = ["FoldPreview", "baked", "is_preview", "make_fold_preview", "panel_solid",
           "previews_of"]
