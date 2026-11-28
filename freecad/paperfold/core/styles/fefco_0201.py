"""FEFCO 0201: regular slotted container (RSC).

Written from the published conventions and first-principles geometry, not
from any pattern book. What each number rests on:

Confirmed in public sources
    * Dimensions are internal, L x B x H, L the longer side at the opening,
      measured on the flat blank from the centre of the crease "bearing the
      thickness of the material in mind" (FEFCO International Fibreboard
      Case Code, 11th ed., 2007, "Case dimensions"). FEFCO gives no numeric
      allowance itself.
    * Layouts are drawn viewed from the inside of the case (same document).
    * All flaps have the same length, and the outer flaps (normally the
      lengthwise ones) are one half the container's width so they meet in
      the centre (Fibre Box Association, "Box Styles Basics", 2014; PMMI
      B155-TR2.1-2018 section 3).
    * Major flaps should not overlap, and their gap should not exceed
      1/4 in (6.4 mm) (PMMI B155-TR2.1-2018 section 5.2).
    * Gap at the manufacturer's joint, at the flap scores: 1/8 in (3 mm)
      to 1/2 in (12.7 mm) (PMMI B155-TR2.1-2018 section 5.1.2).
    * Score allowance: panel score-to-score = inside dimension plus an
      allowance that depends on flute (B155-TR2.1 section 4.4, no numbers).
      Two independent converter tables give the same pattern, roughly one
      board caliper on length and width panels and two on the depth
      (between the two flap scores): E 1/16, 1/16, 1/8 in; B 1/8, 1/8,
      1/4 in; C 3/16, 3/16, 3/8 in (Atlantic Packaging, "How to Measure a
      Corrugated Box"); B 3, 3, 6 mm; C 4, 4, 8 mm (OfficeMax NZ carton
      guide). Hence the defaults T, T, 2T.

Unconfirmed defaults (explicit parameters; override them per converter)
    * ``slot_width`` = board thickness. No public figure found.
    * ``glue_flap_width`` = 32 mm. One customer spec (Snap-on, "Standard for
      Corrugated Box Construction") asks 1.25 to 1.375 in (31.8 to 34.9 mm)
      for single wall and 1.5 to 1.75 in for double wall; that is one
      company's rule, not a standard.
    * ``glue_tab_taper`` = 10 mm. A cosmetic chamfer so the tab clears the
      flap slots; not taken from any source.
    * Flap length uses the score-to-score width: ``(W + width_allowance -
      flap_gap) / 2``. This is the half-width rule applied at the crease
      centreline (the outer flap spans from the wall's mid-plane to the box
      centre); it is geometry, not a quoted figure.
"""

from __future__ import annotations

from ..params import Dimension, Param, StyleSchema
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

STYLE = "FEFCO 0201"
NAME = "Regular slotted container (RSC)"

DEFAULT_GLUE_FLAP_WIDTH = 32.0
DEFAULT_GLUE_TAB_TAPER = 10.0
DEFAULT_JOINT_GAP = 3.0  # B155-TR2.1 minimum, 1/8 in

FOLD_ANGLE = 90.0


