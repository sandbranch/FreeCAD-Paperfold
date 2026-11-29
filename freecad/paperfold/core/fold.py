"""Fold kinematics: fold a FlatPattern into 3D, pure Python.

How a pattern folds
    The creases form a graph whose nodes are panels (each crease names the
    two panels it joins in ``Edge.panels``). :func:`build_tree` picks a base
    panel (the first wall unless told otherwise), walks the graph breadth
    first and keeps a spanning tree. A crease that closes a loop is not
    used for motion; it is checked instead (its two panels must agree on
    where the crease lies once folded), and a mismatch is reported as a
    conflicting crease. Creases naming unknown panels, and panels no crease
    reaches, are reported too.

    Each tree crease rotates its child panel about the crease line by
    ``fraction x angle``. The sense comes from the fold direction and the
    face the blank is drawn from: ``VALLEY`` lifts the child towards the
    viewer (+z on the flat blank), ``MOUNTAIN`` away from it. Since the
    viewed face is the inside for FEFCO (all inward folds are valleys) and
    the outside for ECMA (all inward folds are mountains), both styles fold
    the same way round: inward. A child's world transform is its parent's
    composed with the crease rotation, so motion propagates down the tree.
    The base panel stays where it lies on the flat blank, so at fraction 0
    the folded pattern coincides with the blank.

Board thickness
    Every panel is a slab of thickness T. Creases are the hinge lines of
    the boards' mid-planes, which is what the dimensioning conventions
    assume: FEFCO adds one caliper to L and B because the walls' mid-planes
    stand T/2 outside the inner faces, and ECMA dimensions are crease
    centre to crease centre. A slab can be offset from the mid-surface
    along its normal, by ``layer x T`` towards the outside of the box, to
    model flaps that stack: the two caliper height allowance of FEFCO 0201
    puts each flap crease at the interface between the inner and outer
    flaps, so inner (minor) flaps have layer -1/2 and outer (major) flaps
    +1/2. A glued joint tab lies against its panel, so its layer is -1
    (inside) or +1 (outside). Everything else is centred (layer 0). A
    panel can override this with ``metadata["fold_layer"]``. The offset
    grows linearly with the panel's own fold fraction, so the flat blank is
    flat.

    Two panels joined by a crease always overlap a little at that crease in
    this model (the corner where two mid-plane hinged slabs meet), as real
    board crushes and bulges there; the interference check therefore skips
    crease-joined pairs.

Several pieces
    A style made of separate blanks (a telescope box: body and lid) lists
    them in ``metadata["pieces"]``: ``{name: {"base": panel, "place":
    4x4}}``. Each further piece folds from its own base panel, and in a
    last stage, ``assemble``, moves from where it lies on the blank to its
    ``place`` (a rigid transform of the piece's folded shape, row-major).
    Panels name their piece in ``metadata["piece"]``.

Folding order
    Folding everything at once makes the outer flaps pass through the inner
    ones halfway, so by default creases fold in stages, each stage taking an
    equal share of the fraction: the walls (body), then the glued joint tab,
    then minor flaps (FEFCO inner flaps, ECMA dust flaps), then tuck flaps,
    then major flaps (FEFCO outer flaps, ECMA lids). Flaps that lie on top
    of another flap of their kind (FEFCO 0203) have stages of their own:
    ``minor_under`` before the minor flaps, ``major_over`` after the major
    ones. That is the order a
    packer closes the case in: inner flaps under outer ones, and a tuck flap
    creased before its lid swings it into the carton. The joint tab could
    fold before or after the walls without collision, since it swings
    through the open end of the tube; folding it after the walls keeps the
    body motion clean. Empty stages are dropped. A panel can override its
    stage with ``metadata["fold_stage"]``. ``sequential=False`` folds every
    crease together.

The structural check (:func:`check`) works on the fully folded state:
interference volumes between slabs that are not crease-joined (exact for
convex panels, by clipping one convex prism against the other; non-convex
panels are triangulated first), inside dimensions, the gap and overlap at
glued joints, gaps between flaps that meet, and where tuck flaps land.
Overlaps inherent to a construction (an inside glue tab under the flaps of
the panel it is glued to) are classified as expected rather than as
errors, see :func:`expected_pairs`.
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field
from typing import Iterable

from .pattern import EdgeRole, FlatPattern, Fold, LineType, Panel, PanelKind
from .messages import msg, word

Vec = tuple[float, float, float]

STAGES = ("body", "joint", "minor_under", "minor", "tuck", "major", "major_over")

# Default layer (in units of T, towards the outside of the box) by flap role.
ROLE_LAYERS = {"outer": 0.5, "inner": -0.5}
ROLE_STAGES = {"inner": "minor", "dust": "minor", "tuck": "tuck",
               "outer": "major", "lid": "major"}

TOL = 1e-6


# Small vector algebra -------------------------------------------------------


def _add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _mul(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def _norm(a):
    return math.sqrt(_dot(a, a))


def _unit(a):
    n = _norm(a)
    return (a[0] / n, a[1] / n, a[2] / n)


@dataclass(frozen=True)
class Rigid:
    """A rigid transform x -> R x + t (R as three rows)."""

    R: tuple[Vec, Vec, Vec] = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    t: Vec = (0.0, 0.0, 0.0)

    def apply(self, p) -> Vec:
        p = (p[0], p[1], p[2] if len(p) > 2 else 0.0)
        return (_dot(self.R[0], p) + self.t[0], _dot(self.R[1], p) + self.t[1],
                _dot(self.R[2], p) + self.t[2])

    def rotate(self, v) -> Vec:
        return (_dot(self.R[0], v), _dot(self.R[1], v), _dot(self.R[2], v))

    def __matmul__(self, other: "Rigid") -> "Rigid":
        """self after other."""
        cols = [self.rotate((other.R[0][j], other.R[1][j], other.R[2][j])) for j in range(3)]
        R = tuple((cols[0][i], cols[1][i], cols[2][i]) for i in range(3))
        return Rigid(R, _add(self.rotate(other.t), self.t))

    def matrix(self) -> list[float]:
        """Row-major 4x4, as FreeCAD's ``App.Matrix(*m)`` takes it."""
        r, t = self.R, self.t
        return [r[0][0], r[0][1], r[0][2], t[0], r[1][0], r[1][1], r[1][2], t[1],
                r[2][0], r[2][1], r[2][2], t[2], 0.0, 0.0, 0.0, 1.0]

    @staticmethod
    def rotation(point, axis, angle: float) -> "Rigid":
        """Rotation by ``angle`` radians about the line through ``point``
        along unit ``axis`` (right hand rule)."""
        x, y, z = axis
        c, s = math.cos(angle), math.sin(angle)
        C = 1 - c
        R = ((c + x * x * C, x * y * C - z * s, x * z * C + y * s),
             (y * x * C + z * s, c + y * y * C, y * z * C - x * s),
             (z * x * C - y * s, z * y * C + x * s, c + z * z * C))
        p = (point[0], point[1], point[2] if len(point) > 2 else 0.0)
        rot = Rigid(R, (0.0, 0.0, 0.0))
        return Rigid(R, _sub(p, rot.apply(p)))

    @staticmethod
    def from_matrix(m) -> "Rigid":
        """From a row-major 4x4 (16 numbers, last row ignored) or 3x4."""
        m = [float(v) for v in m]
        return Rigid(((m[0], m[1], m[2]), (m[4], m[5], m[6]), (m[8], m[9], m[10])),
                     (m[3], m[7], m[11]))

    def scaled(self, f: float) -> "Rigid":
        """The fraction ``f`` of this motion from the identity: rotation by
        f x its angle about its own axis (through the origin), f x the
        translation. Exact for pure translations and for f in {0, 1}."""
        R, t = self.R, self.t
        tr = R[0][0] + R[1][1] + R[2][2]
        ang = math.acos(max(-1.0, min(1.0, (tr - 1.0) / 2.0)))
        if ang < 1e-12:
            rot = IDENTITY
        elif f == 1.0:
            rot = Rigid(R, (0.0, 0.0, 0.0))
        else:
            ax = (R[2][1] - R[1][2], R[0][2] - R[2][0], R[1][0] - R[0][1])
            if _norm(ax) < 1e-9:  # half turn: axis from the diagonal
                diag = [(R[i][i] + 1.0) / 2.0 for i in range(3)]
                k = max(range(3), key=lambda i: diag[i])
                ax = [0.0, 0.0, 0.0]
                ax[k] = math.sqrt(max(diag[k], 0.0))
                for j in range(3):
                    if j != k:
                        ax[j] = R[k][j] / (2 * ax[k])
            rot = Rigid.rotation((0.0, 0.0, 0.0), _unit(tuple(ax)), f * ang)
        return Rigid(rot.R, _mul(t, f))

    def close_to(self, other: "Rigid", tol: float = 1e-6) -> bool:
        return all(abs(a - b) <= tol for a, b in zip(self.matrix(), other.matrix()))


