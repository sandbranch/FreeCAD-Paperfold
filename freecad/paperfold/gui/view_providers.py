"""View providers for the parametric Box and its line sketches."""

from __future__ import annotations

import FreeCAD as App
import FreeCADGui as Gui

from ..resources import icon
from .i18n import translate


def attach(box, sketches) -> None:
    """Give a freshly made Box and its sketches their view providers."""
    ViewProviderBox(box.ViewObject)
    for sk in sketches:
        ViewProviderLineSketch(sk.ViewObject)
    vo = box.ViewObject
    try:
        vo.DisplayMode = "Shaded"  # the face only; the sketches draw the lines
    except Exception:  # noqa: BLE001
        pass
    # paper colour, see-through enough that crease colours stay readable
    # (at 30 % transparency they turned grey; checked in screenshots)
    try:
        m = App.Material()
        m.DiffuseColor = (0.95, 0.88, 0.74)
        m.Transparency = 0.6
        vo.ShapeAppearance = [m]
    except Exception:  # noqa: BLE001 (FreeCAD before 1.0 has no ShapeAppearance)
        try:
            vo.ShapeColor = (0.95, 0.88, 0.74)
            vo.Transparency = 60
        except Exception:  # noqa: BLE001
            pass


def edit_box(box) -> None:
    Gui.ActiveDocument.setEdit(box.Name, 0)


class ViewProviderBox:
    def __init__(self, vobj):
        vobj.Proxy = self

    def attach(self, vobj):
        self.Object = vobj.Object

    def getIcon(self):
        return icon("PaperFold_Box")

    def claimChildren(self):
        from ..fc.feature import child_sketches

        return child_sketches(self.Object)

    def setEdit(self, vobj, mode=0):
        if mode != 0:
            return None  # let FreeCAD handle transform etc.
        from . import commands
        from .task_panel import BoxTaskPanel

        commands.last_panel = BoxTaskPanel(vobj.Object, new=False)
        Gui.Control.showDialog(commands.last_panel)
        return True

    def unsetEdit(self, vobj, mode=0):
        if mode != 0:
            return None
        Gui.Control.closeDialog()
        return True

    def doubleClicked(self, vobj):
        edit_box(vobj.Object)
        return True

    def setupContextMenu(self, vobj, menu):
        action = menu.addAction(translate("PaperFold", "Edit box"))
        action.triggered.connect(lambda: edit_box(vobj.Object))

    def onDelete(self, vobj, subelements):
        from ..fc.feature import child_sketches
        from ..fc.preview import previews_of

        doc = vobj.Object.Document
        for pv in previews_of(vobj.Object):
            doc.removeObject(pv.Name)
        for sk in child_sketches(vobj.Object):
            doc.removeObject(sk.Name)
        return True

    def dumps(self):
        return None

    def loads(self, state):
        return None

    __getstate__ = dumps
    __setstate__ = loads


class ViewProviderLineSketch:
    """Sends a double click to the Box: the sketch's geometry is generated,
    so editing it in Sketcher would be overwritten at the next recompute."""

    def __init__(self, vobj):
        vobj.Proxy = self

    def attach(self, vobj):
        self.Object = vobj.Object

    def doubleClicked(self, vobj):
        box = getattr(vobj.Object, "Box", None)
        if box is not None:
            edit_box(box)
            return True
        return False

    def onDelete(self, vobj, subelements):
        box = getattr(vobj.Object, "Box", None)
        if box is not None and box.Name in [o.Name for o in vobj.Object.Document.Objects]:
            App.Console.PrintWarning(
                "PaperFold: delete the Box to remove its sketches\n")
            return False
        return True

    def dumps(self):
        return None

    def loads(self, state):
        return None

    __getstate__ = dumps
    __setstate__ = loads


# Fold preview ----------------------------------------------------------------

# colour by panel kind: walls paper, flaps a shade darker, joint tab blue
KIND_COLOURS = {
    "panel": (0.95, 0.88, 0.74),
    "flap": (0.82, 0.70, 0.50),
    "glue_tab": (0.45, 0.62, 0.85),
}


def attach_preview(obj) -> None:
    ViewProviderFoldPreview(obj.ViewObject)
    try:
        obj.ViewObject.LineColor = (0.15, 0.15, 0.15)
    except Exception:  # noqa: BLE001
        pass


def colour_preview(vobj) -> None:
    """One colour per face, by the kind of panel each solid comes from."""
    obj = vobj.Object
    kinds = obj.Proxy.panel_kinds(obj) if obj.Proxy else []
    solids = obj.Shape.Solids
    if not kinds or len(kinds) != len(solids):
        return
    colours = []
    for kind, solid in zip(kinds, solids):
        colours += [KIND_COLOURS.get(kind, KIND_COLOURS["panel"])] * len(solid.Faces)
    try:
        mats = []
        for c in colours:
            m = App.Material()
            m.DiffuseColor = c
            mats.append(m)
        vobj.ShapeAppearance = mats
    except Exception:  # noqa: BLE001 (FreeCAD before 1.0)
        try:
            vobj.DiffuseColor = colours
        except Exception:  # noqa: BLE001
            pass


class ViewProviderFoldPreview:
    def __init__(self, vobj):
        vobj.Proxy = self

    def attach(self, vobj):
        self.Object = vobj.Object

    def getIcon(self):
        return icon("PaperFold_Fold")

    def updateData(self, obj, prop):
        if prop == "Shape" and getattr(obj, "ViewObject", None) is not None:
            colour_preview(obj.ViewObject)

    def setEdit(self, vobj, mode=0):
        if mode != 0:
            return None
        from . import commands
        from .fold_panel import FoldTaskPanel

        commands.last_panel = FoldTaskPanel(vobj.Object)
        Gui.Control.showDialog(commands.last_panel)
        return True

    def unsetEdit(self, vobj, mode=0):
        if mode != 0:
            return None
        Gui.Control.closeDialog()
        return True

    def doubleClicked(self, vobj):
        Gui.ActiveDocument.setEdit(vobj.Object.Name, 0)
        return True

    def setupContextMenu(self, vobj, menu):
        action = menu.addAction(translate("PaperFold", "Fold preview..."))
        action.triggered.connect(lambda: Gui.ActiveDocument.setEdit(vobj.Object.Name, 0))

    def dumps(self):
        return None

    def loads(self, state):
        return None

    __getstate__ = dumps
    __setstate__ = loads
