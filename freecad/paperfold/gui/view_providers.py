"""View providers for the parametric Box and its line sketches."""

from __future__ import annotations

import FreeCAD as App
import FreeCADGui as Gui

from ..resources import icon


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
        from ..fc.feature import line_sketches

        return line_sketches(self.Object)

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
        action = menu.addAction("Edit box")
        action.triggered.connect(lambda: edit_box(vobj.Object))

    def onDelete(self, vobj, subelements):
        from ..fc.feature import line_sketches

        doc = vobj.Object.Document
        for sk in line_sketches(vobj.Object):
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
