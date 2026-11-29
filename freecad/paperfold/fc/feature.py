"""Parametric PaperFold Box: a FeaturePython holding style and parameters.

Object layout (all created once, by :func:`make_parametric_box`)::

    Box            Part::FeaturePython, proxy BoxFeature
      Cut              Sketcher::SketchObjectPython, proxy LineSketch
      CreaseInward     "
      CreaseOutward    "
      Perforation      "

Why this shape:

* The Box holds the inputs as real properties (Style, Length, Width,
  Height, BoardThickness, and one property per option in the style's
  declared schema), so they show in the property editor, take expressions
  (bind Length to a spreadsheet cell) and survive save and reopen. Its
  execute() runs the style generator, stores the pattern as PatternJSON
  and sets its Shape to the blank's face (outline minus any cut-outs),
  which is handy for area checks and later for the fold preview.
* The line sketches are created up front, one per line class, even when a
  class is empty (no style has perforations yet). FreeCAD must not create
  or delete objects during a recompute, and a style switch can change
  which classes are present, so creating all four once is what keeps the
  whole thing recomputable. An empty class is an empty sketch.
* Each sketch links to its Box (``Box`` property), so the dependency graph
  says Box first, then sketches. Their proxy's execute() rewrites their own
  geometry from the Box's PatternJSON and returns False, which tells
  FreeCAD to run Sketcher's own execute too (solve and build the Shape;
  checked in FreeCAD 1.1.4: without that the Shape is invalid).
* The Box claims the sketches in the tree through its view provider, not
  through a Group property: a group would make the Box depend on its
  children while the children depend on the Box, a cycle.
* Placement: each sketch's Placement is bound by expression to the Box's
  Placement, so moving the Box moves the dieline. Shapes are built at the
  origin, so FreeCAD giving obj.Placement priority over a shape's own
  placement in execute() (the gotcha noted in FreeCAD-Mortise) does not
  bite here.

Option properties: a parameter whose generator default is ``None`` (the
generator derives it, "auto") gets a companion ``<Name>Auto`` boolean. While
that is true the value is ignored on input and overwritten with the value
the generator actually used, so the property editor shows the real number.
The Box carries every style's options and hides those the current style
does not use; switching Style resets the new style's options to their
defaults when done through :func:`set_style` or the task panel (see
:func:`sync_options` for why nothing is ever removed).
"""

from __future__ import annotations

import json

import FreeCAD as App
import Part

from ..core import STYLES, FlatPattern, get_schema, get_style, style_key
from ..core.legacy import FORMAT, FORMAT_PROP, legacy_updates, restore_warning
from ..core.params import Param, StyleSchema
from . import sketch as _sk


def QT_TRANSLATE_NOOP(context, text):  # noqa: N802 (marks text for lupdate)
    return text


OPTION_GROUP = "Options"
MAIN_GROUP = "PaperFold"
_PROP_TYPES = {
    "length": "App::PropertyLength",
    "int": "App::PropertyInteger",
    "choice": "App::PropertyEnumeration",
}


def _is_restoring(obj) -> bool:
    return "Restore" in obj.State or obj.Document.Restoring


# Option properties ----------------------------------------------------------


def _all_option_names() -> dict[str, str]:
    """Every option property any style uses -> its FreeCAD property type."""
    from ..core import SCHEMAS

    names: dict[str, str] = {}
    for schema in SCHEMAS.values():
        for p in schema.params:
            names[p.prop_name] = _PROP_TYPES[p.kind]
            if p.is_auto:
                names[p.prop_name + "Auto"] = "App::PropertyBool"
    return names


def _current_names(schema: StyleSchema) -> list[str]:
    out = []
    for p in schema.params:
        out.append(p.prop_name)
        if p.is_auto:
            out.append(p.prop_name + "Auto")
    return out


def option_properties(obj) -> list[str]:
    """The option properties of the Box's current style (the ones shown)."""
    try:
        names = _current_names(get_schema(obj.Style))
    except KeyError:
        return []
    return [n for n in names if n in obj.PropertiesList]


