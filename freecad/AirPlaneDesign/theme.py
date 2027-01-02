"""Colours that follow the theme actually on screen (roadmap 8.1.5, fix).

FreeCAD paints its dark themes with a style sheet, not with the Qt palette: the palette of the application stays white-on-black-text
(``Window`` white, ``WindowText`` black) while every widget the style sheet knows is dark with light text. A drawing made with
``palette().color(WindowText)`` is therefore black on a dark background, and a widget that fills itself with ``palette().window()``
(what ``QScrollArea.setWidget`` makes its widget do) is white, with the style sheet's light text on it: invisible.

``background(widget)`` reads the colour the widget really shows (a pixel of its own rendering, which includes the style sheet);
``foreground(widget)`` is a colour that reads on it. Both fall back to the palette when the widget cannot be drawn yet (not shown)."""

from PySide import QtCore, QtGui

LIGHT = QtGui.QColor("#e6e6e6")
DARK = QtGui.QColor("#202020")


def background(widget):
    """The colour ``widget`` shows at its top left corner (what the style sheet and the palette make of it); the palette's Window when it
    cannot be rendered."""
    try:
        if widget.width() > 8 and widget.height() > 8:
            colour = widget.grab(QtCore.QRect(2, 2, 3, 3)).toImage().pixelColor(1, 1)
            if colour.isValid() and colour.alpha() > 0:
                return colour
    except Exception:  # noqa: BLE001 - never worth an error  # nosec B110
        pass
    return widget.palette().color(QtGui.QPalette.Window)


def foreground(widget):
    """A colour that reads on what ``widget`` shows: light on a dark background, dark on a light one."""
    return LIGHT if background(widget).lightness() < 128 else DARK
