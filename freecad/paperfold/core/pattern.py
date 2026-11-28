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
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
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

    def __post_init__(self) -> None:
        if self.line_type is LineType.CREASE and self.fold is None:
            raise ValueError("a crease needs a fold direction")
        if self.line_type is not LineType.CREASE and self.fold is not None:
            raise ValueError("only creases carry a fold direction")

    @property
    def length(self) -> float:
        return math.dist(self.start, self.end)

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
                }
                for e in self.edges
            ],
        }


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
