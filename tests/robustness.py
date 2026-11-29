"""Robustness sweep over every style: random L / W / H / T.

For each case the generator must either raise a ``ValueError`` whose
message is a :class:`~freecad.paperfold.core.messages.Msg` (the clear,
translatable rejection every generator uses), or return a pattern that is
valid geometry and folds cleanly:

    * no zero-length edge, no arc with a zero radius;
    * every cut loop closes;
    * no two cut edges cross or run over each other, and no crease crosses
      a cut (arcs sampled);
    * every panel polygon is simple with a positive area, and the panels
      add up to the blank's area (no overlapping panels, no gaps);
    * the fold check runs and passes (only expected overlaps).

Used by ``tests/test_robustness.py`` (a seeded sweep, plus a hypothesis
search when hypothesis is installed) and from the command line for longer
runs:

    python tests/robustness.py [--cases N] [--seed S] [--styles 0427,B20...]
"""

from __future__ import annotations

import math
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from freecad.paperfold.core import STYLES, fold  # noqa: E402
from freecad.paperfold.core.messages import Msg  # noqa: E402
from freecad.paperfold.core.pattern import LineType, arc_points, polygon_area  # noqa: E402

EPS = 1e-6


def log_uniform(rng: random.Random, lo: float, hi: float) -> float:
    return math.exp(rng.uniform(math.log(lo), math.log(hi)))


def sample(rng: random.Random, code: str) -> tuple[float, float, float, float]:
    """L, W, H, T: half the cases plausible for the standard, half wild
    (aspect ratios up to 1:400, boards up to 15 mm)."""
    if rng.random() < 0.5:
        if code.startswith("FEFCO"):
            return (log_uniform(rng, 60, 1200), log_uniform(rng, 40, 900),
                    log_uniform(rng, 20, 900), rng.choice([1.5, 2, 3, 4, 5, 7, 10]))
        return (log_uniform(rng, 15, 400), log_uniform(rng, 10, 300),
                log_uniform(rng, 5, 400), rng.choice([0.25, 0.35, 0.5, 0.6, 0.8, 1.2]))
    return (log_uniform(rng, 2, 4000), log_uniform(rng, 2, 4000), log_uniform(rng, 2, 4000),
            log_uniform(rng, 0.05, 15))


def _segments(edge, n: int = 8):
    if edge.is_arc:
        pts = [edge.start] + arc_points(edge.center, edge.start, edge.end, edge.clockwise, n)
    else:
        pts = [edge.start, edge.end]
    return list(zip(pts, pts[1:]))


def _orient(a, b, c) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _crossing(p, q, r, s, tol: float) -> str | None:
    """'cross' for a proper crossing, 'overlap' for collinear segments
    sharing more than a point, else None (touching at ends is fine)."""
    d1, d2 = _orient(r, s, p), _orient(r, s, q)
    d3, d4 = _orient(p, q, r), _orient(p, q, s)
    lpq = math.dist(p, q)
    lrs = math.dist(r, s)
    if lpq < EPS or lrs < EPS:
        return None
    t1, t2 = d1 / lrs, d2 / lrs  # signed distances of p, q from line rs
    t3, t4 = d3 / lpq, d4 / lpq
    if abs(t1) < tol and abs(t2) < tol:
        # collinear: overlap length along pq
        ux, uy = (q[0] - p[0]) / lpq, (q[1] - p[1]) / lpq
        a0, a1 = 0.0, lpq
        b0 = (r[0] - p[0]) * ux + (r[1] - p[1]) * uy
        b1 = (s[0] - p[0]) * ux + (s[1] - p[1]) * uy
        b0, b1 = min(b0, b1), max(b0, b1)
        return "overlap" if min(a1, b1) - max(a0, b0) > tol else None
    if ((t1 > tol and t2 < -tol) or (t1 < -tol and t2 > tol)) and \
            ((t3 > tol and t4 < -tol) or (t3 < -tol and t4 > tol)):
        return "cross"
    return None


def _pairs(segs_a, segs_b, same: bool):
    """Candidate segment pairs by bounding box (sweep along x)."""
    items = [(min(p[0], q[0]), max(p[0], q[0]), min(p[1], q[1]), max(p[1], q[1]), k, p, q, tag)
             for k, (p, q, tag) in enumerate(segs_a + ([] if same else segs_b))]
    na = len(segs_a)
    items.sort()
    active: list = []
    for it in items:
        x0 = it[0]
        active = [a for a in active if a[1] >= x0 - 1e-9]
        for a in active:
            if a[2] > it[3] + 1e-9 or it[2] > a[3] + 1e-9:
                continue
            if not same and (a[4] < na) == (it[4] < na):
                continue
            yield a, it
        active.append(it)


def _simple(poly) -> bool:
    n = len(poly)
    segs = [(poly[i], poly[(i + 1) % n], i) for i in range(n)]
    tol = 1e-7 * max(1.0, max(abs(c) for p in poly for c in p))
    for a, b in _pairs(segs, [], True):
        i, j = a[7], b[7]
        if abs(i - j) in (1, n - 1):
            continue
        if _crossing(a[5], a[6], b[5], b[6], tol):
            return False
    return True


def _inside(pt, poly) -> bool:
    x, y = pt
    inside = False
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            inside = not inside
    return inside


