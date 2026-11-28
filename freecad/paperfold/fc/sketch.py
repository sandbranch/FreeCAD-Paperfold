"""Turn a FlatPattern into FreeCAD sketches.

Representation: one ``App::Part`` per blank holding one
``Sketcher::SketchObject`` per line class:

    Cut             cut lines (FEFCO CL and SC, ECMA CL)
    CreaseInward    creases that bend inwards (FEFCO CI, ECMA FL)
    CreaseOutward   creases that bend outwards (FEFCO CO, ECMA FL)
    Perforation     perforation lines (PL)

Empty classes get no sketch. Why sketches split by class rather than one
sketch, or Draft objects:

* Sketcher geometry has no per-edge style or attribute beyond the
  construction flag, so a single sketch cannot say which edge is a cut and
  which a crease. Separate sketches carry the class as an object, so each
  gets its own colour and DrawStyle in the GUI, can be hidden, exported
  (DXF layers, SVG groups) or selected as a whole.
* The cut sketch alone forms the blank outline, so FreeCAD itself can check
  it closes (its Shape has one closed wire) and can make a face from it.
* Draft objects (one Wire per edge or per class) would carry DrawStyle too,
  but one object per edge floods the tree, and Draft wires do not do arcs
  and lines in one object; sketches stay editable and parametric.
* Inward/outward rather than valley/mountain makes the class independent
  of which face the style is drawn from (FEFCO inside, ECMA outside).

Everything else the pattern knows (fold angle, role, the panels a crease
joins) is kept: each sketch has an ``EdgeIndex`` list mapping its geometry
index to the edge index in the pattern, and the Part carries the whole
pattern as JSON in ``PatternJSON``.

This module only needs the App side of FreeCAD (Part, Sketcher), so it runs
in FreeCADCmd. View styling is applied only when the GUI is up.
"""

from __future__ import annotations

import json
import math

import FreeCAD as App
import Part
import Sketcher

from ..core import FlatPattern, LineType, get_style
from ..core.pattern import Edge, Fold

# class name -> (line type, inward?) ; inward None for non-creases
CLASSES = {
    "Cut": (LineType.CUT, None),
    "CreaseInward": (LineType.CREASE, True),
    "CreaseOutward": (LineType.CREASE, False),
    "Perforation": (LineType.PERFORATION, None),
}

# GUI look per class: colour, width, DrawStyle
STYLES = {
    "Cut": ((0.0, 0.0, 0.0), 2.0, "Solid"),
    "CreaseInward": ((0.12, 0.37, 0.75), 1.5, "Dashed"),
    "CreaseOutward": ((0.75, 0.22, 0.17), 1.5, "Dashdot"),
    "Perforation": ((0.18, 0.55, 0.34), 1.5, "Dotted"),
    "Grain": ((0.5, 0.5, 0.5), 1.0, "Solid"),
}

# Not a line class of the die: the board's grain (ECMA MD) or flute (FEFCO
# FD) direction, drawn as a double-headed arrow in a sketch of its own.
GRAIN = "Grain"


def edge_class(edge: Edge, viewed_from: str) -> str:
    if edge.line_type is LineType.CUT:
        return "Cut"
    if edge.line_type is LineType.PERFORATION:
        return "Perforation"
    inward = edge.fold is Fold.VALLEY
    if viewed_from == "outside":
        inward = not inward
    return "CreaseInward" if inward else "CreaseOutward"


def _vec(p) -> App.Vector:
    return App.Vector(float(p[0]), float(p[1]), 0.0)


def to_geometry(edge: Edge):
    """Part geometry for an edge, and whether its start is the edge's start.

    Returns ``(geometry, flipped)``; ``flipped`` is True when the geometry's
    start point (Sketcher PointPos 1) is the edge's end point, which happens
    for clockwise arcs since Part arcs always run counter-clockwise.
    """
    if not edge.is_arc:
        return Part.LineSegment(_vec(edge.start), _vec(edge.end)), False
    cx, cy = edge.center
    r = edge.radius
    a_s = math.atan2(edge.start[1] - cy, edge.start[0] - cx)
    a_e = math.atan2(edge.end[1] - cy, edge.end[0] - cx)
    if edge.clockwise:
        a_s, a_e = a_e, a_s
    while a_e <= a_s:
        a_e += 2 * math.pi
    circle = Part.Circle(_vec(edge.center), App.Vector(0, 0, 1), r)
    return Part.ArcOfCircle(circle, a_s, a_e), edge.clockwise


