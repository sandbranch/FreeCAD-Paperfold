"""ECMA A10.10.03.03: glued end (seal end) carton with full overlapping
flaps at both ends.

Written from the ECMA code's published conventions and first-principles
geometry, not from any pattern book.

Confirmed in the ECMA Code (rev. Sept 2009, "ECMA Codes EN 2022")
    * The code: group A, bottom and top closure 10 "full overlapping
      closure system" (closure systems of group A, p. 18), the last
      closing flap on panel 3 at both ends (03.03; p. 17: the 3rd and 4th
      digit pairs name the panel carrying the last closing flap). Drawing
      and 3D sketch on p. 20, erection A (automatic: a glued end carton,
      closed and sealed on a machine).
    * The drawing: four panels A, B, A, B with the glue flap on the left
      hand A panel (panel 1), a flap on every panel at both ends, all of
      about the same depth (B), separated by cuts on the panel creases;
      no tuck. Here the panels are laid out as on the sleeve A01.01.00.00
      (p. 19: B, A, B, A, glue flap on the right), the mirror image of the
      p. 20 drawing: the same carton, panels numbered from the glue seam
      in both.
    * A x B x H crease centre to crease centre (p. 6), drawn printed side
      up (p. 8): viewed from the outside, inward folds are mountain folds.

First-principles geometry (mid-plane hinges, as for the other styles)
    * Each end closes in three layers: the dust flaps on the B panels
      (panels 2 and 4) innermost, the flap on panel 1 over them, the last
      closing flap on panel 3 outside (it is the one glued down last).
      The end creases sit at the middle layer, so the dust flaps lie one
      caliper in (``fold_layer`` -1), panel 1's flap at the crease and
      panel 3's one caliper out (+1); in inside mode the height allowance
      is therefore 3T.
    * Full overlap: panel 3's flap reaches across the whole end (depth B,
      to panel 1's mid-plane), panel 1's flap B - T (it lies at the walls'
      ends, so it stops T/2 short of panel 3's inner face), T in from the
      panel 2 side and 2T from the glue seam (the glue flap lies inside
      panel 4 there).
    * Dust flaps T in from each side wall, as deep as B but at most so far
      that the two leave T between them (A - T)/2.

Unconfirmed defaults: the flap depths above (ECMA draws all four about
B), glue flap width min(15 mm, B/2), taper 0.3 x glue flap width, joint
gap T (as the sleeve and the tuck end cartons). The glue flap's ends lie
under panel 4's dust flaps, which the fold check lists as expected (as on
the tuck end cartons).
"""

from __future__ import annotations

from dataclasses import replace

from ..messages import out_of_range
from ..params import Param, StyleSchema
from ..pattern import Edge, EdgeRole, FlatPattern, LineType, Panel, PanelKind, rect, ring_edges
from . import ecma_a01_01_00_00 as _sleeve

STYLE = "ECMA A10.10.03.03"
NAME = "Glued end (seal end) carton, full overlapping flaps"
FOLD_ANGLE = 90.0
STAGES = ["body", "joint", "minor", "major", "major_over"]


