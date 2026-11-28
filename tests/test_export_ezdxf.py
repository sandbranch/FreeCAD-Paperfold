"""Read the DXF back with ezdxf, an independent DXF library, and audit it.

Skipped when ezdxf is not installed. The repo's .venv has it:
``python3 -m venv .venv && .venv/bin/pip install ezdxf pytest``, then
``.venv/bin/python -m pytest``.
"""

import math
from collections import Counter

import pytest

from freecad.paperfold.core.export import DEFAULT_LAYERS, export, line_key

from test_export import CASES, expected_counts, pattern

ezdxf = pytest.importorskip("ezdxf")


@pytest.mark.parametrize("i", range(len(CASES)))
def test_ezdxf_reads_and_audits(i, tmp_path):
    from ezdxf import recover

    pat = pattern(i)
    path = export(pat, str(tmp_path / "x.dxf"))
    doc, auditor = recover.readfile(path)
    assert not auditor.has_errors, [str(e) for e in auditor.errors]
    assert doc.dxfversion == "AC1009"
    assert doc.units == 4  # mm
    msp = doc.modelspace()
    got = Counter((e.dxftype(), e.dxf.layer) for e in msp)
    assert got == expected_counts(pat)
    for name in set(DEFAULT_LAYERS[line_key(e)] for e in pat.edges):
        layer = doc.layers.get(name)
        assert doc.linetypes.has_entry(layer.dxf.linetype)
    for e in msp.query("ARC"):
        assert e.dxf.radius > 0
    # total drawn length matches the pattern (arcs included)
    total = 0.0
    for e in msp:
        if e.dxftype() == "LINE":
            total += math.dist(e.dxf.start, e.dxf.end)
        else:
            sweep = (e.dxf.end_angle - e.dxf.start_angle) % 360
            total += math.radians(sweep) * e.dxf.radius
    assert total == pytest.approx(sum(e.length for e in pat.edges), rel=1e-9)