def generate(
    length: float,
    width: float,
    height: float,
    board_thickness: float,
    *,
    length_allowance: float | None = None,
    width_allowance: float | None = None,
    height_allowance: float | None = None,
    slot_width: float | None = None,
    flap_gap: float = 0.0,
    joint_gap: float = DEFAULT_JOINT_GAP,
    glue_flap_width: float = DEFAULT_GLUE_FLAP_WIDTH,
    glue_tab_taper: float = DEFAULT_GLUE_TAB_TAPER,
    joint_panel: str = "length",
    joint_side: str = "inside",
) -> FlatPattern:
    """Build the flat blank of an RSC from its internal dimensions.

    Parameters
    ----------
    length, width, height
        Internal dimensions L, B, H in mm (FEFCO convention).
    board_thickness
        Board caliper T in mm. Drives the default allowances and slot width.
    length_allowance, width_allowance, height_allowance
        Score allowances added to L, B and H to get score-to-score panel
        sizes. Defaults T, T and 2T (see module docstring for sources).
    slot_width
        Width of the slots between flaps. Default T (unconfirmed).
    flap_gap
        Designed gap between the outer flaps when closed. 0 means they meet
        exactly; B155-TR2.1 allows up to 6.4 mm and no overlap.
    joint_gap
        The free-end panel is shortened by this much, leaving this gap at
        the manufacturer's joint. B155-TR2.1: 3 to 12.7 mm.
    glue_flap_width, glue_tab_taper
        Glue tab width, and how far each end of its free edge is cut back.
    joint_panel
        ``"length"`` or ``"width"``: which panel type carries the glue tab
        (FEFCO allows either).
    joint_side
        ``"inside"`` or ``"outside"``: whether the tab lies against the
        inside or the outside face of the panel it is glued to. Either way
        its crease bends the same way as the wall creases, inward (a valley
        viewed from inside): an outside tab turns round the outer corner,
        an inside one round the inner corner, both by +90 degrees. (Until
        milestone 6 an outside tab was drawn as a mountain crease; the fold
        preview showed that folds the tab away from the case.)
    """
    L, W, H, T = (float(v) for v in (length, width, height, board_thickness))
    for name, v in (("length", L), ("width", W), ("height", H), ("board_thickness", T)):
        if not v > 0:
            raise ValueError(f"{name} must be positive, got {v}")
    if joint_panel not in ("length", "width"):
        raise ValueError("joint_panel must be 'length' or 'width'")
    if joint_side not in ("inside", "outside"):
        raise ValueError("joint_side must be 'inside' or 'outside'")

    aL = T if length_allowance is None else float(length_allowance)
    aW = T if width_allowance is None else float(width_allowance)
    aH = 2 * T if height_allowance is None else float(height_allowance)
    s = T if slot_width is None else float(slot_width)
    for name, v in (("allowances", min(aL, aW, aH)), ("flap_gap", flap_gap), ("joint_gap", joint_gap)):
        if v < 0:
            raise ValueError(f"{name} must not be negative")
    if not s > 0:
        raise ValueError("slot_width must be positive")
    if not glue_flap_width > 0:
        raise ValueError("glue_flap_width must be positive")

    Lp, Wp, Hp = L + aL, W + aW, H + aH
    F = (Wp - flap_gap) / 2.0
    if not F > 0:
        raise ValueError("flap_gap leaves no flap")
    if not 0 <= glue_tab_taper < Hp / 2:
        raise ValueError("glue_tab_taper must be in [0, panel height / 2)")

    kinds = ["length", "width"] if joint_panel == "length" else ["width", "length"]
    sizes = {"length": Lp, "width": Wp}
    order = [kinds[0], kinds[1], kinds[0], kinds[1]]
    names = [f"{k}_{i // 2 + 1}" for i, k in enumerate(order)]
    widths = [sizes[k] for k in order]
    widths[-1] -= joint_gap
    if widths[-1] <= s:
        raise ValueError("joint_gap leaves no free-end panel")
    if s >= min(widths):
        raise ValueError("slot_width is wider than a panel")

    xs = [0.0]
    for w in widths:
        xs.append(xs[-1] + w)
    x_end = xs[-1]

    y_body0, y_body1 = F, F + Hp
    y_top = 2 * F + Hp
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

    tab_fold = Fold.VALLEY  # inward for both sides, see joint_side above
    panels.append(
        Panel(
            "glue_tab",
            PanelKind.GLUE_TAB,
            [(0.0, y_body0), (0.0, y_body1), (-G, y_body1 - t), (-G, y_body0 + t)],
            {"joint": "glued", "side": joint_side, "attached_to": names[0]},
        )
    )
    edges.append(
        Edge((0.0, y_body0), (0.0, y_body1), LineType.CREASE, tab_fold, FOLD_ANGLE,
             EdgeRole.JOINT_CREASE, ("glue_tab", names[0]))
    )

    for i, (name, kind) in enumerate(zip(names, order)):
        x0, x1 = xs[i], xs[i + 1]
        a, b = extents[i]
        flap_role = "outer" if kind == "length" else "inner"
        panels.append(
            Panel(name, PanelKind.PANEL, rect(x0, y_body0, x1, y_body1),
                  {"side": kind, "score_to_score": (x1 - x0, Hp)})
        )
        for where, (y0, y1), yc in (
            ("bottom", (0.0, y_body0), y_body0),
            ("top", (y_body1, y_top), y_body1),
        ):
            flap = f"{name}_{where}"
            panels.append(
                Panel(flap, PanelKind.FLAP, rect(a, y0, b, y1),
                      {"closure": where, "role": flap_role, "parent": name})
            )
            edges.append(
                Edge((a, yc), (b, yc), LineType.CREASE, Fold.VALLEY, FOLD_ANGLE,
                     EdgeRole.FLAP_CREASE, (name, flap))
            )
        if i < 3:
            edges.append(
                Edge((x1, y_body0), (x1, y_body1), LineType.CREASE, Fold.VALLEY,
                     FOLD_ANGLE, EdgeRole.PANEL_CREASE, (name, names[i + 1]))
            )

    # Outline, counter-clockwise, each point tagged with the role of the
    # segment that leaves it.
    O, S = EdgeRole.OUTLINE, EdgeRole.SLOT
    ring: list[tuple[tuple[float, float], EdgeRole]] = [((0.0, y_body0), S)]
    for i, (a, b) in enumerate(extents):  # bottom, left to right
        ring.append(((a, y_body0), S))
        ring.append(((a, 0.0), O))
        if i < 3:
            ring.append(((b, 0.0), S))
            ring.append(((b, y_body0), S))
        else:
            ring.append(((b, 0.0), O))
    for i in range(3, -1, -1):  # top, right to left
        a, b = extents[i]
        if i == 3:
            ring.append(((b, y_top), O))
        else:
            ring.append(((b, y_body1), S))
            ring.append(((b, y_top), O))
        ring.append(((a, y_top), S))
        ring.append(((a, y_body1), S))
    ring.append(((0.0, y_body1), O))
    ring.append(((-G, y_body1 - t), O))
    ring.append(((-G, y_body0 + t), O))
    ring = simplify_ring(ring)
    outline = [p for p, _ in ring]
    for k, (p, role) in enumerate(ring):
        q = ring[(k + 1) % len(ring)][0]
        edges.append(Edge(p, q, LineType.CUT, role=role))

    metadata = {
        "style": STYLE,
        "name": NAME,
        "units": "mm",
        "viewed_from": "inside",
        "erection": "M/A",  # FEFCO code: manual or automated
        "inside": {"length": L, "width": W, "height": H},
        "board_thickness": T,
        "allowances": {"length": aL, "width": aW, "height": aH},
        "score_to_score": {"length": Lp, "width": Wp, "height": Hp},
        "flap_length": F,
        "flap_gap": float(flap_gap),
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
        "unconfirmed": ["slot_width", "glue_flap_width", "glue_tab_taper"],
        # every keyword argument as actually used, defaults resolved
        "params": {
            "length_allowance": aL,
            "width_allowance": aW,
            "height_allowance": aH,
            "slot_width": s,
            "flap_gap": float(flap_gap),
            "joint_gap": float(joint_gap),
            "glue_flap_width": G,
            "glue_tab_taper": t,
            "joint_panel": joint_panel,
            "joint_side": joint_side,
        },
    }
    return FlatPattern(STYLE, panels, edges, metadata)