IDENTITY = Rigid()


# The fold tree --------------------------------------------------------------


@dataclass
class Hinge:
    """A tree crease: rotating ``child`` about the crease relative to ``parent``."""

    edge: int  # index into pattern.edges
    parent: str
    child: str
    point: tuple[float, float]
    axis: Vec  # unit, oriented so a positive angle lifts the child to +z
    angle: float  # signed target angle, radians (+ valley, - mountain)
    stage: str


@dataclass
class FoldTree:
    pattern: FlatPattern
    base: str
    hinges: dict[str, Hinge]  # by child panel name
    order: list[str]  # panels, parents before children
    loops: list[int] = field(default_factory=list)  # creases closing a loop
    issues: list[str] = field(default_factory=list)
    # base panel of each further piece -> where that piece goes when folded
    places: dict[str, "Rigid"] = field(default_factory=dict)

    @property
    def stages(self) -> list[str]:
        """The stages actually used, in folding order: the pattern's own
        ``metadata["stages"]`` order if it has one, else :data:`STAGES`."""
        used = {h.stage for h in self.hinges.values()}
        if self.places:
            used.add("assemble")
        order = list(self.pattern.metadata.get("stages") or STAGES)
        if "assemble" not in order:
            order.append("assemble")
        extra = sorted(used - set(order))
        return [s for s in order if s in used] + extra

    def adjacent(self) -> set[frozenset[str]]:
        """Pairs of panels joined by a crease (tree or loop)."""
        out = set()
        for e in self.pattern.edges_of(LineType.CREASE):
            if len(e.panels) == 2:
                out.add(frozenset(e.panels))
        return out


