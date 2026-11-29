"""Dimensioned specification sheet of a FlatPattern, as SVG or PDF. Pure
Python, no dependencies.

    python3 -m freecad.paperfold.core.spec 0426 300 200 100 3 spec.pdf
    paperfold spec 0426 300 200 100 3 -o spec.pdf --board "C flute"

The sheet is what goes to a customer for approval and to production with
the die file: the flat blank drawn to a standard scale with its line
types, the overall blank size, chain dimensions between every straight
crease across and along the blank (labels that do not fit their span
stacked on tiers with leaders), a line legend (cut, valley and mountain
crease, perforation, grain), the grain or flute direction arrow, notes
(the face it is drawn from, parameters PaperFold marks as unconfirmed) and
a title block (style code and name, box dimensions, board and caliper,
blank size and area, knife and crease length, scale, sheet, date, and
optional customer, job and drawing number fields). Sheets A3 to A0, and
A4 with the notes moved to a second page (also whenever they do not fit
the band); the PDF then has two pages, the SVG the two stacked.

Why not TechDraw: checked in FreeCAD 1.1.4 (flatpak). In FreeCADCmd a
TechDraw page computes and ``TechDraw.writeDXFPage`` works, but there is
no SVG page writer in the App module, and PDF export is in TechDrawGui,
which refuses to load without the GUI ("Cannot load Gui module in console
application"). A sheet laid out here works headless, in CI and from the
command line, and the GUI command uses the same code.

One layout, two writers: :func:`layout` returns drawing primitives in
sheet millimetres (y down), :func:`to_svg` and :func:`to_pdf` render
them. The PDF is PDF 1.4 with the standard Helvetica fonts (not
embedded; every PDF reader has them), vector lines, Flate compressed.
Text in the PDF is WinAnsiEncoding (the standard fonts' Latin set: Swedish,
Norwegian, Danish, Finnish, German, French and so on, see
:func:`_winansi`), written as octal escapes so the file stays 7-bit; the
SVG is UTF-8 and keeps any character. Text widths come from Adobe's
Helvetica metrics (``_helvetica.py``).
"""

from __future__ import annotations

from .messages import ENGLISH, Lang, error, msg

import datetime as _dt
import math
import os
import sys
import unicodedata
import zlib
from dataclasses import dataclass, field

from ._helvetica import BOLD as _HELV_BOLD
from ._helvetica import REGULAR as _HELV_REGULAR
from .export import _LOOK, grain_arrow, line_key
from .pattern import FlatPattern, LineType

SHEETS = {  # landscape, mm; on A4 the notes go to a second page
    "A4": (297.0, 210.0),
    "A3": (420.0, 297.0),
    "A2": (594.0, 420.0),
    "A1": (841.0, 594.0),
    "A0": (1189.0, 841.0),
}
SCALES = (1, 2, 2.5, 5, 10, 20, 25, 50)  # 1:n
MARGIN = 10.0
BAND = 52.0  # bottom band: legend, notes, title block
DIM_TEXT = 2.5  # dimension text size, mm
TIER = 3.4  # spacing of stacked dimension texts
CHAIN_OFF = 9.0  # chain dimension line, from the blank's edge
FAR_ROOM = 8.0  # space right of and below the blank (no dimensions there)
AUTO_SHEETS = ("A3", "A2", "A1", "A0")  # "auto" never picks A4

BLACK = (0.0, 0.0, 0.0)
GREY = (0.45, 0.45, 0.45)
LIGHT = (0.75, 0.75, 0.75)


def _rgb(hexs: str) -> tuple[float, float, float]:
    return tuple(int(hexs[i:i + 2], 16) / 255 for i in (1, 3, 5))


LINE_STYLES = {k: {"color": _rgb(v[2]),
                   "dash": [float(x) for x in v[3].split()] if v[3] else None}
               for k, v in _LOOK.items()}
LEGEND_TEXT = {
    "cut": msg("Cut"),
    "crease_valley": msg("Crease, valley (folds towards the drawn face)"),
    "crease_mountain": msg("Crease, mountain (folds away from the drawn face)"),
    "perforation": msg("Perforation"),
}


@dataclass
class Prim:
    kind: str  # "line" | "poly" | "text"
    pts: list = field(default_factory=list)
    width: float = 0.25
    color: tuple = BLACK
    dash: list | None = None
    fill: tuple | None = None  # poly only
    closed: bool = False
    text: str = ""
    size: float = 3.0
    anchor: str = "start"  # start | middle | end
    angle: float = 0.0  # degrees, counter-clockwise on the sheet
    bold: bool = False


