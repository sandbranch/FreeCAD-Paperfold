"""Shared builder for FEFCO 02 slotted-type cases (0200, 0201, 0203, ...).

FEFCO: "Slotted-type boxes consist of basically one piece with a glued,
stitched or taped manufacturers joint and top and bottom flaps" (code,
group 02). The styles of the group differ only in which ends have flaps
and how long the flaps are, so one builder makes the body (four panels and
the joint tab) and each style module says what its closures look like.

Coordinates, panel names and conventions are those of FEFCO 0201 (see
``fefco_0201``): drawn from the inside, panels ``length_1, width_1,
length_2, width_2`` (or width first), flaps ``<panel>_bottom`` and
``<panel>_top``, the glue tab on the first panel's free side.
"""

from __future__ import annotations

from ..messages import error, out_of_range, word

from dataclasses import dataclass

from ..pattern import (
    Edge,
    EdgeRole,
    FlatPattern,
    Fold,
    LineType,
    Panel,
    PanelKind,
    rect,
    simplify_ring,
)

FOLD_ANGLE = 90.0


@dataclass(frozen=True)
class Closure:
    """Flaps at one end of a slotted case.

    outer, inner
        Flap lengths (from the crease) on the outer-flap panels (normally
        the length panels) and the inner-flap panels.
    outer_overlap, inner_overlap
        The two flaps of that kind lie on top of each other when closed
        (full overlap styles such as 0203). The second one is then folded
        after the first and one caliper further out (outer) or in (inner),
        through ``metadata["fold_layer"]`` / ``["fold_stage"]``.
    """

    outer: float
    inner: float
    outer_overlap: bool = False
    inner_overlap: bool = False


#: The smallest joint gap (PMMI B155-TR2.1: 1/8 in).
MIN_JOINT_GAP = 3.0


def joint_gap_default(joint_gap: float | None, T: float) -> float:
    """``joint_gap`` or its automatic value: 3 mm (B155-TR2.1's minimum),
    and at least 0.75 T, so the free end's mid-plane stays clear of the
    other wall's face (T/2) by a quarter caliper on thick boards."""
    return max(MIN_JOINT_GAP, 0.75 * T) if joint_gap is None else float(joint_gap)


def check_dims(**dims: float) -> None:
    for name, v in dims.items():
        if not v > 0:
            raise error("{name} must be positive, got {value}", name=name, value=v)