def panel_centroid(panel: Panel) -> tuple[float, float]:
    pts = panel.polygon
    a = cx = cy = 0.0
    for i in range(len(pts)):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % len(pts)]
        w = x0 * y1 - x1 * y0
        a += w
        cx += (x0 + x1) * w
        cy += (y0 + y1) * w
    if abs(a) < 1e-12:
        return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
    return (cx / (3 * a), cy / (3 * a))


def panel_stage(panel: Panel) -> str:
    if "fold_stage" in panel.metadata:
        return str(panel.metadata["fold_stage"])
    if panel.kind is PanelKind.PANEL:
        return "body"
    if panel.kind is PanelKind.GLUE_TAB:
        return "joint"
    return ROLE_STAGES.get(panel.metadata.get("role"), "major")


def panel_layer(panel: Panel) -> float:
    """Slab offset in units of T towards the outside of the box, folded."""
    if "fold_layer" in panel.metadata:
        return float(panel.metadata["fold_layer"])
    if panel.kind is PanelKind.GLUE_TAB:
        return 1.0 if panel.metadata.get("side") == "outside" else -1.0
    if panel.kind is PanelKind.FLAP:
        return ROLE_LAYERS.get(panel.metadata.get("role"), 0.0)
    return 0.0


def default_base(pattern: FlatPattern) -> str:
    walls = pattern.panels_of(PanelKind.PANEL)
    return (walls or pattern.panels)[0].name


def _hinge_for(pattern: FlatPattern, index: int, parent: str, child: str) -> Hinge:
    e = pattern.edges[index]
    p, q = e.start, e.end
    d = (q[0] - p[0], q[1] - p[1])
    n = math.hypot(*d)
    a = (d[0] / n, d[1] / n, 0.0)
    c = panel_centroid(pattern.panel(child))
    side = a[0] * (c[1] - p[1]) - a[1] * (c[0] - p[0])
    if side < 0:
        a = (-a[0], -a[1], 0.0)
    sign = 1.0 if e.fold is Fold.VALLEY else -1.0
    ang = math.radians(e.angle if e.angle is not None else 90.0)
    return Hinge(index, parent, child, p, a, sign * ang, panel_stage(pattern.panel(child)))


def build_tree(pattern: FlatPattern, base: str | None = None) -> FoldTree:
    """Spanning tree of the crease graph rooted at ``base``."""
    names = [p.name for p in pattern.panels]
    known = set(names)
    base = base or default_base(pattern)
    if base not in known:
        raise KeyError(f"no panel {base!r}")
    issues: list[str] = []
    graph: dict[str, list[tuple[int, str]]] = {n: [] for n in names}
    for i, e in enumerate(pattern.edges):
        if e.line_type is not LineType.CREASE:
            continue
        if len(e.panels) != 2 or e.panels[0] == e.panels[1]:
            issues.append(msg("crease {i} does not join two panels: {panels}", i=i, panels=e.panels))
            continue
        missing = [n for n in e.panels if n not in known]
        if missing:
            issues.append(msg("crease {i} names unknown panel(s) {missing}", i=i, missing=missing))
            continue
        a, b = e.panels
        graph[a].append((i, b))
        graph[b].append((i, a))

    hinges: dict[str, Hinge] = {}
    order: list[str] = []
    seen: set[str] = set()
    used: set[int] = set()

    def walk(root: str) -> None:
        order.append(root)
        seen.add(root)
        queue = deque([root])
        while queue:
            cur = queue.popleft()
            for i, nb in graph[cur]:
                if i in used:
                    continue
                used.add(i)
                if nb in seen:
                    continue  # a loop crease, checked below
                seen.add(nb)
                hinges[nb] = _hinge_for(pattern, i, cur, nb)
                order.append(nb)
                queue.append(nb)

    walk(base)
    # Further pieces (a telescope box's lid): each folds from its own base
    # panel, then moves to its place on the main piece in the last stage.
    places: dict[str, Rigid] = {}
    for piece, spec in (pattern.metadata.get("pieces") or {}).items():
        root = spec.get("base")
        if root not in known:
            issues.append(msg("piece {piece}: no base panel {root}", piece=piece, root=repr(root)))
            continue
        if root in seen:
            continue  # the piece the folding starts from
        walk(root)
        places[root] = Rigid.from_matrix(spec.get("place") or IDENTITY.matrix())
    tree_edges = {h.edge for h in hinges.values()}
    loops = sorted({i for n in graph for i, _ in graph[n]} - tree_edges)
    unreached = [n for n in names if n not in seen]
    if unreached:
        issues.append(msg("panels not joined to {base} by any crease: {unreached}", base=base,
                          unreached=unreached))
    tree = FoldTree(pattern, base, hinges, order, loops, issues, places)
    if loops:
        T = transforms(tree, 1.0, sequential=False)
        for i in loops:
            a, b = pattern.edges[i].panels
            h = _hinge_for(pattern, i, a, b)
            want = T[a] @ Rigid.rotation(h.point, h.axis, h.angle)
            if not want.close_to(T[b], 1e-6):
                tree.issues.append(msg(
                    "crease {i} ({a} / {b}) closes a loop and conflicts with the "
                    "other creases when folded", i=i, a=a, b=b))
    return tree