SCHEMA = StyleSchema(
    code=STYLE,
    name=NAME,
    standard="FEFCO",
    length=Dimension("Length L (inside)",
                     "Inside length, the longer side at the opening (FEFCO L)"),
    width=Dimension("Width B (inside)", "Inside width at the opening (FEFCO B)"),
    height=Dimension("Height H (inside)", "Inside depth of the case (FEFCO H)"),
    params=(
        Param("length_allowance", "Length allowance",
              tooltip="Added to L to get the score-to-score length panels",
              auto="T (one board caliper)"),
        Param("width_allowance", "Width allowance",
              tooltip="Added to B to get the score-to-score width panels",
              auto="T (one board caliper)"),
        Param("height_allowance", "Height allowance",
              tooltip="Added to H to get the distance between the flap scores",
              auto="2T (two board calipers)"),
        Param("slot_width", "Slot width",
              tooltip="Width of the slots between flaps",
              auto="T (one board caliper)", unconfirmed=True),
        Param("flap_gap", "Outer flap gap", default=0.0,
              tooltip="Designed gap between the outer flaps when closed; "
                      "PMMI B155-TR2.1 allows up to 6.4 mm, never overlapping"),
        Param("joint_gap", "Joint gap", default=DEFAULT_JOINT_GAP,
              tooltip="Gap at the manufacturer's joint; B155-TR2.1: 3 to 12.7 mm"),
        Param("glue_flap_width", "Glue flap width", default=DEFAULT_GLUE_FLAP_WIDTH,
              tooltip="Width of the glue tab", unconfirmed=True),
        Param("glue_tab_taper", "Glue tab taper", default=DEFAULT_GLUE_TAB_TAPER,
              tooltip="How far each end of the glue tab's free edge is cut back",
              unconfirmed=True),
        Param("joint_panel", "Glue tab on", kind="choice", default="length",
              choices=("length", "width"),
              tooltip="Which panel type carries the glue tab"),
        Param("joint_side", "Glue tab folds", kind="choice", default="inside",
              choices=("inside", "outside"),
              tooltip="Whether the glue tab sits inside or outside the case"),
    ),
)