@dataclass
class Sheet:
    width: float
    height: float
    prims: list[Prim]
    scale: float  # n of 1:n
    name: str
    info: dict
    # further pages (primitives in the same sheet mm), e.g. the notes on A4
    pages: list = field(default_factory=list)


def _winansi(s) -> str:
    """``s`` reduced to what WinAnsiEncoding (code page 1252) can show:
    Latin-1 (a ring, a/o umlaut, ae, o slash, e acute, u umlaut, sharp s
    and the rest) plus the euro sign, typographic quotes and so on stay;
    other letters lose their accents where Unicode decomposes them
    (Polish o acute stays, s comma below becomes s); anything else becomes
    "?". Control characters become spaces."""
    out = []
    for c in str(s):
        if ord(c) < 32 or 0x7F <= ord(c) < 0xA0:
            out.append(" ")
            continue
        if c in _HELV_REGULAR:
            out.append(c)
            continue
        base = "".join(b for b in unicodedata.normalize("NFKD", c)
                       if not unicodedata.combining(b))
        out.append(base if base and all(b in _HELV_REGULAR for b in base) else "?")
    return "".join(out)


def text_width(s: str, size: float, bold: bool = False) -> float:
    """Advance width in mm of ``s`` set in Helvetica (or Helvetica-Bold)
    at ``size`` mm, from Adobe's font metrics, after :func:`_winansi`."""
    w = _HELV_BOLD if bold else _HELV_REGULAR
    return sum(w.get(c, 556) for c in _winansi(s)) / 1000 * size


def _fmt(v: float) -> str:
    s = f"{v:.1f}"
    return s[:-2] if s.endswith(".0") else s


# Layout -------------------------------------------------------------------


def _sample(e, step_deg=3.0):
    """Points along an edge (arcs sampled), in pattern coordinates."""
    if not e.is_arc:
        return [e.start, e.end]
    cx, cy = e.center
    r = e.radius
    a0 = math.atan2(e.start[1] - cy, e.start[0] - cx)
    sw = e.sweep  # signed, radians
    n = max(2, int(abs(math.degrees(sw)) / step_deg) + 1)
    return [(cx + r * math.cos(a0 + sw * i / (n - 1)), cy + r * math.sin(a0 + sw * i / (n - 1)))
            for i in range(n)]


def _positions(pattern: FlatPattern, axis: int, frac: float = 0.0) -> list[float]:
    """Coordinates (x for axis 0, y for 1) of the straight creases normal
    to that axis (every panel and flap crease; with ``frac`` only those at
    least that share of the blank's extent the other way long), plus the
    blank's two extremes, sorted and merged within 0.01 mm."""
    x0, y0, x1, y1 = pattern.bbox
    other = (y1 - y0) if axis == 0 else (x1 - x0)
    vals = [(x0, x1)[0] if axis == 0 else y0, x1 if axis == 0 else y1]
    for e in pattern.edges:
        if e.line_type is not LineType.CREASE or e.is_arc:
            continue
        d = abs(e.start[axis] - e.end[axis])
        run = abs(e.start[1 - axis] - e.end[1 - axis])
        if d < 1e-6 and run >= frac * other:
            vals.append(e.start[axis])
    out = []
    for v in sorted(vals):
        if not out or v - out[-1] > 0.01:
            out.append(v)
    return out


def _arrowhead(tip, back_dir, size=2.2):
    """Filled arrowhead at ``tip`` pointing away from ``back_dir`` (unit)."""
    bx, by = back_dir
    px, py = -by, bx
    a = (tip[0] + bx * size + px * size * 0.3, tip[1] + by * size + py * size * 0.3)
    b = (tip[0] + bx * size - px * size * 0.3, tip[1] + by * size - py * size * 0.3)
    return Prim("poly", [tip, a, b], width=0.1, fill=BLACK, closed=True)


def _chain_tiers(sheet_pts, pattern_vals, size=DIM_TEXT, num=str):
    """Where each label of a chain goes: tier 0 (on the line, inside its
    segment) when it fits between the arrowheads, else the lowest tier
    above it whose span is free of the labels already placed there (a
    leader joins the label to its segment); ``num`` sets the decimal
    point of the labels. Returns ``(labels, top)``:
    per segment ``(text, mid, tier)``, and the highest tier used."""
    labels, taken = [], {}
    gap = 1.2  # clear space between neighbouring labels
    for i in range(len(sheet_pts) - 1):
        s0, s1 = sheet_pts[i], sheet_pts[i + 1]
        text = num(_fmt(abs(pattern_vals[i + 1] - pattern_vals[i])))
        tw = text_width(text, size)
        mid = (s0 + s1) / 2
        lo, hi = min(mid - tw / 2, mid + tw / 2), max(mid - tw / 2, mid + tw / 2)
        if abs(s1 - s0) > tw + 4.5:
            tier = 0
        else:
            tier = 1
            while any(lo - gap < b and a < hi + gap for a, b in taken.get(tier, [])):
                tier += 1
        taken.setdefault(tier, []).append((lo, hi))
        labels.append((text, mid, tier))
    return labels, max((t for _, _, t in labels), default=0)


