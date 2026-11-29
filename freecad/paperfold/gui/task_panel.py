"""Task panel for creating and editing a parametric PaperFold Box.

Fields are built from the style's declared schema (``core.params``): the
style dropdown, the four main dimensions with the style's own labels
(FEFCO inside L x B x H, ECMA A x B x H), the dimensions mode where the
style has one, and a collapsible advanced section with one row per
optional parameter. Auto parameters get an "auto" checkbox; while it is
ticked the field is disabled and shows the value the generator chose.

Every change is validated by running the generator in the panel first; an
invalid combination shows the error in the panel and is not pushed to the
document, so the Box never sits in an error state while you type. Valid
values go to the Box properties and recompute it, after a short delay so
typing a number does not recompute on each digit (live preview). OK keeps
the result, Cancel removes a new Box or restores an edited one.
"""

from __future__ import annotations

import FreeCAD as App
import FreeCADGui as Gui

try:
    from PySide import QtCore, QtGui, QtWidgets
except ImportError:  # older shims put the widgets in QtGui
    from PySide import QtCore, QtGui

    QtWidgets = QtGui

from ..core import SCHEMAS, STYLES, LineType, get_schema, get_style, style_key
from ..core.params import Param
from ..fc.feature import (
    box_inputs,
    option_properties,
    remove_box,
    write_kwargs,
)
from ..resources import icon
from .i18n import tr_core, tr_style, translate

PREVIEW_DELAY_MS = 150
MAIN_PROPS = ("Style", "Length", "Width", "Height", "BoardThickness", "Placement")


class LengthField(QtWidgets.QDoubleSpinBox):
    """A millimetre field. A plain QDoubleSpinBox with a unit suffix: it
    has a typed Python API and signals in every PySide version, which
    Gui::QuantitySpinBox created through UiLoader does not reliably have."""

    def __init__(self, minimum: float | None = 0.0, parent=None):
        super().__init__(parent)
        self.setDecimals(2)
        self.setRange(-1e6 if minimum is None else minimum, 1e6)
        self.setSuffix(" mm")
        self.setSingleStep(1.0)
        self.setKeyboardTracking(True)
        self.setAlignment(QtCore.Qt.AlignRight)


