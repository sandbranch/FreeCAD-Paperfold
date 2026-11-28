"""DXF and SVG export, checked by reading the files back.

ezdxf (if installed, e.g. in the repo's .venv) reads and audits the DXF;
without it the module's own minimal reader is used. SVG is parsed with
ElementTree and arcs are converted back from SVG endpoint form to centre
form to check they bulge the right way.
"""

import math
import xml.etree.ElementTree as ET
from collections import Counter

import pytest

from freecad.paperfold.core import Fold, LineType, get_style
from freecad.paperfold.core.export import (
    DEFAULT_LAYERS,
    as_viewed_from,
    export,
    line_key,
    read_dxf_entities,
    resolve_layers,
    to_dxf,
    to_svg,
)

CASES = [
    ("0201", (300, 200, 150, 4), {}),
    ("0201", (300, 200, 150, 4), {"joint_side": "outside"}),
    ("A20.20.03.01", (60, 30, 120, 0.5), {}),
]
SVG = "{http://www.w3.org/2000/svg}"
INK = "{http://www.inkscape.org/namespaces/inkscape}"


def pattern(i):
    code, dims, kw = CASES[i]
    return get_style(code)(*dims, **kw)


def mixed():
    """A 0201 blank with its joint crease flipped to mountain, so it has
    both valley and mountain creases (no real style does yet)."""
    import dataclasses

    pat = pattern(0)
    edges = [dataclasses.replace(e, fold=Fold.MOUNTAIN)
             if e.panels and e.panels[0] == "glue_tab" else e for e in pat.edges]
    return dataclasses.replace(pat, edges=edges)


def expected_counts(pat, layers=DEFAULT_LAYERS):
    return Counter((("ARC" if e.is_arc else "LINE"), layers[line_key(e)]) for e in pat.edges)


@pytest.mark.parametrize("i", range(len(CASES)))
def test_dxf_entities_per_layer(i):
    pat = pattern(i)
    ents = read_dxf_entities(to_dxf(pat))
    assert Counter((e["type"], e["layer"]) for e in ents) == expected_counts(pat)


def test_dxf_header_and_tables():
    text = to_dxf(pattern(2))
    assert text.endswith("  0\nEOF\n")
    assert "\nAC1009\n" in text and "$INSUNITS\n 70\n4\n" in text
    assert text.isascii()
    for name in ("CUT", "CREASE_MOUNTAIN", "DASHDOT"):
        assert f"\n{name}\n" in text
    # the ECMA blank has no valley creases, so no empty layer
    assert "CREASE_VALLEY" not in text
    assert "viewed from the outside" in text


def test_dxf_arcs_are_real_arcs_on_the_right_side():
    pat = pattern(2)
    x0, y0, _, _ = pat.bbox
    arcs = [e for e in read_dxf_entities(to_dxf(pat)) if e["type"] == "ARC"]
    src = [e for e in pat.edges if e.is_arc]
    assert len(arcs) == len(src) == 4
    for a, e in zip(arcs, src):
        cx, cy, r = a[10] + x0, a[20] + y0, a[40]
        assert abs(cx - e.center[0]) < 1e-5 and abs(cy - e.center[1]) < 1e-5
        assert abs(r - e.radius) < 1e-5
        # counter-clockwise from 50 to 51 must reproduce the edge's sweep
        sweep = math.radians((a[51] - a[50]) % 360)
        assert abs(sweep - abs(e.sweep)) < 1e-6
        mid = math.radians(a[50]) + sweep / 2
        m = (cx + r * math.cos(mid), cy + r * math.sin(mid))
        # the true midpoint of the pattern edge
        a0 = math.atan2(e.start[1] - e.center[1], e.start[0] - e.center[0])
        t = a0 + e.sweep / 2
        want = (e.center[0] + r * math.cos(t), e.center[1] + r * math.sin(t))
        assert math.dist(m, want) < 1e-5


def test_dxf_origin_blank_starts_at_zero():
    ents = read_dxf_entities(to_dxf(pattern(0)))
    xs = [v for e in ents for k, v in e.items() if k in (10, 11)]
    ys = [v for e in ents for k, v in e.items() if k in (20, 21)]
    assert min(xs) == 0 and min(ys) == 0
    ents = read_dxf_entities(to_dxf(pattern(0), origin="pattern"))
    assert min(v for e in ents for k, v in e.items() if k in (10, 11)) < 0


def test_layer_presets_and_overrides():
    pat = mixed()  # has valley and mountain creases
    simple = Counter(e["layer"] for e in read_dxf_entities(to_dxf(pat, layers="simple")))
    assert set(simple) == {"CUT", "CREASE"}
    own = to_dxf(pat, layers={"cut": "KNIFE"})
    layers = Counter(e["layer"] for e in read_dxf_entities(own))
    assert "KNIFE" in layers and "CUT" not in layers and "CREASE_VALLEY" in layers
    with pytest.raises(KeyError):
        resolve_layers({"glue": "X"})
    with pytest.raises(KeyError):
        resolve_layers("nope")
    with pytest.raises(ValueError):
        resolve_layers({"cut": "A/B"})