def _chain_extent(top: int) -> float:
    """Distance from a chain's line to the far edge of its highest label."""
    return 1.0 + top * TIER + DIM_TEXT


def _dim_chain(prims, sheet_pts, pattern_vals, axis, line_at, ext_from, text_side, num=str):
    """Chain dimension. ``sheet_pts``: sheet coordinates of the positions
    along the dimension direction; ``pattern_vals``: the same positions in
    pattern mm (for the labels); ``axis`` 0 = horizontal chain at sheet
    y ``line_at``, 1 = vertical chain at sheet x ``line_at``; extension
    lines start at ``ext_from`` (the blank's edge on the sheet);
    ``text_side`` -1 puts text above / left of the line. Labels that do
    not fit their segment stack on tiers away from the line
    (:func:`_chain_tiers`). Returns the highest tier used."""
    gap = 1.0
    for s in sheet_pts:
        if axis == 0:
            a = (s, ext_from + math.copysign(gap, line_at - ext_from))
            b = (s, line_at + math.copysign(1.5, line_at - ext_from))
        else:
            a = (ext_from + math.copysign(gap, line_at - ext_from), s)
            b = (line_at + math.copysign(1.5, line_at - ext_from), s)
        prims.append(Prim("line", [a, b], width=0.18, color=BLACK))
    labels, top = _chain_tiers(sheet_pts, pattern_vals, num=num)
    for i, (label, mid, tier) in enumerate(labels):
        s0, s1 = sheet_pts[i], sheet_pts[i + 1]
        if axis == 0:
            p, q = (s0, line_at), (s1, line_at)
        else:
            p, q = (line_at, s0), (line_at, s1)
        prims.append(Prim("line", [p, q], width=0.18))
        u = ((q[0] - p[0]), (q[1] - p[1]))
        n = math.hypot(*u) or 1.0
        u = (u[0] / n, u[1] / n)
        size = min(2.2, 0.45 * n) if n < 4.4 else 2.2  # small arrowheads on short spans
        prims.append(_arrowhead(p, u, size))
        prims.append(_arrowhead(q, (-u[0], -u[1]), size))
        off = 1.0 + tier * TIER
        if tier:
            # leader from the segment up to just under the label
            a, b = 0.4, off - 0.4
            if axis == 0:
                prims.append(Prim("line", [(mid, line_at + text_side * a),
                                           (mid, line_at + text_side * b)],
                                  width=0.13, color=GREY))
            else:
                prims.append(Prim("line", [(line_at + text_side * a, mid),
                                           (line_at + text_side * b, mid)],
                                  width=0.13, color=GREY))
        if axis == 0:
            prims.append(Prim("text", [(mid, line_at + text_side * off)], text=label,
                              size=DIM_TEXT, anchor="middle"))
        else:
            prims.append(Prim("text", [(line_at + text_side * off, mid)], text=label,
                              size=DIM_TEXT, anchor="middle", angle=90.0))
    return top


def _box_dims(pattern: FlatPattern) -> str:
    m = pattern.metadata
    if m.get("inside"):
        i = m["inside"]
        return msg("inside L x B x H {l} x {w} x {h} mm", l=_fmt(i["length"]),
                   w=_fmt(i["width"]), h=_fmt(i["height"]))
    c = m.get("crease_to_crease", {})
    if "A" in c:
        return msg("A x B x H {a} x {b} x {h} mm (crease centre to crease centre)",
                   a=_fmt(c["A"]), b=_fmt(c["B"]), h=_fmt(c["H"]))
    return "-"


def _grain_text(pattern: FlatPattern) -> str:
    g = pattern.metadata.get("grain")
    fefco = pattern.style.startswith("FEFCO")
    if not g:
        return msg("Flute direction (FD): not specified.") if fefco else msg(
            "Grain (MD): not specified.")
    if g["axis"] == "y":
        return msg("Flute direction (FD): vertical on this drawing (arrow).") if fefco else msg(
            "Grain (MD): vertical on this drawing (arrow).")
    return msg("Flute direction (FD): horizontal on this drawing (arrow).") if fefco else msg(
        "Grain (MD): horizontal on this drawing (arrow).")