def _close(a, b, tol=1e-6) -> bool:
    return abs(a[0] - b[0]) < tol and abs(a[1] - b[1]) < tol


def _add_props(obj, props):
    for name, typ, group, doc, value in props:
        if name not in obj.PropertiesList:
            obj.addProperty(typ, name, group, doc)
        setattr(obj, name, value)


def build(pattern: FlatPattern, doc=None, name: str | None = None):
    """Create the Part and sketches for ``pattern`` in ``doc``; return the Part."""
    doc = doc or App.ActiveDocument or App.newDocument("PaperFold")
    viewed_from = pattern.metadata.get("viewed_from", "inside")
    label = name or "PaperFold_" + pattern.style.split()[-1].replace(".", "_")
    part = doc.addObject("App::Part", label)
    part.Label = label

    inp = pattern.metadata.get("inside") or pattern.metadata.get("input") or {}
    dims = list(inp.values())
    _add_props(part, [
        ("Style", "App::PropertyString", "PaperFold", "Style code", pattern.style),
        ("StyleName", "App::PropertyString", "PaperFold", "Style name",
         str(pattern.metadata.get("name", ""))),
        ("ViewedFrom", "App::PropertyString", "PaperFold",
         "Face the blank is drawn from (inside: FEFCO, outside: ECMA printed side)",
         viewed_from),
        ("Dimensions", "App::PropertyFloatList", "PaperFold",
         "Input dimensions as given to the generator, mm", [float(v) for v in dims]),
        ("BoardThickness", "App::PropertyLength", "PaperFold", "Board caliper",
         float(pattern.metadata.get("board_thickness", 0.0))),
        ("PatternJSON", "App::PropertyString", "PaperFold",
         "The full FlatPattern as JSON", json.dumps(pattern.to_dict())),
    ])

    groups = class_groups(pattern)
    sketches = {}
    for cls, idx in groups.items():
        if not idx:
            continue
        sk = doc.addObject("Sketcher::SketchObject", f"{label}_{cls}")
        sk.Label = f"{label} {cls}"
        part.addObject(sk)
        fill_sketch(sk, pattern, cls, idx)
        sketches[cls] = sk
    if pattern.metadata.get("grain"):
        sk = doc.addObject("Sketcher::SketchObject", f"{label}_{GRAIN}")
        sk.Label = f"{label} {GRAIN}"
        part.addObject(sk)
        fill_grain_sketch(sk, pattern)
        sketches[GRAIN] = sk
    doc.recompute()
    if App.GuiUp:
        style_sketches(sketches)
    return part


def class_groups(pattern: FlatPattern) -> dict[str, list[int]]:
    """Pattern edge indices per line class (every class present, maybe empty)."""
    viewed_from = pattern.metadata.get("viewed_from", "inside")
    groups: dict[str, list[int]] = {k: [] for k in CLASSES}
    for i, e in enumerate(pattern.edges):
        groups[edge_class(e, viewed_from)].append(i)
    return groups


