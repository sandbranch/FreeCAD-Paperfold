"""PaperFold workbench commands."""

from __future__ import annotations

import os

import FreeCAD as App
import FreeCADGui as Gui

from ..resources import icon
from .i18n import QT_TRANSLATE_NOOP, gui_lang, translate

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
            "MenuText": QT_TRANSLATE_NOOP(
                "PaperFold_NewBox",
                "New box"),
            "ToolTip": QT_TRANSLATE_NOOP(
                "PaperFold_NewBox",
                "Create a parametric box from a FEFCO or ECMA style "
                "and edit it in a task panel"),
        }

    def IsActive(self):
        return not Gui.Control.activeDialog()

    def Activated(self):
        global last_panel
        from ..fc.feature import make_parametric_box
        from .task_panel import BoxTaskPanel

        doc = App.ActiveDocument or App.newDocument("PaperFold")
        doc.openTransaction(translate("PaperFold", "New PaperFold box"))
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
            "MenuText": QT_TRANSLATE_NOOP(
                "PaperFold_EditBox",
                "Edit box"),
            "ToolTip": QT_TRANSLATE_NOOP(
                "PaperFold_EditBox",
                "Edit the selected PaperFold box in the task panel"),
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
            "MenuText": QT_TRANSLATE_NOOP(
                "PaperFold_ExportDieline",
                "Export dieline..."),
            "ToolTip": QT_TRANSLATE_NOOP(
                "PaperFold_ExportDieline",
                "Export the selected box's flat pattern as DXF (layers "
                "CUT, CREASE_VALLEY, CREASE_MOUNTAIN, PERF), layered SVG "
                "or CFF2 (die makers' Common File Format: 1 cut, 2 crease, "
                "3 perforation)"),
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
            Gui.getMainWindow(), translate("PaperFold", "Export dieline"), base,
            translate("PaperFold", "DXF R12 (*.dxf);;SVG, layered, mm (*.svg);;"
                                   "CFF2 die file (*.cf2)"))
        if not path:
            return
        if not os.path.splitext(path)[1]:
            low = flt.lower()
            path += ".svg" if "svg" in low else ".cf2" if "cf2" in low else ".dxf"
        export(pattern, path, lang=gui_lang())
        App.Console.PrintMessage(f"PaperFold: exported {obj.Label} to {path}\n")


class SpecSheet:
    def GetResources(self):
        return {
            "Pixmap": icon("PaperFold_Spec"),
            "MenuText": QT_TRANSLATE_NOOP(
                "PaperFold_SpecSheet",
                "Specification sheet..."),
            "ToolTip": QT_TRANSLATE_NOOP(
                "PaperFold_SpecSheet",
                "Save a dimensioned specification sheet of the selected "
                "box as PDF or SVG: the flat blank to scale, overall and "
                "panel dimensions, line legend, grain / flute direction, "
                "title block"),
        }

    def IsActive(self):
        return _selected_paperfold()[1] is not None

    def Activated(self):
        try:
            from PySide import QtWidgets
        except ImportError:
            from PySide import QtGui as QtWidgets

        from ..fc.spec import write_spec_sheet

        obj, pattern = _selected_paperfold()
        if pattern is None:
            return
        doc_path = App.ActiveDocument.FileName
        base = os.path.join(os.path.dirname(doc_path) if doc_path else os.path.expanduser("~"),
                            obj.Label.replace(" ", "_") + "_spec.pdf")
        path, flt = QtWidgets.QFileDialog.getSaveFileName(
            Gui.getMainWindow(), translate("PaperFold", "Specification sheet"), base,
            translate("PaperFold", "PDF (*.pdf);;SVG, mm (*.svg)"))
        if not path:
            return
        if not os.path.splitext(path)[1]:
            path += ".svg" if "svg" in flt.lower() else ".pdf"
        write_spec_sheet(obj, path, lang=gui_lang())
        App.Console.PrintMessage(f"PaperFold: specification sheet of {obj.Label} "
                                 f"saved to {path}\n")


def _selected_box():
    """The Box behind the selection (a Box, one of its sketches or a fold
    preview), and the preview if one was selected."""
    from ..fc.feature import is_box
    from ..fc.preview import is_preview

    for obj in Gui.Selection.getSelection():
        if is_preview(obj):
            return obj.Box, obj
        if is_box(obj):
            return obj, None
        if is_box(getattr(obj, "Box", None)):
            return obj.Box, None
    return None, None


class FoldPreview:
    def GetResources(self):
        return {
            "Pixmap": icon("PaperFold_Fold"),
            "MenuText": QT_TRANSLATE_NOOP(
                "PaperFold_FoldPreview",
                "Fold preview"),
            "ToolTip": QT_TRANSLATE_NOOP(
                "PaperFold_FoldPreview",
                "Fold the selected box into 3D with a slider, and check "
                "the closed box for interference and gaps"),
        }

    def IsActive(self):
        return not Gui.Control.activeDialog() and _selected_box()[0] is not None

    def Activated(self):
        global last_panel
        from ..fc.feature import child_sketches
        from ..fc.preview import make_fold_preview, previews_of
        from .fold_panel import FoldTaskPanel

        box, preview = _selected_box()
        if box is None:
            return
        preview = preview or next(iter(previews_of(box)), None)
        if preview is not None:
            Gui.ActiveDocument.setEdit(preview.Name, 0)
            return
        doc = box.Document
        doc.openTransaction(translate("PaperFold", "New fold preview"))
        preview = make_fold_preview(box, 1.0)
        # the flat blank would sit inside the folded box; hide it while the
        # preview is shown (Cancel shows it again)
        hidden = [o for o in [box, *child_sketches(box)] if o.ViewObject.Visibility]
        for o in hidden:
            o.ViewObject.Visibility = False
        last_panel = FoldTaskPanel(preview, new=True, hidden=hidden)
        Gui.Control.showDialog(last_panel)
        view = Gui.ActiveDocument.ActiveView
        view.viewIsometric()
        view.fitAll()


class SheetLayout:
    def GetResources(self):
        return {
            "Pixmap": icon("PaperFold_Sheet"),
            "MenuText": QT_TRANSLATE_NOOP(
                "PaperFold_SheetLayout",
                "Sheet layout..."),
            "ToolTip": QT_TRANSLATE_NOOP(
                "PaperFold_SheetLayout",
                "Nest copies of the selected box's blank on a sheet (step "
                "and repeat), with gutter or common-line cutting, and "
                "report the material yield"),
        }

    def IsActive(self):
        return not Gui.Control.activeDialog() and _selected_paperfold()[1] is not None

    def Activated(self):
        global last_panel
        from .layout_panel import LayoutTaskPanel

        obj, pattern = _selected_paperfold()
        if pattern is None:
            return
        last_panel = LayoutTaskPanel(obj, pattern)
        Gui.Control.showDialog(last_panel)


def register() -> None:
    Gui.addCommand("PaperFold_NewBox", NewBox())
    Gui.addCommand("PaperFold_EditBox", EditBox())
    Gui.addCommand("PaperFold_ExportDieline", ExportDieline())
    Gui.addCommand("PaperFold_FoldPreview", FoldPreview())
    Gui.addCommand("PaperFold_SheetLayout", SheetLayout())
    Gui.addCommand("PaperFold_SpecSheet", SpecSheet())


COMMANDS = ["PaperFold_NewBox", "PaperFold_EditBox", "PaperFold_FoldPreview",
            "PaperFold_SheetLayout", "PaperFold_ExportDieline", "PaperFold_SpecSheet"]