def sync_options(obj, schema: StyleSchema, reset: bool) -> None:
    """Show the option properties of ``schema`` and hide the rest.

    The Box carries the union of every style's option properties and only
    hides the ones the current style does not use. Properties are added
    when missing (at creation, or for a document saved before a style
    existed) but never removed: adding and removing dynamic properties
    inside an undo transaction does not roll back cleanly (seen in FreeCAD
    1.1.4: aborting a transaction that switched style left a mix of both
    styles' properties), while value changes do. Options with the same name
    in two styles share one property; ``reset`` sets the style's defaults.
    """
    added = set()
    for name, typ in _all_option_names().items():
        if name not in obj.PropertiesList:
            obj.addProperty(typ, name, OPTION_GROUP, "")
            added.add(name)
            if typ == "App::PropertyBool":
                setattr(obj, name, True)
    shown = set(_current_names(schema))
    for name in _all_option_names():
        mode = 0 if name in shown else 2  # 2 = hidden
        if obj.getEditorMode(name) != ([] if mode == 0 else ["Hidden"]):
            obj.setEditorMode(name, mode)
    for p in schema.params:
        name = p.prop_name
        try:
            obj.setDocumentationOfProperty(name, p.tooltip)
        except Exception:  # noqa: BLE001 (cosmetic)
            pass
        if p.kind == "choice":
            current = getattr(obj, name)
            if list(obj.getEnumerationsOfProperty(name) or []) != list(p.choices):
                setattr(obj, name, list(p.choices))
            setattr(obj, name, p.default if reset or current not in p.choices else current)
        elif (reset or name in added) and not p.is_auto:
            # a plain number new to this document starts at its default,
            # not at the property's 0
            setattr(obj, name, p.default)
        if p.is_auto:
            aname = name + "Auto"
            try:
                obj.setDocumentationOfProperty(
                    aname, f"Derive {p.label.lower()} automatically: {p.auto}")
            except Exception:  # noqa: BLE001
                pass
            if reset:
                setattr(obj, aname, True)


def read_kwargs(obj, schema: StyleSchema) -> dict:
    """Generator keyword arguments from the Box's option properties."""
    kw = {}
    for p in schema.params:
        if p.prop_name not in obj.PropertiesList:
            continue
        if p.is_auto and getattr(obj, p.prop_name + "Auto", True):
            continue
        v = getattr(obj, p.prop_name)
        if p.kind == "length":
            v = float(v.Value if hasattr(v, "Value") else v)
        elif p.kind == "int":
            v = int(v)
        else:
            v = str(v)
        kw[p.name] = v
    return kw


def write_kwargs(obj, schema: StyleSchema, kwargs: dict) -> None:
    """Set option properties from generator keyword arguments; parameters
    not given go back to their default (auto where the style has one)."""
    for p in schema.params:
        if p.name in kwargs:
            setattr(obj, p.prop_name, kwargs[p.name])
            if p.is_auto:
                setattr(obj, p.prop_name + "Auto", False)
        elif p.is_auto:
            setattr(obj, p.prop_name + "Auto", True)
        else:
            setattr(obj, p.prop_name, p.default)


def set_style(box, style: str, **kwargs) -> None:
    """Switch a Box to another style with that style's defaults (plus any
    keyword arguments given). Does not recompute."""
    key = style_key(style)
    box.Style = key
    write_kwargs(box, get_schema(key), kwargs)


def _length(v) -> float:
    return float(v.Value if hasattr(v, "Value") else v)


def _set_format(obj) -> None:
    """Give the Box the current format number (hidden, see core.legacy)."""
    if FORMAT_PROP not in obj.PropertiesList:
        obj.addProperty("App::PropertyInteger", FORMAT_PROP, MAIN_GROUP,
                        QT_TRANSLATE_NOOP("App::Property",
                                          "Format the Box was saved in (keeps old blanks)"))
        obj.setEditorMode(FORMAT_PROP, 2)  # hidden
    if obj.getPropertyByName(FORMAT_PROP) != FORMAT:
        setattr(obj, FORMAT_PROP, FORMAT)


STATUS_PROP = "Status"


