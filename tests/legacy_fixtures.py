"""Read the Boxes of the backward compatibility fixtures (tests/data/
legacy_<commit>.FCStd, saved by older PaperFold versions) without FreeCAD,
and turn their saved properties into generator inputs the way the current
FreeCAD Box does on reopening (fc.feature: sync_options, legacy_updates,
read_kwargs)."""

from __future__ import annotations

import glob
import json
import os
import xml.etree.ElementTree as ET
import zipfile

from freecad.paperfold.core import get_schema
from freecad.paperfold.core.legacy import legacy_updates

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
FIXTURES = sorted(glob.glob(os.path.join(DATA, "legacy_*.FCStd")))


def _value(prop: ET.Element):
    typ = prop.get("type")
    if typ == "App::PropertyEnumeration":
        i = int(prop.find("Integer").get("value"))
        items = [e.get("value") for e in prop.iter("Enum")]
        return items[i] if 0 <= i < len(items) else None
    if typ == "App::PropertyBool":
        return prop.find("Bool").get("value") == "true"
    if typ == "App::PropertyInteger":
        return int(prop.find("Integer").get("value"))
    if typ in ("App::PropertyLength", "App::PropertyDistance", "App::PropertyFloat"):
        return float(prop.find("Float").get("value"))
    if typ == "App::PropertyString":
        return prop.find("String").get("value")
    return None


def read_boxes(path: str) -> list[dict]:
    """Every PaperFold Box in a document: ``{"label", "props"}``, props
    mapping property name to plain value (PatternJSON parsed)."""
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read("Document.xml"))
    boxes = []
    for obj in root.find("ObjectData").findall("Object"):
        props = {}
        for prop in obj.find("Properties").findall("Property"):
            props[prop.get("name")] = _value(prop)
        if "PatternJSON" in props and "Style" in props:
            props["PatternJSON"] = json.loads(props["PatternJSON"])
            boxes.append({"label": props.get("Label", obj.get("name")), "props": props})
    return boxes


def restored_values(style: str, saved: dict) -> dict:
    """The option values a Box has after the current version restores it:
    missing properties added with their defaults (auto on, choices and
    plain numbers at the style's default), then the legacy updates."""
    schema = get_schema(style)
    values = dict(saved)
    for p in schema.params:
        if p.prop_name not in values:
            values[p.prop_name] = p.default if not p.is_auto else 0.0
        elif p.kind == "choice" and values[p.prop_name] not in p.choices:
            values[p.prop_name] = p.default  # as sync_options does
        if p.is_auto and p.prop_name + "Auto" not in values:
            values[p.prop_name + "Auto"] = True
    values.update(legacy_updates(style, saved))
    return values


def kwargs_from(style: str, values: dict) -> dict:
    """Generator keyword arguments, as fc.feature.read_kwargs makes them."""
    kw = {}
    for p in get_schema(style).params:
        if p.is_auto and values.get(p.prop_name + "Auto", True):
            continue
        v = values[p.prop_name]
        kw[p.name] = int(v) if p.kind == "int" else float(v) if p.kind == "length" else str(v)
    return kw


def dims_of(props: dict) -> tuple:
    return tuple(float(props[n]) for n in ("Length", "Width", "Height", "BoardThickness"))


def edge_key(e: dict, nd: int = 6) -> tuple:
    """An edge as geometry and line class, independent of direction."""
    a = tuple(round(c, nd) + 0.0 for c in e["start"])
    b = tuple(round(c, nd) + 0.0 for c in e["end"])
    cw = bool(e.get("clockwise"))
    if b < a:
        a, b = b, a
        cw = not cw if e.get("center") is not None else cw
    center = None if e.get("center") is None else tuple(round(c, nd) + 0.0 for c in e["center"])
    return (e["line_type"], a, b, center, cw if center is not None else None,
            e.get("fold"), e.get("angle"))


def edge_set(pattern: dict) -> list:
    return sorted(edge_key(e) for e in pattern["edges"])
