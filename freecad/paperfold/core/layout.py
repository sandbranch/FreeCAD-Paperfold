"""Sheet layout (step and repeat): nest copies of one blank on a sheet.

Pure Python, no FreeCAD. :func:`nest` places as many copies of a
``FlatPattern``'s blank as fit on a sheet and returns a new
``FlatPattern`` holding all of them (so the DXF / SVG / CFF2 exporters and
the FreeCAD sketch builder take it as they take one blank), with the
layout and the material yield in ``metadata["layout"]``.

How copies are placed
    A lattice: copies side by side at pitch ``dx`` along x, rows at pitch
    ``dy`` along y, each row shifted by ``stagger`` along x relative to the
    one below (modulo ``dx``). ``dx`` and ``dy`` are the smallest that keep
    copies apart by the gutter, from the blank's real outline, not its
    bounding box: two copies are apart when, on every line across the
    joining direction, one's extreme point stays a gutter short of the
    other's (scanline profiles of the outline polygons, exact at the
    polygon vertices, arcs sampled finely). A staggered row can therefore
    sink into the notches of the row below. With ``head_to_tail`` the
    repeating unit is a pair, the blank and a copy turned 180 degrees placed
    as close as the profiles allow, which nests flaps into flaps the way
    carton blanks are commonly laid out. Orientations 0 and 90 degrees are
    tried unless the pattern has a grain or flute direction (turning the
    blank by 90 degrees would turn that direction on the sheet), in which
    case only 0 (and 180 for the pair) is used; ``rotations`` overrides.
    The layout with the most copies wins, then the smaller used area.

Gutter
    Measured along x between copies side by side and along y between rows
    (the scanline test), so at a corner the diagonal gap can be a little
    less than the gutter.

Common line
    With ``common_line=True`` the gutter is 0 and cut lines that coincide
    (one knife serving two blanks) are merged: every straight cut is
    reduced to the union of the cut segments on its line, so each stretch
    is cut once. ``metadata["layout"]`` reports the knife length before and
    after.

Yield
    ``count x blank area / sheet area`` (blank area with slots and holes
    taken off), plus the same over the area the copies actually use.
"""

from __future__ import annotations

from .messages import error, msg

import math
from dataclasses import replace
from typing import Iterable

from .pattern import (
    EPS,
    Edge,
    FlatPattern,
    LineType,
    Panel,
    arc_points,
)

Poly = list[tuple[float, float]]


# geometry helpers ------------------------------------------------------------


def _rot(p, angle: int):
    x, y = p
    a = angle % 360
    if a == 0:
        return (x, y)
    if a == 90:
        return (-y, x)
    if a == 180:
        return (-x, -y)
    if a == 270:
        return (y, -x)
    raise error("rotation must be a multiple of 90 degrees")


def _place(p, angle, dx, dy):
    x, y = _rot(p, angle)
    return (x + dx, y + dy)


def outline_polygons(pattern: FlatPattern, tol: float = 0.02) -> list[Poly]:
    """The closed cut loops of the pattern as polygons, arcs sampled finely
    enough that no chord is more than ``tol`` mm from its arc."""
    out = []
    for loop in pattern.cut_loop_edges():
        if math.dist(loop[0].start, loop[-1].end) > 1e-6:
            continue
        pts = []
        for e in loop:
            if e.center is not None:
                r = e.radius
                step = 2 * math.acos(max(-1.0, 1 - tol / r)) if r > tol else math.pi
                n = max(2, math.ceil(abs(e.sweep) / step))
                pts.extend(arc_points(e.center, e.start, e.end, e.clockwise, n))
            else:
                pts.append(e.end)
        out.append(pts)
    return out


def _transform(polys: list[Poly], angle: int, dx: float = 0.0, dy: float = 0.0) -> list[Poly]:
    return [[_place(p, angle, dx, dy) for p in poly] for poly in polys]


def _bbox(polys: list[Poly]):
    xs = [p[0] for poly in polys for p in poly]
    ys = [p[1] for poly in polys for p in poly]
    return min(xs), min(ys), max(xs), max(ys)


def _profile(polys: list[Poly], c: float, axis: int):
    """(min, max) of the polygons' points on the line ``coord[1-axis] = c``
    along ``axis`` (0: a horizontal line, x extremes; 1: vertical, y
    extremes), or None."""
    other = 1 - axis
    lo = hi = None
    for poly in polys:
        n = len(poly)
        for i in range(n):
            a, b = poly[i], poly[(i + 1) % n]
            ca, cb = a[other], b[other]
            if min(ca, cb) - 1e-12 > c or max(ca, cb) + 1e-12 < c:
                continue
            if abs(cb - ca) < 1e-12:
                vals = (a[axis], b[axis])
            else:
                t = (c - ca) / (cb - ca)
                vals = (a[axis] + t * (b[axis] - a[axis]),)
            for v in vals:
                lo = v if lo is None or v < lo else lo
                hi = v if hi is None or v > hi else hi
    return None if lo is None else (lo, hi)