def _show_status(obj, message) -> None:
    """Show ``message`` (a core Msg, or "" to clear) in the Box's read-only
    Status property, in the user's language when the GUI is up, and as a
    warning in the report view."""
    text = ""
    if message:
        text = str(message)
        if App.GuiUp:
            try:
                from ..gui.i18n import tr_core
                text = tr_core(message)
            except Exception:  # noqa: BLE001 (English is fine)
                pass
    if STATUS_PROP not in obj.PropertiesList:
        if not text:
            return
        obj.addProperty("App::PropertyString", STATUS_PROP, MAIN_GROUP,
                        QT_TRANSLATE_NOOP("App::Property",
                                          "Why the Box shows its saved blank, if it does"))
        obj.setEditorMode(STATUS_PROP, 1)  # read only
    if obj.getPropertyByName(STATUS_PROP) != text:
        setattr(obj, STATUS_PROP, text)
    if text:
        App.Console.PrintWarning(f"{obj.Label}: {text}\n")


def saved_values(obj) -> dict:
    """The Box's option properties and its L / W / H / T as plain values
    (lengths in mm), the input :func:`core.legacy.legacy_updates` takes."""
    names = set(_all_option_names()) | {"Length", "Width", "Height", "BoardThickness",
                                        FORMAT_PROP}
    out = {}
    for n in obj.PropertiesList:
        if n in names:
            v = getattr(obj, n)
            out[n] = float(v.Value) if hasattr(v, "Value") else v
    return out


def box_inputs(obj) -> tuple[str, tuple[float, float, float, float], dict]:
    """(style key, (L, W, H, T), kwargs) as the Box would generate them."""
    schema = get_schema(obj.Style)
    dims = tuple(_length(getattr(obj, n)) for n in
                 ("Length", "Width", "Height", "BoardThickness"))
    return style_key(obj.Style), dims, read_kwargs(obj, schema)


def blank_face(pattern: FlatPattern):
    """The blank as a planar face: each outer cut loop minus the loops
    inside it (slots, cut-outs). A style with several blanks (FEFCO 0320)
    gives a compound of faces."""
    wires = []
    for loop in pattern.cut_loop_edges():
        edges = [_sk.to_geometry(e)[0].toShape() for e in loop]
        w = Part.Wire(Part.__sortEdges__(edges))
        if w.isClosed():
            wires.append(w)
    if not wires:
        return Part.Shape()
    faces = sorted((Part.Face(w) for w in wires), key=lambda f: -f.Area)
    outers: list = []
    for f in faces:
        p = f.Vertexes[0].Point
        for i, o in enumerate(outers):
            if o.isInside(p, 1e-6, True):
                outers[i] = o.cut(f)
                break
        else:
            outers.append(f)
    return outers[0] if len(outers) == 1 else Part.makeCompound(outers)


# Proxies --------------------------------------------------------------------


