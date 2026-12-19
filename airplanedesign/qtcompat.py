"""Small Qt compatibility helpers (PySide2 / PySide6), free of any FreeCAD import."""


def standard_buttons(*names):
    """The ``getStandardButtons()`` value of a FreeCAD task panel: the named
    ``QDialogButtonBox`` buttons (``"Ok"``, ``"Cancel"``...) as an ``int``.

    ``int(QDialogButtonBox.Ok)`` works with PySide2 but raises ``TypeError`` with
    PySide6 (enums are not integers there): their ``.value`` is used instead."""
    try:
        from PySide6 import QtWidgets
    except ImportError:
        from PySide import QtWidgets
    box = QtWidgets.QDialogButtonBox
    total = 0
    for name in names:
        button = getattr(box, name)
        total |= int(getattr(button, "value", button))
    return total