def stage_fractions(tree: FoldTree, fraction: float, sequential: bool = True) -> dict[str, float]:
    """Fold fraction of each tree crease (by child panel) for a global fraction."""
    f = min(max(float(fraction), 0.0), 1.0)
    if not sequential:
        return {c: f for c in [*tree.hinges, *tree.places]}
    stages = tree.stages
    n = len(stages) or 1
    idx = {s: k for k, s in enumerate(stages)}
    out = {c: min(max(f * n - idx[h.stage], 0.0), 1.0) for c, h in tree.hinges.items()}
    for root in tree.places:  # pieces move into place in their own stage
        out[root] = min(max(f * n - idx["assemble"], 0.0), 1.0)
    return out


def transforms(tree: FoldTree, fraction: float, sequential: bool = True) -> dict[str, Rigid]:
    """World transform of every panel (flat blank coordinates in, 3D out)."""
    fr = stage_fractions(tree, fraction, sequential)
    out = {n: IDENTITY for n in (p.name for p in tree.pattern.panels)}
    for root, place in tree.places.items():
        out[root] = place.scaled(fr[root])
    for name in tree.order:
        h = tree.hinges.get(name)
        if h is None:
            continue  # a root
        out[name] = out[h.parent] @ Rigid.rotation(h.point, h.axis, fr[name] * h.angle)
    return out


# Folded state ---------------------------------------------------------------


@dataclass
class FoldedPanel:
    panel: Panel
    transform: Rigid
    z0: float  # slab bottom, local z (flat blank coordinates)
    z1: float  # slab top
    fraction: float  # this panel's own crease fraction (1 for the base)

    @property
    def name(self) -> str:
        return self.panel.name

    @property
    def normal(self) -> Vec:
        """World direction of the blank's viewed face (local +z)."""
        return self.transform.rotate((0.0, 0.0, 1.0))

    def mid_points(self) -> list[Vec]:
        """Polygon on the zero-thickness mid-surface, in world coordinates."""
        return [self.transform.apply(p) for p in self.panel.polygon]

    def slab_points(self) -> list[Vec]:
        return [self.transform.apply((x, y, z)) for z in (self.z0, self.z1)
                for x, y in self.panel.polygon]

    def interval(self, direction: Vec) -> tuple[float, float]:
        s = [_dot(p, direction) for p in self.slab_points()]
        return (min(s), max(s))


@dataclass
class Folded:
    pattern: FlatPattern
    tree: FoldTree
    thickness: float
    fraction: float
    sequential: bool
    panels: dict[str, FoldedPanel]

    def __getitem__(self, name: str) -> FoldedPanel:
        return self.panels[name]


def fold(pattern: FlatPattern, fraction: float = 1.0, thickness: float | None = None,
         base: str | None = None, sequential: bool = True,
         tree: FoldTree | None = None) -> Folded:
    """Fold ``pattern`` to ``fraction`` (0 flat, 1 erected and closed).

    ``thickness`` defaults to the pattern's ``metadata["board_thickness"]``.
    """
    tree = tree or build_tree(pattern, base)
    T = float(pattern.metadata.get("board_thickness", 0.0) if thickness is None else thickness)
    fr = stage_fractions(tree, fraction, sequential)
    tf = transforms(tree, fraction, sequential)
    # local +z is the viewed face; the outside is -z when viewed from inside
    out_sign = -1.0 if pattern.metadata.get("viewed_from", "inside") == "inside" else 1.0
    panels = {}
    for p in pattern.panels:
        f = fr.get(p.name, 1.0)
        c = out_sign * panel_layer(p) * T * f
        panels[p.name] = FoldedPanel(p, tf[p.name], c - T / 2, c + T / 2, f)
    return Folded(pattern, tree, T, float(fraction), sequential, panels)


# Convex prism intersection --------------------------------------------------


def _is_convex(poly) -> bool:
    n = len(poly)
    sign = 0
    for i in range(n):
        a, b, c = poly[i], poly[(i + 1) % n], poly[(i + 2) % n]
        cr = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
        if abs(cr) < 1e-12:
            continue
        s = 1 if cr > 0 else -1
        if sign and s != sign:
            return False
        sign = s
    return True


def _triangulate(poly) -> list[list[tuple[float, float]]]:
    """Ear clipping for a simple counter-clockwise polygon."""
    pts = list(poly)
    tris = []

    def inside(p, a, b, c):
        def cr(o, u, v):
            return (u[0] - o[0]) * (v[1] - o[1]) - (u[1] - o[1]) * (v[0] - o[0])
        return cr(a, b, p) >= 0 and cr(b, c, p) >= 0 and cr(c, a, p) >= 0

    guard = 0
    while len(pts) > 3 and guard < 10000:
        guard += 1
        n = len(pts)
        for i in range(n):
            a, b, c = pts[i - 1], pts[i], pts[(i + 1) % n]
            if (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) <= 1e-12:
                continue
            if any(inside(p, a, b, c) for p in pts if p not in (a, b, c)):
                continue
            tris.append([a, b, c])
            pts.pop(i)
            break
        else:
            break
    if len(pts) >= 3:
        tris.append(pts)
    return tris


def _convex_pieces(fp: FoldedPanel) -> list[list[list[Vec]]]:
    """The slab as convex polyhedra, each a list of faces (point lists)."""
    poly = fp.panel.polygon
    parts = [poly] if _is_convex(poly) else _triangulate(poly)
    out = []
    for part in parts:
        bot = [fp.transform.apply((x, y, fp.z0)) for x, y in part]
        top = [fp.transform.apply((x, y, fp.z1)) for x, y in part]
        faces = [bot, list(reversed(top))]
        n = len(part)
        for i in range(n):
            j = (i + 1) % n
            faces.append([bot[i], bot[j], top[j], top[i]])
        out.append(faces)
    return out


