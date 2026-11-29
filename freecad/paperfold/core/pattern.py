"""The common flat-pattern data structure every style generator returns.

A :class:`FlatPattern` is a set of :class:`Panel` polygons that tile the
blank, plus a list of line-typed :class:`Edge` segments that tell a die
maker (or the FreeCAD Sketch builder, DXF exporter, fold preview) what to
do along each line: cut it, crease it (and which way it folds), or
perforate it.

Conventions, chosen to match the FEFCO code:

* Units are millimetres.
* The blank is drawn as seen from the **inside** of the case, which is how
  the FEFCO code draws every layout ("The layouts of the styles in this
  Code are always viewed from the inside of the case"). The face being
  viewed is recorded in ``FlatPattern.metadata["viewed_from"]``.
* A crease's :class:`Fold` direction is relative to that viewed face:
  ``VALLEY`` means the two sides rise towards the viewer, so with an
  inside view it is FEFCO's "crease line (inward bend)", computer code
  ``CI``; ``MOUNTAIN`` is ``CO``.
* Each style records which face it is drawn from. FEFCO layouts are
  viewed from the inside; ECMA layouts are drawn "printed side up", that
  is from the outside, so an inward fold there is a ``MOUNTAIN``.
* An edge is a straight segment, or a circular arc when ``center`` is set
  (counter-clockwise from ``start`` to ``end`` unless ``clockwise``). The
  edge list is the exact geometry. Panel polygons are for area, fill and
  adjacency only, so where a panel is bounded by an arc its polygon holds
  sampled points along it (see :func:`arc_points`).
"""

from __future__ import annotations

from .messages import error

import math
from dataclasses import dataclass, field, replace
from enum import Enum
from typing import Any, Iterable

Point = tuple[float, float]

# Tolerance for comparing coordinates, in mm. Far below any die tolerance.
EPS = 1e-6


class LineType(str, Enum):
    CUT = "cut"
    CREASE = "crease"
    PERFORATION = "perforation"


class Fold(str, Enum):
    """Fold direction of a crease, relative to the viewed face."""

    VALLEY = "valley"
    MOUNTAIN = "mountain"


class EdgeRole(str, Enum):
    """What an edge is for, beyond its line type.

    Lets exporters pick the right FEFCO symbol (for example slotted cuts,
    ``SC``, versus outline cuts, ``CL``) without re-deriving geometry.
    """

    OUTLINE = "outline"
    SLOT = "slot"
    FLAP_CREASE = "flap_crease"
    PANEL_CREASE = "panel_crease"
    JOINT_CREASE = "joint_crease"
    OTHER = "other"


class PanelKind(str, Enum):
    PANEL = "panel"  # a wall of the erected case
    FLAP = "flap"  # a closing flap
    GLUE_TAB = "glue_tab"  # the manufacturer's joint tab


@dataclass(frozen=True)
class Edge:
    start: Point
    end: Point
    line_type: LineType
    fold: Fold | None = None
    # Target fold angle in degrees when the case is erected (creases only).
    angle: float | None = None
    role: EdgeRole = EdgeRole.OTHER
    # Names of the panels on either side (creases), for the fold preview.
    panels: tuple[str, ...] = ()
    # Circular arc: centre point, and sense of travel from start to end.
    center: Point | None = None
    clockwise: bool = False

    def __post_init__(self) -> None:
        if self.line_type is LineType.CREASE and self.fold is None:
            raise error("a crease needs a fold direction")
        if self.line_type is not LineType.CREASE and self.fold is not None:
            raise error("only creases carry a fold direction")
        if self.center is not None:
            r0 = math.dist(self.center, self.start)
            r1 = math.dist(self.center, self.end)
            if abs(r0 - r1) > 1e-6 * max(1.0, r0):
                raise error("arc start and end are not on one circle")
            if r0 < EPS:
                raise error("arc radius is zero")

    @property
    def is_arc(self) -> bool:
        return self.center is not None

    @property
    def radius(self) -> float | None:
        return None if self.center is None else math.dist(self.center, self.start)

    @property
    def sweep(self) -> float:
        """Signed swept angle in radians (positive counter-clockwise), 0 for lines."""
        if self.center is None:
            return 0.0
        cx, cy = self.center
        a0 = math.atan2(self.start[1] - cy, self.start[0] - cx)
        a1 = math.atan2(self.end[1] - cy, self.end[0] - cx)
        d = (a1 - a0) % (2 * math.pi)
        if d < EPS:
            d = 2 * math.pi  # full circle
        return -(2 * math.pi - d) if self.clockwise else d

    @property
    def length(self) -> float:
        if self.center is None:
            return math.dist(self.start, self.end)
        return abs(self.sweep) * self.radius

    def ecma_code(self) -> str:
        """ECMA drawing-symbol code for this line (CL, FL, PL)."""
        return {LineType.CUT: "CL", LineType.CREASE: "FL", LineType.PERFORATION: "PL"}[
            self.line_type
        ]

    def fefco_code(self, viewed_from: str = "inside") -> str:
        """FEFCO computer code for this line (CL, SC, CI, CO, PL)."""
        if self.line_type is LineType.CUT:
            return "SC" if self.role is EdgeRole.SLOT else "CL"
        if self.line_type is LineType.PERFORATION:
            return "PL"
        inward = self.fold is Fold.VALLEY
        if viewed_from == "outside":
            inward = not inward
        return "CI" if inward else "CO"