def layout(pattern: FlatPattern, *, sheet: str = "auto", scale: float | None = None,
           board: str = "", customer: str = "", job: str = "", drawing_no: str = "",
           drawn_by: str = "", date: str | None = None, title: str = "",
           lang: Lang | None = None) -> Sheet:
    """Lay the sheet out. ``sheet`` "A4".."A0" or "auto" (A3 at the
    largest standard scale that fits, else a larger sheet;
    ``sheet="A0", scale=1`` for a full-size plot; on A4, or whenever the
    notes do not fit the band, they go on a second page, ``Sheet.pages``);
    ``scale`` n of 1:n, or None for the largest standard scale that fits.
    Every straight crease gets a chain dimension across or along the
    blank; labels too long for their span stack on tiers with leaders, and
    the room above and left of the blank grows to fit them. ``lang``
    (``core.messages.Lang``, default English) sets the language of every
    text on the sheet and the decimal point of its numbers."""
    tr = lang or ENGLISH
    num = tr.num
    x0, y0, x1, y1 = pattern.bbox
    bw, bh = x1 - x0, y1 - y0
    xs = _positions(pattern, 0)
    ys = _positions(pattern, 1)
    ys_desc = list(reversed(ys))  # sheet top to bottom

    def room(vals, n, flip=False):
        """Space a side's dimensions need at 1:n: the chain (if any) and
        the overall dimension beyond it."""
        if len(vals) <= 2:
            return CHAIN_OFF + _chain_extent(0) + 2.0
        pts = [(-v if flip else v) / n for v in vals]
        _, top = _chain_tiers(pts, vals, num=num)
        return CHAIN_OFF + _chain_extent(top) + 3.0 + 1.0 + _chain_extent(0) + 2.0

    def rooms(n):
        return room(xs, n), room(ys_desc, n, flip=True)

    def fits(name, n):
        W, H = SHEETS[name]
        rt, rl = rooms(n)
        aw = W - 2 * MARGIN - rl - FAR_ROOM
        ah = H - 2 * MARGIN - BAND - rt - FAR_ROOM
        return bw / n <= aw and bh / n <= ah

    if sheet == "auto":
        # A3 at the largest standard scale that fits (or the scale asked
        # for), else a larger sheet
        choice = None
        for nm in AUTO_SHEETS:
            cands = [scale] if scale else SCALES
            n = next((c for c in cands if fits(nm, c)), None)
            if n is not None:
                choice = (nm, n)
                break
        if choice is None:
            raise error("blank too large for A0 at 1:50")
        sheet, n = choice
    else:
        if sheet not in SHEETS:
            raise error("unknown sheet {sheet}; known: {known} or auto", sheet=repr(sheet),
                        known=", ".join(SHEETS))
        cands = [scale] if scale else SCALES
        n = next((c for c in cands if fits(sheet, c)), None)
        if n is None:
            raise error("blank does not fit on {sheet} at 1:{scale}", sheet=sheet,
                        scale=_fmt(cands[-1]))
    W, H = SHEETS[sheet]
    s = 1.0 / n
    prims: list[Prim] = []

    # frame
    fx0, fy0, fx1, fy1 = MARGIN, MARGIN, W - MARGIN, H - MARGIN
    prims.append(Prim("poly", [(fx0, fy0), (fx1, fy0), (fx1, fy1), (fx0, fy1)],
                      width=0.5, closed=True))
    band_top = fy1 - BAND
    prims.append(Prim("line", [(fx0, band_top), (fx1, band_top)], width=0.35))

    # blank, centred in what the dimensions above and left of it leave
    room_top, room_left = rooms(n)
    cx = (fx0 + room_left + fx1 - FAR_ROOM) / 2
    cy = (fy0 + room_top + band_top - FAR_ROOM) / 2
    ox = cx - (x0 + x1) / 2 * s
    oy = cy + (y0 + y1) / 2 * s

    def T(p):
        return (ox + p[0] * s, oy - p[1] * s)

    order = {"crease_valley": 0, "crease_mountain": 0, "perforation": 1, "cut": 2}
    for e in sorted(pattern.edges, key=lambda e: order[line_key(e)]):
        k = line_key(e)
        st = LINE_STYLES[k]
        prims.append(Prim("line", [T(p) for p in _sample(e)],
                          width=0.35 if k == "cut" else 0.25, color=st["color"],
                          dash=st["dash"]))
    used = {line_key(e) for e in pattern.edges}

    # grain / flute arrow
    arrow = grain_arrow(pattern)
    if arrow:
        (a, b), heads = arrow[0], arrow[1:]
        prims.append(Prim("line", [T(a), T(b)], width=0.35, color=GREY))
        for p, q in heads:
            prims.append(Prim("line", [T(p), T(q)], width=0.35, color=GREY))
        g = pattern.metadata["grain"]
        kind = "FD" if pattern.style.startswith("FEFCO") else g.get("kind", "MD")
        ta, tb = T(a), T(b)
        mid = ((ta[0] + tb[0]) / 2, (ta[1] + tb[1]) / 2)
        if g["axis"] == "y":
            prims.append(Prim("text", [(mid[0] - 2.0, mid[1])], text=kind, size=3.0,
                              anchor="middle", angle=90.0, color=GREY, bold=True))
        else:
            prims.append(Prim("text", [(mid[0], mid[1] - 2.0)], text=kind, size=3.0,
                              anchor="middle", color=GREY, bold=True))

    # dimensions: chains of the main creases, overall size outside them
    bx0, by0 = T((x0, y1))  # sheet top left of the blank
    bx1, by1 = T((x1, y0))
    over_x = over_y = CHAIN_OFF
    if len(xs) > 2:
        top = _dim_chain(prims, [T((v, 0))[0] for v in xs], xs, 0, by0 - CHAIN_OFF, by0, -1,
                         num)
        over_x = CHAIN_OFF + _chain_extent(top) + 3.0
    _dim_chain(prims, [bx0, bx1], [x0, x1], 0, by0 - over_x, by0, -1, num)
    if len(ys) > 2:
        top = _dim_chain(prims, [T((0, v))[1] for v in ys_desc], ys_desc, 1,
                         bx0 - CHAIN_OFF, bx0, -1, num)
        over_y = CHAIN_OFF + _chain_extent(top) + 3.0
    _dim_chain(prims, [by0, by1], [y1, y0], 1, bx0 - over_y, bx0, -1, num)

    # legend (left of the band)
    lx, ly = fx0 + 4.0, band_top + 6.0
    prims.append(Prim("text", [(lx, ly)], text=tr(msg("Lines")), size=3.2, bold=True))
    row = 0
    for k in ("cut", "crease_valley", "crease_mountain", "perforation"):
        if k not in used and k != "cut":
            continue
        y = ly + 5.5 + row * 5.0
        st = LINE_STYLES[k]
        prims.append(Prim("line", [(lx, y - 1.0), (lx + 16.0, y - 1.0)],
                          width=0.35 if k == "cut" else 0.25, color=st["color"],
                          dash=st["dash"]))
        prims.append(Prim("text", [(lx + 19.0, y)], text=tr(LEGEND_TEXT[k]), size=2.6))
        row += 1
    y = ly + 5.5 + row * 5.0
    prims.append(Prim("line", [(lx, y - 1.0), (lx + 16.0, y - 1.0)], width=0.35, color=GREY))
    for d in (1, -1):
        end = lx + 16.0 if d == 1 else lx
        prims.append(Prim("line", [(end, y - 1.0), (end - d * 2.0, y - 2.5)], width=0.35,
                          color=GREY))
        prims.append(Prim("line", [(end, y - 1.0), (end - d * 2.0, y + 0.5)], width=0.35,
                          color=GREY))
    prims.append(Prim("text", [(lx + 19.0, y)], text=tr(msg("Grain / flute direction")),
                      size=2.6))
    legend_bottom = y

    # notes (middle of the band)
    nx = fx0 + 112.0
    m = pattern.metadata
    face = m.get("viewed_from", "inside")
    notes = [tr(msg("Drawn viewed from the outside of the box (printed side up).")
                if face == "outside" else msg("Drawn viewed from the inside of the box.")),
             tr(msg("Dimensions in mm between crease centres and blank edges.")),
             tr(_grain_text(pattern))]
    unc = m.get("unconfirmed") or []
    if unc:
        notes.append(tr(msg("Unconfirmed proportions (PaperFold defaults, check with the "
                            "converter):")))
        rest = list(unc)
        while rest:
            notes.append("  " + ", ".join(rest[:4]) + ("," if len(rest) > 4 else ""))
            rest = rest[4:]
    title_x = fx1 - 150.0
    width_avail = title_x - nx - 4.0
    nsize = 2.4
    for line in notes:
        while text_width(line, nsize) > width_avail and nsize > 1.6:
            nsize -= 0.1
    in_band = (sheet != "A4" and len(notes) <= 8
               and all(text_width(line, nsize) <= width_avail for line in notes))
    if in_band:
        prims.append(Prim("text", [(nx, ly)], text=tr(msg("Notes")), size=3.2, bold=True))
        for k, line in enumerate(notes):
            prims.append(Prim("text", [(nx, ly + 5.0 + k * 4.2)], text=line, size=nsize))
    elif width_avail >= text_width(tr(msg("Notes: see page 2.")), 2.6, True) + 2:
        prims.append(Prim("text", [(nx, ly)], text=tr(msg("Notes: see page 2.")), size=2.6,
                          bold=True))
    else:  # no notes column (A4): say so under the legend
        prims.append(Prim("text", [(lx, legend_bottom + 7.0)],
                          text=tr(msg("Notes: see page 2.")), size=2.6, bold=True))

    # title block (right of the band)
    tx0, ty0, tx1, ty1 = title_x, band_top, fx1, fy1
    prims.append(Prim("line", [(tx0, ty0), (tx0, ty1)], width=0.35))
    blank_m2 = pattern.blank_area() / 1e6
    knife = sum(e.length for e in pattern.edges if e.line_type is LineType.CUT)
    crease = sum(e.length for e in pattern.edges if e.line_type is LineType.CREASE)
    perf = sum(e.length for e in pattern.edges if e.line_type is LineType.PERFORATION)
    params = m.get("params", {})
    T_ = m.get("board_thickness", params.get("board_thickness"))
    date = date or _dt.date.today().isoformat()
    ident = f"{pattern.style}  {tr.style(m.get('name', ''))}"
    caliper = (msg("caliper T {t} mm", t=_fmt(T_)) if T_ is not None
               else msg("caliper not given"))
    rule = (msg("cut {cut} m, crease {crease} m, perf {perf} m", cut=f"{knife / 1000:.3f}",
                crease=f"{crease / 1000:.3f}", perf=f"{perf / 1000:.3f}") if perf else
            msg("cut {cut} m, crease {crease} m", cut=f"{knife / 1000:.3f}",
                crease=f"{crease / 1000:.3f}"))
    scale_row = tr(msg("1:{n}   sheet {sheet}   {date}", n=_fmt(n), sheet=sheet, date=date))
    if not in_band:
        scale_row += "   " + tr(msg("page 1 of 2"))
    if drawn_by:
        scale_row += "   " + tr(msg("drawn {name}", name=drawn_by))
    rows = [
        (tr(msg("Style")), ident),
        (tr(msg("Box")), tr(_box_dims(pattern))),
        (tr(msg("Board")), (board + ", " if board else "") + tr(caliper)),
        (tr(msg("Blank")), tr(msg("{w} x {h} mm, {area} m\u00b2", w=_fmt(bw), h=_fmt(bh),
                                  area=f"{blank_m2:.4f}"))),
        (tr(msg("Rule")), tr(rule)),
        (tr(msg("Customer")), customer or "-"),
        (tr(msg("Job / dwg")), f"{job or '-'} / {drawing_no or '-'}"),
        (tr(msg("Scale")), scale_row),
    ]
    head = title or tr(msg("Packaging specification"))
    prims.append(Prim("text", [(tx0 + 3.0, ty0 + 6.2)], text=head, size=3.6, bold=True))
    prims.append(Prim("text", [(tx1 - 3.0, ty0 + 6.2)], text="PaperFold", size=2.6,
                      anchor="end", color=GREY))
    prims.append(Prim("line", [(tx0, ty0 + 8.5), (tx1, ty0 + 8.5)], width=0.25))
    rh = (ty1 - ty0 - 8.5) / len(rows)
    for i, (k_, v) in enumerate(rows):
        yb = ty0 + 8.5 + (i + 1) * rh
        if i < len(rows) - 1:
            prims.append(Prim("line", [(tx0, yb), (tx1, yb)], width=0.15, color=LIGHT))
        prims.append(Prim("text", [(tx0 + 3.0, yb - 1.3)], text=k_, size=2.3, color=GREY))
        vs = 2.6
        while text_width(v, vs) > 150.0 - 26.0 and vs > 1.5:
            vs -= 0.1
        prims.append(Prim("text", [(tx0 + 23.0, yb - 1.3)], text=v, size=vs,
                          bold=(i == 0)))

    info = {"sheet": sheet, "scale": n, "blank": (bw, bh), "blank_m2": blank_m2,
            "knife_mm": knife, "crease_mm": crease, "perf_mm": perf,
            "x_positions": xs, "y_positions": ys}
    pages = []
    if not in_band:
        pages.append(_notes_page(W, H, notes, head=head, ident=ident,
                                 drawing_no=drawing_no, date=date, tr=tr))
    info["notes_page"] = not in_band
    return Sheet(W, H, prims, n, sheet, info, pages)