def test_mirroring_to_the_other_face():
    pat = mixed()
    out = as_viewed_from(pat, "outside")
    assert out.metadata["viewed_from"] == "outside"
    assert as_viewed_from(pat, "inside") is pat
    assert as_viewed_from(pat, "drawn") is pat
    for a, b in zip(pat.edges, out.edges):
        if a.line_type is LineType.CREASE:
            assert {a.fold, b.fold} == {Fold.VALLEY, Fold.MOUNTAIN}
    assert abs(abs(out.outline_area()) - abs(pat.outline_area())) < 1e-6
    assert all(p.area > 0 for p in out.panels)  # still counter-clockwise
    # arcs survive mirroring with the same shape
    ecma = pattern(2)
    m = as_viewed_from(ecma, "inside")
    assert abs(abs(m.outline_area()) - abs(ecma.outline_area())) < 1e-9
    vf = Counter(line_key(e) for e in m.edges)
    assert vf["crease_valley"] == 12 and vf["crease_mountain"] == 0
    with pytest.raises(ValueError):
        as_viewed_from(pat, "top")


def _svg_arc_center(x1, y1, rx, large, sweep, x2, y2):
    """SVG endpoint arc parameterisation to its centre (circle case)."""
    mx, my = (x1 - x2) / 2, (y1 - y2) / 2
    d2 = mx * mx + my * my
    f = math.sqrt(max(rx * rx - d2, 0) / d2)
    if large == sweep:
        f = -f
    cxp, cyp = f * my, -f * mx
    return (cxp + (x1 + x2) / 2, cyp + (y1 + y2) / 2)


def _parse_path(d):
    toks = d.replace(",", " ").split()
    cmds, i = [], 0
    while i < len(toks):
        t = toks[i]
        c, rest = t[0], t[1:]
        if c == "M" or c == "L":
            cmds.append((c, float(rest), float(toks[i + 1])))
            i += 2
        elif c == "A":
            r = float(rest)
            cmds.append(("A", r, int(toks[i + 3]), int(toks[i + 4]),
                         float(toks[i + 5]), float(toks[i + 6])))
            i += 7
        elif c == "Z":
            cmds.append(("Z",))
            i += 1
        else:
            raise AssertionError(t)
    return cmds


@pytest.mark.parametrize("i", range(len(CASES)))
def test_svg_layers_and_paths(i):
    pat = pattern(i)
    root = ET.fromstring(to_svg(pat))
    assert root.get("width").endswith("mm")
    w, h = pat.blank_size
    assert abs(float(root.get("width")[:-2]) - w) < 1e-6
    assert root.get("viewBox") == f"0 0 {root.get('width')[:-2]} {root.get('height')[:-2]}"
    layers = {g.get(INK + "label"): g for g in root.iter(SVG + "g")
              if g.get(INK + "groupmode") == "layer"}
    want = Counter(DEFAULT_LAYERS[line_key(e)] for e in pat.edges if e.line_type is not LineType.CUT)
    for name, n in want.items():
        assert len(layers[name].findall(SVG + "path")) == n
    cut = layers["CUT"].findall(SVG + "path")
    assert len(cut) == len(pat.cut_loop_edges()) == 1
    cmds = _parse_path(cut[0].get("d"))
    assert cmds[-1] == ("Z",)
    n_cut = len(pat.edges_of(LineType.CUT))
    assert len(cmds) - 2 == n_cut  # M, one per edge, Z
    assert all(g.get("fill") == "none" for g in layers.values())


def test_svg_arcs_bulge_the_right_way():
    pat = pattern(2)
    x0, _, _, y1 = pat.bbox
    root = ET.fromstring(to_svg(pat))
    cut = next(p for p in root.iter(SVG + "path") if p.get("id") == "cut-0")
    cmds = _parse_path(cut.get("d"))
    loop = pat.cut_loop_edges()[0]
    cur = (cmds[0][1], cmds[0][2])
    seen = 0
    for cmd, e in zip(cmds[1:], loop):
        if cmd[0] == "A":
            _, r, large, sweep, x, y = cmd
            cx, cy = _svg_arc_center(cur[0], cur[1], r, large, sweep, x, y)
            assert abs(cx + x0 - e.center[0]) < 1e-3
            assert abs(y1 - cy - e.center[1]) < 1e-3
            seen += 1
            cur = (x, y)
        else:
            cur = (cmd[1], cmd[2])
    assert seen == 4


def test_svg_fill_panels_and_desc():
    pat = pattern(0)
    root = ET.fromstring(to_svg(pat, fill_panels=True, margin=5))
    assert "viewed from the inside" in root.find(SVG + "desc").text
    assert len(root.findall(f".//{SVG}polygon")) == len(pat.panels)
    assert float(root.get("width")[:-2]) == pytest.approx(pat.blank_size[0] + 10)


def test_export_by_extension(tmp_path):
    pat = pattern(2)
    d = export(pat, str(tmp_path / "a.dxf"))
    s = export(pat, str(tmp_path / "a.svg"), face="inside")
    assert open(d).read() == to_dxf(pat)
    assert "viewed from the inside" in open(s).read()
    with pytest.raises(ValueError):
        export(pat, str(tmp_path / "a.pdf"))