@dataclass
class Panel:
    name: str
    kind: PanelKind
    polygon: list[Point]  # counter-clockwise, not repeating the first point
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def area(self) -> float:
        return polygon_area(self.polygon)

    @property
    def bbox(self) -> tuple[float, float, float, float]:
        return _bbox(self.polygon)

    @property
    def width(self) -> float:
        x0, _, x1, _ = self.bbox
        return x1 - x0

    @property
    def height(self) -> float:
        _, y0, _, y1 = self.bbox
        return y1 - y0


@dataclass
class FlatPattern:
    style: str
    panels: list[Panel]
    edges: list[Edge]
    metadata: dict[str, Any] = field(default_factory=dict)

    # Queries ---------------------------------------------------------------

    def panel(self, name: str) -> Panel:
        for p in self.panels:
            if p.name == name:
                return p
        raise KeyError(name)

    def panels_of(self, kind: PanelKind) -> list[Panel]:
        return [p for p in self.panels if p.kind is kind]

    def edges_of(self, line_type: LineType) -> list[Edge]:
        return [e for e in self.edges if e.line_type is line_type]

    def counts(self) -> dict[str, int]:
        out = {t.value: 0 for t in LineType}
        for e in self.edges:
            out[e.line_type.value] += 1
        return out

    @property
    def bbox(self) -> tuple[float, float, float, float]:
        return _bbox(p for panel in self.panels for p in panel.polygon)

    @property
    def blank_size(self) -> tuple[float, float]:
        x0, y0, x1, y1 = self.bbox
        return (x1 - x0, y1 - y0)

    def cut_loops(self) -> list[list[Point]]:
        """Chain the cut edges into loops of points.

        Each returned loop is a list of points with the first point repeated
        at the end when (and only when) the chain closes. A well-formed blank
        has exactly one closed loop (the outline) plus one per internal
        cut-out.
        """
        remaining = list(self.edges_of(LineType.CUT))
        loops: list[list[Point]] = []
        while remaining:
            e = remaining.pop(0)
            chain = [e.start, e.end]
            extended = True
            while extended and not _close(chain[0], chain[-1]):
                extended = False
                for i, f in enumerate(remaining):
                    if _close(f.start, chain[-1]):
                        chain.append(f.end)
                    elif _close(f.end, chain[-1]):
                        chain.append(f.start)
                    else:
                        continue
                    remaining.pop(i)
                    extended = True
                    break
            loops.append(chain)
        return loops

    def outline_area(self) -> float:
        """Exact signed area enclosed by the outer cut loop, arcs included."""
        loops = self.cut_loop_edges()
        return max((loop_area(lp) for lp in loops), key=abs, default=0.0)

    def blank_area(self) -> float:
        """Board area of the blank(s): every outer cut loop minus the loops
        nested in it (slots, cut-outs), arcs exact. Unlike
        :meth:`outline_area` this counts every blank of a multi-piece style
        and takes interior cut-outs off."""
        loops = [lp for lp in self.cut_loop_edges()
                 if _close(lp[0].start, lp[-1].end)]
        polys = []
        for lp in loops:
            pts = []
            for e in lp:
                pts.extend(arc_points(e.center, e.start, e.end, e.clockwise, 8)
                           if e.center else [e.end])
            polys.append(pts)
        total = 0.0
        for i, lp in enumerate(loops):
            probe = lp[0].start
            depth = sum(1 for j, poly in enumerate(polys)
                        if j != i and _inside(probe, poly)
                        and abs(loop_area(loops[j])) > abs(loop_area(lp)))
            total += abs(loop_area(lp)) * (1 if depth % 2 == 0 else -1)
        return total

    def cut_loop_edges(self) -> list[list["Edge"]]:
        """Like :meth:`cut_loops` but returns oriented edges, arcs kept.

        Edges that had to be walked backwards are returned reversed (an arc
        reversed swaps its sense), so each loop runs head to tail.
        """
        remaining = list(self.edges_of(LineType.CUT))
        loops: list[list[Edge]] = []
        while remaining:
            chain = [remaining.pop(0)]
            extended = True
            while extended and not _close(chain[0].start, chain[-1].end):
                extended = False
                for i, f in enumerate(remaining):
                    if _close(f.start, chain[-1].end):
                        chain.append(f)
                    elif _close(f.end, chain[-1].end):
                        chain.append(reversed_edge(f))
                    else:
                        continue
                    remaining.pop(i)
                    extended = True
                    break
            loops.append(chain)
        return loops

    def to_dict(self) -> dict[str, Any]:
        """Plain-data form (JSON-serialisable) for other tools."""
        return {
            "style": self.style,
            "metadata": self.metadata,
            "panels": [
                {
                    "name": p.name,
                    "kind": p.kind.value,
                    "polygon": [list(pt) for pt in p.polygon],
                    "metadata": p.metadata,
                }
                for p in self.panels
            ],
            "edges": [
                {
                    "start": list(e.start),
                    "end": list(e.end),
                    "line_type": e.line_type.value,
                    "fold": e.fold.value if e.fold else None,
                    "angle": e.angle,
                    "role": e.role.value,
                    "panels": list(e.panels),
                    "center": list(e.center) if e.center else None,
                    "clockwise": e.clockwise,
                }
                for e in self.edges
            ],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "FlatPattern":
        """Inverse of :meth:`to_dict` (for example from a saved document)."""
        def pt(p):
            return (float(p[0]), float(p[1]))

        panels = [
            Panel(p["name"], PanelKind(p["kind"]), [pt(q) for q in p["polygon"]],
                  dict(p.get("metadata") or {}))
            for p in data["panels"]
        ]
        edges = [
            Edge(
                pt(e["start"]), pt(e["end"]), LineType(e["line_type"]),
                fold=Fold(e["fold"]) if e.get("fold") else None,
                angle=e.get("angle"),
                role=EdgeRole(e.get("role", "other")),
                panels=tuple(e.get("panels") or ()),
                center=pt(e["center"]) if e.get("center") else None,
                clockwise=bool(e.get("clockwise", False)),
            )
            for e in data["edges"]
        ]
        return cls(data["style"], panels, edges, dict(data.get("metadata") or {}))


# Geometry helpers ------------------------------------------------------------


def polygon_area(points: list[Point]) -> float:
    """Signed shoelace area; positive for counter-clockwise polygons."""
    n = len(points)
    s = 0.0
    for i in range(n):
        x0, y0 = points[i]
        x1, y1 = points[(i + 1) % n]
        s += x0 * y1 - x1 * y0
    return s / 2.0


def arc_points(center: Point, start: Point, end: Point, clockwise: bool = False,
               n: int = 16) -> list[Point]:
    """Points along an arc, excluding ``start`` and including ``end``."""
    e = Edge(start, end, LineType.CUT, center=center, clockwise=clockwise)
    cx, cy = center
    r = e.radius
    a0 = math.atan2(start[1] - cy, start[0] - cx)
    sw = e.sweep
    pts = [
        (cx + r * math.cos(a0 + sw * k / n), cy + r * math.sin(a0 + sw * k / n))
        for k in range(1, n)
    ]
    pts.append(end)
    return pts


def reversed_edge(e: Edge) -> Edge:
    return replace(e, start=e.end, end=e.start, clockwise=not e.clockwise)


def loop_area(edges: list[Edge]) -> float:
    """Signed area of a closed head-to-tail loop of lines and arcs."""
    s = 0.0
    for e in edges:
        (x0, y0), (x1, y1) = e.start, e.end
        s += (x0 * y1 - x1 * y0) / 2.0
        if e.center is not None:
            th = e.sweep
            r = e.radius
            s += 0.5 * r * r * (th - math.sin(th))
    return s


def rect(x0: float, y0: float, x1: float, y1: float) -> list[Point]:
    """Counter-clockwise rectangle."""
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def simplify_ring(points: list[tuple[Point, Any]]) -> list[tuple[Point, Any]]:
    """Drop repeated points and merge collinear runs that share a tag.

    ``points`` is a closed ring of ``(point, tag)`` where ``tag`` labels the
    segment leaving that point. Returns the same form.
    """
    ring = list(points)
    changed = True
    while changed and len(ring) > 2:
        changed = False
        n = len(ring)
        for i in range(n):
            (p, tag) = ring[i]
            (q, _) = ring[(i + 1) % n]
            if _close(p, q):
                # zero-length segment: keep the later point's tag
                ring.pop(i)
                changed = True
                break
            (a, atag) = ring[i - 1]
            if atag == tag and _collinear(a, p, q):
                ring.pop(i)
                changed = True
                break
    return ring


def ring_edges(ring: list[tuple[Point, Any]], role: "EdgeRole" = None) -> list["Edge"]:
    """Cut edges along a closed ring of ``(point, tag)`` (as for
    :func:`simplify_ring`): tag ``None`` is a line to the next point, or
    ``(centre, clockwise)`` for an arc. The ring is simplified first."""
    role = EdgeRole.OUTLINE if role is None else role
    ring = simplify_ring(ring)
    out = []
    for k, (p, tag) in enumerate(ring):
        q = ring[(k + 1) % len(ring)][0]
        if tag is None:
            out.append(Edge(p, q, LineType.CUT, role=role))
        else:
            cen, cw = tag
            out.append(Edge(p, q, LineType.CUT, role=role, center=cen, clockwise=cw))
    return out


def path_edges(points: list, role: "EdgeRole" = None) -> list["Edge"]:
    """Cut edges along an open polyline, skipping repeated points and
    merging collinear runs. Entries are points, or ``(point, tag)`` pairs
    as for :func:`ring_edges` (tag ``None``: a line to the next point;
    ``(centre, clockwise)``: an arc)."""
    role = EdgeRole.OUTLINE if role is None else role
    tagged = [q if isinstance(q[0], tuple) else (q, None) for q in points]
    pts: list[tuple[Point, Any]] = []
    for p, tag in tagged:
        if pts and _close(pts[-1][0], p):
            pts[-1] = (pts[-1][0], tag)
            continue
        if (len(pts) >= 2 and pts[-2][1] is None and pts[-1][1] is None
                and _collinear(pts[-2][0], pts[-1][0], p)):
            pts[-1] = (p, tag)
            continue
        pts.append((p, tag))
    out = []
    for (a, tag), (b, _) in zip(pts, pts[1:]):
        if tag is None:
            out.append(Edge(a, b, LineType.CUT, role=role))
        else:
            cen, cw = tag
            out.append(Edge(a, b, LineType.CUT, role=role, center=cen, clockwise=cw))
    return out


def _inside(p: Point, poly: list[Point]) -> bool:
    """Even-odd point in polygon (points on the boundary may go either way;
    callers probe loops that do not touch)."""
    x, y = p
    inside = False
    n = len(poly)
    for i in range(n):
        (x0, y0), (x1, y1) = poly[i], poly[(i + 1) % n]
        if (y0 > y) != (y1 > y):
            xc = x0 + (y - y0) * (x1 - x0) / (y1 - y0)
            if xc > x:
                inside = not inside
    return inside


def _collinear(a: Point, b: Point, c: Point) -> bool:
    cross = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    return abs(cross) < EPS


def _close(a: Point, b: Point) -> bool:
    return abs(a[0] - b[0]) < EPS and abs(a[1] - b[1]) < EPS


def _bbox(points: Iterable[Point]) -> tuple[float, float, float, float]:
    pts = list(points)
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return (min(xs), min(ys), max(xs), max(ys))
