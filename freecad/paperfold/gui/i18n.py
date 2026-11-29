"""Translation helpers for the workbench (Qt .ts/.qm, FreeCAD's addon
convention: see the Addon Academy "Translations (i18n)" guide).

Contexts:

``"PaperFold"``
    the workbench's own panels, dialogs and messages;
``"PaperFoldStyle"``
    texts declared by the style schemas in ``core`` (style names, field
    labels, tooltips, auto rules, choice values). ``core`` stays free of
    FreeCAD and Qt, so these are listed for ``lupdate`` in the generated
    ``_schema_strings.py`` (``tools/gen_schema_strings.py``; a test fails
    when it is out of date) and looked up here at run time;
``"PaperFold_<Command>"``
    command menu texts and tooltips (FreeCAD looks them up with the command
    name as context);
``"PaperFoldCore"``
    the core's reports and error messages (structural check, sheet layout
    summary, generator validation). The core builds them as
    ``core.messages.Msg`` (English text that keeps its template and
    arguments); ``_core_strings.py`` lists the templates for lupdate
    (``tools/gen_core_strings.py``) and :func:`tr_core` renders them. The
    entry ``PAPERFOLD_DECIMAL_POINT`` (Qt's ``QT_LAYOUT_DIRECTION`` idiom)
    gives the language's decimal separator for numbers in those messages;
``"Workbench"``
    toolbar and menu names; ``"App::Property"`` property descriptions.

Compiled files live in ``resources/translations`` as
``PaperFold_<locale>.qm``; FreeCAD loads the one matching its language
(``sv-SE`` for Swedish).
"""

from __future__ import annotations

import os

import FreeCAD as App

TRANSLATIONS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "resources", "translations")


def QT_TRANSLATE_NOOP(context, text):  # noqa: N802 (Qt's name, lupdate keys on it)
    return text


def translate(context, text):
    """Qt lookup through FreeCAD (returns ``text`` when no translation)."""
    qt = getattr(App, "Qt", None)
    if qt is None or not text:
        return text
    return qt.translate(context, text)


def tr(text: str) -> str:
    """Workbench text, context "PaperFold", for strings built at run time
    (literals should call ``translate("PaperFold", ...)`` directly so
    lupdate sees them)."""
    return translate("PaperFold", text)


def tr_style(text: str) -> str:
    """A text declared by a style schema (context "PaperFoldStyle")."""
    return translate("PaperFoldStyle", text)


def decimal_point() -> str:
    """The current language's decimal separator (from the catalogue)."""
    d = translate("PaperFoldCore", "PAPERFOLD_DECIMAL_POINT")
    return "." if d in ("", "PAPERFOLD_DECIMAL_POINT") else d


def gui_lang():
    """FreeCAD's current language as a ``core.messages.Lang``, for text
    the core writes into files (specification sheet, export notes), so
    they match the workbench's language."""
    from ..core.messages import Lang

    code = "en"
    try:
        import FreeCADGui as Gui
        code = Gui.getLocale() if hasattr(Gui, "getLocale") else "en"
    except ImportError:
        pass
    return Lang(translate, decimal_point(), code=str(code))


def tr_core(m, schema=None) -> str:
    """A core message (``core.messages.Msg``, or a plain English string)
    in the user's language. With a style ``schema``, a parameter
    identifier passed as ``name`` (the generators' validation errors) is
    shown as that parameter's translated label."""
    from ..core.messages import render

    labels = {}
    if schema is not None:
        labels = {p.name: p.label for p in schema.params}
        labels.update(length=schema.length.label, width=schema.width.label,
                      height=schema.height.label,
                      board_thickness=schema.board_thickness.label)

    def name(n):
        return tr_style(labels[n]) if n in labels else n

    return render(m, lambda t: translate("PaperFoldCore", t), decimal_point(), name)


def report_lines(obj) -> list[str]:
    """A FoldPreview's report, translated (from ReportData when the
    document has it, else line by line from the English Report)."""
    import json

    from ..core.messages import from_data

    data = getattr(obj, "ReportData", "")
    if data:
        try:
            return [tr_core(from_data(d)) for d in json.loads(data)]
        except (ValueError, TypeError, KeyError):
            pass
    return [tr_core(s) for s in obj.Report]


def install() -> None:
    """Register the translations folder with FreeCAD and reload the
    translators for the current language."""
    import FreeCADGui as Gui

    Gui.addLanguagePath(TRANSLATIONS)
    Gui.updateLocale()
