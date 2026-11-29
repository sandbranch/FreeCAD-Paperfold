"""The declared parameter schemas must match the generators exactly."""

import json

import pytest

from freecad.paperfold.core import SCHEMAS, STYLES, FlatPattern, get_schema
from freecad.paperfold.core.params import check_schema, signature_params

class _Dims(dict):
    """Test dimensions per style: FEFCO cases in mm of corrugated, ECMA
    cartons in mm of paperboard."""

    def __missing__(self, code):
        if code.startswith("ECMA B"):  # trays
            return (200, 150, 50, 0.5)
        return (60, 30, 120, 0.5) if code.startswith("ECMA") else (300, 200, 150, 4)


DIMS = _Dims()


def test_every_style_has_a_schema():
    assert set(SCHEMAS) == set(STYLES)


@pytest.mark.parametrize("code", sorted(STYLES))
def test_schema_matches_signature(code):
    assert check_schema(SCHEMAS[code], STYLES[code]) == []


@pytest.mark.parametrize("code", sorted(STYLES))
def test_schema_labels_and_tooltips(code):
    s = SCHEMAS[code]
    assert s.code == code
    for d in (s.length, s.width, s.height, s.board_thickness):
        assert d.label
    names = set()
    for p in s.params:
        assert p.label and p.tooltip, p.name
        assert p.prop_name not in names
        names.add(p.prop_name)
        if p.is_auto:
            assert p.auto, f"{p.name} is auto but does not say how"


@pytest.mark.parametrize("code", sorted(STYLES))
def test_metadata_params_report_every_argument_resolved(code):
    pat = STYLES[code](*DIMS[code])
    resolved = pat.metadata["params"]
    assert set(resolved) == set(signature_params(STYLES[code]))
    assert all(v is not None for v in resolved.values())
    # feeding the resolved values back gives the same blank
    again = STYLES[code](*DIMS[code], **resolved)
    assert again.to_dict()["edges"] == pat.to_dict()["edges"]


def test_ecma_dimensions_mode_is_a_main_param():
    s = get_schema("A20.20.03.01")
    assert [p.name for p in s.main_params] == ["dimensions"]
    assert get_schema("0201").main_params == ()


@pytest.mark.parametrize("code", sorted(STYLES))
def test_from_dict_round_trip(code):
    pat = STYLES[code](*DIMS[code])
    data = json.loads(json.dumps(pat.to_dict()))
    back = FlatPattern.from_dict(data)
    assert back.to_dict() == data
    assert back.edges == pat.edges
    assert abs(back.outline_area() - pat.outline_area()) < 1e-9


def test_shared_option_names_share_a_kind():
    """The FreeCAD Box keeps one property per option name across styles,
    so two styles using the same name must agree on its type."""
    kinds = {}
    for schema in SCHEMAS.values():
        for p in schema.params:
            k = kinds.setdefault(p.prop_name, p.kind)
            assert k == p.kind, (p.prop_name, k, p.kind)
