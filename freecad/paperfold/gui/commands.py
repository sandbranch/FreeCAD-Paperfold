"""PaperFold workbench commands."""

from __future__ import annotations

import os

import FreeCAD as App
import FreeCADGui as Gui

from ..resources import icon

# the task panel most recently opened by a command (lets tests drive it)
last_panel = None


def _selected_paperfold():
    from ..fc.feature import pattern_of

    for obj in Gui.Selection.getSelection():
        try:
            return obj, pattern_of(obj)
        except (ValueError, AttributeError):
            continue
    return None, None


class NewBox:
    def GetResources(self):
        return {
            "Pixmap": icon("PaperFold_NewBox"),
            "MenuText": "New box",
            "ToolTip": "Create a parametric box from a FEFCO or ECMA style "
                       "and edit it in a task panel",
        }

    def IsActive(self):
        return not Gui.Control.activeDialog()

    def Activated(self):
        global last_panel
        from ..fc.feature import make_parametric_box
        from .task_panel import BoxTaskPanel

        doc = App.ActiveDocument or App.newDocument("PaperFold")
        doc.openTransaction("New PaperFold box")
        box = make_parametric_box("0201", 300, 200, 150, 4, doc=doc)
        last_panel = BoxTaskPanel(box, new=True)
        Gui.Control.showDialog(last_panel)
        view = Gui.ActiveDocument.ActiveView
        view.viewTop()
        view.fitAll()


class EditBox:
    def GetResources(self):
        return {
            "Pixmap": icon("PaperFold_Box"),
            "MenuText": "Edit box",
            "ToolTip": "Edit the selected PaperFold box in the task panel",
        }

    def IsActive(self):
        from ..fc.feature import is_box

        sel = Gui.Selection.getSelection()
        return bool(sel) and (is_box(sel[0]) or is_box(getattr(sel[0], "Box", None)))

    def Activated(self):
        from ..fc.feature import is_box

        obj = Gui.Selection.getSelection()[0]
        box = obj if is_box(obj) else obj.Box
        Gui.ActiveDocument.setEdit(box.Name, 0)


class ExportDieline:
    def GetResources(self):
        return {
            "Pixmap": icon("PaperFold_Export"),
            "MenuText": "Export dieline...",
            "ToolTip": "Export the selected box's flat pattern as DXF (layers "
                       "CUT, CREASE_VALLEY, CREASE_MOUNTAIN, PERF) or layered SVG",
        }

    def IsActive(self):
        return _selected_paperfold()[1] is not None

    def Activated(self):
        try:
            from PySide import QtWidgets
        except ImportError:
            from PySide import QtGui as QtWidgets

        from ..core.export import export

        obj, pattern = _selected_paperfold()
        if pattern is None:
            return
        doc_path = App.ActiveDocument.FileName
        base = os.path.join(os.path.dirname(doc_path) if doc_path else os.path.expanduser("~"),
                            obj.Label.replace(" ", "_") + ".dxf")
        path, flt = QtWidgets.QFileDialog.getSaveFileName(
            Gui.getMainWindow(), "Export dieline", base,
            "DXF R12 (*.dxf);;SVG, layered, mm (*.svg)")
        if not path:
            return
        if not os.path.splitext(path)[1]:
            path += ".svg" if "svg" in flt.lower() else ".dxf"
        export(pattern, path)
        App.Console.PrintMessage(f"PaperFold: exported {obj.Label} to {path}\n")


def register() -> None:
    Gui.addCommand("PaperFold_NewBox", NewBox())
    Gui.addCommand("PaperFold_EditBox", EditBox())
    Gui.addCommand("PaperFold_ExportDieline", ExportDieline())


COMMANDS = ["PaperFold_NewBox", "PaperFold_EditBox", "PaperFold_ExportDieline"]