def _breaks(polys: list[Poly], axis: int) -> list[float]:
    return sorted({p[1 - axis] for poly in polys for p in poly})


class Profile:
    """Extremes of a set of non-overlapping polygons along ``axis`` as a
    function of the cross coordinate ``c``.

    Between two consecutive vertex coordinates the extremes come from
    segments that do not cross, so each is linear there; the profile keeps,
    per interval, its values at both ends (from two interior samples), and
    the closed values at the vertex coordinates themselves (horizontal or
    vertical edges). Queries are exact."""

    def __init__(self, polys: list[Poly], axis: int):
        self.axis = axis
        self.breaks = _breaks(polys, axis)
        self.at = [_profile(polys, c, axis) for c in self.breaks]
        self.left, self.right = [], []  # interval i: values at its two ends
        for c0, c1 in zip(self.breaks, self.breaks[1:]):
            p, q = _profile(polys, c0 + 0.25 * (c1 - c0), axis), \
                _profile(polys, c0 + 0.75 * (c1 - c0), axis)
            if p is None or q is None:
                self.left.append(None)
                self.right.append(None)
                continue
            self.left.append((1.5 * p[0] - 0.5 * q[0], 1.5 * p[1] - 0.5 * q[1]))
            self.right.append((1.5 * q[0] - 0.5 * p[0], 1.5 * q[1] - 0.5 * p[1]))

    def query(self, c: float, side: int = 0):
        """(lo, hi) at ``c``; ``side`` -1 / +1 for the limit from below /
        above, 0 for the closed value. None outside."""
        import bisect

        br = self.breaks
        if not br or c < br[0] - 1e-9 or c > br[-1] + 1e-9:
            return None
        i = bisect.bisect_left(br, c - 1e-9)
        on = i < len(br) and abs(br[i] - c) <= 1e-9
        if on and side == 0:
            return self.at[i]
        if on:
            k = i - 1 if side < 0 else i  # interval index
            if k < 0 or k >= len(self.left):
                return None
            v = self.right[k] if side < 0 else self.left[k]
            return v
        k = i - 1
        if k < 0 or k >= len(self.left) or self.left[k] is None:
            return None
        c0, c1 = br[k], br[k + 1]
        t = (c - c0) / (c1 - c0)
        l, r = self.left[k], self.right[k]
        return (l[0] + t * (r[0] - l[0]), l[1] + t * (r[1] - l[1]))


def min_offset(a, b, axis: int, cross: float = 0.0, gutter: float = 0.0) -> float | None:
    """Smallest shift ``t`` along ``axis`` such that ``b`` moved by ``t``
    along ``axis`` and by ``cross`` across it lies a gutter beyond ``a`` on
    every scanline (b on the positive side). None when the two never share
    a scanline (any shift works). ``a`` and ``b`` are polygon lists or
    :class:`Profile` objects for ``axis``."""
    pa = a if isinstance(a, Profile) else Profile(a, axis)
    pb = b if isinstance(b, Profile) else Profile(b, axis)
    best = None
    for c in sorted(set(pa.breaks) | {x + cross for x in pb.breaks}):
        for side in (-1, 0, 1):
            va, vb = pa.query(c, side), pb.query(c - cross, side)
            if va is None or vb is None:
                continue
            need = va[1] - vb[0] + gutter
            best = need if best is None or need > best else best
    return best


# lattice ------------------------------------------------------------------------


class _Unit:
    """The repeating unit: one blank, or a head-to-tail pair."""

    def __init__(self, polys: list[Poly], members: list[tuple[int, float, float]]):
        x0, y0, _, _ = _bbox(polys)
        # normalise so the unit's bbox starts at the origin
        self.polys = [[(p[0] - x0, p[1] - y0) for p in poly] for poly in polys]
        self.members = [(ang, dx - x0, dy - y0) for ang, dx, dy in members]
        _, _, self.w, self.h = _bbox(self.polys)