def build(
    style: str,
    name: str,
    L: float,
    W: float,
    H: float,
    T: float,
    *,
    aL: float,
    aW: float,
    aH: float,
    slot_width: float,
    joint_gap: float,
    glue_flap_width: float,
    glue_tab_taper: float,
    joint_panel: str,
    joint_side: str,
    bottom: Closure | None,
    top: Closure | None,
) -> FlatPattern:
    """The blank of a slotted case; returns a pattern whose metadata the
    caller completes (style specific entries, ``params``)."""
    if joint_panel not in ("length", "width"):
        raise error("joint_panel must be 'length' or 'width'")
    if joint_side not in ("inside", "outside"):
        raise error("joint_side must be 'inside' or 'outside'")
    s = float(slot_width)
    for nm, v in (("allowances", min(aL, aW, aH)), ("joint_gap", joint_gap)):
        if v < 0:
            raise error("{name} must not be negative", name=nm)
    if not s > 0:
        raise error("slot_width must be positive")
    if not glue_flap_width > 0:
        raise error("glue_flap_width must be positive")
    for where, c in (("bottom", bottom), ("top", top)):
        if c is not None and not (c.outer > 0 and c.inner > 0):
            raise error("{where} flaps must have a positive length", where=word(where))

    Lp, Wp, Hp = L + aL, W + aW, H + aH
    if not Hp > 0:
        raise error("height allowance leaves no panel")
    # the closures stack up to two calipers inside each end
    if not Hp > 4 * T:
        raise out_of_range("height")
    if not 0 <= glue_tab_taper < Hp / 2:
        raise error("glue_tab_taper must be in [0, panel height / 2)")

    kinds = ["length", "width"] if joint_panel == "length" else ["width", "length"]
    sizes = {"length": Lp, "width": Wp}
    order = [kinds[0], kinds[1], kinds[0], kinds[1]]
    names = [f"{k}_{i // 2 + 1}" for i, k in enumerate(order)]
    widths = [sizes[k] for k in order]
    widths[-1] -= joint_gap
    if widths[-1] <= s:
        raise error("joint_gap leaves no free-end panel")
    if s >= min(widths):
        raise error("slot_width is wider than a panel")
    # the glue tab lies along the last panel from the joint corner; wider
    # than that panel it would run round the next corner
    if glue_flap_width > widths[-1] + joint_gap - T:
        raise out_of_range("glue_flap_width")
    # the inner flaps (on the width panels) fold towards each other across
    # the length; FEFCO: L is the longer side at the opening
    for c in (bottom, top):
        if c is not None and not c.inner_overlap and 2 * c.inner > Lp + 1e-9:
            raise error("the inner flaps would overlap: the width must not exceed "
                        "the length (FEFCO: L is the longer side at the opening)")

    xs = [0.0]
    for w in widths:
        xs.append(xs[-1] + w)
    x_end = xs[-1]

    def flap_len(c: Closure | None, kind: str) -> float:
        if c is None:
            return 0.0
        # outer flaps on the length panels, inner on the width panels
        return c.outer if kind == "length" else c.inner

    Fb = max((flap_len(bottom, k) for k in order), default=0.0)
    y_body0, y_body1 = Fb, Fb + Hp
    G = float(glue_flap_width)
    t = float(glue_tab_taper)

    # Flap extents: half a slot is taken off each side that meets a crease
    # (including the joint crease at x = 0); the free end is left square.
    extents = []
    for i in range(4):
        a = xs[i] + s / 2
        b = xs[i + 1] - s / 2 if i < 3 else x_end
        extents.append((a, b))

    panels: list[Panel] = []
    edges: list[Edge] = []

    panels.append(
        Panel(
            "glue_tab",
            PanelKind.GLUE_TAB,
            [(0.0, y_body0), (0.0, y_body1), (-G, y_body1 - t), (-G, y_body0 + t)],
            {"joint": "glued", "side": joint_side, "attached_to": names[0]},
        )
    )
    # inward for both joint sides (a valley seen from inside)
    edges.append(
        Edge((0.0, y_body0), (0.0, y_body1), LineType.CREASE, Fold.VALLEY, FOLD_ANGLE,
             EdgeRole.JOINT_CREASE, ("glue_tab", names[0]))
    )

    seen_role: dict[tuple[str, str], int] = {}
    for i, (pname, kind) in enumerate(zip(names, order)):
        x0, x1 = xs[i], xs[i + 1]
        a, b = extents[i]
        flap_role = "outer" if kind == "length" else "inner"
        panels.append(
            Panel(pname, PanelKind.PANEL, rect(x0, y_body0, x1, y_body1),
                  {"side": kind, "score_to_score": (x1 - x0, Hp)})
        )
        for where, c, yc, sgn in (("bottom", bottom, y_body0, -1),
                                  ("top", top, y_body1, +1)):
            if c is None:
                continue
            F = flap_len(c, kind)
            flap = f"{pname}_{where}"
            meta = {"closure": where, "role": flap_role, "parent": pname}
            k = seen_role.get((where, flap_role), 0)
            seen_role[(where, flap_role)] = k + 1
            if k == 1 and flap_role == "outer" and c.outer_overlap:
                meta.update(fold_layer=1.5, fold_stage="major_over", overlaps=True)
            if k == 1 and flap_role == "inner" and c.inner_overlap:
                meta.update(fold_layer=-1.5, fold_stage="minor_under", overlaps=True)
            y0, y1 = sorted((yc, yc + sgn * F))
            panels.append(Panel(flap, PanelKind.FLAP, rect(a, y0, b, y1), meta))
            edges.append(
                Edge((a, yc), (b, yc), LineType.CREASE, Fold.VALLEY, FOLD_ANGLE,
                     EdgeRole.FLAP_CREASE, (pname, flap))
            )
        if i < 3:
            edges.append(
                Edge((x1, y_body0), (x1, y_body1), LineType.CREASE, Fold.VALLEY,
                     FOLD_ANGLE, EdgeRole.PANEL_CREASE, (pname, names[i + 1]))
            )

    # Outline, counter-clockwise, each point tagged with the role of the
    # segment that leaves it.
    O, S = EdgeRole.OUTLINE, EdgeRole.SLOT
    ring: list[tuple[tuple[float, float], EdgeRole]] = []
    if bottom is not None:
        ring.append(((0.0, y_body0), S))
        for i, (a, b) in enumerate(extents):  # bottom, left to right
            yb = y_body0 - flap_len(bottom, order[i])
            ring.append(((a, y_body0), S))
            ring.append(((a, yb), O))
            if i < 3:
                ring.append(((b, yb), S))
                ring.append(((b, y_body0), S))
            else:
                ring.append(((b, yb), O))
    else:
        ring.append(((0.0, y_body0), O))
        ring.append(((x_end, y_body0), O))
    if top is not None:
        for i in range(3, -1, -1):  # top, right to left
            a, b = extents[i]
            yt = y_body1 + flap_len(top, order[i])
            if i == 3:
                ring.append(((b, yt), O))
            else:
                ring.append(((b, y_body1), S))
                ring.append(((b, yt), O))
            ring.append(((a, yt), S))
            ring.append(((a, y_body1), S))
    else:
        ring.append(((x_end, y_body1), O))
    ring.append(((0.0, y_body1), O))
    ring.append(((-G, y_body1 - t), O))
    ring.append(((-G, y_body0 + t), O))
    ring = simplify_ring(ring)
    outline = [p for p, _ in ring]
    for k, (p, role) in enumerate(ring):
        q = ring[(k + 1) % len(ring)][0]
        edges.append(Edge(p, q, LineType.CUT, role=role))

    metadata = {
        "style": style,
        "name": name,
        "units": "mm",
        "viewed_from": "inside",
        "erection": "M/A",
        "inside": {"length": L, "width": W, "height": H},
        "board_thickness": T,
        "allowances": {"length": aL, "width": aW, "height": aH},
        "score_to_score": {"length": Lp, "width": Wp, "height": Hp},
        "slot_width": s,
        "joint": {
            "type": "glued",
            "panel": joint_panel,
            "side": joint_side,
            "gap": float(joint_gap),
            "glue_flap_width": G,
            "glue_tab_taper": t,
        },
        "outline": outline,
    }
    return FlatPattern(style, panels, edges, metadata)