def _notes_page(W, H, notes, *, head, ident, drawing_no, date, tr=ENGLISH):
    """Second page: the notes in full, under a one line title."""
    fx0, fy0, fx1, fy1 = MARGIN, MARGIN, W - MARGIN, H - MARGIN
    out = [Prim("poly", [(fx0, fy0), (fx1, fy0), (fx1, fy1), (fx0, fy1)], width=0.5,
                closed=True),
           Prim("text", [(fx0 + 4.0, fy0 + 8.0)], text=head, size=3.6, bold=True),
           Prim("text", [(fx1 - 4.0, fy0 + 8.0)], text="PaperFold", size=2.6,
                anchor="end", color=GREY),
           Prim("text", [(fx0 + 4.0, fy0 + 14.0)], text=ident, size=2.8),
           Prim("text", [(fx1 - 4.0, fy0 + 14.0)],
                text=f"{drawing_no or '-'}   {date}   " + tr(msg("page 2 of 2")), size=2.6,
                anchor="end"),
           Prim("line", [(fx0, fy0 + 17.0), (fx1, fy0 + 17.0)], width=0.25),
           Prim("text", [(fx0 + 4.0, fy0 + 26.0)], text=tr(msg("Notes")), size=3.2,
                bold=True)]
    size = 3.0
    width = fx1 - fx0 - 8.0
    for line in notes:
        while text_width(line, size) > width and size > 1.6:
            size -= 0.1
    y = fy0 + 33.0
    for line in notes:
        out.append(Prim("text", [(fx0 + 4.0, y)], text=line, size=size))
        y += size * 1.6
    return out


