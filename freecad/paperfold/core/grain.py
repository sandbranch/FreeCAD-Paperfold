"""Board direction on the blank: ECMA fibre (machine) direction, FEFCO flute
direction.

ECMA marks the fibre direction with an MD / CD symbol (ECMA code p. 6),
FEFCO the flute direction with its FD indicator (FEFCO code p. 5,
"Flute direction"). Neither code says which way it should run for a given
style; FEFCO only fixes how sheet sizes are quoted ("1st dimension = along
the glue lines, 2nd dimension = across the glue lines", p. 6). So the
direction is an input: ``"vertical"`` (along y as drawn), ``"horizontal"``
(along x) or ``"unspecified"`` (the default; nothing is drawn).

A pattern carries it as ``metadata["grain"] = {"axis": "x" | "y",
"kind": "MD" | "FD", "label": ...}`` (or ``None``); the exporters and the
FreeCAD Grain sketch draw it as a double-headed arrow
(:func:`export.grain_arrow`).
"""

from __future__ import annotations

from .messages import error

import functools
import inspect
from dataclasses import replace

from .params import Param, StyleSchema

CHOICES = ("unspecified", "vertical", "horizontal")
LABELS = {"MD": "fibre (machine) direction", "FD": "flute direction"}


def grain_meta(value: str, kind: str) -> dict | None:
    if value not in CHOICES:
        raise error("grain direction must be one of {choices}, got {value}", choices=CHOICES,
                    value=repr(value))
    if value == "unspecified":
        return None
    return {"axis": "y" if value == "vertical" else "x", "kind": kind,
            "label": LABELS[kind]}


FLUTE_PARAM = Param(
    "flute_direction", "Flute direction (FD)", kind="choice", default="unspecified",
    choices=CHOICES,
    tooltip="Direction of the flutes on the blank as drawn: vertical runs along "
            "the drawing's y axis. FEFCO gives the FD symbol, not a rule")


def with_flute(generate):
    """Give a FEFCO generator a ``flute_direction`` keyword that sets
    ``metadata["grain"]`` (kind FD) and ``params["flute_direction"]``."""
    sig = inspect.signature(generate)

    @functools.wraps(generate)
    def wrapped(*args, flute_direction: str = "unspecified", **kwargs):
        meta = grain_meta(flute_direction, "FD")
        pat = generate(*args, **kwargs)
        pat.metadata["grain"] = meta
        pat.metadata.setdefault("params", {})["flute_direction"] = flute_direction
        return pat

    params = list(sig.parameters.values())
    params.append(inspect.Parameter("flute_direction", inspect.Parameter.KEYWORD_ONLY,
                                    default="unspecified", annotation=str))
    wrapped.__signature__ = sig.replace(parameters=params)
    return wrapped


def with_flute_param(schema: StyleSchema) -> StyleSchema:
    if any(p.name == FLUTE_PARAM.name for p in schema.params):
        return schema
    return replace(schema, params=schema.params + (FLUTE_PARAM,))
