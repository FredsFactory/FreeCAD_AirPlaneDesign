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

"""Wing wizard command: opens the dialog, then builds the wing (``wizardBuild``)."""

__title__ = "FreeCAD Airplane Design - wing wizard"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

from airplanedesign.i18n import QT_TRANSLATE_NOOP
from .wingCommon import FreeCAD, FreeCADGui, QtCore, os, smWB_icons_path  # noqa: F401
from . import wizardBuild as WB


class CommandWingWizard:
    "Create a wing from a table of panels (the planform is drawn as you type)."

    def GetResources(self):
        return {
            "Pixmap": os.path.join(smWB_icons_path, "wing2.png"),
            "MenuText": QT_TRANSLATE_NOOP("airPlaneDesignWingWizard", "Wing wizard"),
            "ToolTip": QT_TRANSLATE_NOOP("airPlaneDesignWingWizard", "Create a wing from a table of panels: span, chords, sweep, dihedral, "
            "twist, ribs and cavity of each panel, with a preview of the planform"),
        }

    def IsActive(self):
        return FreeCAD.ActiveDocument is not None

    def Activated(self):
        from PySide import QtWidgets

        from .wizardDialog import WizardDialog

        doc = FreeCAD.ActiveDocument
        base = None
        selection = FreeCADGui.Selection.getSelectionEx()
        if selection:
            base = selection[0].Object
            if hasattr(base, "WingPanels") or not hasattr(base, "Wings"):
                FreeCAD.Console.PrintError(
                    "Wing wizard: select a plane (the new wing is hung on it) or nothing; to add "
                    "a panel to a wing use the wing panel button\n"
                )
                return
        dialog = WizardDialog(FreeCADGui.getMainWindow())
        if not dialog.exec_():
            return  # cancelled: nothing was created
        spec = dialog.spec()
        warnings = []
        doc.openTransaction("Wing wizard")
        try:
            wing = WB.buildWing(
                doc,
                spec["rows"],
                profile=spec["profile"],
                planform=spec["planform"],
                name=spec["name"],
                attach_to=base,
                warnings=warnings,
            )
        except WB.WizardError as exc:
            doc.abortTransaction()
            QtWidgets.QMessageBox.critical(FreeCADGui.getMainWindow(), "Wing wizard", str(exc))
            return
        except Exception:
            doc.abortTransaction()
            raise
        doc.commitTransaction()
        FreeCADGui.Selection.clearSelection()
        FreeCADGui.Selection.addSelection(wing)
        FreeCADGui.activeDocument().activeView().viewAxonometric()
        FreeCADGui.SendMsgToActiveView("ViewFit")
        if warnings:
            QtWidgets.QMessageBox.warning(FreeCADGui.getMainWindow(), "Wing wizard", "\n".join(warnings))


if FreeCAD.GuiUp:
    from airplanedesign.live import register

    register("airPlaneDesignWingWizard", CommandWingWizard())
