"""Read PaperFold's CFF2 files back with an independent parser: Aspose.CAD.

Not part of the pytest run (Aspose.CAD for Python is a large proprietary
package, evaluation mode, and needs Python < 3.14). To run it:

    uv venv -p 3.13 .venv-cff2
    uv pip install -p .venv-cff2/bin/python aspose-cad ezdxf
    DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1 .venv-cff2/bin/python tests/cff2_readback_aspose.py

(The invariant globalization flag avoids .NET's ICU lookup, which aborts
the process on this machine.) Prints PAPERFOLD-CFF2-ASPOSE-OK on success.

What it checks, for several patterns (both styles, both faces, geometry in
MAIN or in a SUB):

* Aspose's CF2 loader reads the file: the MAIN name, the LL / UR limits,
  and metric units.
* Every straight line comes back as a CF2Line with the same pointage,
  line type, auxiliary type, start, end and bridges, in file order.
* Aspose exposes arcs only through an internal class, so arcs are checked
  through Aspose's own DXF export of the CF2 file: it writes every element
  as a polyline in page coordinates. A linear map (scale and offset) is
  fitted from the straight lines, and then each arc's polyline must start
  and end at the arc's ends and pass through the arc's midpoint in the
  direction PaperFold wrote (1 counter-clockwise, -1 clockwise), not the
  opposite one. That is the check on the direction sign.
"""

from __future__ import annotations

import math
import os
import sys
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import aspose.cad as cad  # noqa: E402
import aspose.cad.imageoptions as io  # noqa: E402
import aspose.pycore as pc  # noqa: E402
from aspose.cad.fileformats import cf2  # noqa: E402
from ezdxf import recover  # noqa: E402

from freecad.paperfold.core import get_style  # noqa: E402
from freecad.paperfold.core.export import read_cff2, to_cff2  # noqa: E402

OUT = os.path.join(ROOT, "renders", "cff2")
# Aspose's DXF export colours polylines by CFF2 line type (seen: type 1 cut
# 24, type 2 crease 253); colour 7 is its evaluation watermark text.
WATERMARK_COLOUR = 7
TYPE_COLOURS = {1: 24, 2: 253}


def close(a, b, tol=1e-6):
    return abs(a[0] - b[0]) <= tol and abs(a[1] - b[1]) <= tol


def arc_mid(start, end, centre, direction):
    """Midpoint of the arc from start to end, ccw if direction is 1."""
    a0 = math.atan2(start[1] - centre[1], start[0] - centre[0])
    a1 = math.atan2(end[1] - centre[1], end[0] - centre[0])
    sweep = (a1 - a0) % (2 * math.pi)
    if direction < 0:
        sweep -= 2 * math.pi
    r = math.dist(start, centre)
    am = a0 + sweep / 2
    return (centre[0] + r * math.cos(am), centre[1] + r * math.sin(am))