class BoxFeature:
    """Proxy for the parametric Box (Part::FeaturePython)."""

    TYPE = "PaperFold::Box"

    def __init__(self, obj, style: str = "FEFCO 0201"):
        obj.Proxy = self
        self.Type = self.TYPE
        add = obj.addProperty
        add("App::PropertyEnumeration", "Style", MAIN_GROUP,
            QT_TRANSLATE_NOOP("App::Property", "FEFCO or ECMA style code"))
        obj.Style = list(STYLES)
        obj.Style = style_key(style)
        for name, tip in (
                ("Length", QT_TRANSLATE_NOOP("App::Property",
                                             "First main dimension (see the style)")),
                ("Width", QT_TRANSLATE_NOOP("App::Property", "Second main dimension")),
                ("Height", QT_TRANSLATE_NOOP("App::Property", "Third main dimension")),
                ("BoardThickness", QT_TRANSLATE_NOOP("App::Property", "Board caliper T"))):
            add("App::PropertyLength", name, MAIN_GROUP, tip)
        obj.Length, obj.Width, obj.Height, obj.BoardThickness = 300, 200, 150, 4
        add("App::PropertyString", "StyleName", MAIN_GROUP,
            QT_TRANSLATE_NOOP("App::Property", "Name of the style"))
        add("App::PropertyString", "ViewedFrom", MAIN_GROUP,
            QT_TRANSLATE_NOOP("App::Property", "Face the blank is drawn from (inside: FEFCO, "
                                               "outside: ECMA printed side)"))
        add("App::PropertyLength", "BlankWidth", MAIN_GROUP,
            QT_TRANSLATE_NOOP("App::Property", "Width of the flat blank"))
        add("App::PropertyLength", "BlankHeight", MAIN_GROUP,
            QT_TRANSLATE_NOOP("App::Property", "Height of the flat blank"))
        add("App::PropertyString", "PatternJSON", MAIN_GROUP,
            QT_TRANSLATE_NOOP("App::Property", "The full FlatPattern as JSON"))
        _set_format(obj)
        for name in ("StyleName", "ViewedFrom", "BlankWidth", "BlankHeight", "PatternJSON"):
            obj.setEditorMode(name, 1)  # read only
        obj.setEditorMode("PatternJSON", 2)  # hidden
        sync_options(obj, get_schema(obj.Style), reset=True)

    def onDocumentRestored(self, obj):
        # A style or option added after the document was saved brings new
        # option properties. Where a new option's default would change this
        # Box's blank, core.legacy gives the values that keep the blank the
        # saving version made (missing properties date the document).
        try:
            schema = get_schema(obj.Style)
        except KeyError:
            return
        values = saved_values(obj)
        sync_options(obj, schema, reset=False)
        for name, value in legacy_updates(style_key(obj.Style), values).items():
            if name in obj.PropertiesList:
                setattr(obj, name, value)
        _set_format(obj)  # migrated: resaving must not migrate again
        # A Box this version cannot rebuild (W > L on a slotted case became
        # an error in format 4) keeps the blank stored in the document and
        # says why, instead of failing on the next recompute, which leaves
        # it in an error state.
        key, dims, kw = box_inputs(obj)
        try:
            get_style(key)(*dims, **kw)
        except ValueError as e:
            self.held = True
            _show_status(obj, restore_warning(key, dims, e))
        else:
            _show_status(obj, "")

    def onChanged(self, obj, prop):
        # Only show and hide here. Resetting values on a Style change would
        # fight undo: rolling back a transaction restores Style, which lands
        # here, and a reset would then clobber the values the rollback just
        # restored (seen in FreeCAD 1.1.4). Callers that want the new
        # style's defaults use set_style() or write_kwargs().
        if prop == "Style" and "Proxy" in obj.PropertiesList and not _is_restoring(obj):
            try:
                schema = get_schema(obj.Style)
            except KeyError:
                return
            sync_options(obj, schema, reset=False)

    def execute(self, obj):
        key, dims, kw = box_inputs(obj)
        try:
            pattern = get_style(key)(*dims, **kw)
        except ValueError as e:
            if not getattr(self, "held", False):
                raise
            # restored Box this version cannot rebuild: keep its stored
            # Shape and PatternJSON (the sketches follow PatternJSON)
            _show_status(obj, restore_warning(key, dims, e))
            return
        self.held = False
        _show_status(obj, "")
        text = json.dumps(pattern.to_dict())
        if obj.PatternJSON != text:
            obj.PatternJSON = text
        obj.StyleName = str(pattern.metadata.get("name", ""))
        obj.ViewedFrom = pattern.metadata.get("viewed_from", "inside")
        bw, bh = pattern.blank_size
        obj.BlankWidth, obj.BlankHeight = bw, bh
        resolved = pattern.metadata.get("params", {})
        for p in get_schema(key).params:
            if p.is_auto and getattr(obj, p.prop_name + "Auto", False) and p.name in resolved:
                if abs(_length(getattr(obj, p.prop_name)) - float(resolved[p.name])) > 1e-9:
                    v = resolved[p.name]
                    setattr(obj, p.prop_name, int(v) if p.kind == "int" else float(v))
        obj.Shape = blank_face(pattern)

    def pattern(self, obj) -> FlatPattern:
        return FlatPattern.from_dict(json.loads(obj.PatternJSON))

    def dumps(self):
        return None

    def loads(self, state):
        self.Type = self.TYPE

    __getstate__ = dumps
    __setstate__ = loads


class LineSketch:
    """Proxy for one line class sketch of a Box (Sketcher::SketchObjectPython)."""

    TYPE = "PaperFold::LineSketch"

    def __init__(self, obj, box, cls: str):
        obj.Proxy = self
        self.Type = self.TYPE
        obj.addProperty("App::PropertyLink", "Box", MAIN_GROUP,
                        QT_TRANSLATE_NOOP("App::Property", "The Box this sketch shows"))
        obj.Box = box
        _sk._add_props(obj, [("LineClass", "App::PropertyString", MAIN_GROUP,
                              QT_TRANSLATE_NOOP("App::Property", "Line class"), cls)])
        obj.setEditorMode("LineClass", 1)

    def execute(self, obj):
        box = obj.Box
        if box is None or not box.PatternJSON:
            obj.deleteAllGeometry()
            return False
        pattern = FlatPattern.from_dict(json.loads(box.PatternJSON))
        if obj.LineClass == _sk.GRAIN:
            _sk.fill_grain_sketch(obj, pattern)
            return False
        idx = _sk.class_groups(pattern)[obj.LineClass]
        _sk.fill_sketch(obj, pattern, obj.LineClass, idx)
        # False: let Sketcher's own execute solve and build the Shape
        return False

    def dumps(self):
        return None

    def loads(self, state):
        self.Type = self.TYPE

    __getstate__ = dumps
    __setstate__ = loads


