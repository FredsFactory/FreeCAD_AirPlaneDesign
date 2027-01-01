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

from freecad.AirPlaneDesign.i18n import QT_TRANSLATE_NOOP, translate
from freecad.AirPlaneDesign.undo import undoStep
from .wingCommon import FreeCAD, FreeCADGui, QtCore, os, smWB_icons_path  # noqa: F401
from . import wizardBuild as WB


def createFromSpec(doc, spec, base=None):
    """The work of the wizard's *Create*, as ONE undo step (``undoStep``): build the wing of ``spec`` (see ``WizardDialog.spec``), hung on ``base`` (a
    plane) when there is one. Returns ``(wing, warnings)``; raises ``WizardError`` (nothing is left in the document)."""
    warnings = []
    with undoStep(doc, translate("UndoStep", "Wing wizard")):
        wing = WB.buildWing(
            doc,
            spec["rows"],
            profile=spec["profile"],
            planform=spec["planform"],
            name=spec["name"],
            attach_to=base,
            warnings=warnings,
            role=spec.get("role"),
            frame=True,  # every surface the wizard makes is in a frame of its own (at the identity unless the plans put it elsewhere)
        )
        from . import wingFrame

        if spec.get("placement") is not None:
            wingFrame.frameOf(wing).Placement = spec["placement"]  # where the plans put it (a fin points up)
            doc.recompute()
        wingFrame.showFrame(wing, base)
    return wing, warnings


def openWingPanel(wing):
    """Open the Wing panel (the dock) on ``wing``: the wizard creates the wing, the panel is where it is refined."""
    from . import wingDock, wingDockModel

    if wingDockModel.isReadable(wing):
        wingDock.showDock().followSelection([wing])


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
        source = None
        selection = FreeCADGui.Selection.getSelectionEx()
        if selection:
            base = selection[0].Object
            if hasattr(base, "WingPanels"):
                source, base = base, None  # a wing is selected: the table starts as a copy of its panels (the new wing is a new one)
            elif not hasattr(base, "Wings"):
                FreeCAD.Console.PrintError(
                    "Wing wizard: select a plane (the new wing is hung on it), a wing (its panels fill the table) or nothing; to add "
                    "a panel to a wing use the wing panel button\n"
                )
                return
        dialog = WizardDialog(FreeCADGui.getMainWindow())
        if source is not None:
            try:
                dialog.loadWing(source)
            except Exception as exc:  # noqa: BLE001 - say why the table is not the wing's, keep the remembered one
                FreeCAD.Console.PrintWarning("Wing wizard: %s\n" % exc)
        if not dialog.exec_():
            return  # cancelled: nothing was created
        spec = dialog.spec()
        try:
            wing, warnings = createFromSpec(doc, spec, base)
        except WB.WizardError as exc:
            QtWidgets.QMessageBox.critical(FreeCADGui.getMainWindow(), "Wing wizard", str(exc))
            return
        FreeCADGui.Selection.clearSelection()
        FreeCADGui.Selection.addSelection(wing)
        FreeCADGui.activeDocument().activeView().viewAxonometric()
        FreeCADGui.SendMsgToActiveView("ViewFit")
        openWingPanel(wing)
        if warnings:
            QtWidgets.QMessageBox.warning(FreeCADGui.getMainWindow(), "Wing wizard", "\n".join(warnings))


if FreeCAD.GuiUp:
    from freecad.AirPlaneDesign.live import register

    register("airPlaneDesignWingWizard", CommandWingWizard())
