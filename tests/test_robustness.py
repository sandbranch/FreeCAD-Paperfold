"""Every style over a wide range of L / W / H / T: either a clear Msg
rejection or valid geometry that folds cleanly (see tests/robustness.py),
plus the fixes the sweep led to."""

import os
import random
import sys

import pytest
from pytest import approx

from freecad.paperfold.core import STYLES, fold, get_style
from freecad.paperfold.core.legacy import legacy_updates
from freecad.paperfold.core.messages import Msg

sys.path.insert(0, os.path.dirname(__file__))
import robustness as R  # noqa: E402

CASES = 40  # per style; tests/robustness.py --cases N for longer runs


@pytest.mark.parametrize("code", sorted(STYLES))
def test_seeded_sweep(code):
    rng = random.Random(f"paperfold-{code}")
    seen = {"ok": 0, "rejected": 0, "bad": []}
    for _ in range(CASES):
        dims = R.sample(rng, code)
        status, probs = R.run_case(code, *dims)
        if status == "bad":
            seen["bad"].append((dims, probs))
        else:
            seen[status] += 1
    assert not seen["bad"], seen["bad"][:3]
    assert seen["ok"] > 0  # the sample reaches valid boxes too


def test_hypothesis_search():
    hyp = pytest.importorskip("hypothesis")
    st = pytest.importorskip("hypothesis.strategies")
    codes = sorted(STYLES)
    dim = st.floats(min_value=1.0, max_value=5000.0, allow_nan=False)

    @hyp.settings(max_examples=300, deadline=None, derandomize=True,
                  suppress_health_check=list(hyp.HealthCheck))
    @hyp.given(st.sampled_from(codes), dim, dim, dim,
               st.floats(min_value=0.05, max_value=15.0, allow_nan=False))
    def check(code, L, W, H, T):
        status, probs = R.run_case(code, L, W, H, T)
        assert status != "bad", (code, L, W, H, T, probs)

    check()


def test_checker_finds_bad_geometry():
    """Negative controls for the checker itself."""
    p = get_style("0201")(300, 200, 150, 4)
    assert R.geometry_problems(p) == []
    q = get_style("0201")(300, 200, 150, 4)
    flap = q.panel("length_1_top")
    a, b, c, d = flap.polygon
    flap.polygon[:] = [a, b, d, (c[0] + 100, c[1])]  # a lopsided bow tie
    assert any("not a simple polygon" in m for m in R.geometry_problems(q))
    q = get_style("0201")(300, 200, 150, 4)
    q.panels.append(q.panel("length_1"))  # a panel twice: areas no longer add up
    assert any("add up" in m for m in R.geometry_problems(q))
    q = get_style("0201")(300, 200, 150, 4)
    e = q.edges[-1]
    q.edges.append(type(e)(e.start, e.start, e.line_type, role=e.role))
    assert any("zero-length" in m for m in R.geometry_problems(q))


@pytest.mark.parametrize("code", ["0200", "0201", "0216", "0320", "0711"])
def test_width_over_length_is_a_clear_error(code):
    with pytest.raises(ValueError) as exc:
        get_style(code)(200, 300, 150, 4)
    assert isinstance(exc.value.args[0], Msg) and "longer side" in exc.value.args[0]
    get_style(code)(300, 300, 150, 4)  # a square opening is fine


def test_0203_near_square_and_wide():
    g = get_style("0203")
    p = g(300, 296, 150, 4)
    assert p.metadata["params"]["inner_flap_length"] == approx(304 - 8)
    assert fold.is_ok(fold.check(p))
    with pytest.raises(ValueError):
        g(300, 310, 150, 4)


def test_joint_gap_follows_thick_boards():
    for T, gap in ((3, 3.0), (4, 3.0), (7, 5.25), (10, 7.5)):
        p = get_style("0201")(300, 200, 150, T)
        assert p.metadata["params"]["joint_gap"] == approx(gap)
        assert fold.is_ok(fold.check(p))
    assert get_style("0201")(300, 200, 150, 7, joint_gap=6).metadata["params"]["joint_gap"] == 6


def test_glue_tab_wider_than_its_panel_is_rejected():
    with pytest.raises(ValueError):
        get_style("0201")(300, 30, 150, 4)  # 32 mm tab on a 31 mm panel
    assert fold.is_ok(fold.check(get_style("0201")(300, 30, 150, 4, glue_flap_width=20)))


def test_legacy_format_4():
    old = {"PaperFoldFormat": 3, "BoardThickness": 7.0, "Length": 300.0, "Width": 200.0,
           "Height": 150.0, "JointGap": 3.0, "JointGapAuto": True}
    for st in ("FEFCO 0200", "FEFCO 0201", "FEFCO 0711"):
        assert legacy_updates(st, old)["JointGapAuto"] is False
    near = dict(old, BoardThickness=4.0, Width=296.0, FlapLengthAuto=True)
    up = legacy_updates("FEFCO 0203", near)
    assert up["InnerFlapLengthAuto"] is False and up["InnerFlapLength"] == approx(300.0)
    assert "InnerFlapLength" not in legacy_updates("FEFCO 0203", dict(near, Width=200.0))
    assert "JointGapAuto" not in legacy_updates("FEFCO 0201", dict(old, PaperFoldFormat=4))