def _pair(polys: list[Poly], gutter: float, samples: int) -> _Unit | None:
    """Best head-to-tail pair: the blank and a copy turned 180 degrees
    beside it, shifted along y to where the pair's bbox is smallest."""
    r = _transform(polys, 180)
    _, ay0, _, ay1 = _bbox(polys)
    _, ry0, _, ry1 = _bbox(r)
    pa, pr = Profile(polys, 0), Profile(r, 0)
    best = None
    lo, hi = ay0 - ry1, ay1 - ry0  # every y shift where they share a row
    for k in range(samples + 1):
        sy = lo + (hi - lo) * k / samples
        sx = min_offset(pa, pr, 0, cross=sy, gutter=gutter)
        if sx is None:
            continue
        both = polys + _transform(r, 0, sx, sy)
        x0, y0, x1, y1 = _bbox(both)
        area = (x1 - x0) * (y1 - y0)
        if best is None or area < best[0] - 1e-9:
            best = (area, sx, sy)
    if best is None:
        return None
    _, sx, sy = best
    return _Unit(polys + _transform(r, 0, sx, sy), [(0, 0.0, 0.0), (180, sx, sy)])


def _lattice(unit: _Unit, W: float, H: float, gutter: float, stagger_samples: int):
    """Best (count, used area, dx, dy, stagger, positions) for a unit on a
    W x H usable area."""
    if unit.w > W + EPS or unit.h > H + EPS:
        return None
    px, py = Profile(unit.polys, 0), Profile(unit.polys, 1)
    dx = min_offset(px, px, 0, gutter=gutter)
    dx = max(dx if dx is not None else unit.w + gutter, EPS)
    best = None
    for k in range(stagger_samples):
        st = dx * k / stagger_samples
        need = None
        for m in (-2, -1, 0, 1, 2):
            t = min_offset(py, py, 1, cross=st + m * dx, gutter=gutter)
            if t is not None and (need is None or t > need):
                need = t
        dy = max(need if need is not None else unit.h + gutter, EPS)
        pos = []
        j = 0
        while j * dy + unit.h <= H + EPS:
            o = (j * st) % dx
            i = 0
            while o + i * dx + unit.w <= W + EPS:
                pos.append((o + i * dx, j * dy))
                i += 1
            j += 1
        if not pos:
            continue
        x1 = max(p[0] for p in pos) + unit.w
        y1 = max(p[1] for p in pos) + unit.h
        cand = (len(pos), x1 * y1, dx, dy, st, pos)
        if best is None or cand[0] > best[0] or (cand[0] == best[0] and cand[1] < best[1] - 1e-9):
            best = cand
    return best


# common line ---------------------------------------------------------------------


def merge_common_lines(edges: Iterable[Edge]) -> list[Edge]:
    """Merge coincident straight cut edges: on each line, keep the union of
    the cut segments. Arcs and non-cut edges pass through (arcs that are
    exact duplicates are dropped)."""
    out: list[Edge] = []
    lines: dict[tuple, list] = {}
    seen_arcs = set()
    for e in edges:
        if e.line_type is not LineType.CUT:
            out.append(e)
            continue
        if e.center is not None:
            a, b = sorted([e.start, e.end])
            key = tuple(round(v, 6) for v in (*a, *b, *e.center))
            if key in seen_arcs:
                continue
            seen_arcs.add(key)
            out.append(e)
            continue
        (x0, y0), (x1, y1) = e.start, e.end
        ang = math.atan2(y1 - y0, x1 - x0) % math.pi
        if abs(ang - math.pi) < 1e-9:
            ang = 0.0
        ux, uy = math.cos(ang), math.sin(ang)
        off = -uy * x0 + ux * y0  # signed distance of the line from the origin
        key = (round(ang, 7), round(off, 5))
        t0, t1 = sorted((ux * x0 + uy * y0, ux * x1 + uy * y1))
        lines.setdefault(key, [ang, off, e.role, []])[3].append((t0, t1))
    for ang, off, role, segs in lines.values():
        ux, uy = math.cos(ang), math.sin(ang)
        segs.sort()
        merged = []
        for t0, t1 in segs:
            if merged and t0 <= merged[-1][1] + 1e-7:
                merged[-1][1] = max(merged[-1][1], t1)
            else:
                merged.append([t0, t1])
        for t0, t1 in merged:
            p = (ux * t0 - uy * off, uy * t0 + ux * off)
            q = (ux * t1 - uy * off, uy * t1 + ux * off)
            out.append(Edge(p, q, LineType.CUT, role=role))
    return out


def knife_length(edges: Iterable[Edge]) -> float:
    return sum(e.length for e in edges if e.line_type is LineType.CUT)


# public ----------------------------------------------------------------------------