def _holes_inside_panels(p) -> float:
    """Area of the cut-outs that lie inside a panel's polygon (a euro
    slot): panels do not carry holes, so their areas include these."""
    from freecad.paperfold.core.pattern import loop_area

    loops = [lp for lp in p.cut_loop_edges() if math.dist(lp[0].start, lp[-1].end) < 1e-6]
    polys = []
    for lp in loops:
        pts = []
        for e in lp:
            pts += [a for a, _ in _segments(e)]
        polys.append(pts)
    extra = 0.0
    for i, poly in enumerate(polys):
        cx = sum(x for x, _ in poly) / len(poly)
        cy = sum(y for _, y in poly) / len(poly)
        nested = any(j != i and _inside(poly[0], other) for j, other in enumerate(polys))
        if nested and any(_inside((cx, cy), q.polygon) for q in p.panels):
            extra += abs(loop_area(loops[i]))
    return extra


def geometry_problems(p) -> list[str]:
    out = []
    size = max(1.0, max(abs(c) for e in p.edges for pt in (e.start, e.end) for c in pt))
    tol = 1e-7 * size
    for e in p.edges:
        if math.dist(e.start, e.end) < EPS:
            out.append(f"zero-length {e.line_type.value} edge at {e.start}")
        if e.is_arc and not e.radius > EPS:
            out.append(f"arc with zero radius at {e.start}")
    if out:
        return out
    for loop in p.cut_loops():
        if len(loop) < 3 or math.dist(loop[0], loop[-1]) > 1e-6:
            out.append(f"open cut chain from {loop[0]} to {loop[-1]}")
    cuts = [(a, b, "cut") for e in p.edges_of(LineType.CUT) for a, b in _segments(e)]
    for a, b in _pairs(cuts, [], True):
        kind = _crossing(a[5], a[6], b[5], b[6], tol)
        if kind:
            out.append(f"cut edges {kind} near {a[5]} / {b[5]}")
            break
    creases = [(a, b, "crease") for e in p.edges if e.line_type is not LineType.CUT
               for a, b in _segments(e)]
    for a, b in _pairs(cuts, creases, False):
        if _crossing(a[5], a[6], b[5], b[6], tol) == "cross":
            out.append(f"crease crosses a cut near {a[5]} / {b[5]}")
            break
    total = 0.0
    for q in p.panels:
        area = polygon_area(q.polygon)
        poly = q.polygon
        if any(math.dist(a, b) < EPS for a, b in zip(poly, poly[1:] + poly[:1])):
            out.append(f"panel {q.name} repeats a vertex")
        if not _simple(q.polygon):
            out.append(f"panel {q.name} is not a simple polygon")
        elif not area > EPS:  # also a clockwise polygon
            out.append(f"panel {q.name} has area {area}")
        total += abs(area)
    blank = p.blank_area() + _holes_inside_panels(p)
    if abs(total - blank) > 3e-3 * blank + 1e-6 * size:
        out.append(f"panels add up to {total:.6g}, blank area {blank:.6g}")
    return out


def run_case(code: str, L: float, W: float, H: float, T: float) -> tuple[str, list[str]]:
    """("rejected" | "ok" | "bad", problems) for one case."""
    try:
        p = STYLES[code](L, W, H, T)
    except ValueError as exc:
        if exc.args and isinstance(exc.args[0], Msg):
            return "rejected", []
        return "bad", [f"ValueError without a Msg: {exc!r}"]
    except Exception as exc:  # noqa: BLE001 - any other exception is a finding
        return "bad", [f"{type(exc).__name__}: {exc}"]
    probs = geometry_problems(p)
    try:
        rep = fold.check(p)
    except Exception as exc:  # noqa: BLE001
        return "bad", probs + [f"fold check raised {type(exc).__name__}: {exc}"]
    if not fold.is_ok(rep):
        unexpected, _ = fold.split_interferences(rep)
        worst = sorted(unexpected, key=lambda i: -i[2])[:3]
        issues = [str(i) for i in rep.get("issues", [])]
        probs.append("fold check: " + "; ".join(
            [f"{a} / {b} {v:.3g} mm3" for a, b, v in worst] + issues))
    return ("bad" if probs else "ok"), probs


def sweep(cases: int, seed: int, styles=None):
    rng = random.Random(seed)
    codes = [c for c in STYLES if not styles or any(c.endswith(s) for s in styles)]
    stats = {c: {"ok": 0, "rejected": 0, "bad": 0} for c in codes}
    bad = []
    for _ in range(cases):
        for code in codes:
            dims = sample(rng, code)
            status, probs = run_case(code, *dims)
            stats[code][status] += 1
            if status == "bad":
                bad.append((code, dims, probs))
    return stats, bad


def main(argv=None) -> int:
    import argparse

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cases", type=int, default=200, help="cases per style")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--styles", default="", help="comma separated code suffixes")
    a = ap.parse_args(argv)
    stats, bad = sweep(a.cases, a.seed, [s for s in a.styles.split(",") if s])
    for code, s in stats.items():
        print(f"{code:22s} ok {s['ok']:5d}  rejected {s['rejected']:5d}  bad {s['bad']:5d}")
    for code, dims, probs in bad[:60]:
        print(code, tuple(round(v, 4) for v in dims), probs[:3])
    print(f"{len(bad)} bad cases")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
