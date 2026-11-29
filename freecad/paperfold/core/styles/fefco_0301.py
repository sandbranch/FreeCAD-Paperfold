"""FEFCO 0301: telescope box of two trays, body and lid, each with corner
flaps.

Read from the FEFCO code (International Fibreboard Case Code, 11th ed.,
2007, p. 33, layout 0301, erection M/A), zoomed to 500 dpi: two blanks,
each a base with four walls. In the body (L x B x H) the two end walls (H,
at the L ends) carry a corner flap at each end, hinged on the continuation
of the base's side creases and cut free from the side walls by slots; the
3D sketch shows the flap's edge on the inside of the rear wall, so the
flaps fold inside the side walls. In the lid (L+ x B+ x H+) it is the
other way round: the long walls carry the corner flaps (the end walls are
cut free by slots), so they fold inside the lid's end walls. FEFCO codes
both as "telescope-type boxes" (p. 33): the lid telescopes over the body.
Dimensions inside, drawn from the inside (p. 5), every crease a valley.

Each tray is the corner flap tray of ECMA B40.20.00.00 (same topology,
see that module for its first-principles geometry: walls without flaps T
short of the flap-carrying walls' creases, flaps T clear of the base crease
line, flaps one caliper inside the wall they lie against), mirrored to the
inside view, with ``dimensions="inside"`` (allowances T, T, T/2).

First principles for the lid
    * The lid fits over the body's walls with ``lid_clearance`` in all (an
      unconfirmed default of T, as for 0320). Across B the lid's long walls
      meet the body's long walls directly: lid inside B = body outside B +
      clearance = B + 2T + clearance. Along L the lid's corner flaps lie
      inside the lid's end walls, between them and the body's end walls,
      so the lid needs one more caliper per end there: lid inside L =
      L + 4T + clearance (between the end walls; L + 2T + clearance between
      the flaps).
    * ``lid_height`` (H+, inside) defaults to H: the lid's top rests on the
      body's walls, and its walls then reach down to T above the body's
      underside (full telescope, as the 3D sketch shows the lid about as
      deep as the body).

Unconfirmed defaults: ``lid_clearance`` (T), the corner flap reach
(``flap_length``, ``lid_flap_length``): as FEFCO draws it, as far as the
wall is high (crease height), capped at half the wall the flap lies on
less T so the two flaps on one wall cannot meet.
"""

from __future__ import annotations

from ..messages import error

from dataclasses import replace

from .. import grain as _grain
from ..params import Dimension, Param, StyleSchema
from ..pattern import Edge, FlatPattern, Panel
from . import ecma_b40_20_00_00 as _tray
from ._slotted import check_dims

STYLE = "FEFCO 0301"
NAME = "Telescope box, tray and lid with corner flaps"
BLANK_GAP = 20.0  # between the two blanks on the drawing


def _as_inside(p: FlatPattern) -> FlatPattern:
    from ..export import as_viewed_from

    return as_viewed_from(p, "inside")


def _move(p: FlatPattern, fn, prefix: str, rename: dict, piece: str) -> tuple[list, list]:
    def nm(n):
        return prefix + rename.get(n, n)

    panels = []
    for q in p.panels:
        md = {**q.metadata, "piece": piece}
        for key in ("parent", "attached_to", "glued_to"):
            if key in md:
                md[key] = nm(md[key])
        panels.append(Panel(nm(q.name), q.kind, [fn(v) for v in q.polygon], md))
    edges = [replace(e, start=fn(e.start), end=fn(e.end),
                     center=fn(e.center) if e.center else None,
                     panels=tuple(nm(n) for n in e.panels)) for e in p.edges]
    return panels, edges


def _names(walls_with_flaps: str, walls_without: str) -> dict:
    """B40's names (side_k carry the flaps, end_k do not) to ours."""
    out = {}
    for k in (1, 2):
        out[f"side_{k}"] = f"{walls_with_flaps}_{k}"
        out[f"end_{k}"] = f"{walls_without}_{k}"
        for j in (1, 2):
            out[f"glue_flap_side_{k}_end_{j}"] = f"flap_{walls_with_flaps}_{k}_{j}"
    return out


