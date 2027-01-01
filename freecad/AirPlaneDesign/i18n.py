"""Translation of the texts the user reads (see ``docs/I18N_PLAN.md``).

The source language of the code is English. ``translate(context, text)`` returns the text in
the language of FreeCAD when a Qt catalog (``translations/AirPlaneDesign_<lang>.qm``) is loaded,
and the English text otherwise: without Qt (the pure Python ``core`` modules, ``pytest``) or
without a catalog for the language.

Rules for the code that uses it:

* one **context** per dialog or module (``"WingWizard"``, ``"RibEditor"``...);
* the whole sentence is translated, never a piece of it; a variable part is a placeholder
  (``translate("X", "%s is not a number") % value``): the code formats **after** translating;
* a text kept in a module-level table is marked with ``QT_TRANSLATE_NOOP`` there and passed to
  ``translate`` where it is shown (so the dialog follows the language each time it opens);
* what is stored in a document (property names, enumeration values) is never translated: show
  ``translate`` of the value, keep the value as data.

``scripts/i18n/update_translations.py`` finds these calls (the names must stay ``translate`` and
``QT_TRANSLATE_NOOP``) and keeps the ``.ts`` catalogs up to date.
"""

__title__ = "AirPlaneDesign - translation"

import os

try:  # no Qt: the text is returned as it is
    from PySide import QtCore
except ImportError:  # pragma: no cover - depends on the installation
    try:
        from PySide6 import QtCore
    except ImportError:
        QtCore = None


SOURCE_ONLY_ENV = "AIRPLANEDESIGN_SOURCE_LANG"


def use_source_language(on=True):
    """Show the English source texts whatever the language of FreeCAD. For the tests, which compare
    texts, so that they give the same result on a machine where FreeCAD runs in French. It is an
    environment variable, read at each call, so that it survives the reloading of the modules."""
    if on:
        os.environ[SOURCE_ONLY_ENV] = "1"
    else:
        os.environ.pop(SOURCE_ONLY_ENV, None)


def QT_TRANSLATE_NOOP(context, text):
    """Mark ``text`` for extraction in a table; it is translated where it is shown."""
    return text


def translate(context, text, disambiguation=None, n=-1):
    """``text`` in the current language (English when there is no translation).

    ``n`` is the count for a text with ``%n`` (plural forms)."""
    if os.environ.get(SOURCE_ONLY_ENV) or QtCore is None or QtCore.QCoreApplication.instance() is None:
        return text.replace("%n", str(n)) if n >= 0 else text
    return QtCore.QCoreApplication.translate(context, text, disambiguation, n)