# Writers ------------------------------------------------------------------


def _esc_xml(s: str) -> str:
    s = "".join(c if ord(c) >= 32 and c not in "\ufffe\uffff" else " " for c in str(s))
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


PAGE_GAP = 10.0  # between stacked pages in the SVG


def to_svg(pattern_or_sheet, **kw) -> str:
    """The sheet as an SVG document (mm units). A sheet with a second page
    (the notes on A4) has the pages stacked top to bottom, PAGE_GAP apart."""
    sh = pattern_or_sheet if isinstance(pattern_or_sheet, Sheet) else layout(pattern_or_sheet, **kw)

    def col(c):
        return "#%02x%02x%02x" % tuple(round(v * 255) for v in c)

    pages = [sh.prims] + list(sh.pages)
    total = len(pages) * sh.height + (len(pages) - 1) * PAGE_GAP
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           f'<svg xmlns="http://www.w3.org/2000/svg" xml:space="preserve" '
           f'width="{_fmt(sh.width)}mm" height="{_fmt(total)}mm" '
           f'viewBox="0 0 {_fmt(sh.width)} {_fmt(total)}">',
           f'<desc>PaperFold specification sheet, {sh.name}, scale 1:{_fmt(sh.scale)}</desc>']
    for k, prims in enumerate(pages):
        dy = k * (sh.height + PAGE_GAP)
        out.append(f'<g id="page{k + 1}" transform="translate(0 {_fmt(dy)})">')
        out.append(f'<rect width="{_fmt(sh.width)}" height="{_fmt(sh.height)}" fill="#ffffff"/>')
        for p in prims:
            if p.kind in ("line", "poly"):
                d = " ".join(f"{x:.3f},{y:.3f}" for x, y in p.pts)
                tag = "polygon" if p.closed else "polyline"
                dash = (f' stroke-dasharray="{" ".join(_fmt(v) if v else "0.01" for v in p.dash)}"'
                        if p.dash else "")
                fill = col(p.fill) if p.fill else "none"
                out.append(f'<{tag} points="{d}" fill="{fill}" stroke="{col(p.color)}" '
                           f'stroke-width="{p.width}"{dash} stroke-linecap="round" '
                           f'stroke-linejoin="round"/>')
            else:
                (x, y), = p.pts
                rot = f' transform="rotate({-p.angle:.1f} {x:.3f} {y:.3f})"' if p.angle else ""
                weight = ' font-weight="bold"' if p.bold else ""
                out.append(f'<text x="{x:.3f}" y="{y:.3f}" font-family="Helvetica, Arial, '
                           f'sans-serif" font-size="{p.size:.2f}" text-anchor="{p.anchor}" '
                           f'fill="{col(p.color)}"{weight}'
                           f'{rot}>{_esc_xml(p.text)}</text>')
        out.append("</g>")
    out.append("</svg>")
    return "\n".join(out) + "\n"


