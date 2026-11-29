"""Task panel for a fold preview: a Fraction slider and the check report.

Dragging the slider sets the preview's Fraction and recomputes it (only the
preview is touched, so the Box and its sketches stay as they are). At 100 %
the structural check runs and its report is shown. OK keeps the values,
Cancel restores them (or removes a preview the command just made).
"""

from __future__ import annotations

import FreeCAD as App
import FreeCADGui as Gui

try:
    from PySide import QtCore, QtGui, QtWidgets
except ImportError:  # older shims put the widgets in QtGui
    from PySide import QtCore, QtGui

    QtWidgets = QtGui

from ..resources import icon
from .i18n import report_lines, translate

STEPS = 100
DELAY_MS = 30


class FoldTaskPanel:
    def __init__(self, preview, new: bool = False, hidden=()):
        self.obj = preview
        self.doc = preview.Document
        self.new = new
        self.hidden = list(hidden)  # objects the command hid, shown again on cancel
        self.snapshot = {"Fraction": preview.Fraction, "Sequential": preview.Sequential}
        if not new:
            self.doc.openTransaction(translate("PaperFold", "Fold preview"))
        self.timer = QtCore.QTimer()
        self.timer.setSingleShot(True)
        self.timer.setInterval(DELAY_MS)
        self.timer.timeout.connect(self.apply)

        self.form = QtWidgets.QWidget()
        self.form.setWindowTitle(translate("PaperFold", "Fold preview"))
        self.form.setWindowIcon(QtGui.QIcon(icon("PaperFold_Fold")))
        lay = QtWidgets.QVBoxLayout(self.form)
        box = preview.Box
        lay.addWidget(QtWidgets.QLabel(f"<b>{box.Label}</b>, {box.Style}" if box else ""))

        row = QtWidgets.QHBoxLayout()
        self.slider = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        self.slider.setRange(0, STEPS)
        self.slider.setPageStep(10)
        self.slider.setValue(round(preview.Fraction * STEPS))
        self.value = QtWidgets.QLabel()
        self.value.setMinimumWidth(48)
        row.addWidget(QtWidgets.QLabel(translate("PaperFold", "Flat")))
        row.addWidget(self.slider, 1)
        row.addWidget(QtWidgets.QLabel(translate("PaperFold", "Closed")))
        row.addWidget(self.value)
        lay.addLayout(row)

        self.sequential = QtWidgets.QCheckBox(translate(
            "PaperFold", "Fold in stages (walls, joint, minor flaps, tucks, major flaps)"))
        self.sequential.setChecked(bool(preview.Sequential))
        lay.addWidget(self.sequential)

        lay.addWidget(QtWidgets.QLabel(translate("PaperFold", "Structural check (at 100 %):")))
        self.report = QtWidgets.QPlainTextEdit()
        self.report.setReadOnly(True)
        self.report.setLineWrapMode(QtWidgets.QPlainTextEdit.WidgetWidth)
        self.report.setMinimumHeight(220)
        lay.addWidget(self.report, 1)

        self.slider.valueChanged.connect(self._changed)
        self.sequential.toggled.connect(self._changed)
        self._show()

    # ------------------------------------------------------------------------

    def _changed(self, *_):
        self.value.setText(f"{self.slider.value()} %")
        self.timer.start()

    def apply(self):
        o = self.obj
        f = self.slider.value() / STEPS
        if abs(o.Fraction - f) > 1e-12:
            o.Fraction = f
        if o.Sequential != self.sequential.isChecked():
            o.Sequential = self.sequential.isChecked()
        self.doc.recompute()
        self._show()

    def _show(self):
        self.value.setText(f"{self.slider.value()} %")
        self.report.setPlainText("\n".join(report_lines(self.obj)))

    # task dialog API --------------------------------------------------------

    def getStandardButtons(self):
        b = QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel
        return int(getattr(b, "value", b))  # PySide6 enums are not ints

    def accept(self):
        if self.timer.isActive():
            self.timer.stop()
            self.apply()
        self.doc.commitTransaction()
        self._close()
        return True

    def reject(self):
        self.timer.stop()
        if self.new:
            for o in self.hidden:
                if o.Name in [x.Name for x in self.doc.Objects]:
                    o.ViewObject.Visibility = True
            self.doc.removeObject(self.obj.Name)
        else:
            for name, value in self.snapshot.items():
                setattr(self.obj, name, value)
            self.doc.recompute()
        self.doc.abortTransaction()
        self._close()
        return True

    def _close(self):
        Gui.Control.closeDialog()
        gdoc = Gui.getDocument(self.doc.Name)
        if gdoc is not None and gdoc.getInEdit() is not None:
            gdoc.resetEdit()
        App.Console.PrintLog("PaperFold: fold panel closed\n")