class BoxTaskPanel:
    def __init__(self, box, new: bool = False):
        self.box = box
        self.doc = box.Document
        self.new = new
        self.error = ""
        self.applied = 0  # how many previews were pushed (for tests)
        self.snapshot = self._snapshot()
        if not new:
            # a new Box is made inside the command's own open transaction
            self.doc.openTransaction(translate("PaperFold", "Edit PaperFold box"))
        self._loading = False
        self.timer = QtCore.QTimer()
        self.timer.setSingleShot(True)
        self.timer.setInterval(PREVIEW_DELAY_MS)
        self.timer.timeout.connect(self.apply)

        self.form = QtWidgets.QWidget()
        self.form.setWindowTitle(translate("PaperFold", "PaperFold box"))
        self.form.setWindowIcon(QtGui.QIcon(icon("PaperFold_Box")))
        lay = QtWidgets.QVBoxLayout(self.form)

        self.style = QtWidgets.QComboBox()
        for code in STYLES:
            self.style.addItem(f"{code}  ({tr_style(SCHEMAS[code].name)})", code)
        # long (translated) style names must not widen the task panel; the
        # popup list still shows them in full
        self.style.setSizeAdjustPolicy(
            QtWidgets.QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.style.setMinimumContentsLength(28)
        self.style.view().setMinimumWidth(self.style.view().sizeHintForColumn(0) + 24)
        self.style.setToolTip(translate("PaperFold",
                                        "FEFCO (corrugated) or ECMA (folding carton) style"))
        top = QtWidgets.QFormLayout()
        top.addRow(translate("PaperFold", "Style"), self.style)
        lay.addLayout(top)

        # thumbnails of every style, built when first shown
        self.browser = None
        self.browse_toggle = QtWidgets.QToolButton()
        self.browse_toggle.setText(translate("PaperFold", "Style browser"))
        self.browse_toggle.setToolTip(translate("PaperFold",
                                                "Pick a style from a thumbnail of its blank"))
        self.browse_toggle.setCheckable(True)
        self.browse_toggle.setToolButtonStyle(QtCore.Qt.ToolButtonTextBesideIcon)
        self.browse_toggle.setArrowType(QtCore.Qt.RightArrow)
        self.browse_toggle.setStyleSheet("QToolButton { border: none; font-weight: bold; }")
        self.browse_toggle.toggled.connect(self._toggle_browser)
        lay.addWidget(self.browse_toggle)
        self.browser_box = QtWidgets.QVBoxLayout()
        self.browser_box.setContentsMargins(0, 0, 0, 0)
        lay.addLayout(self.browser_box)

        self.dims_box = QtWidgets.QGroupBox(translate("PaperFold", "Dimensions"))
        self.dims = QtWidgets.QFormLayout(self.dims_box)
        self.length, self.width, self.height = LengthField(), LengthField(), LengthField()
        self.thickness = LengthField()
        self.thickness.setDecimals(3)
        self.thickness.setSingleStep(0.1)
        self.dim_labels = [QtWidgets.QLabel() for _ in range(4)]
        for label, field in zip(self.dim_labels,
                                (self.length, self.width, self.height, self.thickness)):
            self.dims.addRow(label, field)
        self.main_rows: list[tuple[QtWidgets.QLabel, QtWidgets.QWidget]] = []
        lay.addWidget(self.dims_box)

        self.adv_toggle = QtWidgets.QToolButton()
        self.adv_toggle.setText(translate("PaperFold", "Advanced"))
        self.adv_toggle.setCheckable(True)
        self.adv_toggle.setToolButtonStyle(QtCore.Qt.ToolButtonTextBesideIcon)
        self.adv_toggle.setArrowType(QtCore.Qt.RightArrow)
        self.adv_toggle.setStyleSheet("QToolButton { border: none; font-weight: bold; }")
        self.adv_toggle.toggled.connect(self._toggle_advanced)
        lay.addWidget(self.adv_toggle)
        self.adv = QtWidgets.QWidget()
        self.adv_form = QtWidgets.QFormLayout(self.adv)
        # in a narrow task dock a field goes under its label instead of
        # pushing the panel wider (translated labels can be long)
        for form in (self.dims, self.adv_form):
            form.setRowWrapPolicy(QtWidgets.QFormLayout.WrapLongRows)
        self.adv.setVisible(False)
        lay.addWidget(self.adv)

        self.status = QtWidgets.QLabel()
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        lay.addStretch(1)

        # name -> (param, value widget, auto checkbox or None)
        self.fields: dict[str, tuple[Param, QtWidgets.QWidget, QtWidgets.QCheckBox | None]] = {}
        self._load_from_box()
        self.style.currentIndexChanged.connect(self._style_changed)
        for f in (self.length, self.width, self.height, self.thickness):
            f.valueChanged.connect(self.changed)
        self._update_status_from_box()
        if new:  # choosing the style is the first step of a new box
            self.browse_toggle.setChecked(True)

    # building -----------------------------------------------------------------

    def _snapshot(self) -> dict:
        b = self.box
        names = list(MAIN_PROPS) + option_properties(b)
        return {n: getattr(b, n) for n in names}

    def _toggle_browser(self, on: bool) -> None:
        if on and self.browser is None:
            from .style_browser import StyleBrowser

            self.browser = StyleBrowser()
            self.browser.picked.connect(self._browser_picked)
            self.browser_box.addWidget(self.browser)
            self.browser.select(self.code())
        if self.browser is not None:
            self.browser.setVisible(on)
        self.browse_toggle.setArrowType(QtCore.Qt.DownArrow if on else QtCore.Qt.RightArrow)

    def _browser_picked(self, code: str) -> None:
        i = self.style.findData(code)
        if i >= 0 and i != self.style.currentIndex():
            self.style.setCurrentIndex(i)  # runs _style_changed

    def _toggle_advanced(self, on: bool) -> None:
        self.adv.setVisible(on)
        self.adv_toggle.setArrowType(QtCore.Qt.DownArrow if on else QtCore.Qt.RightArrow)

    def _clear_params(self) -> None:
        for label, w in self.main_rows:
            self.dims.removeRow(w)
        self.main_rows = []
        while self.adv_form.rowCount():
            self.adv_form.removeRow(0)
        self.fields = {}

    def _value_widget(self, p: Param) -> QtWidgets.QWidget:
        if p.kind == "choice":
            w = QtWidgets.QComboBox()
            for c in p.choices:  # shown translated, the value kept as item data
                w.addItem(tr_style(c), c)
            w.currentIndexChanged.connect(self.changed)
        elif p.kind == "int":
            w = QtWidgets.QSpinBox()
            w.setRange(int(p.minimum or 0), 10000)
            w.valueChanged.connect(self.changed)
        else:
            w = LengthField(p.minimum)
            w.valueChanged.connect(self.changed)
        tip = tr_style(p.tooltip)
        if p.unconfirmed:
            tip += " " + translate("PaperFold",
                                   "(default not backed by a published source; see README)")
        w.setToolTip(tip)
        return w

    def _build_params(self, code: str) -> None:
        self._clear_params()
        schema = get_schema(code)
        for d, label in zip((schema.length, schema.width, schema.height,
                             schema.board_thickness), self.dim_labels):
            label.setText(tr_style(d.label))
            label.setToolTip(tr_style(d.tooltip))
        for p in schema.params:
            w = self._value_widget(p)
            auto = None
            if p.is_auto:
                auto = QtWidgets.QCheckBox(translate("PaperFold", "auto"))
                auto.setToolTip(translate("PaperFold", "Derive automatically: {rule}")
                                .format(rule=tr_style(p.auto)))
                auto.toggled.connect(w.setDisabled)
                auto.toggled.connect(self.changed)
                row = QtWidgets.QWidget()
                h = QtWidgets.QHBoxLayout(row)
                h.setContentsMargins(0, 0, 0, 0)
                h.addWidget(w, 1)
                h.addWidget(auto)
                cell = row
            else:
                cell = w
            label = QtWidgets.QLabel(tr_style(p.label) + (" *" if p.unconfirmed else ""))
            label.setToolTip(w.toolTip())
            if p.main:
                self.dims.addRow(label, cell)
                self.main_rows.append((label, cell))
            else:
                self.adv_form.addRow(label, cell)
            self.fields[p.name] = (p, w, auto)

    @staticmethod
    def _set(w, value) -> None:
        if isinstance(w, QtWidgets.QComboBox):
            w.setCurrentIndex(max(0, w.findData(str(value))))
        elif isinstance(w, QtWidgets.QSpinBox):
            w.setValue(int(value))
        else:
            w.setValue(float(getattr(value, "Value", value)))

    @staticmethod
    def _get(w):
        if isinstance(w, QtWidgets.QComboBox):
            return w.currentData()
        return w.value()

    def _load_from_box(self) -> None:
        self._loading = True
        b = self.box
        code = style_key(b.Style)
        self.style.setCurrentIndex(self.style.findData(code))
        self._build_params(code)
        for f, prop in ((self.length, "Length"), (self.width, "Width"),
                        (self.height, "Height"), (self.thickness, "BoardThickness")):
            f.setValue(getattr(b, prop).Value)
        for name, (p, w, auto) in self.fields.items():
            if p.prop_name in b.PropertiesList:
                self._set(w, getattr(b, p.prop_name))
            if auto is not None:
                on = bool(getattr(b, p.prop_name + "Auto", True))
                auto.setChecked(on)
                w.setDisabled(on)
        self._loading = False

    # live preview -------------------------------------------------------------

    def code(self) -> str:
        return self.style.currentData()

    def values(self) -> tuple[str, tuple[float, float, float, float], dict]:
        """(style, (L, W, H, T), kwargs) as currently entered."""
        kw = {}
        for name, (p, w, auto) in self.fields.items():
            if auto is not None and auto.isChecked():
                continue
            kw[name] = self._get(w)
        dims = (self.length.value(), self.width.value(), self.height.value(),
                self.thickness.value())
        return self.code(), dims, kw

    def _style_changed(self, _index=None) -> None:
        if self._loading:
            return
        code = self.code()
        if self.browser is not None:
            self.browser.select(code)
        self._loading = True
        self._build_params(code)
        schema = get_schema(code)
        for name, (p, w, auto) in self.fields.items():
            if not p.is_auto:
                self._set(w, p.default)
            else:
                auto.setChecked(True)
                w.setDisabled(True)
        self._loading = False
        self.changed()

    def changed(self, *_args) -> None:
        if self._loading:
            return
        self.timer.start()

    def apply(self) -> bool:
        """Validate the entered values and push them to the Box. Returns
        True when the Box now matches the panel."""
        self.timer.stop()
        code, dims, kw = self.values()
        try:
            pattern = get_style(code)(*dims, **kw)
        except (ValueError, TypeError) as exc:
            self.error = str(exc)
            text = tr_core(exc.args[0] if exc.args else str(exc), get_schema(code))
            msg = translate("PaperFold", "Not applied: {error}").format(error=text)
            self.status.setText(f'<span style="color:#c0392b">{msg}</span>')
            return False
        self.error = ""
        b = self.box
        size = max(pattern.blank_size)
        last = getattr(self, "_last_size", None)
        # refit the view on a style switch or when the blank grows or
        # shrinks a lot, not on every small edit
        refit = (style_key(b.Style) != code or last is None
                 or not 0.5 < size / last < 2.0)
        if refit:
            self._last_size = size
        if style_key(b.Style) != code:
            b.Style = code  # shows that style's option properties
        b.Length, b.Width, b.Height, b.BoardThickness = dims
        write_kwargs(b, get_schema(code), kw)
        self.doc.recompute()
        if refit:
            self._fit()
        self.applied += 1
        self._show_resolved(pattern.metadata.get("params", {}))
        self._update_status(pattern)
        return True

    def _fit(self) -> None:
        try:
            gdoc = Gui.getDocument(self.doc.Name)
            gdoc.ActiveView.fitAll()
        except Exception:  # noqa: BLE001 (no 3D view, e.g. a TechDraw page)
            pass

    def _show_resolved(self, resolved: dict) -> None:
        self._loading = True
        for name, (p, w, auto) in self.fields.items():
            if auto is not None and auto.isChecked() and name in resolved:
                self._set(w, resolved[name])
        self._loading = False

    def _update_status(self, pattern) -> None:
        bw, bh = pattern.blank_size
        face = pattern.metadata.get("viewed_from", "inside")
        blank = (translate("PaperFold", "Blank {w} x {h} mm, drawn from the outside.")
                 if face == "outside" else
                 translate("PaperFold", "Blank {w} x {h} mm, drawn from the inside."))
        lines = translate("PaperFold", "{cut} cut, {crease} crease, {perf} perforation lines.")
        note = translate("PaperFold", "* default not backed by a published source")
        self.status.setText(
            blank.format(w=f"{bw:.1f}", h=f"{bh:.1f}") + " "
            + lines.format(cut=len(pattern.edges_of(LineType.CUT)),
                           crease=len(pattern.edges_of(LineType.CREASE)),
                           perf=len(pattern.edges_of(LineType.PERFORATION)))
            + f"<br><small>{note}</small>")

    def _update_status_from_box(self) -> None:
        if self.box.PatternJSON:
            from ..fc.feature import pattern_of

            self._update_status(pattern_of(self.box))

    # task dialog API ----------------------------------------------------------

    def getStandardButtons(self):
        b = QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel
        return int(getattr(b, "value", b))  # PySide6 enums are not ints

    def accept(self):
        if self.timer.isActive() or self.applied == 0:
            if not self.apply():
                return False  # keep the panel open, the error is shown
        elif self.error:
            return False
        self.doc.commitTransaction()
        self._close()
        return True

    def reject(self):
        self.timer.stop()
        if self.new:
            remove_box(self.box)
        else:
            b = self.box
            style = self.snapshot.get("Style")
            if style is not None and b.Style != style:
                b.Style = style
            for name, value in self.snapshot.items():
                if name in b.PropertiesList and name != "Style":
                    setattr(b, name, value)
        self.doc.recompute()
        self.doc.abortTransaction()
        self._close()
        return True

    def _close(self) -> None:
        Gui.Control.closeDialog()
        gdoc = Gui.getDocument(self.doc.Name)
        if gdoc is not None and gdoc.getInEdit() is not None:
            gdoc.resetEdit()