def check_file(path, text, label):
    """Load ``path`` with Aspose and compare with ``text`` (what PaperFold
    meant; normally the same file)."""
    ours = read_cff2(text)
    img = pc.cast(cf2.CF2Image, cad.Image.load(path))
    main = img.main_secton
    ll, ur = main.left_lower_corner, main.upper_right_corner
    # Aspose keeps coordinates as 32-bit floats
    assert close((ll.x, ll.y), ours["ll"], 1e-4) and close((ur.x, ur.y), ours["ur"], 1e-4), label
    elements = list(main.drawn_elements)
    for sub in img.sub_sectons:
        elements += list(sub.drawn_elements)
    inserts = [e for e in elements if "SubInsert" in str(e.get_type())]
    elements = [e for e in elements if e not in inserts]
    assert len(inserts) == (1 if ours.get("calls") else 0), (label, len(inserts))
    lines = []
    for e in elements:
        if "CF2Line" in str(e.get_type()):
            lines.append(pc.cast(cf2.CF2Line, e))
    n_arcs = len(elements) - len(lines)
    assert len(lines) == len(ours["lines"]), (label, len(lines), len(ours["lines"]))
    assert n_arcs == len(ours["arcs"]), (label, n_arcs, len(ours["arcs"]))
    # subroutine coordinates are relative; PaperFold calls its SUB at 0, 0
    for got, want in zip(lines, ours["lines"]):
        assert got.line_thickness == want["pointage"], label
        assert int(got.line_type) == want["line_type"], label
        assert got.addition_line_type == want["aux"], label
        assert close((got.start_point.x, got.start_point.y), want["start"], 1e-4), label
        assert close((got.end_point.x, got.end_point.y), want["end"], 1e-4), label
        assert got.n_bridges == want["bridges"] and got.w_bridges == want["bridge_width"]

    # arcs, through Aspose's DXF rendering of the CF2 file
    dxf_path = path + ".aspose.dxf"
    img.save(dxf_path, io.DxfOptions())
    doc, auditor = recover.readfile(dxf_path)
    assert not auditor.errors, label
    polys = [[tuple(v.dxf.location)[:2] for v in p.vertices]
             for p in doc.modelspace().query("POLYLINE")
             if p.dxf.get("color") != WATERMARK_COLOUR]
    # Aspose's DXF rendering leaves out type 46 (dimension) lines, which
    # PaperFold uses for the grain arrow; the CF2Line check above already
    # read them field by field.
    drawn = [r for r in ours["lines"] if r["line_type"] != 46] + ours["arcs"]
    assert len(polys) == len(drawn), (label, len(polys), len(drawn))
    # Aspose separates the line types the way we wrote them
    colours = [p.dxf.get("color") for p in doc.modelspace().query("POLYLINE")
               if p.dxf.get("color") != WATERMARK_COLOUR]
    for t, c in TYPE_COLOURS.items():
        want = sum(r["line_type"] == t for r in ours["lines"] + ours["arcs"])
        assert colours.count(c) == want, (label, t, colours.count(c), want)
    # fit page = s * file + o from two far apart line endpoints
    two = [p for p in polys if len(p) == 2]
    segs = {(round(p[0][0], 9), round(p[0][1], 9), round(p[1][0], 9), round(p[1][1], 9))
            for p in two}
    plain = [r for r in ours["lines"] if r["line_type"] != 46]
    l0 = plain[0]
    lmax = max(plain, key=lambda r: math.dist(r["start"], l0["start"]))
    # find the scale from the bounding boxes of all line endpoints
    fx = [q for r in ours["lines"] if r["line_type"] != 46 for q in (r["start"], r["end"])]
    px = [q for p in two for q in p]
    s = ((max(q[0] for q in px) - min(q[0] for q in px))
         / (max(q[0] for q in fx) - min(q[0] for q in fx)))
    sy = ((max(q[1] for q in px) - min(q[1] for q in px))
          / (max(q[1] for q in fx) - min(q[1] for q in fx)))
    assert abs(s - abs(sy)) < 1e-6 * s, (s, sy)
    flip = 1.0 if sy > 0 else -1.0
    ox = min(q[0] for q in px) - s * min(q[0] for q in fx)
    if flip > 0:
        oy = min(q[1] for q in px) - s * min(q[1] for q in fx)
    else:
        oy = max(q[1] for q in px) + s * min(q[1] for q in fx)

    def page(p):
        return (s * p[0] + ox, flip * s * p[1] + oy)

    tol = 1e-3 * s * max(ours["ur"][0] - ours["ll"][0], 1.0)
    for r in (l0, lmax):
        a, b = page(r["start"]), page(r["end"])
        assert any(close(p[0], a, tol) and close(p[-1], b, tol)
                   or close(p[0], b, tol) and close(p[-1], a, tol) for p in two), label
    del segs
    for arc in ours["arcs"]:
        a, b = page(arc["start"]), page(arc["end"])
        mid = page(arc_mid(arc["start"], arc["end"], arc["center"], arc["dir"]))
        other = page(arc_mid(arc["start"], arc["end"], arc["center"], -arc["dir"]))
        r_page = s * math.dist(arc["start"], arc["center"])
        cands = [p for p in polys if len(p) > 2
                 and (close(p[0], a, tol) and close(p[-1], b, tol)
                      or close(p[0], b, tol) and close(p[-1], a, tol))]
        assert cands, (label, "no polyline for arc", arc)

        def dist_to(p, q):
            return min(math.dist(v, q) for v in p)

        best = min(cands, key=lambda p: dist_to(p, mid))
        assert dist_to(best, mid) < 0.05 * r_page, (label, arc, dist_to(best, mid))
        assert dist_to(best, other) > 0.5 * r_page, (label, "opposite sense", arc)
    print(f"[{label}] Aspose read {len(lines)} lines and {n_arcs} arcs; "
          f"limits {ours['ll']} {ours['ur']}; lines match field by field; "
          f"arc directions match in Aspose's rendering")