def _centroid(points) -> Vec:
    n = len(points)
    return (sum(p[0] for p in points) / n, sum(p[1] for p in points) / n,
            sum(p[2] for p in points) / n)


def _planes(faces) -> list[tuple[Vec, float]]:
    """Outward planes (n, d) with n . x <= d inside, of a convex polyhedron."""
    c = _centroid([p for f in faces for p in f])
    out = []
    for f in faces:
        nrm = (0.0, 0.0, 0.0)
        for i in range(len(f)):  # Newell's method
            a, b = f[i], f[(i + 1) % len(f)]
            nrm = _add(nrm, ((a[1] - b[1]) * (a[2] + b[2]), (a[2] - b[2]) * (a[0] + b[0]),
                             (a[0] - b[0]) * (a[1] + b[1])))
        if _norm(nrm) < 1e-12:
            continue
        nrm = _unit(nrm)
        d = _dot(nrm, f[0])
        if _dot(nrm, c) > d:
            nrm, d = _mul(nrm, -1.0), -d
        out.append((nrm, d))
    return out


def _clip(faces, n: Vec, d: float):
    """Keep the part of a convex polyhedron with n . x <= d."""
    ds = [_dot(n, p) - d for f in faces for p in f]
    if max(ds) <= 1e-9:
        return faces  # wholly inside (or touching the plane)
    if min(ds) >= -1e-9:
        return []  # wholly outside
    new_faces = []
    cut_pts: list[Vec] = []
    for f in faces:
        out = []
        m = len(f)
        for i in range(m):
            a, b = f[i], f[(i + 1) % m]
            da, db = _dot(n, a) - d, _dot(n, b) - d
            if da <= 1e-12:
                out.append(a)
            if (da < -1e-12 and db > 1e-12) or (da > 1e-12 and db < -1e-12):
                t = da / (da - db)
                p = _add(a, _mul(_sub(b, a), t))
                out.append(p)
                cut_pts.append(p)
            elif abs(da) <= 1e-12:
                cut_pts.append(a)
        if len(out) >= 3:
            new_faces.append(out)
    if len(cut_pts) >= 3:
        c = _centroid(cut_pts)
        u = _sub(cut_pts[0], c)
        if _norm(u) < 1e-12:
            u = next((_sub(p, c) for p in cut_pts if _norm(_sub(p, c)) > 1e-12), None)
        if u is not None:
            u = _unit(u)
            v = _cross(n, u)
            cap = sorted(cut_pts, key=lambda p: math.atan2(_dot(_sub(p, c), v),
                                                         _dot(_sub(p, c), u)))
            new_faces.append(cap)
    return new_faces


def _volume(faces) -> float:
    pts = [p for f in faces for p in f]
    if len(pts) < 4:
        return 0.0
    c = _centroid(pts)
    vol = 0.0
    for f in faces:
        for i in range(1, len(f) - 1):
            a, b, e = _sub(f[0], c), _sub(f[i], c), _sub(f[i + 1], c)
            vol += abs(_dot(a, _cross(b, e))) / 6.0
    return vol


def _bbox3(points):
    xs, ys, zs = zip(*points)
    return (min(xs), min(ys), min(zs), max(xs), max(ys), max(zs))


def _bbox_overlap(a, b, tol=1e-9) -> bool:
    return all(a[i] < b[i + 3] - tol and b[i] < a[i + 3] - tol for i in range(3))


def intersection_volume(a: FoldedPanel, b: FoldedPanel) -> float:
    """Volume common to two panel slabs, in mm^3."""
    vol = 0.0
    pa, pb = _convex_pieces(a), _convex_pieces(b)
    bb = [_bbox3([p for f in q for p in f]) for q in pb]
    for qa in pa:
        ba = _bbox3([p for f in qa for p in f])
        for qb, bbq in zip(pb, bb):
            if not _bbox_overlap(ba, bbq):
                continue
            faces = qa
            for n, d in _planes(qb):
                faces = _clip(faces, n, d)
                if not faces:
                    break
            if faces:
                vol += _volume(faces)
    return vol


def interferences(folded: Folded, min_volume: float = 1e-3) -> list[tuple[str, str, float]]:
    """(panel, panel, volume) for every pair of slabs that are not joined by
    a crease and share more than ``min_volume`` mm^3, largest first."""
    adj = folded.tree.adjacent()
    names = list(folded.panels)
    boxes = {n: _bbox3(folded.panels[n].slab_points()) for n in names}
    out = []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if frozenset((a, b)) in adj or not _bbox_overlap(boxes[a], boxes[b]):
                continue
            v = intersection_volume(folded.panels[a], folded.panels[b])
            if v > min_volume:
                out.append((a, b, v))
    return sorted(out, key=lambda r: -r[2])


# Measurements on the folded box ---------------------------------------------

AXES = {"x": (1.0, 0.0, 0.0), "y": (0.0, 1.0, 0.0), "z": (0.0, 0.0, 1.0)}


def _parallel(u: Vec, v: Vec, tol: float = 1e-6) -> bool:
    return _norm(_cross(u, v)) < tol