def fill_sketch(sk, pattern: FlatPattern, cls: str, idx: list[int]) -> None:
    """Replace the sketch's geometry with the pattern edges ``idx`` of line
    class ``cls``, constrain touching endpoints, and set the PaperFold
    properties. Also used by the parametric Box's child sketches, from
    inside their own execute()."""
    viewed_from = pattern.metadata.get("viewed_from", "inside")
    line_type, inward = CLASSES[cls]
    sk.deleteAllGeometry()
    geos, ends = [], []
    for i in idx:
        g, flipped = to_geometry(pattern.edges[i])
        geos.append(g)
        e = pattern.edges[i]
        # (point at PointPos 1, point at PointPos 2)
        ends.append((e.end, e.start) if flipped else (e.start, e.end))
    if geos:
        sk.addGeometry(geos, False)
        sk.addConstraint(_coincidences(ends))
    sample = pattern.edges[idx[0]] if idx else None
    if cls == "Cut":
        fefco = "CL/SC"
    elif sample is not None:
        fefco = sample.fefco_code(viewed_from)
    else:
        fefco = {"CreaseInward": "CI", "CreaseOutward": "CO", "Perforation": "PL"}[cls]
    ecma = {"Cut": "CL", "Perforation": "PL"}.get(cls, "FL")
    _add_props(sk, [
        ("LineClass", "App::PropertyString", "PaperFold", "Line class", cls),
        ("LineType", "App::PropertyString", "PaperFold", "cut, crease or perforation",
         line_type.value),
        ("Inward", "App::PropertyString", "PaperFold",
         "Creases: true if they bend inwards", "" if inward is None else str(inward).lower()),
        ("FefcoCode", "App::PropertyString", "PaperFold", "FEFCO line code", fefco),
        ("EcmaCode", "App::PropertyString", "PaperFold", "ECMA line code", ecma),
        ("EdgeIndex", "App::PropertyIntegerList", "PaperFold",
         "Pattern edge index of each geometry index", list(idx)),
    ])


def fill_grain_sketch(sk, pattern: FlatPattern) -> None:
    """Replace the sketch's geometry with the pattern's grain arrow (none
    when the grain is unspecified) and set its PaperFold properties."""
    from ..core.export import grain_arrow

    sk.deleteAllGeometry()
    segs = grain_arrow(pattern)
    if segs:
        sk.addGeometry([Part.LineSegment(_vec(a), _vec(b)) for a, b in segs], False)
    g = pattern.metadata.get("grain") or {}
    _add_props(sk, [
        ("LineClass", "App::PropertyString", "PaperFold", "Line class", GRAIN),
        ("GrainKind", "App::PropertyString", "PaperFold",
         "MD (ECMA fibre direction) or FD (FEFCO flute direction); empty if "
         "unspecified", str(g.get("kind", ""))),
        ("GrainAxis", "App::PropertyString", "PaperFold",
         "x or y on the drawing; empty if unspecified", str(g.get("axis", ""))),
    ])


def _coincidences(ends):
    """Coincident constraints between endpoints that touch.

    ``ends[g]`` is (point at PointPos 1, point at PointPos 2) of geometry g.
    Each touching pair is constrained once; T-junctions (an endpoint landing
    mid-edge) are left alone.
    """
    pts = [(g, pos, p) for g, (a, b) in enumerate(ends) for pos, p in ((1, a), (2, b))]
    out, used = [], set()
    for i, (g, pos, p) in enumerate(pts):
        if (g, pos) in used:
            continue
        for h, qpos, q in pts[i + 1:]:
            if h != g and (h, qpos) not in used and _close(p, q):
                out.append(Sketcher.Constraint("Coincident", g, pos, h, qpos))
                used.add((h, qpos))
        used.add((g, pos))
    return out


def style_sketches(sketches):
    for cls, sk in sketches.items():
        vo = getattr(sk, "ViewObject", None)
        if vo is None:
            continue
        colour, width, draw = STYLES[cls]
        for prop, value in (("LineColor", colour), ("LineWidth", width),
                            ("DrawStyle", draw), ("PointSize", 1.0),
                            ("PointColor", colour)):
            try:
                setattr(vo, prop, value)
            except Exception:  # noqa: BLE001 (styling is cosmetic)
                pass


def make_box(style: str, length: float, width: float, height: float,
             board_thickness: float, doc=None, name: str | None = None, **kwargs):
    """Generate a style and build it in FreeCAD. Returns the ``App::Part``.

    ``style`` is any code ``get_style`` accepts ("0201", "FEFCO 0201",
    "A20.20.03.01"). Extra keyword arguments go to the style generator.

        from freecad.paperfold.fc import make_box
        make_box("0201", 300, 200, 150, 4)
    """
    pattern = get_style(style)(length, width, height, board_thickness, **kwargs)
    return build(pattern, doc=doc, name=name)