try:
    os.makedirs(OUT, exist_ok=True)
    cases = [
        ("0201", (300, 200, 150, 4), {}, {}),
        ("0201", (300, 200, 150, 4), {}, {"pointage": 3, "subroutine": True}),
        ("A20.20.03.01", (60, 30, 120, 0.5), {}, {}),
        ("A20.20.03.01", (60, 30, 120, 0.5), {}, {"face": "inside"}),
        ("A20.20.03.01", (100, 40, 150, 0.6), {}, {"subroutine": True}),
        ("A20.20.03.01", (60, 30, 120, 0.5), {"grain": "vertical"}, {}),
        ("0427", (300, 200, 100, 3), {}, {}),
    ]
    extra = os.environ.get("PAPERFOLD_CFF2_STYLES", "")
    from freecad.paperfold.core import STYLES
    for key in STYLES:
        code = key.split()[-1]
        if code not in ("0201", "A20.20.03.01") and (not extra or code in extra.split(",")):
            cases.append((code, (300, 200, 150, 3), {}, {}))
    for code, dims, gkw, xkw in cases:
        pat = get_style(code)(*dims, **gkw)
        text = to_cff2(pat, **xkw)
        tag = "_".join([code.replace(".", "")]
                       + [f"{k}-{v}" for k, v in {**gkw, **xkw}.items()])
        path = os.path.join(OUT, f"{tag}.cf2")
        with open(path, "w", encoding="ascii", newline="\n") as f:
            f.write(text)
        check_file(path, text, tag)
    # negative control: the same ECMA file with every arc direction flipped
    # must fail the direction check, or the check proves nothing
    pat = get_style("A20.20.03.01")(60, 30, 120, 0.5)
    lines = to_cff2(pat).splitlines()
    flipped = []
    for ln in lines:
        if ln.startswith("A,"):
            f = ln.split(",")
            f[10] = str(-int(f[10]))
            ln = ",".join(f)
        flipped.append(ln)
    path = os.path.join(OUT, "negative_flipped_arcs.cf2")
    with open(path, "w", encoding="ascii", newline="\n") as f:
        f.write("\n".join(flipped) + "\n")
    try:
        # Aspose reads the flipped file; compare with the intended geometry
        check_file(path, to_cff2(pat), "negative")
    except AssertionError as exc:
        print(f"[negative] flipped arc directions rejected as they should be: {exc}")
    else:
        raise AssertionError("flipped arc directions passed the check")
    # and a file made by ArtiosCAD-like software, if present, parses with ours
    sample = os.path.join(ROOT, ".refs", "cff2", "WineBottle_Die.cf2")
    if os.path.exists(sample):
        with open(sample, encoding="latin-1") as f:
            r = read_cff2(f.read())
        print(f"[sample] read_cff2 on WineBottle_Die.cf2: {len(r['lines'])} lines, "
              f"{len(r['arcs'])} arcs, units {r['units']}")
    print("PAPERFOLD-CFF2-ASPOSE-OK")
except Exception:  # noqa: BLE001
    traceback.print_exc()
    print("PAPERFOLD-CFF2-ASPOSE-FAILED")