def _esc_pdf(s: str) -> str:
    """A PDF literal string body in WinAnsiEncoding, kept 7-bit: bytes
    above 126 as octal escapes, backslash and parentheses escaped."""
    out = []
    for b in _winansi(s).encode("cp1252"):
        if b in (0x5C, 0x28, 0x29):
            out.append("\\" + chr(b))
        elif b > 126:
            out.append(f"\\{b:03o}")
        else:
            out.append(chr(b))
    return "".join(out)


def _pdf_content(prims, H) -> bytes:
    k = 72.0 / 25.4

    def P(pt):
        return f"{pt[0] * k:.3f} {(H - pt[1]) * k:.3f}"

    ops = ["1 J 1 j"]
    for p in prims:
        if p.kind in ("line", "poly"):
            ops.append(f"{p.width * k:.3f} w {p.color[0]:.3f} {p.color[1]:.3f} "
                       f"{p.color[2]:.3f} RG")
            if p.dash:
                ops.append("[" + " ".join(f"{max(v, 0.01) * k:.3f}" for v in p.dash) + "] 0 d")
            else:
                ops.append("[] 0 d")
            path = [f"{P(p.pts[0])} m"] + [f"{P(q)} l" for q in p.pts[1:]]
            if p.closed:
                path.append("h")
            if p.fill:
                ops.append(f"{p.fill[0]:.3f} {p.fill[1]:.3f} {p.fill[2]:.3f} rg")
                ops.append(" ".join(path) + " B")
            else:
                ops.append(" ".join(path) + " S")
        else:
            (x, y), = p.pts
            w = text_width(p.text, p.size, p.bold)
            dx = {"start": 0.0, "middle": -w / 2, "end": -w}[p.anchor]
            a = math.radians(p.angle)
            ca, sa = math.cos(a), math.sin(a)
            # baseline start, rotated about (x, y) on the sheet (y down)
            sx, sy = x + dx * ca, y - dx * sa
            font = "/F2" if p.bold else "/F1"
            ops.append(f"{p.color[0]:.3f} {p.color[1]:.3f} {p.color[2]:.3f} rg BT {font} "
                       f"{p.size * k:.3f} Tf {ca:.5f} {sa:.5f} {-sa:.5f} {ca:.5f} "
                       f"{P((sx, sy))} Tm ({_esc_pdf(p.text)}) Tj ET")
    return zlib.compress("\n".join(ops).encode("ascii"))