def box_centre(folded: Folded) -> Vec:
    walls = [fp for fp in folded.panels.values() if fp.panel.kind is PanelKind.PANEL]
    pts = [p for fp in walls for p in fp.mid_points()]
    lo, hi = _bbox3(pts)[:3], _bbox3(pts)[3:]
    return _mul(_add(lo, hi), 0.5)


def inside_dimensions(folded: Folded, kinds: Iterable[PanelKind] | None = None) -> dict[str, float]:
    """Clear distance between the innermost slab faces on each world axis.

    With ``kinds=None`` the slabs counted on an axis are the walls normal to
    it, or the flaps where no wall is (the closures): the nominal inside
    size. Where walls stand on one side only, the closing flaps on the
    other side count (a mailer's lid over its base); where that end has no
    closure at all (an open case or tray) the far end is the walls' edge.
    Panels with ``metadata["inside_measure"] = False`` (a mailer's end wall
    rims, which lie outside the inside length) are left out of the nominal
    size but still count for the clearance. Pass a set of kinds (for example every kind) to get the smallest
    clearance including tucks and joint tabs.
    """
    c = box_centre(folded)
    out = {}
    for key, ax in AXES.items():
        normal = [fp for fp in folded.panels.values() if _parallel(fp.normal, ax)
                  and (kinds is not None or fp.panel.metadata.get("inside_measure", True))]
        if kinds is None:
            pick = [fp for fp in normal if fp.panel.kind is PanelKind.PANEL]
            if not pick:
                pick = [fp for fp in normal if fp.panel.kind is PanelKind.FLAP]
        else:
            ks = set(kinds)
            pick = [fp for fp in normal if fp.panel.kind in ks]
        lo = [fp.interval(ax)[1] for fp in pick if fp.interval(ax)[1] <= c[_idx(key)] + TOL]
        hi = [fp.interval(ax)[0] for fp in pick if fp.interval(ax)[0] >= c[_idx(key)] - TOL]
        if kinds is None and (lo or hi) and not (lo and hi):
            # walls on one side only: a closing flap (a lid) on the other?
            flaps = [fp for fp in normal if fp.panel.kind is PanelKind.FLAP]
            if not hi:
                hi = [fp.interval(ax)[0] for fp in flaps
                      if fp.interval(ax)[0] >= c[_idx(key)] - TOL]
            if not lo:
                lo = [fp.interval(ax)[1] for fp in flaps
                      if fp.interval(ax)[1] <= c[_idx(key)] + TOL]
        if (lo or hi) and not (lo and hi):
            # an open end (FEFCO 0200, trays): measure to the walls' edge
            walls = [fp for fp in folded.panels.values()
                     if fp.panel.kind is PanelKind.PANEL and abs(_dot(fp.normal, ax)) < 1e-6]
            if walls:
                ends = [_dot(p, ax) for fp in walls for p in fp.mid_points()]
                if not hi:
                    hi = [max(ends)]
                else:
                    lo = [min(ends)]
        if not lo and not hi:
            # open at both ends (a sleeve): the walls' length along the axis
            walls = [fp for fp in folded.panels.values()
                     if fp.panel.kind is PanelKind.PANEL and abs(_dot(fp.normal, ax)) < 1e-6]
            ends = [_dot(p, ax) for fp in walls for p in fp.mid_points()]
            if ends:
                lo, hi = [min(ends)], [max(ends)]
        out[key] = (min(hi) - max(lo)) if lo and hi else float("nan")
    return out


def _idx(key: str) -> int:
    return "xyz".index(key)


def _hinge_world(folded: Folded, child: str) -> tuple[Vec, Vec, Vec]:
    """(point, unit axis, unit in-plane direction from the hinge into the
    child) of a tree crease, in world coordinates."""
    h = folded.tree.hinges[child]
    e = folded.pattern.edges[h.edge]
    tf = folded[child].transform
    p = tf.apply(e.start)
    q = tf.apply(e.end)
    axis = _unit(_sub(q, p))
    into = _unit(_cross(folded[child].normal, axis))
    c2 = panel_centroid(folded[child].panel)
    if _dot(_sub(tf.apply(c2), p), into) < 0:
        into = _mul(into, -1.0)
    return p, axis, into


def joint_report(folded: Folded) -> list[dict]:
    """For each glued joint tab: the panel it lands on, the gap between that
    panel's free edge and the tab's crease (on the mid-surface), the glued
    overlap, and the distance between the two mid-surfaces."""
    adj = folded.tree.adjacent()
    c = box_centre(folded)
    out = []
    for fp in folded.panels.values():
        if fp.panel.kind is not PanelKind.GLUE_TAB or fp.name not in folded.tree.hinges:
            continue
        n = fp.normal
        o = fp.mid_points()[0]
        best = None
        named = folded.panels.get(fp.panel.metadata.get("glued_to"))
        if named is not None and _parallel(named.normal, n):
            # the style says where the tab is glued (several panels may lie
            # at the same distance, as at a glued corner)
            best = (named, abs(_dot(_sub(named.mid_points()[0], o), n)))
        for other in ([] if best else folded.panels.values()):
            if (other.panel.kind is not PanelKind.PANEL or other is fp
                    or frozenset((fp.name, other.name)) in adj
                    or not _parallel(other.normal, n)):
                continue
            sep = abs(_dot(_sub(other.mid_points()[0], o), n))
            if best is None or sep < best[1]:
                best = (other, sep)
        if best is None:
            out.append({"tab": fp.name, "target": None})
            continue
        other, _ = best
        p, axis, into = _hinge_world(folded, fp.name)
        gap = min(_dot(_sub(v, p), into) for v in other.mid_points())
        width = max(_dot(_sub(v, p), into) for v in fp.mid_points())
        # slab separation: positive when the tab's slab and the panel's slab
        # do not overlap through the thickness
        ti, oi = fp.interval(n), other.interval(n)
        clear = max(oi[0] - ti[1], ti[0] - oi[1])
        tab_mid = sum(ti) / 2
        pan_mid = sum(oi) / 2
        side = "inside" if abs(tab_mid - _dot(c, n)) < abs(pan_mid - _dot(c, n)) else "outside"
        out.append({"tab": fp.name, "target": other.name, "gap": gap,
                    "overlap": width - gap, "mid_separation": abs(tab_mid - pan_mid),
                    "slab_clearance": clear, "side": side})
    return out


