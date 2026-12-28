"""How a lifting surface is to be made (roadmap 8.6.4): the method (traditional build, 3D printing, hot wire), its settings, the export
folder and the names of the parts. Everything is kept on the surface (the wing object, so each surface of an aircraft has its own), in
properties added only when something is chosen; none of them touches the geometry."""

__title__ = "AirPlaneDesign - manufacturing settings"

import os
import re
import unicodedata

from airplanedesign.i18n import QT_TRANSLATE_NOOP, translate
from airplanedesign.undo import undoStep

NONE = "none"
METHODS = (NONE, "traditional", "print3d", "hotwire")
GROUP = "Manufacturing"

# method: (property, default in mm, label, what it is)
SETTINGS = {
    "traditional": (
        ("CutWidth", 0.15, QT_TRANSLATE_NOOP("ManufacturingFields", "Width of the cut (laser, mill)"), "Material the cutter removes: the outlines are moved out by half of it"),
    ),
    "print3d": (
        ("PrinterX", 220.0, QT_TRANSLATE_NOOP("ManufacturingFields", "Printer width (X)"), "Printing volume, X"),
        ("PrinterY", 220.0, QT_TRANSLATE_NOOP("ManufacturingFields", "Printer depth (Y)"), "Printing volume, Y"),
        ("PrinterZ", 250.0, QT_TRANSLATE_NOOP("ManufacturingFields", "Printer height (Z)"), "Printing volume, Z"),
        ("WallThickness", 0.8, QT_TRANSLATE_NOOP("ManufacturingFields", "Wall thickness"), "Thickness of the printed skin"),
    ),
    "hotwire": (
        ("WireKerf", 1.0, QT_TRANSLATE_NOOP("ManufacturingFields", "Width the wire melts"), "Foam the hot wire melts away: the templates make up for it"),
        ("MaxBlockLength", 1000.0, QT_TRANSLATE_NOOP("ManufacturingFields", "Longest core"), "Longest core the cutter can make, along the span"),
    ),
}


def method(wing):
    """The method chosen for ``wing``: one of ``METHODS``."""
    return str(getattr(wing, "ManufacturingMethod", NONE))


def _add(wing, kind, name, tip):
    wing.addProperty(kind, name, GROUP, tip)
    wing.setPropertyStatus(name, "Output")  # a manufacturing setting never asks for a recompute


def _addSettings(wing, chosen):
    for name, default, _label, tip in SETTINGS.get(chosen, ()):
        if name not in wing.PropertiesList:
            _add(wing, "App::PropertyLength", name, tip)
            setattr(wing, name, default)


def setMethod(wing, chosen):
    """Choose how ``wing`` is made (one undo step). The settings of a method already chosen once are kept."""
    if chosen not in METHODS:
        raise ValueError("unknown manufacturing method %s" % chosen)
    if chosen == method(wing):
        return
    with undoStep(wing.Document, translate("Manufacturing", "Manufacturing method")):
        if "ManufacturingMethod" not in wing.PropertiesList:
            _add(wing, "App::PropertyEnumeration", "ManufacturingMethod", "How this surface is made")
            wing.ManufacturingMethod = list(METHODS)
        wing.ManufacturingMethod = chosen
        _addSettings(wing, chosen)


def setExportFolder(wing, folder):
    """Where the files of ``wing`` go; empty: beside the document (one undo step)."""
    folder = folder.strip()
    if folder == str(getattr(wing, "ExportFolder", "")):
        return
    with undoStep(wing.Document, translate("Manufacturing", "Export folder")):
        if "ExportFolder" not in wing.PropertiesList:
            _add(wing, "App::PropertyString", "ExportFolder", "Folder of the manufacturing files; empty: <document>_parts beside the document")
        wing.ExportFolder = folder


def exportFolder(wing):
    """The folder of the files of ``wing`` (not created here). ``ValueError`` when none is set and the document was never saved."""
    chosen = str(getattr(wing, "ExportFolder", ""))
    if chosen:
        return chosen
    path = wing.Document.FileName
    if not path:
        raise ValueError(translate("Manufacturing", "save the document first, or choose an export folder"))
    return os.path.splitext(path)[0] + "_parts"


def _plain(text):
    ascii_ = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^A-Za-z0-9-]+", "_", ascii_).strip("_") or "part"


def partName(wing, what, number=None, panel=None):
    """The name of a part, the same for every method: ``<surface>[_P<panel>]_<what>[<number>]``, such as ``Wing_P2_rib03``."""
    name = _plain(wing.Label)
    if panel is not None:
        name += "_P%d" % panel
    name += "_" + _plain(what)
    return name if number is None else "%s%02d" % (name, number)