def to_pdf(pattern_or_sheet, **kw) -> bytes:
    """The sheet as a vector PDF (PDF 1.4), one page per sheet page."""
    sh = pattern_or_sheet if isinstance(pattern_or_sheet, Sheet) else layout(pattern_or_sheet, **kw)
    pages = [(prims, sh.width, sh.height) for prims in [sh.prims] + list(sh.pages)]
    return pdf_document(pages, f"PaperFold specification sheet, {sh.info.get('style', '')}")


def pdf_document(pages, title: str) -> bytes:
    """A PDF 1.4 document of ``pages``, each ``(primitives, width, height)``
    in sheet millimetres (y down); also used by the style catalogue."""
    k = 72.0 / 25.4
    n = len(pages)
    # objects: 1 catalog, 2 pages, 3 and 4 fonts, 5 info, then page + content pairs
    first = 6
    kids = " ".join(f"{first + 2 * i} 0 R" for i in range(n))
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{kids}] /Count {n} >>".encode(),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold "
        b"/Encoding /WinAnsiEncoding >>",
        f"<< /Producer (PaperFold) /Title ({_esc_pdf(title)}) >>".encode(),
    ]
    for i, (prims, W, H) in enumerate(pages):
        content = _pdf_content(prims, H)
        objs.append((f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {W * k:.2f} "
                     f"{H * k:.2f}] /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> "
                     f"/Contents {first + 2 * i + 1} 0 R >>").encode())
        objs.append(f"<< /Length {len(content)} /Filter /FlateDecode >>\nstream\n".encode()
                    + content + b"\nendstream")
    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for i, body in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += (f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R /Info 5 0 R >>\n"
            f"startxref\n{xref}\n%%EOF\n").encode()
    return bytes(out)


def write(pattern: FlatPattern, path: str, **kw) -> str:
    """Write the sheet to ``path`` (.pdf or .svg); returns the path."""
    sh = layout(pattern, **kw)
    sh.info["style"] = pattern.style
    ext = os.path.splitext(path)[1].lower()
    if ext == ".pdf":
        with open(path, "wb") as f:
            f.write(to_pdf(sh))
    elif ext == ".svg":
        with open(path, "w", encoding="utf-8") as f:
            f.write(to_svg(sh))
    else:
        raise error("spec sheet path must end in .pdf or .svg")
    return path


def main(argv: list[str]) -> int:
    from .styles import get_style

    if len(argv) != 6:
        print(__doc__.splitlines()[2].strip())
        return 2
    code, L, B, H, T, path = argv
    print(write(get_style(code)(float(L), float(B), float(H), float(T)), path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
