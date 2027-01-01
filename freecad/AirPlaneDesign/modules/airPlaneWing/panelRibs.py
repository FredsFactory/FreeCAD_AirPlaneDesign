#################################################
#
# Airfoil creation - Aircraft
#
# Copyright (c) F. Nivoix - 2019 - V0.1
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU Lesser General Public License (LGPL)
# as published by the Free Software Foundation; either version 2 of
# the License, or (at your option) any later version.
# for detail see the LICENCE text file.
#
################################################

__title__ = "FreeCAD Airplane Design - ribs per section"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

from freecad.AirPlaneDesign.i18n import QT_TRANSLATE_NOOP, translate
from freecad.AirPlaneDesign.undo import undoStep
from .wingCommon import FreeCAD, FreeCADGui, QtCore, os, smWB_icons_path  # noqa: F401

MAX_RIBS = 200
WARN_RIBS = 50  # every rib is a document object: above this the recompute is slow


class RibsError(Exception):
    """The number of ribs cannot be applied (reason in the message)."""


def panelsOf(selection):
    """The wing panels designated by ``selection`` (objects): the selected
    panels, or all the panels of the selected wings."""
    panels = []
    for obj in selection:
        if hasattr(obj, "WingPanels"):
            panels += list(obj.WingPanels)
        elif hasattr(obj, "IntermediateRibs"):
            panels.append(obj)
    unique = []
    for panel in panels:
        if panel not in unique:
            unique.append(panel)
    return unique


def setRibsPerSection(panels, count):
    """Give each of ``panels`` ``count`` ribs between its root and tip ribs
    (the existing rib objects are reused, see WingPanel.deleteAllRib)."""
    count = int(count)
    if not 0 <= count <= MAX_RIBS:
        raise RibsError("the number of intermediate ribs must be between 0 and %d" % MAX_RIBS)
    if not panels:
        raise RibsError("select a wing or one or more wing panels")
    for panel in panels:
        if "IntermediateRibs" not in panel.PropertiesList:
            raise RibsError("%s is not a wing panel" % panel.Label)
    for panel in panels:
        if int(panel.IntermediateRibs) != count:
            panel.IntermediateRibs = count
    panels[0].Document.recompute()


def applyRibsPerSection(panels, count):
    """The work of the menu command: ``setRibsPerSection`` as ONE undo step."""
    if not panels:
        raise RibsError("select a wing or one or more wing panels")
    with undoStep(panels[0].Document, translate("UndoStep", "Ribs per section")):
        setRibsPerSection(panels, count)


class CommandRibsPerSection:
    "Menu command: number of intermediate ribs of the selected panels / wing."

    def GetResources(self):
        return {
            "Pixmap": os.path.join(smWB_icons_path, "panel.png"),
            "MenuText": QT_TRANSLATE_NOOP("airPlaneDesignRibsPerSection", "Ribs per section..."),
            "ToolTip": QT_TRANSLATE_NOOP("airPlaneDesignRibsPerSection", "Set the number of ribs between the root rib and the tip rib of the "
            "selected wing panels (or of every panel of the selected wing)"),
        }

    def IsActive(self):
        return FreeCAD.ActiveDocument is not None

    def Activated(self):
        panels = panelsOf([s.Object for s in FreeCADGui.Selection.getSelectionEx()])
        if not panels:
            FreeCAD.Console.PrintError("Ribs per section: select a wing or wing panels\n")
            return
        from PySide import QtWidgets

        current = int(panels[0].IntermediateRibs)
        count, ok = QtWidgets.QInputDialog.getInt(
            None,
            "Ribs per section",
            "Ribs between the root rib and the tip rib\n(%d panel(s): %s)"
            % (len(panels), ", ".join(p.Label for p in panels[:4]) + ("..." if len(panels) > 4 else "")),
            current, 0, MAX_RIBS,
        )
        if not ok:
            return
        if count * len(panels) > WARN_RIBS:
            FreeCAD.Console.PrintWarning(
                "Ribs per section: %d ribs to generate, the recompute may be slow\n"
                % (count * len(panels))
            )
        try:
            applyRibsPerSection(panels, count)
        except RibsError as exc:
            FreeCAD.Console.PrintError("Ribs per section: %s\n" % exc)


if FreeCAD.GuiUp:
    from freecad.AirPlaneDesign.live import register

    register("airPlaneDesignRibsPerSection", CommandRibsPerSection())