def is_box(obj) -> bool:
    return getattr(getattr(obj, "Proxy", None), "Type", None) == BoxFeature.TYPE


def _children(box) -> list:
    # InList lists an object once per reference (the link and the
    # Placement expression), so dedupe by name
    return list({o.Name: o for o in box.InList
                 if getattr(getattr(o, "Proxy", None), "Type", None) == LineSketch.TYPE
                 and o.Box == box}.values())


def line_sketches(box) -> list:
    """The Box's four line class sketches (cut, creases, perforation), in
    class order. The grain sketch is not one of them, see
    :func:`child_sketches`."""
    order = list(_sk.CLASSES)
    kids = [o for o in _children(box) if o.LineClass in order]
    return sorted(kids, key=lambda o: order.index(o.LineClass))


def grain_sketch(box):
    """The Box's grain direction sketch, or None (Boxes made before it
    existed have none)."""
    return next((o for o in _children(box) if o.LineClass == _sk.GRAIN), None)


def child_sketches(box) -> list:
    """Every sketch the Box owns: the line sketches, then the grain sketch."""
    g = grain_sketch(box)
    return line_sketches(box) + ([g] if g is not None else [])


def pattern_of(obj) -> FlatPattern:
    """The FlatPattern behind a Box, one of its sketches, a static
    ``make_box`` Part or one of that Part's sketches."""
    if getattr(obj, "Box", None) is not None and is_box(obj.Box):
        obj = obj.Box
    if "PatternJSON" not in obj.PropertiesList:
        for parent in obj.InList:
            if "PatternJSON" in parent.PropertiesList:
                obj = parent
                break
        else:
            raise ValueError(f"{obj.Label} is not a PaperFold object")
    return FlatPattern.from_dict(json.loads(obj.PatternJSON))


def make_parametric_box(style: str = "0201", length: float = 300.0,
                        width: float = 200.0, height: float = 150.0,
                        board_thickness: float = 4.0, doc=None,
                        name: str | None = None, recompute: bool = True, **kwargs):
    """Create a parametric Box, its four line sketches and its grain sketch.
    Returns the Box.

        from freecad.paperfold.fc import make_parametric_box
        box = make_parametric_box("0201", 300, 200, 150, 4, joint_gap=5)
        box.Height = 180
        box.Document.recompute()
    """
    doc = doc or App.ActiveDocument or App.newDocument("PaperFold")
    key = style_key(style)
    label = name or "Box_" + key.split()[-1].replace(".", "_")
    box = doc.addObject("Part::FeaturePython", "Box")
    BoxFeature(box, key)
    box.Label = label
    box.Length, box.Width, box.Height = length, width, height
    box.BoardThickness = board_thickness
    write_kwargs(box, get_schema(key), kwargs)
    sketches = {}
    for cls in [*_sk.CLASSES, _sk.GRAIN]:
        sk = doc.addObject("Sketcher::SketchObjectPython", f"{box.Name}_{cls}")
        LineSketch(sk, box, cls)
        sk.Label = f"{label} {cls}"
        sk.setExpression("Placement", f"{box.Name}.Placement")
        sketches[cls] = sk
    if App.GuiUp:
        from ..gui import view_providers as vp

        vp.attach(box, list(sketches.values()))
        _sk.style_sketches(sketches)
    if recompute:
        doc.recompute()
    return box


def remove_box(box) -> None:
    """Delete a Box, its line sketches and any fold previews of it."""
    from .preview import previews_of

    doc = box.Document
    for pv in previews_of(box):
        doc.removeObject(pv.Name)
    for sk in child_sketches(box):
        doc.removeObject(sk.Name)
    doc.removeObject(box.Name)
