"""Style browser for the box task panel: a thumbnail of every style's
blank to pick from.

The thumbnails are drawn at run time from the real generators (sample
sizes per standard, default parameters), so they always match the code:
cut lines dark, creases red, perforations green, each blank fitted into
the icon with its aspect kept. Drawing goes straight through QPainter (no
SVG module needed); a cache keeps each pixmap for the session.
"""

from __future__ import annotations

try:
    from PySide import QtCore, QtGui, QtWidgets
except ImportError:  # older shims put the widgets in QtGui
    from PySide import QtCore, QtGui

    QtWidgets = QtGui

from ..core import SCHEMAS, STYLES, LineType
from ..core.pattern import arc_points
from .i18n import tr_style, translate

ICON_W, ICON_H = 120, 84
#: sample inside dimensions (L, W, H, T) tried in turn per standard: FEFCO
#: corrugated sizes, ECMA folding carton sizes (a tray needs a low one)
SAMPLES = {
    "FEFCO": [(300, 200, 150, 4), (300, 225, 150, 4), (400, 300, 120, 4)],
    "ECMA": [(60, 30, 120, 0.5), (200, 150, 50, 0.5), (100, 60, 150, 0.5)],
}
COLOURS = {
    LineType.CUT: "#202020",
    LineType.CREASE: "#c0392b",
    LineType.PERFORATION: "#1e8449",
}

_cache: dict[tuple[str, int, int], QtGui.QPixmap] = {}


def sample_pattern(code: str):
    """The style's blank at the first sample size it accepts, or None."""
    gen, schema = STYLES[code], SCHEMAS[code]
    for dims in SAMPLES.get(schema.standard, SAMPLES["FEFCO"]):
        try:
            return gen(*dims)
        except (ValueError, TypeError):
            continue
    return None


def edge_points(e) -> list[tuple[float, float]]:
    if e.is_arc:
        return [e.start, *arc_points(e.center, e.start, e.end, e.clockwise, 12)]
    return [e.start, e.end]


def thumbnail(code: str, w: int = ICON_W, h: int = ICON_H) -> QtGui.QPixmap:
    """The style's blank drawn into a ``w`` x ``h`` pixmap (cached)."""
    key = (code, w, h)
    if key in _cache:
        return _cache[key]
    pm = QtGui.QPixmap(w, h)
    pm.fill(QtGui.QColor("white"))
    pat = sample_pattern(code)
    if pat is not None and pat.edges:
        pts = [p for e in pat.edges for p in edge_points(e)]
        x0 = min(p[0] for p in pts)
        x1 = max(p[0] for p in pts)
        y0 = min(p[1] for p in pts)
        y1 = max(p[1] for p in pts)
        m = 4.0
        s = min((w - 2 * m) / max(x1 - x0, 1e-9), (h - 2 * m) / max(y1 - y0, 1e-9))
        ox = (w - s * (x1 - x0)) / 2
        oy = (h - s * (y1 - y0)) / 2

        def q(p):  # blank coordinates are y up, the pixmap's y down
            return QtCore.QPointF(ox + s * (p[0] - x0), h - (oy + s * (p[1] - y0)))

        painter = QtGui.QPainter(pm)
        painter.setRenderHint(QtGui.QPainter.Antialiasing, True)
        # creases first, so the cut outline stays on top
        order = sorted(pat.edges, key=lambda e: e.line_type is LineType.CUT)
        for e in order:
            pen = QtGui.QPen(QtGui.QColor(COLOURS.get(e.line_type, "#808080")))
            pen.setWidthF(1.0 if e.line_type is LineType.CUT else 0.8)
            painter.setPen(pen)
            ep = edge_points(e)
            for a, b in zip(ep, ep[1:]):
                painter.drawLine(q(a), q(b))
        painter.end()
    _cache[key] = pm
    return pm


class StyleBrowser(QtWidgets.QListWidget):
    """Icon grid of every style; ``picked(code)`` when one is chosen."""

    picked = QtCore.Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setViewMode(QtWidgets.QListView.IconMode)
        self.setIconSize(QtCore.QSize(ICON_W, ICON_H))
        self.setGridSize(QtCore.QSize(ICON_W + 16, ICON_H + 34))
        self.setResizeMode(QtWidgets.QListView.Adjust)
        self.setMovement(QtWidgets.QListView.Static)
        self.setWrapping(True)
        self.setWordWrap(True)
        self.setUniformItemSizes(True)
        self.setSelectionMode(QtWidgets.QAbstractItemView.SingleSelection)
        # two rows visible, the rest by scrolling; never wider than the dock
        self.setMinimumWidth(ICON_W + 40)
        self.setFixedHeight(2 * (ICON_H + 34) + 12)
        self.setToolTip(translate("PaperFold", "Click a blank to use that style"))
        for code in STYLES:
            item = QtWidgets.QListWidgetItem(QtGui.QIcon(thumbnail(code)), code)
            item.setData(QtCore.Qt.UserRole, code)
            item.setToolTip(f"{code}\n{tr_style(SCHEMAS[code].name)}")
            item.setTextAlignment(QtCore.Qt.AlignHCenter | QtCore.Qt.AlignTop)
            self.addItem(item)
        self.itemClicked.connect(self._clicked)
        self.itemActivated.connect(self._clicked)

    def _clicked(self, item) -> None:
        self.picked.emit(item.data(QtCore.Qt.UserRole))

    def select(self, code: str) -> None:
        """Show ``code`` as the current one, without emitting."""
        self.blockSignals(True)
        try:
            for i in range(self.count()):
                if self.item(i).data(QtCore.Qt.UserRole) == code:
                    self.setCurrentRow(i)
                    self.scrollToItem(self.item(i))
                    break
        finally:
            self.blockSignals(False)
