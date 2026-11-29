"""Task panel for a sheet layout: sheet size, gutter, margin, common line.

Every change reruns the nesting (pure Python, a fraction of a second) and
shows the count and the yield; OK builds the layout Part
(``fc.layout.make_sheet_layout``), Cancel leaves the document alone.
"""

from __future__ import annotations

import FreeCAD as App
import FreeCADGui as Gui

try:
    from PySide import QtCore, QtGui, QtWidgets
except ImportError:  # older shims put the widgets in QtGui
    from PySide import QtCore, QtGui

    QtWidgets = QtGui

from ..core.layout import nest, summary
from ..resources import icon
from .i18n import tr_core, translate

DELAY_MS = 200


class LayoutTaskPanel:
    def __init__(self, source, pattern):
        self.source = source
        self.pattern = pattern
        self.part = None
        self.result = None
        self.timer = QtCore.QTimer()
        self.timer.setSingleShot(True)
        self.timer.setInterval(DELAY_MS)
        self.timer.timeout.connect(self.update)

        self.form = QtWidgets.QWidget()
        self.form.setWindowTitle(translate("PaperFold", "Sheet layout"))
        self.form.setWindowIcon(QtGui.QIcon(icon("PaperFold_Sheet")))
        lay = QtWidgets.QVBoxLayout(self.form)
        lay.addWidget(QtWidgets.QLabel(f"<b>{source.Label}</b>, {pattern.style}"))
        grid = QtWidgets.QFormLayout()

        def length(label, value, maximum=10000.0):
            w = QtWidgets.QDoubleSpinBox()
            w.setRange(0.0, maximum)
            w.setDecimals(1)
            w.setSuffix(" mm")
            w.setValue(value)
            w.valueChanged.connect(self.schedule)
            grid.addRow(label, w)
            return w

        self.width = length(translate("PaperFold", "Sheet width"), 1600.0)
        self.height = length(translate("PaperFold", "Sheet height"), 1200.0)
        self.gutter = length(translate("PaperFold", "Gutter"), 5.0, 500.0)
        self.margin = length(translate("PaperFold", "Margin"), 10.0, 500.0)
        self.common = QtWidgets.QCheckBox(
            translate("PaperFold", "Common line (gutter 0, shared cuts merged)"))
        self.pairs = QtWidgets.QCheckBox(
            translate("PaperFold", "Head to tail pairs (one copy turned 180 degrees)"))
        self.pairs.setChecked(True)
        grain = pattern.metadata.get("grain")
        self.turn = QtWidgets.QCheckBox(
            translate("PaperFold", "Allow turning the blank by 90 degrees"))
        self.turn.setChecked(not grain)
        if grain:
            self.turn.setToolTip(
                translate("PaperFold", "Off by default: the blank has a {direction}, "
                                       "which turning would turn on the sheet")
                .format(direction=translate("PaperFold", "flute direction")
                        if grain.get("kind") == "FD" else
                        translate("PaperFold", "fibre (machine) direction")))
        for w in (self.common, self.pairs, self.turn):
            w.toggled.connect(self.schedule)
            grid.addRow(w)
        lay.addLayout(grid)
        self.report = QtWidgets.QLabel()
        self.report.setWordWrap(True)
        lay.addWidget(self.report)
        lay.addStretch(1)
        self.update()

    def kwargs(self) -> dict:
        return {
            "gutter": self.gutter.value(),
            "margin": self.margin.value(),
            "common_line": self.common.isChecked(),
            "head_to_tail": self.pairs.isChecked(),
            "rotations": (0, 90) if self.turn.isChecked() else (0,),
        }

    def schedule(self, *_):
        self.gutter.setEnabled(not self.common.isChecked())
        self.timer.start()

    def update(self):
        try:
            self.result = nest(self.pattern, self.width.value(), self.height.value(),
                               **self.kwargs())
            self.report.setText(tr_core(summary(self.result)))
        except ValueError as exc:
            self.result = None
            self.report.setText(f"<span style='color:#b00'>{tr_core(exc.args[0])}</span>")

    def getStandardButtons(self):
        b = QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel
        return int(getattr(b, "value", b))  # PySide6 enums are not ints

    def accept(self):
        from ..fc.layout import make_sheet_layout

        self.timer.stop()
        self.update()
        if self.result is None:
            return False
        doc = self.source.Document
        doc.openTransaction(translate("PaperFold", "Sheet layout"))
        try:
            self.part = make_sheet_layout(self.pattern, self.width.value(),
                                          self.height.value(), doc=doc, **self.kwargs())
        finally:
            doc.commitTransaction()
        App.Console.PrintMessage(f"PaperFold: {self.part.Summary}\n")
        Gui.Control.closeDialog()
        return True

    def reject(self):
        self.timer.stop()
        Gui.Control.closeDialog()
        return True