def flap_gaps(folded: Folded) -> list[dict]:
    """Gaps between pairs of flaps of one closure that end up in the same
    plane, facing each other (FEFCO outer flaps meeting at the centre,
    ECMA dust flaps). Negative means they overlap."""
    flaps = [fp for fp in folded.panels.values() if fp.panel.kind is PanelKind.FLAP]
    out = []
    for i, a in enumerate(flaps):
        for b in flaps[i + 1:]:
            ma, mb = a.panel.metadata, b.panel.metadata
            if ma.get("closure") != mb.get("closure") or ma.get("role") != mb.get("role"):
                continue
            if not _parallel(a.normal, b.normal):
                continue
            n = a.normal
            ia, ib = a.interval(n), b.interval(n)
            if ia[1] <= ib[0] + TOL or ib[1] <= ia[0] + TOL:
                continue  # different layers
            if a.name not in folded.tree.hinges or b.name not in folded.tree.hinges:
                continue
            # measured across the hinge of a, from a's tip to b's tip
            _, _, u = _hinge_world(folded, a.name)
            _, _, ub = _hinge_world(folded, b.name)
            if _dot(u, ub) > -1 + 1e-6:
                continue  # not facing each other
            gap = (min(_dot(v, u) for v in b.mid_points())
                   - max(_dot(v, u) for v in a.mid_points()))
            out.append({"flaps": (a.name, b.name), "closure": ma.get("closure"),
                        "role": ma.get("role"), "gap": gap})
    return out


def tuck_report(folded: Folded) -> list[dict]:
    """Where each tuck flap lands: the wall it lies against, on which side,
    the clearance to that wall, and the clearance to each dust flap of its
    closure (positive: the dust flap stays inside the tuck)."""
    c = box_centre(folded)
    out = []
    for fp in folded.panels.values():
        if fp.panel.metadata.get("role") != "tuck":
            continue
        n = fp.normal
        walls = [w for w in folded.panels.values()
                 if w.panel.kind is PanelKind.PANEL and _parallel(w.normal, n)]
        if not walls:
            continue
        ti = fp.interval(n)
        tmid = sum(ti) / 2
        wall = min(walls, key=lambda w: abs(sum(w.interval(n)) / 2 - tmid))
        wi = wall.interval(n)
        inward = 1.0 if _dot(c, n) > sum(wi) / 2 else -1.0
        # coordinates along the inward normal
        t_lo, t_hi = sorted((ti[0] * inward, ti[1] * inward))
        w_lo, w_hi = sorted((wi[0] * inward, wi[1] * inward))
        rec = {"tuck": fp.name, "wall": wall.name,
               "side": "inside" if t_lo >= w_lo else "outside",
               "wall_clearance": t_lo - w_hi, "dust": {}}
        for d in folded.panels.values():
            md = d.panel.metadata
            if md.get("role") == "dust" and md.get("closure") == fp.panel.metadata.get("closure"):
                di = d.interval(n)
                d_lo = min(di[0] * inward, di[1] * inward)
                rec["dust"][d.name] = d_lo - t_hi
        out.append(rec)
    return out


def expected_pairs(folded: Folded, joints: list[dict] | None = None) -> dict[frozenset, str]:
    """Pairs of panels whose overlap in this model is expected, with why.

    An inside glue tab lies against the inner face of the panel it is glued
    to, so it sits right where that panel's own flaps fold over: the flap's
    root crosses the tab's end. At the joint corner it also lies under the
    edge of the flaps of the panel carrying it, when those fold inside
    (FEFCO 0201 with the tab on a width panel, whose inner flaps meet the
    tab there). Real board crushes there (the tab is often
    skived or the flap crease takes the extra caliper), so the overlap is a
    known property of the construction, not a layout error. FEFCO 0201
    with an inside tab shows it at full board thickness, an ECMA glue flap
    at its tapered end. Any other overlap is unexpected.

    Styles can add pairs of their own through
    ``metadata["expected_overlaps"]``: a list of ``[panel, panel, reason]``.
    """
    joints = joint_report(folded) if joints is None else joints
    out: dict[frozenset, str] = {}
    for j in joints:
        if j.get("target") is None or j.get("side") != "inside":
            continue
        carrier = folded[j["tab"]].panel.metadata.get("attached_to")
        for fp in folded.panels.values():
            md = fp.panel.metadata
            if fp.panel.kind is not PanelKind.FLAP:
                continue
            if md.get("parent") == j["target"]:
                out[frozenset((j["tab"], fp.name))] = msg(
                    "inside glue tab under the flap crease of {target}, the panel it "
                    "is glued to; board crushes at the joint", target=j["target"])
            elif carrier and md.get("parent") == carrier:
                out[frozenset((j["tab"], fp.name))] = msg(
                    "inside glue tab at the joint corner, under the edge of a flap of "
                    "{carrier}, the panel carrying it; board crushes at the joint",
                    carrier=carrier)
    for a, b, why in folded.pattern.metadata.get("expected_overlaps", []):
        out[frozenset((a, b))] = why if isinstance(why, str) else str(why)
    return out


