"""Declared parameter schemas for style generators.

Each style module declares a :class:`StyleSchema` next to its ``generate``
function: labels and tooltips for the four main dimensions, and one
:class:`Param` per optional keyword argument. User interfaces (the FreeCAD
task panel, the parametric Box feature, a future CLI) build their fields
from it instead of guessing from the function signature, so labels, units
and tooltips read well. ``tests/test_params.py`` checks every schema
against its generator's real signature, so the two cannot drift apart.
"""

from __future__ import annotations

import inspect
from dataclasses import dataclass, field
from typing import Any, Callable


#: FEFCO Code editions a style can take its drawing from (``edition``
#: parameter of the styles whose drawing changed between them): the 12th
#: edition (2022) and the 11th (2007).
FEFCO_EDITIONS = ("2022", "2007")

#: Property editor names of options whose label differs between the
#: styles that share them. FreeCAD's property editor shows one name per
#: property name (``LockTabCount`` -> "Lock Tab Count", translated in
#: context ``App::Property``; checked in FreeCAD 1.1.4
#: ``Gui/propertyeditor/PropertyItem.cpp``, ``setPropertyName``), with no
#: per-object variant, so a shared property gets this neutral label (and
#: its translation) there. The task panel and the tooltips, which are per
#: object, keep each style's own wording. ``tests/test_i18n.py`` checks
#: every shared option with differing labels is listed.
SHARED_LABELS = {
    "ear_length": "Ear length",
    "flap_length": "Flap length",
    "height_allowance": "Height allowance",
    "inner_flap_length": "Inner flap length",
    "length_allowance": "Length allowance",
    "lid_flap_length": "Lid flap length",
    "lid_height": "Lid height",
    "lock_tab_count": "Lock tab count",
    "width_allowance": "Width allowance",
}


@dataclass(frozen=True)
class Param:
    """One optional keyword argument of a style generator.

    kind
        ``"length"`` (mm), ``"int"`` or ``"choice"``.
    default
        The generator's default. ``None`` means the generator derives the
        value from other inputs ("auto"); ``auto`` then says how.
    main
        Show with the main dimensions rather than in the advanced section
        (used for the dimensions mode).
    unconfirmed
        The default is not backed by a published source (see README).
    """

    name: str
    label: str
    kind: str = "length"
    default: Any = None
    tooltip: str = ""
    auto: str = ""
    choices: tuple[str, ...] = ()
    minimum: float | None = 0.0
    main: bool = False
    unconfirmed: bool = False

    def __post_init__(self) -> None:
        if self.kind not in ("length", "int", "choice"):
            raise ValueError(f"{self.name}: unknown kind {self.kind!r}")
        if self.kind == "choice" and self.default not in self.choices:
            raise ValueError(f"{self.name}: default not among choices")

    @property
    def is_auto(self) -> bool:
        return self.default is None

    @property
    def prop_name(self) -> str:
        """CamelCase name, used for FreeCAD properties (``glue_flap_width``
        becomes ``GlueFlapWidth``)."""
        return "".join(w.capitalize() for w in self.name.split("_"))


@dataclass(frozen=True)
class Dimension:
    label: str
    tooltip: str = ""


@dataclass(frozen=True)
class StyleSchema:
    code: str
    name: str
    standard: str  # "FEFCO" or "ECMA"
    length: Dimension
    width: Dimension
    height: Dimension
    board_thickness: Dimension = Dimension(
        "Board thickness T", "Board caliper in mm")
    params: tuple[Param, ...] = field(default_factory=tuple)

    def param(self, name: str) -> Param:
        for p in self.params:
            if p.name == name:
                return p
        raise KeyError(name)

    @property
    def main_params(self) -> tuple[Param, ...]:
        return tuple(p for p in self.params if p.main)

    @property
    def advanced_params(self) -> tuple[Param, ...]:
        return tuple(p for p in self.params if not p.main)

    def defaults(self) -> dict[str, Any]:
        """Explicit defaults only (auto parameters are left out)."""
        return {p.name: p.default for p in self.params if not p.is_auto}


def signature_params(generate: Callable) -> dict[str, Any]:
    """Keyword-only parameters of a generator and their defaults."""
    sig = inspect.signature(generate)
    return {
        n: p.default
        for n, p in sig.parameters.items()
        if p.kind is inspect.Parameter.KEYWORD_ONLY
    }


def check_schema(schema: StyleSchema, generate: Callable) -> list[str]:
    """Differences between a schema and its generator's signature."""
    problems = []
    sig = signature_params(generate)
    names = [p.name for p in schema.params]
    for n in sig:
        if n not in names:
            problems.append(f"{n} missing from schema")
    for p in schema.params:
        if p.name not in sig:
            problems.append(f"{p.name} not a generator argument")
        elif sig[p.name] != p.default:
            problems.append(f"{p.name}: schema default {p.default!r}, "
                            f"generator {sig[p.name]!r}")
    return problems