def nest(pattern: FlatPattern, sheet_width: float, sheet_height: float, *,
         gutter: float = 5.0, margin: float = 10.0, common_line: bool = False,
         head_to_tail: bool = True, rotations: tuple[int, ...] | None = None,
         stagger_samples: int = 24, pair_samples: int = 48) -> FlatPattern:
    """Nest copies of ``pattern``'s blank on a sheet; see the module doc.

    Returns a FlatPattern with every copy (panels prefixed ``b<k>_``) and
    ``metadata["layout"]``. Raises ValueError when not even one copy fits.
    """
    W, H = float(sheet_width), float(sheet_height)
    m, g = float(margin), 0.0 if common_line else float(gutter)
    if not (W > 0 and H > 0):
        raise error("sheet size must be positive")
    if m < 0 or g < 0:
        raise error("margin and gutter must not be negative")
    Wu, Hu = W - 2 * m, H - 2 * m
    if rotations is None:
        rotations = (0,) if pattern.metadata.get("grain") else (0, 90)
    base = outline_polygons(pattern)
    if not base:
        raise error("the pattern has no closed outline")

    candidates = []
    for rot in rotations:
        polys = _transform(base, rot)
        units = [_Unit(polys, [(rot, 0.0, 0.0)])]
        if head_to_tail:
            pair = _pair(polys, g, pair_samples)
            if pair is not None:
                pair.members = [((rot + a) % 360, dx, dy) for a, dx, dy in pair.members]
                units.append(pair)
        for unit in units:
            res = _lattice(unit, Wu, Hu, g, stagger_samples)
            if res is not None:
                count = res[0] * len(unit.members)
                candidates.append((count, -res[1], unit, res))
    if not candidates:
        raise error("the blank does not fit on the sheet")
    candidates.sort(key=lambda c: (c[0], c[1]), reverse=True)
    count, _, unit, (_, used, dx, dy, st, pos) = candidates[0]

    placements = []
    for ux, uy in pos:
        for ang, mx, my in unit.members:
            placements.append((ang, ux + mx + m, uy + my + m))

    panels: list[Panel] = []
    edges: list[Edge] = []
    for k, (ang, ox, oy) in enumerate(placements):
        pre = f"b{k + 1}_"
        for p in pattern.panels:
            panels.append(Panel(pre + p.name, p.kind,
                                [_place(q, ang, ox, oy) for q in p.polygon],
                                dict(p.metadata, copy=k + 1)))
        for e in pattern.edges:
            ccw = e.clockwise
            edges.append(replace(
                e, start=_place(e.start, ang, ox, oy), end=_place(e.end, ang, ox, oy),
                center=_place(e.center, ang, ox, oy) if e.center else None,
                clockwise=ccw, panels=tuple(pre + n for n in e.panels)))
    knife_before = knife_length(edges)
    if common_line:
        edges = merge_common_lines(edges)
    knife_after = knife_length(edges)

    blank = pattern.blank_area()
    meta = {k: v for k, v in pattern.metadata.items()
            if k in ("units", "viewed_from", "board_thickness", "grain", "erection")}
    if pattern.metadata.get("grain"):
        meta["grain"] = dict(pattern.metadata["grain"])
    rot_used = sorted({a for a, _, _ in placements})
    meta.update({
        "style": f"Sheet layout of {pattern.style}",
        "name": f"{count} x {pattern.style} on {W:g} x {H:g} mm",
        "source_style": pattern.style,
        "source_params": pattern.metadata.get("params", {}),
        "layout": {
            "sheet": [W, H],
            "margin": m,
            "gutter": g,
            "common_line": bool(common_line),
            "head_to_tail": len(unit.members) == 2,
            "rotations": rot_used,
            "count": len(placements),
            "pitch": [dx, dy],
            "stagger": st,
            "placements": [list(p) for p in placements],
            "blank_area": blank,
            "sheet_area": W * H,
            "used_area": used,
            "yield": len(placements) * blank / (W * H),
            "yield_used": len(placements) * blank / used if used > 0 else 0.0,
            "knife_length": knife_after,
            "knife_length_separate": knife_before,
        },
        "sheet_outline": [(0.0, 0.0), (W, 0.0), (W, H), (0.0, H)],
    })
    # the first copy's walls come first, so tools that look for "the first
    # wall" (the grain arrow) find one
    return FlatPattern(meta["style"], panels, edges, meta)


def summary(layout: FlatPattern) -> str:
    """One line: count, yield, knife length."""
    d = layout.metadata["layout"]
    args = dict(count=d["count"], w=f"{d['sheet'][0]:g}", h=f"{d['sheet'][1]:g}",
                sheet_yield=f"{100 * d['yield']:.1f}", used=f"{100 * d['yield_used']:.1f}")
    if d["common_line"]:
        saved = d["knife_length_separate"] - d["knife_length"]
        return msg("{count} blanks on {w} x {h} mm, yield {sheet_yield} % of the sheet "
                   "({used} % of the used area), common line saves {saved} mm of knife",
                   saved=f"{saved:.0f}", **args)
    return msg("{count} blanks on {w} x {h} mm, yield {sheet_yield} % of the sheet "
               "({used} % of the used area)", **args)


__all__ = ["nest", "summary", "merge_common_lines", "outline_polygons", "min_offset",
           "knife_length"]