def split_interferences(rep: dict) -> tuple[list[tuple[str, str, float]],
                                            list[tuple[str, str, float, str]]]:
    """(unexpected, expected) interferences of a :func:`check` result.

    Expected entries carry their reason as a fourth item. Works on whatever
    is in ``rep["interferences"]``, so a caller may swap in volumes from
    another kernel (the FreeCAD preview puts OCCT's there).
    """
    exp = {frozenset((a, b)): why for a, b, why in rep.get("expected_pairs", [])}
    bad, ok = [], []
    for a, b, v in rep["interferences"]:
        why = exp.get(frozenset((a, b)))
        if why is None:
            bad.append((a, b, v))
        else:
            ok.append((a, b, v, why))
    return bad, ok


def check(pattern: FlatPattern, thickness: float | None = None, base: str | None = None,
          min_volume: float = 1e-3) -> dict:
    """Fold fully and measure: the structural sanity check as a dict.

    ``interferences`` lists every overlap; ``expected_pairs`` names the
    pairs whose overlap is inherent to the construction (see
    :func:`expected_pairs`), and :func:`split_interferences` sorts one from
    the other. ``ok`` is true when there are no issues and no unexpected
    interference.
    """
    folded = fold(pattern, 1.0, thickness, base)
    joints = joint_report(folded)
    exp = expected_pairs(folded, joints)
    rep = {
        "style": pattern.style,
        "base": folded.tree.base,
        "issues": list(folded.tree.issues),
        "thickness": folded.thickness,
        "inside": inside_dimensions(folded),
        "clear": inside_dimensions(folded, set(PanelKind)),
        "joints": joints,
        "flap_gaps": flap_gaps(folded),
        "tucks": tuck_report(folded),
        "interferences": interferences(folded, min_volume),
        "expected_pairs": sorted([*sorted(k), why] for k, why in exp.items()),
    }
    rep["ok"] = is_ok(rep)
    return rep


def is_ok(rep: dict) -> bool:
    """No tree issues and no unexpected interference."""
    return not rep["issues"] and not split_interferences(rep)[0]


def format_report(rep: dict) -> list[str]:
    """Human readable lines for :func:`check` output (English
    :class:`~.messages.Msg` strings the GUI can translate)."""
    def f(v):
        return f"{0.0 if abs(v) < 0.005 else v:.2f}"  # no "-0.00"

    def vol(v):
        return f"{v:.3g}"

    lines = [msg("{style}, board {t} mm, base panel {base}", style=rep["style"],
                 t=f(rep["thickness"]), base=rep["base"])]
    for m in rep["issues"]:
        lines.append(msg("ISSUE: {issue}", issue=m))
    i, c = rep["inside"], rep["clear"]
    lines.append(msg("inside (walls/closures) x {x} y {y} z {z} mm",
                     **{k: f(i[k]) for k in "xyz"}))
    lines.append(msg("clear (all panels)      x {x} y {y} z {z} mm",
                     **{k: f(c[k]) for k in "xyz"}))
    for j in rep["joints"]:
        if j.get("target") is None:
            lines.append(msg("joint {tab}: no panel to glue to", tab=j["tab"]))
            continue
        lines.append(msg("joint {tab} -> {target} ({side}): gap {gap}, glued overlap "
                         "{overlap}, mid-surfaces {mid} apart", tab=j["tab"],
                         target=j["target"], side=word(j["side"]), gap=f(j["gap"]),
                         overlap=f(j["overlap"]), mid=f(j["mid_separation"])))
    for g in rep["flap_gaps"]:
        lines.append(msg("{role} flaps {closure}: gap {gap} ({a}, {b})",
                         role=word(str(g["role"])), closure=word(str(g["closure"])),
                         gap=f(g["gap"]), a=g["flaps"][0], b=g["flaps"][1]))
    for t in rep["tucks"]:
        dust = ", ".join(f"{k} {f(v)}" for k, v in t["dust"].items())
        lines.append(msg("{tuck} lands {side} {wall}, clearance {clearance}; dust flap "
                         "clearance: {dust}", tuck=t["tuck"], side=word(t["side"]),
                         wall=t["wall"], clearance=f(t["wall_clearance"]), dust=dust))
    bad, ok = split_interferences(rep)
    for a, b, v in bad:
        lines.append(msg("INTERFERENCE {a} / {b}: {volume} mm^3", a=a, b=b, volume=vol(v)))
    for a, b, v, why in ok:
        lines.append(msg("expected overlap {a} / {b}: {volume} mm^3 ({why})", a=a, b=b,
                         volume=vol(v), why=why))
    if not bad:
        lines.append(msg("no unexpected interference between panels not joined by a crease"))
    lines.append(msg("check: OK") if not rep["issues"] and not bad
                 else msg("check: PROBLEMS"))
    return lines