def generate(
    length: float,
    width: float,
    height: float,
    board_thickness: float,
    *,
    lid_height: float | None = None,
    lid_clearance: float | None = None,
    flap_length: float | None = None,
    lid_flap_length: float | None = None,
) -> FlatPattern:
    """Flat blanks of a FEFCO 0301 from the body's inside L x B x H.

    Parameters
    ----------
    lid_height
        Inside height of the lid (FEFCO's H+); default H.
    lid_clearance
        Total play between body and lid on each horizontal axis; default T.
    flap_length, lid_flap_length
        How far the body's and the lid's corner flaps reach along the wall
        they fold onto.
    """
    L, B, H, T = (float(v) for v in (length, width, height, board_thickness))
    check_dims(length=L, width=B, height=H, board_thickness=T)
    h = H if lid_height is None else float(lid_height)
    cl = T if lid_clearance is None else float(lid_clearance)
    if not (0 < h and cl >= 0):
        raise error("lid_height must be positive and lid_clearance not negative")
    Ll, Bl = L + 4 * T + cl, B + 2 * T + cl  # lid inside

    # body: B40 with A = B (end walls carry the flaps), B = L
    # flap reach as drawn: as far as the wall is high, capped so the two
    # flaps on one wall cannot meet (B40's own cap)
    if flap_length is None:
        flap_length = min(H + T / 2, (L + T) / 2 - T)
    if lid_flap_length is None:
        lid_flap_length = min(h + T / 2, (Bl + T) / 2 - T)
    body = _tray.generate(B, L, H, T, dimensions="inside", glue_flap_length=flap_length)
    lid = _tray.generate(Ll, Bl, h, T, dimensions="inside", glue_flap_length=lid_flap_length)
    body, lid = _as_inside(body), _as_inside(lid)

    # body as it comes (x across L, y along B); lid turned 90 degrees so its
    # L+ runs across too, and set to the right of the body, as FEFCO draws
    bx0, by0, bx1, by1 = body.bbox
    lx0, ly0, lx1, ly1 = lid.bbox
    # rotation (x, y) -> (-y, x) maps the lid's bbox x range to [-ly1, -ly0]
    dx = bx1 + BLANK_GAP + ly1
    dy = (by0 + by1) / 2 - (lx0 + lx1) / 2

    def rot(v):
        return (-v[1] + dx, v[0] + dy)

    def ident(v):
        return (v[0], v[1])

    bp, be = _move(body, ident, "", _names("end", "side"), "body")
    lp, le = _move(lid, rot, "lid_", _names("side", "end"), "lid")

    # where the folded lid goes: turned over (half turn about x) and set on
    # the body. Both pieces fold with their base at z = 0, walls up to +z.
    bb = [p for p in bp if p.name == "base"][0]
    lb = [p for p in lp if p.name == "lid_base"][0]
    cxb, cyb = ((bb.bbox[0] + bb.bbox[2]) / 2, (bb.bbox[1] + bb.bbox[3]) / 2)
    cxl, cyl = ((lb.bbox[0] + lb.bbox[2]) / 2, (lb.bbox[1] + lb.bbox[3]) / 2)
    bm, lm = body.metadata, lid.metadata
    Hp = bm["crease_to_crease"]["H"]
    z = Hp + T / 2  # lid base mid-plane: on the body's wall tops, half a caliper up
    place = [1.0, 0.0, 0.0, cxb - cxl, 0.0, -1.0, 0.0, cyb + cyl, 0.0, 0.0, -1.0, z,
             0.0, 0.0, 0.0, 1.0]
    # The lid's base rests on the body walls' top edges: the walls end at
    # Hp (crease height) and the lid base's underside is at z - T/2.

    meta = {
        "style": STYLE,
        "name": NAME,
        "units": "mm",
        "viewed_from": "inside",
        "erection": "M/A",
        "inside": {"length": L, "width": B, "height": H},
        "board_thickness": T,
        "stages": ["body", "joint", "ends"],
        "pieces": {"body": {"base": "base"},
                   "lid": {"base": "lid_base", "place": place}},
        "body": {"crease_to_crease": {"length": bm["crease_to_crease"]["B"],
                                      "width": bm["crease_to_crease"]["A"],
                                      "height": Hp}},
        "lid": {"inside": {"length": Ll, "width": Bl, "height": h}, "clearance": cl,
                "crease_to_crease": {"length": lm["crease_to_crease"]["A"],
                                     "width": lm["crease_to_crease"]["B"],
                                     "height": lm["crease_to_crease"]["H"]}},
        "unconfirmed": ["lid_clearance", "flap_length", "lid_flap_length"],
        "params": {"lid_height": h, "lid_clearance": cl,
                   "flap_length": bm["params"]["glue_flap_length"],
                   "lid_flap_length": lm["params"]["glue_flap_length"]},
    }
    return FlatPattern(STYLE, bp + lp, be + le, meta)


SCHEMA = StyleSchema(
    code=STYLE,
    name=NAME,
    standard="FEFCO",
    length=Dimension("Length L (inside)", "Inside length of the body tray"),
    width=Dimension("Width W (inside)", "Inside width of the body tray"),
    height=Dimension("Height H (inside)", "Inside height of the body tray"),
    params=(
        Param("lid_height", "Lid height H+ (inside)",
              tooltip="Inside height of the lid", auto="H (full telescope)"),
        Param("lid_clearance", "Lid clearance",
              tooltip="Total play between body and lid on each horizontal axis",
              auto="T", unconfirmed=True),
        Param("flap_length", "Body corner flap length",
              tooltip="How far the body's corner flaps reach along the side walls",
              auto="wall height, at most L/2 - T", unconfirmed=True),
        Param("lid_flap_length", "Lid corner flap length",
              tooltip="How far the lid's corner flaps reach along its end walls",
              auto="lid wall height, at most lid width/2 - T", unconfirmed=True),
    ),
)


generate = _grain.with_flute(generate)
SCHEMA = _grain.with_flute_param(SCHEMA)