def generate(
    length: float,
    width: float,
    height: float,
    board_thickness: float,
    *,
    dimensions: str = "crease",
    length_allowance: float | None = None,
    width_allowance: float | None = None,
    height_allowance: float | None = None,
    outer_flap_depth: float | None = None,
    inner_flap_depth: float | None = None,
    dust_flap_depth: float | None = None,
    glue_flap_width: float | None = None,
    glue_flap_taper: float | None = None,
    joint_gap: float | None = None,
    grain: str = "unspecified",
) -> FlatPattern:
    """Flat blank of an ECMA A10.10.03.03 seal end carton.

    ``length``, ``width``, ``height`` are ECMA A, B and H; ``dimensions``
    ``"crease"`` (default) or ``"inside"`` (allowances then T, T and 3T).
    ``outer_flap_depth`` (panel 3, the last closing flap),
    ``inner_flap_depth`` (panel 1) and ``dust_flap_depth`` (panels 2 and
    4) as in the module docstring; the glue flap and joint as on the
    sleeve A01.01.00.00.
    """
    T = float(board_thickness)
    inside = dimensions == "inside"
    if height_allowance is None:
        height_allowance = 3 * T if inside else 0.0
    sl = _sleeve.generate(length, width, height, board_thickness, dimensions=dimensions,
                          length_allowance=length_allowance, width_allowance=width_allowance,
                          height_allowance=height_allowance, glue_flap_width=glue_flap_width,
                          glue_flap_taper=glue_flap_taper, joint_gap=joint_gap, grain=grain)
    m = sl.metadata
    Ap, Bp, Hp = (m["crease_to_crease"][k] for k in "ABH")
    jg, G, tg = m["joint"]["gap"], m["joint"]["glue_flap_width"], m["joint"]["glue_flap_taper"]

    def pick(v, default):
        return default if v is None else float(v)

    Do = pick(outer_flap_depth, Bp)
    Di = pick(inner_flap_depth, Bp - T)
    Dd = pick(dust_flap_depth, min(Bp, (Ap - T) / 2))
    x4, x3, x2, x1, xe = jg, Bp, Bp + Ap, 2 * Bp + Ap, 2 * Bp + 2 * Ap
    d4 = max(x4, T)  # panel 4's dust flap, T in from the corner (or at the free edge)
    for name, ok in (("outer_flap_depth", 0 < Do <= Bp + T / 2 + 1e-9),
                     ("inner_flap_depth", 0 < Di <= Bp - T + 1e-9),
                     ("dust_flap_depth", 0 < Dd <= (Ap - T) / 2 + 1e-9),
                     ("width", x3 - T - d4 > 0 and Ap > 3 * T),
                     # three flap layers at each end, T/2 to 1.5T in
                     ("height", Hp > 3 * T)):
        if not ok:
            raise out_of_range(name)

    # flaps per panel: (panel, name, x0, x1, depth, role, layer, stage)
    spec = [("panel_4", d4, x3 - T, Dd, "dust", -1.0, "minor"),
            ("panel_3", x3, x2, Do, "outer", 1.0, "major_over"),
            ("panel_2", x2 + T, x1 - T, Dd, "dust", -1.0, "minor"),
            ("panel_1", x1 + T, xe - 2 * T, Di, "inner", 0.0, "major")]
    panels = list(sl.panels)
    edges = [e for e in sl.edges if e.line_type is not LineType.CUT]
    for end, y0, s in (("bottom", 0.0, -1.0), ("top", Hp, 1.0)):
        for parent, a, b, d, role, layer, stage in spec:
            nm = f"{parent}_{end}"
            ya, yb = sorted((y0, y0 + s * d))
            panels.append(Panel(nm, PanelKind.FLAP, rect(a, ya, b, yb),
                                {"closure": end, "role": role, "parent": parent,
                                 "fold_layer": layer, "fold_stage": stage}))
            p, q = ((a, y0), (b, y0)) if s < 0 else ((b, y0), (a, y0))
            edges.append(Edge(p, q, LineType.CREASE, _sleeve._INWARD, FOLD_ANGLE,
                              EdgeRole.FLAP_CREASE, (parent, nm)))

    def run(y0, s):
        pts = [(x4, y0)]
        for _parent, a, b, d, *_ in spec:
            pts += [(a, y0), (a, y0 + s * d), (b, y0 + s * d), (b, y0)]
        return pts + [(xe, y0)]

    ring = run(0.0, -1.0) + [(xe + G, tg), (xe + G, Hp - tg)] + list(reversed(run(Hp, 1.0)))
    edges += ring_edges([(p, None) for p in ring])

    meta = dict(m)
    meta.update({
        "style": STYLE, "name": NAME, "erection": "A", "stages": STAGES,
        "flaps": {"outer": Do, "inner": Di, "dust": Dd},
        "unconfirmed": m["unconfirmed"] + ["outer_flap_depth", "inner_flap_depth",
                                           "dust_flap_depth"],
    })
    meta["params"] = {**m["params"], "outer_flap_depth": Do, "inner_flap_depth": Di,
                      "dust_flap_depth": Dd}
    return FlatPattern(STYLE, panels, edges, meta)


def _params():
    out = []
    for p in _sleeve.SCHEMA.params:
        if p.name == "dimensions":
            p = replace(p, tooltip="crease: A, B, H crease centre to crease centre (the "
                                   "ECMA convention); inside: inner dimensions of the carton")
        if p.name == "height_allowance":
            p = replace(p, auto="0 for crease, 3T for inside (three layers at each end)")
        out.append(p)
        if p.name == "height_allowance":
            out += [
                Param("outer_flap_depth", "Outer flap depth",
                      tooltip="Depth of panel 3's flap, the last closing flap, which "
                              "covers the whole end", auto="B", unconfirmed=True),
                Param("inner_flap_depth", "Inner flap depth",
                      tooltip="Depth of panel 1's flap, under the outer flap",
                      auto="B - T", unconfirmed=True),
                Param("dust_flap_depth", "Dust flap depth",
                      tooltip="Depth of the flaps on the B panels, innermost",
                      auto="min(B, (A - T)/2)", unconfirmed=True),
            ]
    return tuple(out)


SCHEMA = StyleSchema(
    code=STYLE,
    name=NAME,
    standard="ECMA",
    length=_sleeve.SCHEMA.length,
    width=_sleeve.SCHEMA.width,
    height=replace(_sleeve.SCHEMA.height, label="H",
                   tooltip="ECMA H: height of the carton, end crease to end crease"),
    params=_params(),
)
